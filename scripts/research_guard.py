#!/usr/bin/env python3
"""Serialize managed research windows and retain crash evidence on Linux."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import uuid


class BusyWindow(RuntimeError):
    pass


def other_bounded_services():
    """Reject surviving system services, including an orphan of a dead launcher."""
    if not Path('/run/systemd/system').is_dir():
        return []
    try:
        result = subprocess.run([
            'systemctl', '--system', 'list-units', '--type=service',
            '--state=activating,active,deactivating', '--plain', '--no-legend',
            '--no-pager', 'dexlab-bounded-*',
        ], check=True, capture_output=True, text=True, timeout=5)
        cgroup = Path('/proc/self/cgroup').read_text()
    except (OSError, subprocess.SubprocessError) as error:
        raise BusyWindow('Cannot verify surviving bounded system services') from error
    ancestors = {part for line in cgroup.splitlines() for part in line.split(':', 2)[-1].split('/')}
    return [u for line in result.stdout.splitlines() if line.strip() and (u := line.split()[0]) not in ancestors]


def _proc_table():
    """Return {pid: (state, ppid, pgrp)} for live non-zombie processes."""
    table = {}
    for item in Path('/proc').iterdir():
        if not item.name.isdecimal():
            continue
        try:
            fields = (item / 'stat').read_text().rsplit(')', 1)[1].split()
            if fields[0] not in ('Z', 'X'):
                table[int(item.name)] = (fields[0], int(fields[1]), int(fields[2]))
        except (FileNotFoundError, ProcessLookupError, IndexError, ValueError):
            continue
    return table


def group_members(group):
    """Ignore zombies, which no longer execute or perform I/O."""
    return [pid for pid, (_, _, pgrp) in _proc_table().items() if pgrp == group]


def descendant_pids(root_pids):
    """Find live descendants (even after setsid/setpgid escape) rooted at root_pids."""
    table = _proc_table()
    children_of = {}
    for pid, (_, ppid, _) in table.items():
        children_of.setdefault(ppid, []).append(pid)
    seen, stack = set(), list(root_pids)
    while stack:
        cur = stack.pop()
        for child in children_of.get(cur, ()):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return sorted(seen)


def atomic_json(path, value):
    path = Path(path)
    tmp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    with tmp.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def run_window(lock_path, kind, receipt, command):
    """Called only inside a newly created, private process session."""
    if os.getpid() != os.getpgrp() or os.getpid() != os.getsid(0):
        raise RuntimeError('A private session is required before opening a window')
    lock_path, receipt = Path(lock_path).resolve(), Path(receipt).resolve()
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    active = lock_path.with_name(lock_path.name + '.active.json')
    if receipt in (lock_path, active):
        raise ValueError('Receipt must be separate from lock and active marker')
    with lock_path.open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if services := other_bounded_services():
            raise BusyWindow('Bounded system services remain active: ' + ', '.join(services))
        recovered, recovery_reason = None, None
        boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        if active.exists():
            previous = json.loads(active.read_text())
            prior_boot = previous.get('boot_id')
            rebooted = prior_boot is not None and prior_boot != boot_id
            if not rebooted and (group_members(previous['process_group'])
                                 or any(p in _proc_table() for p in previous.get('escaped_pids', ()))):
                raise BusyWindow('Previous window has surviving processes; preserve it and retry later')
            recovered = previous['id']
            recovery_reason = 'previous_boot' if rebooted else 'no_surviving_processes'
        if receipt.exists():
            raise FileExistsError('Choose a new receipt; existing evidence is immutable')
        state = {
            'schema_version': 2, 'id': uuid.uuid4().hex, 'kind': kind, 'boot_id': boot_id,
            'process_group': os.getpgrp(), 'started_at_unix_s': time.time(),
            'state': 'active', 'recovered_window': recovered, 'recovery_reason': recovery_reason,
        }
        atomic_json(active, state)
        atomic_json(receipt, state)
        start = time.monotonic()
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        proc = subprocess.Popen(command)
        child_pid = proc.pid
        observed_descendants = set()
        while proc.poll() is None:
            observed_descendants.update(descendant_pids([child_pid]))
            time.sleep(0.02)
        returncode = proc.returncode
        live_table = _proc_table()
        survivors = sorted(
            {p for p in group_members(os.getpgrp()) if p != os.getpid()}
            | {p for p in descendant_pids([os.getpid(), child_pid]) if p != os.getpid()}
            | {p for p in observed_descendants if p in live_table and p != os.getpid()}
        )
        if survivors:
            state['escaped_pids'] = survivors
            atomic_json(active, state)
            raise BusyWindow('Command exited with live descendants; active marker retained')
        final_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        state.update({
            'state': 'completed', 'returncode': returncode, 'finished_at_unix_s': time.time(),
            'whole_command_wall_s': time.monotonic() - start,
            'child_user_cpu_s': final_usage.ru_utime - usage.ru_utime,
            'child_system_cpu_s': final_usage.ru_stime - usage.ru_stime,
            'maximum_child_rss_kib': final_usage.ru_maxrss,
            'resource_scope': 'Whole command including setup and subprocesses; RSS is the largest child high-water mark, not summed process-tree peak or physics-step timing.',
        })
        atomic_json(receipt, state)
        active.unlink()
        return returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('run', '_run'))
    parser.add_argument('--lock', required=True, type=Path)
    parser.add_argument('--kind', required=True, choices=('timing', 'archive', 'qualification'))
    parser.add_argument('--receipt', required=True, type=Path)
    if '--' not in sys.argv:
        parser.error('Provide a foreground command after --')
    sep = sys.argv.index('--')
    args, command = parser.parse_args(sys.argv[1:sep]), sys.argv[sep + 1:]
    if not command:
        parser.error('Provide a foreground command after --')
    if args.mode == '_run':
        try:
            raise SystemExit(run_window(args.lock, args.kind, args.receipt, command))
        except BusyWindow as error:
            parser.exit(75, str(error) + '\n')
    child = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), '_run', '--lock', str(args.lock),
         '--kind', args.kind, '--receipt', str(args.receipt), '--', *command],
        start_new_session=True,
    )
    def forward(signum, _frame):
        try:
            os.killpg(child.pid, signum)
        except ProcessLookupError:
            pass
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, forward)
    raise SystemExit(child.wait())


if __name__ == '__main__':
    main()
