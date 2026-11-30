import numpy as np
import pytest

from dexlab.garment_fold import GarmentFold, assist, commands, landmarks, score


def folded_reference(case):
    """Construct a smooth kinematic test fixture for the offline scorer."""
    points, _, _ = case.mesh()
    handles, _ = landmarks(points)
    steps = np.arange(case.steps + 1)
    angle_fraction = np.clip((steps - 500.) / 2400., 0., 1.)
    angle_fraction = 3 * angle_fraction**2 - 2 * angle_fraction**3
    angle = np.pi * angle_fraction
    pos = np.broadcast_to(points, (len(steps), *points.shape)).copy()
    moving = points[:, 0] < 0.
    x = points[moving, 0]
    pos[:, moving, 0] = np.cos(angle[:, None]) * x
    pos[:, moving, 2] -= (np.sin(angle[:, None]) + .035 * angle_fraction[:, None]) * x
    vel = np.gradient(pos, case.dt, axis=0)
    targets, active = commands(case, points[handles], steps[:-1])
    force = assist(targets, active, pos[:-1, handles], vel[:-1, handles])
    return {"positions": pos, "velocities": vel, "assist_n": force, "time_s": steps * case.dt}


def test_terminal_alignment_requires_release():
    case = GarmentFold("fold")
    assert score(case, folded_reference(case))["passed"]

    case = GarmentFold("no-release")
    result = score(case, folded_reference(case))
    assert not result["passed"]
    assert {key for key, passed in result["checks"].items() if not passed} == {"release"}


def test_recorded_generalized_force_is_checked():
    case = GarmentFold("fold")
    record = folded_reference(case)
    record["assist_n"][case.release_step, 0, 0] = .001
    with pytest.raises(ValueError, match="Saved generalized forces"):
        score(case, record)
