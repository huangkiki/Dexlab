"""Publish a native run and its acceptance evidence after the resource-bounded run ends."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path

from admission import make_record, write_record


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resource_summary(path):
    data = json.loads(path.read_text())
    t = data['telemetry']
    if data['state'] != 'completed' or t['workload_returncode'] or not t['final']:
        raise ValueError('Missing successful final cgroup telemetry')
    return dict(receipt_sha256=digest(path), limits=t['effective_limits'],
                peak_memory_bytes=int(t['final']['memory.peak']), service_wall_s=t['wall_s'],
                workload_exit_code=t['workload_returncode'], swap_limit_bytes=int(t['effective_limits']['memory.swap.max']))


def pack(engine, backend, source, native_path, receipt, directory):
    run = json.loads(native_path.read_text())
    record = make_record(engine, backend, source)
    previous = directory / engine / (source['scene'] + '-' + backend + '.json')
    if previous.exists():
        old = json.loads(previous.read_text())['evidence']
        readback = old.get('readback')
        if readback:
            record['evidence']['import_readback'] = readback
    samples = run['samples_us']
    if not samples or any(x <= 0 for x in samples):
        raise ValueError('invalid timing samples')
    median = statistics.median(samples)
    trace = run['trace']
    if trace[-1]['step'] != source['steps']:
        raise ValueError('did not cover the prescribed horizon')
    record['native_backend'] = {
        'drake': 'MultibodyPlant discrete SAP, point contact',
        'newton': 'SolverXPBD, 10 iterations, synchronized Warp device',
        'genesis': 'Genesis RigidSolver, one environment',
        'sofa': 'FreeMotionAnimationLoop, BlockGaussSeidel, OBB collision',
        'raisim': 'RaiSim World native CPU',
        'superdex': 'SuperDex FP64 native rigid solver',
    }[engine]
    record['samples_us'] = samples
    record['median_us_per_step'] = median
    record['mad_us_per_step'] = statistics.median(abs(t-median) for t in samples) if len(samples)>1 else None
    record['wall_seconds_per_simulated_second'] = median/1e6/source['timestep_s']
    record['evidence'].update(stage='native full-horizon replay and independent timing', checkpoints=trace,
                              timing_scope=run['timing'], resource=resource_summary(receipt),
                              source_native_output_sha256=digest(native_path),
                              contact_statistics='No synchronized whole-window contact-row or iteration counter in this recorder.')
    record['status'] = 'measured'
    note = None
    if engine == 'drake' and source['scene']=='humanoid':
        note = ('All 21 source motor targets were mapped to joint efforts. The Drake importer warned that MJCF joint stiffness was ignored.',
                '已按名称映射 21 个源电机的控制序列。Drake 导入器警告其忽略了 MJCF 关节刚度。')
        record['evidence']['control_sha256'] = run['control_sha256']
        record['evidence']['mapped_motors'] = run['mapped_motors']
    elif engine in ('drake','superdex','sofa','raisim') and source['scene']=='boxpile':
        note = ('The native material models lateral friction. The source gives its last two boxes different spin/roll contact dimensions.',
                '原生材质实现侧向摩擦。源场景末两个箱体还指定不同的扭转与滚动接触维度。')
    elif engine in ('sofa','raisim') and source['scene']=='stonehenge':
        note = ('The upper face of a fixed slab represents the tilted infinite plane inside the traversed region.',
                '运动区域内的倾斜无限平面用固定厚板的上表面近似。')
    if note:
        record['status'] = 'approximate'
        record['reason_en'], record['reason_zh'] = note
        record['evidence']['next_check'] = (
            'Reconcile the named model difference before coupling this time to a common physical result.'
        )
    failed = next((row for row in trace if row.get('minimum_body_z_m',1)<-0.001), None)
    if failed:
        if note:
            record['evidence']['material_approximation'] = note[0]
        record['status'] = 'diverged'
        z = failed['minimum_body_z_m']
        record['reason_en'] = (f"A body center was first observed below the horizontal support plane at sampled step {failed['step']} "
                               f"(z={z:.5f} m). Timing samples are retained outside matched-task comparisons.")
        record['evidence']['next_check'] = ('Replay the last above-plane and first below-plane samples at every step, '
                                             'read the relevant contact pairs and penetration, then isolate geometry vs solver settings.')
        record['reason_zh'] = f"第 {failed['step']} 步采样首次发现物体中心低于水平地面，z={z:.5f} 米。耗时保留在偏离记录中。"
    write_record(directory, record)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('engine')
    p.add_argument('backend')
    p.add_argument('source', type=Path)
    p.add_argument('native', type=Path)
    p.add_argument('receipt', type=Path)
    p.add_argument('directory', type=Path)
    a=p.parse_args()
    pack(a.engine,a.backend,json.loads(a.source.read_text()),a.native,a.receipt,a.directory)
