#!/usr/bin/env python3
"""Run local research in a verified Linux systemd resource envelope."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid

try:
    from scripts.research_guard import atomic_json
except ModuleNotFoundError:
    from research_guard import atomic_json

FILES = ('memory.max', 'memory.high', 'memory.swap.max', 'cpu.max', 'pids.max', 'io.max')
METRICS = ('memory.current', 'memory.peak', 'memory.events', 'cpu.stat',
           'pids.current', 'pids.peak', 'pids.events', 'io.stat')
MEMORY_TIERS_GIB = (8, 16, 24, 32, 40)
TASK_TIERS = (128, 256, 2048)

_EXP = dict(memory=16384, high=15360, cpu=200, tasks=128, timeout=3600, read=33554432, write=16777216)
PROFILES = {
    'archive': dict(memory=8192, high=6144, cpu=100, tasks=32, timeout=900, read=16777216, write=8388608),
    'experiment': _EXP,
    'experiment-24g': {**_EXP, 'memory': 24576, 'high': 23552},
    **{
        f'adaptive-{g}g-{c}c' + (f'-{t}t' if t != 128 else ''): {
            **_EXP, 'memory': g * 1024, 'high': (g - 1) * 1024, 'cpu': c * 100, 'tasks': t,
        }
        for g in MEMORY_TIERS_GIB for c in (4, 8) for t in TASK_TIERS
    },
}


def select_profile(peak_mib=None, complex_model=False, cores=4, task_limit=128):
    if cores not in (4, 8):
        raise ValueError('CPU quota must be 4 or 8 core equivalents')
    if task_limit not in TASK_TIERS:
        raise ValueError('Task limit must be 128, 256 or 2048')
    if peak_mib is not None and (not math.isfinite(peak_mib) or peak_mib <= 0):
        raise ValueError('Measured peak must be finite and positive')
    required = peak_mib * 1.5 if peak_mib is not None else (24 if complex_model else 16) * 1024
    for gib in MEMORY_TIERS_GIB:
        if gib * 1024 >= required:
            return f'adaptive-{gib}g-{cores}c' + (f'-{task_limit}t' if task_limit != 128 else '')
    raise ValueError('Measured peak needs more than the 40 GiB maximum; split the workload')


def freeze_resources(path, peak_receipt=None, complex_model=False, cores=4, task_limit=128):
    """Reuse an immutable batch plan; never silently raise a running batch's cap."""
    measurement, peak = None, None
    if peak_receipt is not None:
        raw = peak_receipt.read_bytes()
        prev = json.loads(raw)
        tel = prev.get('telemetry') or prev
        peak = int((tel.get('final') or tel.get('latest') or {})['memory.peak']) / 1024**2
        measurement = {'sha256': hashlib.sha256(raw).hexdigest(), 'peak_mib': peak}
    plan = {
        'schema_version': 1, 'profile': select_profile(peak, complex_model, cores, task_limit),
        'measurement': measurement, 'complex_model': complex_model,
        'cpu_cores': cores, 'peak_margin': 1.5, 'desktop_reserve_gib': 8,
        **({'task_limit': task_limit} if task_limit != 128 else {}),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('x') as stream:
            json.dump(plan, stream, indent=2)
            stream.write('\n')
    except FileExistsError:
        if json.loads(path.read_text()) != plan:
            raise ValueError('Batch resource plan is frozen; use a new batch to retune resources')
    return plan


def pressure(root):
    return {n: (root / n).read_text().strip() if (root / n).exists() else None
            for n in ('memory.pressure', 'cpu.pressure', 'io.pressure')}


def gpu_memory():
    try:
        res = subprocess.run(
            ['nvidia-smi', '--query-gpu=uuid,memory.used,memory.total', '--format=csv,noheader,nounits'],
            text=True, capture_output=True, timeout=2, check=True)
        return res.stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        return None


def verify_gpu_budget(rows, uuid_str, limit_mib):
    if not rows or not uuid_str.startswith('GPU-') or limit_mib <= 0:
        raise RuntimeError('GPU budget requires a UUID and available memory telemetry')
    matches = [line.split(',') for line in rows if line.split(',')[0].strip() == uuid_str]
    if len(matches) != 1 or len(matches[0]) != 3:
        raise RuntimeError('Selected GPU is missing or ambiguous in memory telemetry')
    try:
        used, total = map(int, matches[0][1:])
    except ValueError as err:
        raise RuntimeError('GPU memory telemetry is not numeric') from err
    if not 0 <= used <= total or not 0 < limit_mib < total:
        raise RuntimeError('GPU memory budget must leave device headroom')
    if used > limit_mib:
        raise RuntimeError(f'Sampled GPU usage {used} MiB exceeds {limit_mib} MiB')
    return {'used_mib': used, 'total_mib': total}


def stop_workload_group(child):
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        return child.wait()
    try:
        return child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        return child.wait(timeout=5)


def read_values(root, names):
    return {n: (None if n in ('memory.peak', 'pids.peak') and not (root / n).exists()
                else (root / n).read_text().strip()) for n in names}


def verify_limits(root, device, memory, high, profile='archive'):
    policy = PROFILES[profile]
    limits = read_values(root, FILES)
    expected = {'memory.max': str(memory), 'memory.high': str(high), 'memory.swap.max': '0',
                'cpu.max': f"{policy['cpu'] * 1000} 100000", 'pids.max': str(policy['tasks'])}
    if any(limits[k] != v for k, v in expected.items()):
        raise RuntimeError('Effective cgroup limits differ from the requested envelope')
    rows = {p[0]: dict(f.split('=', 1) for f in p[1:]) for l in limits['io.max'].splitlines() if (p := l.split())}
    if rows.get(device, {}).get('rbps') != str(policy['read']) or rows.get(device, {}).get('wbps') != str(policy['write']):
        raise RuntimeError('Effective data-device I/O limits are missing or different')
    return limits


def verify_headroom(available, free, memory):
    if available < memory + 8 * 1024**3:
        raise RuntimeError('Insufficient available RAM for the envelope plus 8 GiB desktop reserve')
    if free < 20 * 1024**3:
        raise RuntimeError('Data volume requires at least 20 GiB free before admission')


def experiment_admission(data_dir, device_number, memory):
    data_dir = data_dir.resolve(strict=True)
    if not data_dir.is_dir():
        raise ValueError('Data directory must exist')
    dev = data_dir.stat().st_dev
    block = Path('/sys/dev/block') / f'{os.major(dev)}:{os.minor(dev)}'
    if not block.exists():
        raise ValueError('Data directory must reside on a block-backed filesystem')
    block = block.resolve()
    devices = [(block / 'dev').read_text().strip()]
    if (block / 'partition').exists():
        devices.append((block.parent / 'dev').read_text().strip())
    if device_number not in devices:
        raise ValueError('I/O device does not cover the data directory; stacked devices require separate qualification')
    mem = dict(l.split(':', 1) for l in Path('/proc/meminfo').read_text().splitlines())
    available = int(mem['MemAvailable'].split()[0]) * 1024
    free = shutil.disk_usage(data_dir).free
    verify_headroom(available, free, memory)
    return {'available_memory_bytes': available, 'data_free_bytes': free,
            'desktop_reserve_bytes': 8 * 1024**3, 'data_device': device_number}


def counters(values, device):
    cpu = dict(l.split() for l in values['cpu.stat'].splitlines())
    rows = {p[0]: dict(f.split('=', 1) for f in p[1:]) for l in values['io.stat'].splitlines() if (p := l.split())}
    io = rows.get(device, {})
    return int(cpu['usage_usec']), int(io.get('rbytes', 0)), int(io.get('wbytes', 0))


def current_cgroup():
    grp = next(l[3:] for l in Path('/proc/self/cgroup').read_text().splitlines() if l.startswith('0::'))
    return Path('/sys/fs/cgroup') / grp.lstrip('/')


def verify_service(unit, timeout, tasks):
    out = subprocess.run(
        ['systemctl', '--system', 'show', unit, '--no-pager', '-p', 'LoadState',
         '-p', 'RuntimeMaxUSec', '-p', 'TasksMax', '-p', 'KillMode'],
        text=True, capture_output=True, check=True).stdout
    vals = dict(l.split('=', 1) for l in out.splitlines() if '=' in l)
    dur = vals.get('RuntimeMaxUSec', '')
    if not re.fullmatch(r'(?:\d+(?:min|h|s)\s*)+', dur):
        raise RuntimeError('Finite service runtime could not be verified')
    secs = sum(int(v) * {'h': 3600, 'min': 60, 's': 1}[s] for v, s in re.findall(r'(\d+)(min|h|s)', dur))
    if vals.get('LoadState') != 'loaded' or secs != timeout or vals.get('TasksMax') != str(tasks) or vals.get('KillMode') != 'control-group':
        raise RuntimeError('Effective service properties differ from the requested envelope')
    return vals


def delegate_containers(root):
    if subprocess.check_output(['systemctl', '--system', 'show', root.name, '-p', 'Delegate', '--value'], text=True).strip() != 'yes':
        raise RuntimeError('Container execution requires effective systemd delegation')
    if set((root / 'cgroup.procs').read_text().split()) != {str(os.getpid())}:
        raise RuntimeError('Container delegation requires a sole supervisor before launch')
    ctrls = {'cpu', 'io', 'memory', 'pids'}
    if not ctrls <= set((root / 'cgroup.controllers').read_text().split()):
        raise RuntimeError('Required container resource controllers are unavailable')
    sup = root / 'supervisor'
    sup.mkdir()
    (sup / 'cgroup.procs').write_text(str(os.getpid()))
    (root / 'cgroup.subtree_control').write_text(' '.join('+' + c for c in sorted(ctrls)))
    if not ctrls <= set((root / 'cgroup.subtree_control').read_text().split()):
        raise RuntimeError('Container resource controllers were not enabled')
    return {'parent': str(root.relative_to('/sys/fs/cgroup')), 'controllers': sorted(ctrls)}


def inside(args):
    if os.getuid() == 0:
        raise RuntimeError('Workload must run as an unprivileged user')
    root = current_cgroup()
    limits = verify_limits(root, args.device_number, args.memory_bytes, args.high_bytes, args.profile)
    admission = experiment_admission(args.data_dir, args.device_number, args.memory_bytes) if args.profile != 'archive' else None
    service = verify_service(root.name, args.timeout, PROFILES[args.profile]['tasks'])
    delegation = delegate_containers(root) if getattr(args, 'delegate_containers', False) else None
    start = time.monotonic()
    state = {
        'state': 'running', 'profile': args.profile, 'admission': admission, 'cgroup_path': str(root),
        'effective_service_properties': service, 'effective_limits': limits,
        'started_at_unix_s': time.time(), 'initial': read_values(root, METRICS),
        'initial_pressure': pressure(root), 'initial_gpu_memory_mib': gpu_memory(),
        **({'container_delegation': delegation} if delegation else {}),
    }
    gpu_limit = None
    if getattr(args, 'gpu_uuid', None):
        gpu_limit = {'uuid': args.gpu_uuid, 'limit_mib': args.gpu_memory_limit_mib, 'sampling_interval_s': 2,
                     'scope': 'Whole-device sampled stop threshold, not a hard allocation limit'}
        verify_gpu_budget(state['initial_gpu_memory_mib'], args.gpu_uuid, args.gpu_memory_limit_mib)
        state['gpu_budget'] = gpu_limit
    atomic_json(args.telemetry, state)
    prev_t, prev = start, counters(state['initial'], args.device_number)
    peaks, peak_mem, peak_tasks, next_gpu, gpu_samples, stop_reason = [0.0, 0.0, 0.0], 0, 0, start, [], None
    opts = {'start_new_session': True} if gpu_limit else {}
    if delegation:
        opts['env'] = {**os.environ, 'DEXLAB_BOUNDED_CGROUP': '/' + delegation['parent']}
    child = subprocess.Popen(args.command, **opts)
    while child.poll() is None:
        now = time.monotonic()
        latest = read_values(root, METRICS)
        cur = counters(latest, args.device_number)
        rates = [(n - o) / (now - prev_t) for n, o in zip(cur, prev)]
        rates[0] /= 1e6
        peaks = [max(o, n) for o, n in zip(peaks, rates)]
        peak_mem = max(peak_mem, int(latest['memory.current'])) if latest.get('memory.current') is not None else peak_mem
        peak_tasks = max(peak_tasks, int(latest['pids.current'])) if latest.get('pids.current') is not None else peak_tasks
        state.update(wall_s=now - start, latest=latest, pressure=pressure(root),
                     sampled_peak_cpu_cores=peaks[0], sampled_peak_read_bytes_s=peaks[1],
                     sampled_peak_write_bytes_s=peaks[2], sampling_interval_s=0.25,
                     sampled_peak_memory_bytes=peak_mem or None, sampled_peak_tasks=peak_tasks or None)
        if now >= next_gpu:
            gpu_samples.append({'wall_s': now - start, 'devices': gpu_memory()})
            state['gpu_memory_samples_mib'] = gpu_samples
            next_gpu = now + (2 if gpu_limit else 10)
            if gpu_limit:
                try:
                    verify_gpu_budget(gpu_samples[-1]['devices'], gpu_limit['uuid'], gpu_limit['limit_mib'])
                except RuntimeError as err:
                    stop_reason = state['gpu_budget_stop_reason'] = str(err)
                    atomic_json(args.telemetry, state)
                    stop_workload_group(child)
                    break
        prev_t, prev = now, cur
        atomic_json(args.telemetry, state)
        time.sleep(0.25)
    final_gpu = gpu_memory()
    if gpu_limit and stop_reason is None:
        try:
            verify_gpu_budget(final_gpu, gpu_limit['uuid'], gpu_limit['limit_mib'])
        except RuntimeError as err:
            stop_reason = state['gpu_budget_stop_reason'] = str(err)
    code = 125 if stop_reason is not None else child.returncode
    state.update(state='completed', returncode=code, workload_returncode=child.returncode,
                 wall_s=time.monotonic() - start, final=read_values(root, METRICS),
                 final_pressure=pressure(root), final_gpu_memory_mib=final_gpu)
    atomic_json(args.telemetry, state)
    return code


def launch(args):
    policy = PROFILES[args.profile]
    device = args.io_device.resolve(strict=True)
    info = device.stat()
    if not stat.S_ISBLK(info.st_mode):
        raise ValueError('I/O device must be a block device')
    if os.getuid() == 0:
        raise ValueError('Launch as the ordinary workload owner, not root')
    dev_num = f'{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}'
    if args.profile != 'archive':
        experiment_admission(args.data_dir, dev_num, args.memory_mib * 1024**2)
    args.receipt = args.receipt.resolve()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open('x') as stream:
        json.dump({'state': 'starting', 'started_at_unix_s': time.time()}, stream)
    telemetry = args.receipt.with_name(args.receipt.name + '.cgroup.json')
    if telemetry.exists():
        raise FileExistsError('Existing cgroup evidence must not be overwritten')
    unit = 'dexlab-bounded-' + uuid.uuid4().hex
    mem, high = args.memory_mib * 1024**2, args.high_mib * 1024**2
    props = [
        f'MemoryMax={mem}', f'MemoryHigh={high}', 'MemorySwapMax=0',
        f"CPUQuota={policy['cpu']}%", 'CPUQuotaPeriodSec=100ms', f"TasksMax={policy['tasks']}",
        f'RuntimeMaxSec={args.timeout}', 'TimeoutStopSec=5', 'KillMode=control-group',
        'OOMPolicy=stop', 'Nice=15', 'CPUAccounting=yes', 'MemoryAccounting=yes',
        'IOAccounting=yes', 'IOSchedulingClass=idle', f'WorkingDirectory={Path.cwd()}',
        f"IOReadBandwidthMax={device} {policy['read']}", f"IOWriteBandwidthMax={device} {policy['write']}",
        *(['Delegate=yes'] if args.delegate_containers else []),
    ]
    cmd = ['sudo', '-n', 'systemd-run', '--wait', '--pipe', f'--unit={unit}',
           f'--uid={os.getuid()}', f'--gid={os.getgid()}', *[x for p in props for x in ('-p', p)]]
    cmd += [f'--setenv={k}={policy["cpu"] // 100}' for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')]
    cmd += [f'--setenv={k}={v}' for k, v in os.environ.items() if k.lower() in ('http_proxy', 'https_proxy', 'all_proxy', 'no_proxy')]
    cmd += [sys.executable, str(Path(__file__).resolve()), '--inside', '--profile', args.profile,
            '--timeout', str(args.timeout), '--device-number', dev_num,
            '--memory-bytes', str(mem), '--high-bytes', str(high), '--telemetry', str(telemetry)]
    if args.data_dir is not None:
        cmd += ['--data-dir', str(args.data_dir.resolve())]
    if args.gpu_uuid:
        cmd += ['--gpu-uuid', args.gpu_uuid, '--gpu-memory-limit-mib', str(args.gpu_memory_limit_mib)]
    if args.delegate_containers:
        cmd += ['--delegate-containers']
    cmd += ['--', *args.command]
    start = time.monotonic()
    res = subprocess.run(cmd, check=False)
    query = subprocess.run(
        ['systemctl', '--system', 'show', unit, '--no-pager', '-p', 'LoadState', '-p', 'Result',
         '-p', 'ExecMainStatus', '-p', 'MemoryPeak', '-p', 'CPUUsageNSec', '-p', 'IOReadBytes',
         '-p', 'IOWriteBytes', '-p', 'RuntimeMaxUSec', '-p', 'TasksMax', '-p', 'KillMode'],
        text=True, capture_output=True)
    tel_data = json.loads(telemetry.read_text()) if telemetry.exists() else None
    qprops = dict(l.split('=', 1) for l in query.stdout.splitlines() if '=' in l)
    complete = tel_data is not None and tel_data.get('state') == 'completed' and tel_data.get('returncode') == 0
    code = res.returncode or (0 if complete else 1)
    atomic_json(args.receipt, {
        'state': 'completed' if code == 0 else 'failed', 'resource_plan': getattr(args, 'resource_selection', None),
        'returncode': code, 'wall_s': time.monotonic() - start, 'service': unit,
        'service_properties': query.stdout if qprops.get('LoadState') == 'loaded' else None,
        'service_query_state': qprops.get('LoadState', 'unavailable'), 'service_query_returncode': query.returncode,
        'telemetry': tel_data,
        'measurement_scope': 'Whole service, not physics throughput. memory.peak is a kernel high-water mark; CPU/I/O counters are cumulative; reported rate peaks are interval-sampled estimates, not instantaneous peaks. Missing final telemetry means interruption, not successful validation.',
    })
    return code


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--delegate-containers', action='store_true')
    p.add_argument('--io-device', type=Path)
    p.add_argument('--receipt', type=Path)
    p.add_argument('--profile', choices=[*PROFILES, 'adaptive'], default='archive')
    p.add_argument('--resource-plan', type=Path)
    p.add_argument('--peak-receipt', type=Path)
    p.add_argument('--complex-model', action='store_true')
    p.add_argument('--cpu-cores', type=int, choices=(4, 8), default=4)
    p.add_argument('--task-limit', type=int, choices=TASK_TIERS, default=128)
    p.add_argument('--data-dir', type=Path)
    p.add_argument('--gpu-uuid')
    p.add_argument('--gpu-memory-limit-mib', type=int)
    p.add_argument('--timeout', type=int)
    p.add_argument('--memory-mib', type=int)
    p.add_argument('--high-mib', type=int)
    for hidden, kw in (('--device-number', {}), ('--memory-bytes', {'type': int}),
                       ('--high-bytes', {'type': int}), ('--telemetry', {'type': Path})):
        p.add_argument(hidden, help=argparse.SUPPRESS, **kw)
    p.add_argument('command', nargs=argparse.REMAINDER)
    args = p.parse_args()
    if bool(args.gpu_uuid) != (args.gpu_memory_limit_mib is not None) or (args.gpu_memory_limit_mib is not None and args.gpu_memory_limit_mib <= 0):
        p.error('Provide a GPU UUID together with a positive sampled memory limit')
    if args.profile == 'adaptive':
        if args.inside or args.resource_plan is None or args.memory_mib is not None or args.high_mib is not None:
            p.error('Adaptive launch requires --resource-plan and forbids memory overrides')
        args.resource_selection = freeze_resources(args.resource_plan, args.peak_receipt, args.complex_model, args.cpu_cores, args.task_limit)
        args.profile = args.resource_selection['profile']
    elif args.resource_plan is not None or args.peak_receipt is not None or args.complex_model or args.cpu_cores != 4 or args.task_limit != 128:
        p.error('Resource selection options require --profile adaptive')
    pol = PROFILES[args.profile]
    args.memory_mib = pol['memory'] if args.memory_mib is None else args.memory_mib
    args.high_mib = pol['high'] if args.high_mib is None else args.high_mib
    args.timeout = pol['timeout'] if args.timeout is None else args.timeout
    if args.command[:1] == ['--']:
        args.command = args.command[1:]
    if not args.command:
        p.error('Provide a foreground command after --')
    if not args.inside and (args.io_device is None or args.receipt is None
                            or not 0 < args.high_mib <= args.memory_mib <= pol['memory'] or not 0 < args.timeout <= 3600):
        p.error('Require device, fresh receipt, 0 < high <= memory <= profile cap, and timeout <= 3600 s')
    if args.profile != 'archive' and args.data_dir is None:
        p.error('Experiment profile requires --data-dir')
    return inside(args) if args.inside else launch(args)


if __name__ == '__main__':
    raise SystemExit(main())
