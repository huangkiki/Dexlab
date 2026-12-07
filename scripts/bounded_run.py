#!/usr/bin/env python3
"""Run local research in a verified Linux systemd resource envelope."""

import argparse
import hashlib
import json
import math
import os
import re
import signal
from pathlib import Path
import stat
import shutil
import subprocess
import sys
import time
import uuid

from research_guard import atomic_json

FILES = ('memory.max', 'memory.high', 'memory.swap.max', 'cpu.max',
         'pids.max', 'io.max')
PROFILES = {
    'archive': dict(memory=8192, high=6144, cpu=100, tasks=32, timeout=900, read=16777216, write=8388608),
    'experiment': dict(memory=16384, high=15360, cpu=200, tasks=128, timeout=3600, read=33554432, write=16777216),
}
# Explicit opt-in after measured pressure; the default experiment cap is unchanged.
PROFILES['experiment-24g'] = {**PROFILES['experiment'], 'memory': 24576, 'high': 23552}

# Additive profiles preserve every historical experiment envelope.
MEMORY_TIERS_GIB = (8, 16, 24, 32, 40)
TASK_TIERS = (128, 256, 2048)
for gib in MEMORY_TIERS_GIB:
    for cores in (4, 8):
        name = f'adaptive-{gib}g-{cores}c'
        PROFILES[name] = {
            **PROFILES['experiment'], 'memory': gib * 1024,
            'high': (gib - 1) * 1024, 'cpu': cores * 100,
        }
        # Isaac Sim can reach the legacy ceilings during native initialization.
        for task_limit in TASK_TIERS[1:]:
            PROFILES[f'{name}-{task_limit}t'] = {**PROFILES[name], 'tasks': task_limit}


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
            suffix = f'-{task_limit}t' if task_limit != 128 else ''
            return f'adaptive-{gib}g-{cores}c' + suffix
    raise ValueError('Measured peak needs more than the 40 GiB maximum; split the workload')


def freeze_resources(path, peak_receipt=None, complex_model=False, cores=4, task_limit=128):
    """Reuse an immutable batch plan; never silently raise a running batch's cap."""
    measurement = None
    peak = None
    if peak_receipt is not None:
        raw = peak_receipt.read_bytes()
        previous = json.loads(raw)
        telemetry = previous.get('telemetry') or previous
        counters = telemetry.get('final') or telemetry.get('latest') or {}
        peak = int(counters['memory.peak']) / 1024**2
        measurement = {'sha256': hashlib.sha256(raw).hexdigest(), 'peak_mib': peak}
    plan = {'schema_version': 1, 'profile': select_profile(peak, complex_model, cores, task_limit),
            'measurement': measurement, 'complex_model': complex_model,
            'cpu_cores': cores, 'peak_margin': 1.5, 'desktop_reserve_gib': 8}
    if task_limit != 128:
        plan['task_limit'] = task_limit
    # Exclusive create protects existing plans, including interrupted batches.
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('x') as stream:
            json.dump(plan, stream, indent=2)
            stream.write('\n')
    except FileExistsError:
        if json.loads(path.read_text()) != plan:
            raise ValueError('Batch resource plan is frozen; use a new batch to retune resources')
    return plan

METRICS = ('memory.current', 'memory.peak', 'memory.events', 'cpu.stat',
         'pids.current', 'pids.peak', 'pids.events', 'io.stat')


def pressure(root):
    """PSI includes I/O stalls; absence remains explicit, never zero."""
    return {name: (root / name).read_text().strip() if (root / name).exists() else None
            for name in ('memory.pressure', 'cpu.pressure', 'io.pressure')}


def gpu_memory():
    """Whole-device samples, not exclusive ownership or a VRAM high-water mark."""
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=uuid,memory.used,memory.total', '--format=csv,noheader,nounits'],
            text=True, capture_output=True, timeout=2, check=True)
        return result.stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        return None


def verify_gpu_budget(rows, uuid, limit_mib):
    """Check whole-device sampled usage; this is not a driver allocation cap."""
    if not rows or not uuid.startswith('GPU-') or limit_mib <= 0:
        raise RuntimeError('GPU budget requires a UUID and available memory telemetry')
    matches = [line.split(',') for line in rows if line.split(',')[0].strip() == uuid]
    if len(matches) != 1 or len(matches[0]) != 3:
        raise RuntimeError('Selected GPU is missing or ambiguous in memory telemetry')
    try:
        used, total = map(int, matches[0][1:])
    except ValueError as error:
        raise RuntimeError('GPU memory telemetry is not numeric') from error
    if not 0 <= used <= total or not 0 < limit_mib < total:
        raise RuntimeError('GPU memory budget must leave device headroom')
    if used > limit_mib:
        raise RuntimeError(f'Sampled GPU usage {used} MiB exceeds {limit_mib} MiB')
    return {'used_mib': used, 'total_mib': total}


def stop_workload_group(child):
    """Stop only the workload's new session, leaving the telemetry writer alive."""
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
    # Older kernels omit optional high-water files; enforcement stays fail-closed.
    optional_peaks = ('memory.peak', 'pids.peak')
    return {name: (None if name in optional_peaks and not (root / name).exists()
                   else (root / name).read_text().strip()) for name in names}


def verify_limits(root, device, memory, high, profile='archive'):
    policy = PROFILES[profile]
    limits = read_values(root, FILES)
    expected = {'memory.max': str(memory), 'memory.high': str(high),
                'memory.swap.max': '0', 'cpu.max': f"{policy['cpu'] * 1000} 100000",
                'pids.max': str(policy['tasks'])}
    if any(limits[key] != value for key, value in expected.items()):
        raise RuntimeError('Effective cgroup limits differ from the requested envelope')
    rows = {parts[0]: dict(field.split('=', 1) for field in parts[1:])
            for line in limits['io.max'].splitlines() if (parts := line.split())}
    if rows.get(device, {}).get('rbps') != str(policy['read']) or rows.get(device, {}).get('wbps') != str(policy['write']):
        raise RuntimeError('Effective data-device I/O limits are missing or different')
    return limits


def experiment_admission(data_dir, device_number, memory):
    """Require measured headroom and a directly mapped data block device."""
    data_dir = data_dir.resolve(strict=True)
    if not data_dir.is_dir():
        raise ValueError('Data directory must exist')
    device = data_dir.stat().st_dev
    block = Path('/sys/dev/block') / f'{os.major(device)}:{os.minor(device)}'
    if not block.exists():
        raise ValueError('Data directory must reside on a block-backed filesystem')
    block = block.resolve()
    devices = [(block / 'dev').read_text().strip()]
    if (block / 'partition').exists():
        devices.append((block.parent / 'dev').read_text().strip())
    if device_number not in devices:
        raise ValueError('I/O device does not cover the data directory; stacked devices require separate qualification')
    fields = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    available = int(fields['MemAvailable'].split()[0]) * 1024
    free = shutil.disk_usage(data_dir).free
    verify_headroom(available, free, memory)
    return {'available_memory_bytes': available, 'data_free_bytes': free,
            'desktop_reserve_bytes': 8 * 1024**3, 'data_device': device_number}


def verify_headroom(available, free, memory):
    if available < memory + 8 * 1024**3:
        raise RuntimeError('Insufficient available RAM for the envelope plus 8 GiB desktop reserve')
    if free < 20 * 1024**3:
        raise RuntimeError('Data volume requires at least 20 GiB free before admission')


def counters(values, device):
    cpu = dict(line.split() for line in values['cpu.stat'].splitlines())
    rows = {parts[0]: dict(field.split('=', 1) for field in parts[1:])
            for line in values['io.stat'].splitlines() if (parts := line.split())}
    io = rows.get(device, {})
    return int(cpu['usage_usec']), int(io.get('rbytes', 0)), int(io.get('wbytes', 0))


def current_cgroup():
    group = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines()
                 if line.startswith('0::'))
    return Path('/sys/fs/cgroup') / group.lstrip('/')


def verify_service(unit, timeout, tasks):
    result = subprocess.run(['systemctl', '--system', 'show', unit, '--no-pager',
                             '-p', 'LoadState', '-p', 'RuntimeMaxUSec',
                             '-p', 'TasksMax', '-p', 'KillMode'],
                            text=True, capture_output=True, check=True)
    values = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    duration = values.get('RuntimeMaxUSec', '')
    if not re.fullmatch(r'(?:\d+(?:min|h|s)\s*)+', duration):
        raise RuntimeError('Finite service runtime could not be verified')
    seconds = sum(int(value) * {'h': 3600, 'min': 60, 's': 1}[suffix]
                  for value, suffix in re.findall(r'(\d+)(min|h|s)', duration))
    if (values.get('LoadState') != 'loaded' or seconds != timeout
            or values.get('TasksMax') != str(tasks) or values.get('KillMode') != 'control-group'):
        raise RuntimeError('Effective service properties differ from the requested envelope')
    return values


def delegate_containers(root):
    """Keep Docker descendants inside the measured service envelope.

    A cgroup with resident processes cannot host domain-controller children.
    Move this sole supervisor into a child before enabling those controllers;
    limits and telemetry remain on the original service ancestor.
    """
    delegation = subprocess.check_output(
        ['systemctl', '--system', 'show', root.name, '-p', 'Delegate', '--value'], text=True).strip()
    if delegation != 'yes':
        raise RuntimeError('Container execution requires effective systemd delegation')
    if set((root / 'cgroup.procs').read_text().split()) != {str(os.getpid())}:
        raise RuntimeError('Container delegation requires a sole supervisor before launch')
    controllers = {'cpu', 'io', 'memory', 'pids'}
    if not controllers <= set((root / 'cgroup.controllers').read_text().split()):
        raise RuntimeError('Required container resource controllers are unavailable')
    supervisor = root / 'supervisor'
    supervisor.mkdir()
    (supervisor / 'cgroup.procs').write_text(str(os.getpid()))
    (root / 'cgroup.subtree_control').write_text(' '.join('+' + c for c in sorted(controllers)))
    if not controllers <= set((root / 'cgroup.subtree_control').read_text().split()):
        raise RuntimeError('Container resource controllers were not enabled')
    return {'parent': str(root.relative_to('/sys/fs/cgroup')), 'controllers': sorted(controllers)}


def inside(args):
    if os.getuid() == 0:
        raise RuntimeError('Workload must run as an unprivileged user')
    root = current_cgroup()
    limits = verify_limits(root, args.device_number, args.memory_bytes, args.high_bytes, args.profile)
    admission = (experiment_admission(args.data_dir, args.device_number, args.memory_bytes)
                 if args.profile != 'archive' else None)
    service = verify_service(root.name, args.timeout, PROFILES[args.profile]['tasks'])
    delegation = delegate_containers(root) if getattr(args, 'delegate_containers', False) else None
    # Include initialization/GPU-query time in the first counter interval.
    # Taking its timestamp afterwards inflates the first sampled CPU/I/O rate.
    start = time.monotonic()
    state = {'state': 'running', 'profile': args.profile, 'admission': admission,
             'cgroup_path': str(root),
             'effective_service_properties': service,
             'effective_limits': limits,
             'started_at_unix_s': time.time(), 'initial': read_values(root, METRICS),
             'initial_pressure': pressure(root), 'initial_gpu_memory_mib': gpu_memory()}
    if delegation:
        state['container_delegation'] = delegation
    gpu_limit = None
    if getattr(args, 'gpu_uuid', None):
        gpu_limit = {'uuid': args.gpu_uuid, 'limit_mib': args.gpu_memory_limit_mib,
                     'sampling_interval_s': 2,
                     'scope': 'Whole-device sampled stop threshold, not a hard allocation limit'}
        verify_gpu_budget(state['initial_gpu_memory_mib'], args.gpu_uuid, args.gpu_memory_limit_mib)
        state['gpu_budget'] = gpu_limit
    atomic_json(args.telemetry, state)
    previous_time = start
    previous = counters(state['initial'], args.device_number)
    peaks = [0.0, 0.0, 0.0]
    peak_memory = 0
    peak_tasks = 0
    next_gpu_sample = start
    gpu_samples = []
    child_options = {'start_new_session': True} if gpu_limit else {}
    if delegation:
        child_options['env'] = {**os.environ, 'DEXLAB_BOUNDED_CGROUP': '/' + delegation['parent']}
    child = subprocess.Popen(args.command, **child_options)
    stop_reason = None
    while child.poll() is None:
        now = time.monotonic()
        latest = read_values(root, METRICS)
        current = counters(latest, args.device_number)
        rates = [(new - old) / (now - previous_time) for new, old in zip(current, previous)]
        rates[0] /= 1e6
        peaks = [max(old, new) for old, new in zip(peaks, rates)]
        state.update(wall_s=now - start, latest=latest,
                     pressure=pressure(root),
                     sampled_peak_cpu_cores=peaks[0], sampled_peak_read_bytes_s=peaks[1],
                     sampled_peak_write_bytes_s=peaks[2], sampling_interval_s=0.25)
        if latest.get('memory.current') is not None:
            peak_memory = max(peak_memory, int(latest['memory.current']))
        if latest.get('pids.current') is not None:
            peak_tasks = max(peak_tasks, int(latest['pids.current']))
        state.update(sampled_peak_memory_bytes=peak_memory or None,
                     sampled_peak_tasks=peak_tasks or None)
        if now >= next_gpu_sample:
            gpu_samples.append({'wall_s': now - start, 'devices': gpu_memory()})
            state['gpu_memory_samples_mib'] = gpu_samples
            next_gpu_sample = now + (2 if gpu_limit else 10)
            if gpu_limit:
                try:
                    verify_gpu_budget(gpu_samples[-1]['devices'], gpu_limit['uuid'], gpu_limit['limit_mib'])
                except RuntimeError as error:
                    stop_reason = str(error)
                    state['gpu_budget_stop_reason'] = stop_reason
                    atomic_json(args.telemetry, state)
                    stop_workload_group(child)
                    break
        previous_time, previous = now, current
        atomic_json(args.telemetry, state)
        time.sleep(0.25)
    final_gpu = gpu_memory()
    if gpu_limit and stop_reason is None:
        try:
            verify_gpu_budget(final_gpu, gpu_limit['uuid'], gpu_limit['limit_mib'])
        except RuntimeError as error:
            stop_reason = str(error)
            state['gpu_budget_stop_reason'] = stop_reason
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
    device_number = f'{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}'
    if args.profile != 'archive':
        experiment_admission(args.data_dir, device_number, args.memory_mib * 1024**2)
    args.receipt = args.receipt.resolve()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive reservation preserves previous evidence even across failed launches.
    with args.receipt.open('x') as stream:
        json.dump({'state': 'starting', 'started_at_unix_s': time.time()}, stream)
    telemetry = args.receipt.with_name(args.receipt.name + '.cgroup.json')
    if telemetry.exists():
        raise FileExistsError('Existing cgroup evidence must not be overwritten')
    unit = 'dexlab-bounded-' + uuid.uuid4().hex
    memory, high = args.memory_mib * 1024 ** 2, args.high_mib * 1024 ** 2
    properties = [f'MemoryMax={memory}', f'MemoryHigh={high}', 'MemorySwapMax=0',
                  f"CPUQuota={policy['cpu']}%", 'CPUQuotaPeriodSec=100ms', f"TasksMax={policy['tasks']}",
                  f'RuntimeMaxSec={args.timeout}', 'TimeoutStopSec=5',
                  'KillMode=control-group', 'OOMPolicy=stop', 'Nice=15',
                  'CPUAccounting=yes', 'MemoryAccounting=yes', 'IOAccounting=yes',
                  'IOSchedulingClass=idle', f'WorkingDirectory={Path.cwd()}',
                  f"IOReadBandwidthMax={device} {policy['read']}",
                  f"IOWriteBandwidthMax={device} {policy['write']}"]
    if args.delegate_containers:
        properties.append('Delegate=yes')
    command = ['sudo', '-n', 'systemd-run', '--wait', '--pipe', '--unit=' + unit,
               '--uid=' + str(os.getuid()), '--gid=' + str(os.getgid())]
    for prop in properties:
        command += ['-p', prop]
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        command += ['--setenv=' + key + '=' + str(policy['cpu'] // 100)]
    # Inherit only the caller's proxy routing, not authentication configuration.
    for key, value in os.environ.items():
        if key.lower() in ('http_proxy', 'https_proxy', 'all_proxy', 'no_proxy'):
            command += ['--setenv=' + key + '=' + value]
    command += [sys.executable, str(Path(__file__).resolve()), '--inside',
                '--profile', args.profile, '--timeout', str(args.timeout), '--device-number', device_number,
                '--memory-bytes', str(memory), '--high-bytes', str(high),
                '--telemetry', str(telemetry)]
    if args.data_dir is not None:
        command += ['--data-dir', str(args.data_dir.resolve())]
    if args.gpu_uuid:
        command += ['--gpu-uuid', args.gpu_uuid, '--gpu-memory-limit-mib', str(args.gpu_memory_limit_mib)]
    if args.delegate_containers:
        command += ['--delegate-containers']
    command += ['--', *args.command]
    start = time.monotonic()
    result = subprocess.run(command, check=False)
    query = subprocess.run(['systemctl', '--system', 'show', unit, '--no-pager', '-p', 'LoadState',
                            '-p', 'Result', '-p', 'ExecMainStatus', '-p', 'MemoryPeak',
                            '-p', 'CPUUsageNSec', '-p', 'IOReadBytes', '-p', 'IOWriteBytes',
                            '-p', 'RuntimeMaxUSec', '-p', 'TasksMax', '-p', 'KillMode'],
                           text=True, capture_output=True)
    telemetry_data = json.loads(telemetry.read_text()) if telemetry.exists() else None
    properties = dict(line.split('=', 1) for line in query.stdout.splitlines() if '=' in line)
    complete = (telemetry_data is not None and telemetry_data.get('state') == 'completed'
                and telemetry_data.get('returncode') == 0)
    code = result.returncode or (0 if complete else 1)
    data = {'state': 'completed' if code == 0 else 'failed',
            'resource_plan': getattr(args, 'resource_selection', None),
            'returncode': code, 'wall_s': time.monotonic() - start,
            'service': unit,
            'service_properties': query.stdout if properties.get('LoadState') == 'loaded' else None,
            'service_query_state': properties.get('LoadState', 'unavailable'),
            'service_query_returncode': query.returncode,
            'telemetry': telemetry_data,
            'measurement_scope': 'Whole service, not physics throughput. memory.peak is a kernel high-water mark; CPU/I/O counters are cumulative; reported rate peaks are interval-sampled estimates, not instantaneous peaks. Missing final telemetry means interruption, not successful validation.'}
    atomic_json(args.receipt, data)
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--delegate-containers', action='store_true',
                        help='Expose DEXLAB_BOUNDED_CGROUP for Docker children inside this measured envelope')
    parser.add_argument('--io-device', type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--profile', choices=[*PROFILES, 'adaptive'], default='archive')
    parser.add_argument('--resource-plan', type=Path, help='Immutable plan shared by one batch')
    parser.add_argument('--peak-receipt', type=Path, help='Previous measured bounded-run receipt')
    parser.add_argument('--complex-model', action='store_true')
    parser.add_argument('--cpu-cores', type=int, choices=(4, 8), default=4)
    parser.add_argument('--task-limit', type=int, choices=TASK_TIERS, default=128,
                        help='Threads/processes allowed; a non-default limit requires a new frozen adaptive plan')
    parser.add_argument('--data-dir', type=Path, help='Required existing data volume directory for experiments')
    parser.add_argument('--gpu-uuid', help='Opt in to sampled whole-device memory admission and stopping')
    parser.add_argument('--gpu-memory-limit-mib', type=int,
                        help='Paired with --gpu-uuid; sampled every 2 s, not a hard GPU allocation cap')
    parser.add_argument('--timeout', type=int)
    parser.add_argument('--memory-mib', type=int)
    parser.add_argument('--high-mib', type=int)
    parser.add_argument('--device-number', help=argparse.SUPPRESS)
    parser.add_argument('--memory-bytes', type=int, help=argparse.SUPPRESS)
    parser.add_argument('--high-bytes', type=int, help=argparse.SUPPRESS)
    parser.add_argument('--telemetry', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if bool(args.gpu_uuid) != (args.gpu_memory_limit_mib is not None) or \
            (args.gpu_memory_limit_mib is not None and args.gpu_memory_limit_mib <= 0):
        parser.error('Provide a GPU UUID together with a positive sampled memory limit')
    if args.profile == 'adaptive':
        if args.inside or args.resource_plan is None or args.memory_mib is not None or args.high_mib is not None:
            parser.error('Adaptive launch requires --resource-plan and forbids memory overrides')
        args.resource_selection = freeze_resources(
            args.resource_plan, args.peak_receipt, args.complex_model, args.cpu_cores, args.task_limit)
        args.profile = args.resource_selection['profile']
    elif (args.resource_plan is not None or args.peak_receipt is not None or args.complex_model
          or args.cpu_cores != 4 or args.task_limit != 128):
        parser.error('Resource selection options require --profile adaptive')
    policy = PROFILES[args.profile]
    args.memory_mib = policy['memory'] if args.memory_mib is None else args.memory_mib
    args.high_mib = policy['high'] if args.high_mib is None else args.high_mib
    args.timeout = policy['timeout'] if args.timeout is None else args.timeout
    if args.command[:1] == ['--']:
        args.command = args.command[1:]
    if not args.command:
        parser.error('Provide a foreground command after --')
    if not args.inside and (args.io_device is None or args.receipt is None
                            or not 0 < args.high_mib <= args.memory_mib <= policy['memory']
                            or not 0 < args.timeout <= 3600):
        parser.error('Require device, fresh receipt, 0 < high <= memory <= profile cap, and timeout <= 3600 s')
    if args.profile != 'archive' and args.data_dir is None:
        parser.error('Experiment profile requires --data-dir')
    return inside(args) if args.inside else launch(args)


if __name__ == '__main__':
    raise SystemExit(main())
