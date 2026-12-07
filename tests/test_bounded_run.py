"""Fail-closed checks before an archival workload may start."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch
from types import SimpleNamespace

SCRIPTS = Path(__file__).parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from bounded_run import (verify_limits, verify_headroom, verify_service, main,
                         select_profile, freeze_resources, pressure, PROFILES, inside, read_values,
                         verify_gpu_budget, stop_workload_group, delegate_containers)
from archive_run import record_stage
sys.path.pop(0)


class AdaptiveResourceTests(unittest.TestCase):
    def test_container_delegation_fails_before_mutation_without_service_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch('bounded_run.subprocess.check_output', return_value='no\n'):
                with self.assertRaisesRegex(RuntimeError, 'effective systemd delegation'):
                    delegate_containers(root)
            self.assertEqual(list(root.iterdir()), [])

    def test_container_delegation_refuses_to_move_unrelated_processes(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'cgroup.procs').write_text(f'{os.getpid()}\n999999999\n')
            with patch('bounded_run.subprocess.check_output', return_value='yes\n'):
                with self.assertRaisesRegex(RuntimeError, 'sole supervisor'):
                    delegate_containers(root)
            self.assertFalse((root / 'supervisor').exists())

    def test_gpu_budget_rejects_unknown_usage_and_preserves_headroom(self):
        rows = ['GPU-selected, 2000, 23028', 'GPU-other, 22000, 24000']
        self.assertEqual(verify_gpu_budget(rows, 'GPU-selected', 20480)['used_mib'], 2000)
        for observation, uuid, limit in ((None, 'GPU-selected', 20480),
                (rows, 'GPU-missing', 20480), (rows, 'GPU-selected', 23028),
                (rows, 'GPU-other', 20480), (['GPU-selected, N/A, 23028'], 'GPU-selected', 20480)):
            with self.assertRaises(RuntimeError):
                verify_gpu_budget(observation, uuid, limit)

    def test_gpu_overage_stops_only_workload_and_retains_final_receipt(self):
        clock, receipts, usage = [0.], [], iter([100, 201, 100])

        def gpu():
            clock[0] += .1
            return [f'GPU-selected, {next(usage)}, 1000']

        def values(*args):
            return {'cpu.stat': f'usage_usec {int(clock[0] * 1e6)}', 'io.stat': '',
                    'memory.current': str(int(clock[0] * 1024**2)), 'pids.current': '7'}

        args = SimpleNamespace(device_number='8:0', memory_bytes=1, high_bytes=1,
            profile='archive', timeout=10, telemetry=Path('unused'), command=['unused'],
            gpu_uuid='GPU-selected', gpu_memory_limit_mib=200)
        replacements = {'os.getuid': lambda: 1000, 'current_cgroup': lambda: Path('/unused'),
            'verify_limits': lambda *a: {}, 'verify_service': lambda *a: {}, 'read_values': values,
            'pressure': lambda *a: {}, 'gpu_memory': gpu, 'time.monotonic': lambda: clock[0],
            'time.sleep': lambda seconds: clock.__setitem__(0, clock[0] + seconds),
            'atomic_json': lambda path, state: receipts.append(deepcopy(state))}
        with ExitStack() as stack:
            for name, replacement in replacements.items():
                stack.enter_context(patch('bounded_run.' + name, replacement))
            popen = stack.enter_context(patch('bounded_run.subprocess.Popen'))
            child = popen.return_value
            child.poll.return_value = None
            child.returncode = -15
            stop = stack.enter_context(patch('bounded_run.stop_workload_group'))
            self.assertEqual(inside(args), 125)
            popen.assert_called_once_with(['unused'], start_new_session=True)
            stop.assert_called_once_with(child)
        self.assertEqual(receipts[-1]['returncode'], 125)
        self.assertEqual(receipts[-1]['state'], 'completed')
        self.assertIn('exceeds', receipts[-1]['gpu_budget_stop_reason'])
        self.assertIn('final', receipts[-1])

    def test_workload_group_termination_does_not_target_telemetry_process(self):
        import signal
        from unittest.mock import Mock
        child = Mock(pid=12345)
        child.wait.return_value = -15
        with patch('bounded_run.os.killpg') as kill:
            self.assertEqual(stop_workload_group(child), -15)
            kill.assert_called_once_with(12345, signal.SIGTERM)
            child.wait.assert_called_once_with(timeout=5)

    def test_workload_group_stops_a_real_child_without_stopping_the_test_process(self):
        import subprocess
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'],
                                 start_new_session=True)
        try:
            self.assertLess(stop_workload_group(child), 0)
            self.assertIsNotNone(child.poll())
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)

    def test_larger_task_limit_preserves_legacy_limits(self):
        name = select_profile(complex_model=True, task_limit=256)
        self.assertEqual(name, 'adaptive-24g-4c-256t')
        expected = {**PROFILES['adaptive-24g-4c'], 'tasks': 256}
        self.assertEqual(PROFILES[name], expected)
        native = select_profile(complex_model=True, task_limit=2048)
        self.assertEqual(native, 'adaptive-24g-4c-2048t')
        self.assertEqual(PROFILES[native]['tasks'], 2048)
        self.assertEqual(PROFILES['adaptive-24g-4c']['tasks'], 128)
        self.assertEqual(PROFILES['experiment']['tasks'], 128)
        for value in (0, 127, 257, 1024):
            with self.assertRaises(ValueError):
                select_profile(task_limit=value)

    def test_task_limit_is_frozen_across_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'batch.json'
            plan = freeze_resources(path)
            self.assertNotIn('task_limit', plan)  # Historical plan bytes remain compatible.
            original = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'frozen'):
                freeze_resources(path, task_limit=256)
            self.assertEqual(path.read_bytes(), original)
            larger = Path(directory) / 'new-batch.json'
            plan = freeze_resources(larger, task_limit=256)
            self.assertEqual(plan['task_limit'], 256)
            self.assertEqual(freeze_resources(larger, task_limit=256), plan)
            with self.assertRaisesRegex(ValueError, 'frozen'):
                freeze_resources(larger)
            native = Path(directory) / 'native-plan.json'
            self.assertEqual(freeze_resources(native, task_limit=2048)['task_limit'], 2048)

    def test_cli_passes_frozen_task_limit_to_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            args = ['bounded_run.py', '--profile', 'adaptive', '--resource-plan',
                    str(Path(directory) / 'plan.json'), '--task-limit', '256',
                    '--io-device', '/dev/test', '--data-dir', directory,
                    '--receipt', str(Path(directory) / 'receipt.json'), '--', 'true']
            with patch.object(sys, 'argv', args), patch('bounded_run.launch', return_value=0) as launch:
                self.assertEqual(main(), 0)
                self.assertEqual(launch.call_args.args[0].profile, 'adaptive-16g-4c-256t')

    def test_slow_gpu_query_does_not_inflate_initial_cpu_rate(self):
        clock, receipts = [0.], []

        def gpu():
            clock[0] += 2.
            return []

        def values(*args):
            return {'cpu.stat': f'usage_usec {int(clock[0] * 1e6)}', 'io.stat': '',
                    'memory.current': str(int(clock[0] * 1024**2)), 'pids.current': '7'}

        args = SimpleNamespace(device_number='8:0', memory_bytes=1, high_bytes=1,
                               profile='archive', timeout=10, telemetry=Path('unused'), command=['unused'])
        replacements = {'os.getuid': lambda: 1000, 'current_cgroup': lambda: Path('/unused'),
                        'verify_limits': lambda *a: {}, 'verify_service': lambda *a: {},
                        'read_values': values, 'pressure': lambda *a: {}, 'gpu_memory': gpu,
                        'time.monotonic': lambda: clock[0],
                        'time.sleep': lambda seconds: clock.__setitem__(0, clock[0] + seconds),
                        'atomic_json': lambda path, state: receipts.append(deepcopy(state))}
        with ExitStack() as stack:
            for name, replacement in replacements.items():
                stack.enter_context(patch('bounded_run.' + name, replacement))
            child = stack.enter_context(patch('bounded_run.subprocess.Popen')).return_value
            child.poll.side_effect = [None, 0]
            child.returncode = 0
            self.assertEqual(inside(args), 0)
        self.assertAlmostEqual(receipts[-1]['sampled_peak_cpu_cores'], 1.)
        self.assertGreater(receipts[-1]['sampled_peak_memory_bytes'], 0)
        self.assertEqual(receipts[-1]['sampled_peak_tasks'], 7)

    def test_smallest_tier_reserves_fifty_percent_above_peak(self):
        self.assertEqual(select_profile(), 'adaptive-16g-4c')
        self.assertEqual(select_profile(complex_model=True), 'adaptive-24g-4c')
        for peak_gib, tier in ((4, 8), (8, 16), (12, 24), (17, 32), (24, 40)):
            self.assertEqual(select_profile(peak_gib * 1024, cores=8), f'adaptive-{tier}g-8c')
        for peak in (0, -1, float('inf'), float('nan'), 28 * 1024):
            with self.assertRaises(ValueError):
                select_profile(peak)
        self.assertEqual(PROFILES['experiment']['cpu'], 200)
        self.assertEqual(PROFILES['experiment-24g']['memory'], 24576)

    def test_batch_restart_reuses_plan_but_cannot_change_resources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt = root / 'prior.json'
            receipt.write_text(json.dumps({'telemetry': {'final': {'memory.peak': str(12 * 1024**3)}}}))
            path = root / 'batch.json'
            plan = freeze_resources(path, receipt)
            self.assertEqual(plan['profile'], 'adaptive-24g-4c')
            original = path.read_bytes()
            self.assertEqual(freeze_resources(path, receipt), plan)
            with self.assertRaisesRegex(ValueError, 'frozen'):
                freeze_resources(path, receipt, cores=8)
            self.assertEqual(path.read_bytes(), original)
            receipt.write_text('{}')
            with self.assertRaises(KeyError):
                freeze_resources(root / 'missing.json', receipt)
            self.assertFalse((root / 'missing.json').exists())

    def test_missing_pressure_is_not_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(all(value is None for value in pressure(Path(directory)).values()))


class EffectiveLimitTests(unittest.TestCase):
    def test_missing_task_peak_is_null_but_missing_enforcement_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            optional = read_values(root, ['memory.peak', 'pids.peak'])
            self.assertIsNone(optional['memory.peak'])
            self.assertIsNone(optional['pids.peak'])
            with self.assertRaises(FileNotFoundError):
                read_values(root, ['pids.max'])
            (root / 'pids.peak').write_text('138')
            self.assertEqual(read_values(root, ['pids.peak'])['pids.peak'], '138')

    def test_framework_task_limit_requires_exact_effective_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            values = {'memory.max': '1024', 'memory.high': '768',
                      'memory.swap.max': '0', 'cpu.max': '400000 100000',
                      'pids.max': '256', 'io.max': '8:0 rbps=33554432 wbps=16777216'}
            for name, value in values.items():
                (root / name).write_text(value)
            self.assertEqual(verify_limits(root, '8:0', 1024, 768, 'adaptive-24g-4c-256t'), values)
            for bad in ('128', '512', 'max'):
                (root / 'pids.max').write_text(bad)
                with self.assertRaises(RuntimeError):
                    verify_limits(root, '8:0', 1024, 768, 'adaptive-24g-4c-256t')

    def test_requested_but_missing_cpu_or_device_limits_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            values = {'memory.max': '1024', 'memory.high': '768',
                      'memory.swap.max': '0', 'cpu.max': '100000 100000',
                      'pids.max': '32', 'io.max': '8:0 rbps=16777216 wbps=8388608'}
            for name, value in values.items():
                (root / name).write_text(value)
            self.assertEqual(verify_limits(root, '8:0', 1024, 768), values)
            for name, bad in [('cpu.max', 'max 100000'), ('memory.swap.max', 'max'),
                              ('memory.high', 'max'), ('pids.max', 'max'),
                              ('io.max', '8:1 rbps=16777216 wbps=8388608'),
                              ('io.max', '8:0 rbps=max wbps=8388608')]:
                with self.subTest(name=name, bad=bad):
                    (root / name).write_text(bad)
                    with self.assertRaises(RuntimeError):
                        verify_limits(root, '8:0', 1024, 768)
                    (root / name).write_text(values[name])


class ArchiveStageTests(unittest.TestCase):
    def test_failed_stage_retains_receipt_and_propagates_error(self):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / 'stage.json'
            with self.assertRaisesRegex(RuntimeError, 'reader failed'):
                with record_stage(receipt, 'offline_reader'):
                    self.assertEqual(json.loads(receipt.read_text())['state'], 'running')
                    raise RuntimeError('reader failed')
            result = json.loads(receipt.read_text())
            self.assertEqual(result['state'], 'failed')
            self.assertEqual(result['stage'], 'offline_reader')
            self.assertGreaterEqual(result['wall_s'], 0)

    def test_completed_stage_is_distinct_from_started(self):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / 'stage.json'
            with record_stage(receipt, 'transfer'):
                pass
            self.assertEqual(json.loads(receipt.read_text())['state'], 'completed')


class ExperimentAdmissionTests(unittest.TestCase):
    def test_larger_profile_is_explicit_and_preserves_desktop_reserve(self):
        args = ["bounded_run", "--profile", "experiment", "--memory-mib", "24576",
                "--high-mib", "23552", "--io-device", "/dev/example",
                "--receipt", "/tmp/example-receipt", "--data-dir", "/tmp", "--", "true"]
        with patch.object(sys, "argv", args), patch("bounded_run.launch") as launch:
            with self.assertRaises(SystemExit) as failure:
                main()
            self.assertEqual(failure.exception.code, 2)
            launch.assert_not_called()
        args[2] = "experiment-24g"
        with patch.object(sys, "argv", args), patch("bounded_run.launch", return_value=0) as launch:
            self.assertEqual(main(), 0)
            self.assertEqual(launch.call_args.args[0].memory_mib, 24576)
        gib = 1024**3
        with self.assertRaises(RuntimeError):
            verify_headroom(32 * gib - 1, 20 * gib, 24 * gib)
        verify_headroom(32 * gib, 20 * gib, 24 * gib)

    def test_headroom_rejects_memory_or_disk_shortfall(self):
        gib = 1024**3
        verify_headroom(24 * gib, 20 * gib, 16 * gib)
        for available, free in [(24 * gib - 1, 20 * gib), (24 * gib, 20 * gib - 1)]:
            with self.subTest(available=available, free=free):
                with self.assertRaises(RuntimeError):
                    verify_headroom(available, free, 16 * gib)

    def test_experiment_requires_its_effective_cpu_tasks_and_io(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            values = {'memory.max': '16384', 'memory.high': '15360',
                      'memory.swap.max': '0', 'cpu.max': '200000 100000',
                      'pids.max': '128', 'io.max': '8:0 rbps=33554432 wbps=16777216'}
            for name, value in values.items():
                (root / name).write_text(value)
            self.assertEqual(verify_limits(root, '8:0', 16384, 15360, 'experiment'), values)
            for name, bad in [('cpu.max', 'max 100000'), ('pids.max', 'max'),
                              ('memory.swap.max', '1'), ('io.max', '8:0 rbps=max wbps=max')]:
                with self.subTest(name=name):
                    (root / name).write_text(bad)
                    with self.assertRaises(RuntimeError):
                        verify_limits(root, '8:0', 16384, 15360, 'experiment')
                    (root / name).write_text(values[name])
            with self.assertRaises(RuntimeError):
                verify_limits(root, '8:0', 16384, 15360)  # archival contract unchanged


class ServiceRuntimeTests(unittest.TestCase):
    def test_live_runtime_and_process_cleanup_are_required(self):
        valid = 'LoadState=loaded\nRuntimeMaxUSec=1h\nTasksMax=128\nKillMode=control-group\n'
        with patch('bounded_run.subprocess.run', return_value=SimpleNamespace(stdout=valid)):
            self.assertEqual(verify_service('example.service', 3600, 128)['RuntimeMaxUSec'], '1h')
        for old, new in [('1h', 'infinity'), ('1h', '2h'), ('loaded', 'not-found'),
                         ('128', 'max'), ('control-group', 'process')]:
            with self.subTest(new=new), patch('bounded_run.subprocess.run',
                    return_value=SimpleNamespace(stdout=valid.replace(old, new))):
                with self.assertRaises(RuntimeError):
                    verify_service('example.service', 3600, 128)
