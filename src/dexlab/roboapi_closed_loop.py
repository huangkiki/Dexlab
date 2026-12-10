"""Closed-loop Poke RoboAPI evaluation runner and independent scorer (#279).

Connects the dependency-free Poke RoboAPI adapter (``dexlab.roboapi_poke``) to a
headless MuJoCo grasp-and-hold / manipulation physics backend aligned with the
Poke single-arm UR + Robotiq 2F-85 coordinate & wrist-camera contract, paired
with an independent multi-layer scorer.

Execution receipts (``completed`` / ``interrupted``), environment qualification,
physics validity, and task success are kept strictly separate. API keys are
never written to manifests, attempts, score files, logs, or trace files.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import platform
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from dexlab.roboapi_poke import (
    GRIPPER_INDEX,
    QUATERNION_SLICE,
    STATE_LENGTH,
    PokeProtocolError,
    PokeSession,
    RoboApiClient,
    RoboApiError,
    validate_output,
    validate_state,
)

BINDING_SCHEMA_VERSION = "dexlab-roboapi-binding-v2"
TASK_ID = "roboapi-block-grasp-hold-v1"
CONTROL_HZ = 30.0
SUBSTEPS_PER_CONTROL = 20
SIM_DT = 1.0 / (CONTROL_HZ * SUBSTEPS_PER_CONTROL)  # Exact 1/600 s

# Robotiq 2F-85 + UR coupling plate geometry relative to flange mounting plane (+Z_EE down)
FLANGE_TO_PAD_CENTER_Z = 0.163
FINGER_HALF_THICKNESS_X = 0.006
FINGER_HALF_DEPTH_Y = 0.011
FINGER_HALF_HEIGHT_Z = 0.019
GRIPPER_MAX_OPENING_M = 0.085  # Robotiq 2F-85 85 mm nominal stroke

CUBE_HALF_SIZE = 0.020
CUBE_MASS_KG = 0.064
GRAVITY_M_S2 = 9.81
TABLE_FRICTION = 0.8
CUBE_FRICTION = 0.8
PAD_FRICTION = 1.0

# Canonical Poke single-arm Home orientation: +Z_EE straight down (-Z_task),
# +X_EE toward camera right (-X_task), +Y_EE toward camera down (+Y_task).
HOME_QUAT_XYZW: tuple[float, float, float, float] = (0.0, 1.0, 0.0, 0.0)
R_HOME = np.diag([-1.0, 1.0, -1.0])


@dataclass(frozen=True)
class WorkspaceLimits:
    xyz_min: tuple[float, float, float] = (-0.35, -0.40, 0.165)
    xyz_max: tuple[float, float, float] = (0.35, 0.35, 0.58)
    max_step_translation_m: float = 0.055
    max_step_rotation_rad: float = 0.45
    gripper_min: float = -0.01
    gripper_max: float = 1.01


@dataclass(frozen=True)
class CameraBinding:
    name: str = "wrist_rgb"
    projection: str = "fisheye_equidistant"  # fisheye_equidistant | wide_pinhole | narrow_pinhole
    width: int = 640
    height: int = 360
    hfov_deg: float = 142.0
    fovy_deg: float = 95.0
    image_format: str = "jpeg"
    jpeg_quality: int = 88
    extrinsic_pos_in_flange_m: tuple[float, float, float] = (0.0, -0.065, 0.032)
    tilt_deg: float = -8.0
    extrinsic_xyaxes_in_flange: tuple[float, float, float, float, float, float] = (
        1.0,
        0.0,
        0.0,
        0.0,
        -0.990268,
        0.139173,
    )
    distortion_note: str = (
        "Simulated equidistant wide-angle wrist fisheye (142 deg hfov, 16:9, "
        "gripper palm at bottom edge) matching Poke single-arm wrist framing; "
        "not a lens-calibrated real camera."
    )


@dataclass(frozen=True)
class FrameCalibration:
    frame_name: str = "poke_single_arm_task_frame"
    control_point: str = "flange_mounting_plane_center"
    flange_tcp_offset_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
    home_pose: tuple[float, ...] = (0.0, 0.0, 0.36, 0.0, 1.0, 0.0, 0.0, 1.0)
    point_a_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
    point_b_m: tuple[float, float, float] = (0.15, 0.0, 0.0)  # A->B toward camera left = +X_task
    point_c_m: tuple[float, float, float] = (0.0, 0.15, 0.0)  # +Y_task toward camera bottom


@dataclass(frozen=True)
class ScoringThresholds:
    max_penetration_m: float = 0.0025
    max_clock_error_s: float = 1e-9
    min_lift_clearance_m: float = 0.08
    min_hold_duration_s: float = 1.0
    min_finger_normal_force_n: float = 0.15
    max_table_contact_force_lifted_n: float = 0.01
    max_hold_speed_m_s: float = 0.05
    max_hold_drift_m: float = 0.015
    max_tracking_error_m: float = 0.035
    place_target_xy_tol_m: float = 0.075


@dataclass(frozen=True)
class EpisodeBudget:
    max_turns: int = 8
    max_control_steps: int = 180
    wall_timeout_s: float = 120.0
    execute_steps_per_turn: int | None = None  # None = execute full returned chunk


@dataclass(frozen=True)
class PhysicsConfig:
    condim: int = 4  # 3 = point contact, 4 = torsional friction, 6 = full rolling+torsional
    cone: str = "elliptic"  # elliptic | pyramidal
    integrator: str = "implicitfast"
    impratio: float = 5.0
    iterations: int = 80
    solref: tuple[float, float] = (0.004, 1.0)
    solimp: tuple[float, float, float] = (0.95, 0.99, 0.001)
    torsional_friction: float = 0.005
    rolling_friction: float = 0.0005
    flange_kp_xy: float = 600.0
    flange_kv_xy: float = 45.0
    flange_kp_z: float = 800.0
    flange_kv_z: float = 55.0
    flange_force_limit: float = 80.0
    gripper_kp: float = 650.0
    gripper_force_limit: float = 25.0
    action_delay_steps: int = 0


@dataclass(frozen=True)
class VisualConfig:
    table_style: str = "wood"  # wood | flat_gray | dark_slate
    lighting_gain: float = 1.0
    camera_offset_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
    camera_tilt_delta_deg: float = 0.0
    distractor_green_cube: bool = False
    distractor_xy: tuple[float, float] = (0.09, -0.02)
    occlusion_patch: bool = False


@dataclass(frozen=True)
class RoboApiTaskBinding:
    binding_version: str = BINDING_SCHEMA_VERSION
    task_id: str = TASK_ID
    task_type: str = "grasp_hold"  # grasp_hold | move_next_to_green | lift_sphere | lift_thin
    embodiment_id: str = "mujoco-6dof-flange-robotiq-2f85"
    control_hz: float = CONTROL_HZ
    sim_dt: float = SIM_DT
    substeps_per_control: int = SUBSTEPS_PER_CONTROL
    state_layout: tuple[str, ...] = ("x", "y", "z", "qx", "qy", "qz", "qw", "gripper")
    quaternion_order: str = "xyzw"
    gripper_convention: str = "0=closed,1=open"
    camera: CameraBinding = field(default_factory=CameraBinding)
    calibration: FrameCalibration = field(default_factory=FrameCalibration)
    workspace: WorkspaceLimits = field(default_factory=WorkspaceLimits)
    thresholds: ScoringThresholds = field(default_factory=ScoringThresholds)
    physics: PhysicsConfig = field(default_factory=PhysicsConfig)
    visual: VisualConfig = field(default_factory=VisualConfig)
    object_shape: str = "box"  # box | cylinder | sphere | thin_box
    cube_half_size_m: float = CUBE_HALF_SIZE
    object_half_extents_m: tuple[float, float, float] | None = None
    cube_mass_kg: float = CUBE_MASS_KG
    gravity_m_s2: float = GRAVITY_M_S2
    table_friction: float = TABLE_FRICTION
    cube_friction: float = CUBE_FRICTION
    pad_friction: float = PAD_FRICTION

    def effective_half_extents(self) -> tuple[float, float, float]:
        if self.object_half_extents_m is not None:
            return self.object_half_extents_m
        if self.object_shape == "thin_box":
            return (0.024, 0.024, 0.008)
        h = self.cube_half_size_m
        return (h, h, h)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def sha256(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


def _canonical_json_sha256(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _assert_no_secret_and_write(path: Path, text: str, secret: str | None) -> None:
    if secret and secret in text:
        raise RuntimeError(f"Refusing to write {path.name} containing API key material")
    path.write_text(text, encoding="utf-8")


def _quat_xyzw_to_rotmat(quat_xyzw: Sequence[float]) -> np.ndarray:
    qx, qy, qz, qw = [float(v) for v in quat_xyzw]
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if norm <= 0.0:
        raise ValueError("zero quaternion norm")
    qx, qy, qz, qw = qx / norm, qy / norm, qz / norm, qw / norm
    return np.array(
        [
            [1.0 - 2.0 * (qy * qy + qz * qz), 2.0 * (qx * qy - qz * qw), 2.0 * (qx * qz + qy * qw)],
            [2.0 * (qx * qy + qz * qw), 1.0 - 2.0 * (qx * qx + qz * qz), 2.0 * (qy * qz - qx * qw)],
            [2.0 * (qx * qz - qy * qw), 2.0 * (qy * qz + qx * qw), 1.0 - 2.0 * (qx * qx + qy * qy)],
        ],
        dtype=np.float64,
    )


def _rotmat_to_intrinsic_xyz(R: np.ndarray) -> tuple[float, float, float]:
    """Decompose R = Rx(rx) @ Ry(ry) @ Rz(rz) matching MuJoCo sequential rx, ry, rz hinges."""
    sy = max(-1.0, min(1.0, float(R[0, 2])))
    ry = math.asin(sy)
    if abs(abs(sy) - 1.0) > 1e-6:
        rx = math.atan2(float(-R[1, 2]), float(R[2, 2]))
        rz = math.atan2(float(-R[0, 1]), float(R[0, 0]))
    else:
        rx = math.atan2(float(R[2, 1]), float(R[1, 1]))
        rz = 0.0
    return rx, ry, rz


def _quat_xyzw_to_rel_euler_xyz(quat_xyzw: Sequence[float]) -> tuple[float, float, float]:
    """Return local (rx, ry, rz) relative to R_HOME so Home is at (0, 0, 0), away from gimbal lock."""
    R_target = _quat_xyzw_to_rotmat(quat_xyzw)
    R_rel = R_HOME.T @ R_target
    return _rotmat_to_intrinsic_xyz(R_rel)


def _normalize_quat_xyzw(quat_xyzw: Sequence[float]) -> list[float]:
    qx, qy, qz, qw = [float(v) for v in quat_xyzw]
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if norm <= 0.0:
        raise ValueError("zero quaternion norm")
    return [qx / norm, qy / norm, qz / norm, qw / norm]


def _quat_angular_distance_rad(q1_xyzw: Sequence[float], q2_xyzw: Sequence[float]) -> float:
    n1 = _normalize_quat_xyzw(q1_xyzw)
    n2 = _normalize_quat_xyzw(q2_xyzw)
    dot = abs(sum(a * b for a, b in zip(n1, n2)))
    dot = max(-1.0, min(1.0, dot))
    return 2.0 * math.acos(dot)


def _quat_wxyz_to_xyzw(q_wxyz: Sequence[float], *, canonical_ref: Sequence[float] | None = None) -> list[float]:
    qw, qx, qy, qz = [float(v) for v in q_wxyz]
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if norm <= 0.0:
        return list(HOME_QUAT_XYZW)
    q = [qx / norm, qy / norm, qz / norm, qw / norm]
    if canonical_ref is not None:
        dot = sum(a * b for a, b in zip(q, canonical_ref))
        if dot < 0.0:
            q = [-v for v in q]
    return q


def validate_binding_against_schema(
    binding: RoboApiTaskBinding,
    instruction: str,
    schema: dict[str, Any],
) -> list[str]:
    """Return a list of schema compatibility errors (empty means valid).

    Supports both the live Poke RoboAPI JSON schema (``text.max_chars``,
    ``inputs.properties.state.minItems``/``maxItems``) and simplified mock
    schemas (top-level ``max_chars``, ``state_dim``).
    """
    errors: list[str] = []
    if not isinstance(schema, dict) or not schema:
        return ["model schema response must be a non-empty JSON object"]
    if not instruction or not instruction.strip():
        errors.append("instruction must be non-empty")

    max_chars = None
    if isinstance(schema.get("max_chars"), int):
        max_chars = schema["max_chars"]
    elif isinstance(schema.get("text"), dict) and isinstance(schema["text"].get("max_chars"), int):
        max_chars = schema["text"]["max_chars"]
    elif isinstance(schema.get("instruction"), dict) and isinstance(
        schema["instruction"].get("max_chars"), int
    ):
        max_chars = schema["instruction"]["max_chars"]
    elif (
        isinstance(schema.get("inputs"), dict)
        and isinstance(schema["inputs"].get("properties"), dict)
        and isinstance(schema["inputs"]["properties"].get("instruction"), dict)
        and isinstance(schema["inputs"]["properties"]["instruction"].get("maxLength"), int)
    ):
        max_chars = schema["inputs"]["properties"]["instruction"]["maxLength"]
    if max_chars is not None and len(instruction) > max_chars:
        errors.append(f"instruction length {len(instruction)} exceeds schema max_chars {max_chars}")

    state_dim = None
    if isinstance(schema.get("state_dim"), int):
        state_dim = schema["state_dim"]
    elif isinstance(schema.get("state"), dict) and isinstance(schema["state"].get("dim"), int):
        state_dim = schema["state"]["dim"]
    elif (
        isinstance(schema.get("inputs"), dict)
        and isinstance(schema["inputs"].get("properties"), dict)
        and isinstance(schema["inputs"]["properties"].get("state"), dict)
        and isinstance(schema["inputs"]["properties"]["state"].get("minItems"), int)
    ):
        state_dim = schema["inputs"]["properties"]["state"]["minItems"]
    if state_dim is not None and state_dim != STATE_LENGTH:
        errors.append(f"schema state_dim {state_dim} does not match binding 8D state")

    if len(binding.state_layout) != STATE_LENGTH:
        errors.append("binding state_layout must have 8 entries")
    if binding.camera.image_format not in ("png", "jpeg"):
        errors.append("camera image_format must be png or jpeg")
    return errors


def validate_action_chunk_limits(
    actions: Sequence[Sequence[float]],
    current_state: Sequence[float],
    limits: WorkspaceLimits,
) -> tuple[bool, str | None]:
    """Check workspace bounds and per-step motion limits before executing actions."""
    prev_pos = [float(v) for v in current_state[:3]]
    prev_quat = [float(v) for v in current_state[QUATERNION_SLICE]]
    for idx, row in enumerate(actions):
        pos = [float(v) for v in row[:3]]
        quat = [float(v) for v in row[QUATERNION_SLICE]]
        grip = float(row[GRIPPER_INDEX])
        for axis, (val, lo, hi) in enumerate(zip(pos, limits.xyz_min, limits.xyz_max)):
            if val < lo or val > hi:
                axis_name = ("x", "y", "z")[axis]
                return (
                    False,
                    f"action row {idx} {axis_name}={val:.4f} outside workspace [{lo:.4f}, {hi:.4f}]",
                )
        step_dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(pos, prev_pos)))
        if step_dist > limits.max_step_translation_m:
            return (
                False,
                f"action row {idx} translation step {step_dist:.4f} m exceeds limit {limits.max_step_translation_m:.4f} m",
            )
        rot_dist = _quat_angular_distance_rad(quat, prev_quat)
        if rot_dist > limits.max_step_rotation_rad:
            return (
                False,
                f"action row {idx} rotation step {rot_dist:.4f} rad exceeds limit {limits.max_step_rotation_rad:.4f} rad",
            )
        if grip < limits.gripper_min or grip > limits.gripper_max:
            return (
                False,
                f"action row {idx} gripper={grip:.4f} outside [{limits.gripper_min}, {limits.gripper_max}]",
            )
        prev_pos = pos
        prev_quat = quat
    return True, None


def _camera_basis_in_flange(tilt_deg: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (cam_x, cam_y_up, cam_z_back) in flange frame (+X_EE right, +Y_EE down, +Z_EE down)."""
    rad = math.radians(tilt_deg)
    c, s = math.cos(rad), math.sin(rad)
    cam_x = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    cam_y = np.array([0.0, -c, -s], dtype=np.float64)
    cam_z = np.cross(cam_x, cam_y)
    return cam_x, cam_y, cam_z


def _fmt_xyaxes(x_vec: np.ndarray, y_vec: np.ndarray) -> str:
    return " ".join(f"{float(v):.6f}" for v in (*x_vec, *y_vec))


def _build_grasp_hold_mjcf(binding: RoboApiTaskBinding, cube_xy: tuple[float, float]) -> str:
    hx, hy, hz = binding.effective_half_extents()
    cx, cy = cube_xy
    cz = hz
    cam = binding.camera
    vis = binding.visual
    phys = binding.physics
    home = binding.calibration.home_pose

    cam_pos_vec = tuple(
        a + b for a, b in zip(cam.extrinsic_pos_in_flange_m, vis.camera_offset_m)
    )
    cam_pos = " ".join(f"{v:.6f}" for v in cam_pos_vec)
    cx_vec, cy_vec, cz_vec = _camera_basis_in_flange(cam.tilt_deg + vis.camera_tilt_delta_deg)
    fwd = -cz_vec  # optical forward

    # Five cubemap cameras (90 deg FOV each) at the exact wrist camera origin for equidistant fisheye
    # Face order: 0=front, 1=left, 2=right, 3=up, 4=down
    face_axes = {
        "wrist_cm_front": (cx_vec, cy_vec),
        "wrist_cm_left": (fwd, cy_vec),
        "wrist_cm_right": (-fwd, cy_vec),
        "wrist_cm_up": (cx_vec, -fwd),
        "wrist_cm_down": (cx_vec, fwd),
    }
    pinhole_fovy = 58.0 if cam.projection == "narrow_pinhole" else cam.fovy_deg
    cm_cams_xml = "\n".join(
        f'        <camera name="{name}" pos="{cam_pos}" xyaxes="{_fmt_xyaxes(x_v, y_v)}" fovy="90"/>'
        for name, (x_v, y_v) in face_axes.items()
    )

    # Target object geometry
    fric_str = f"{binding.cube_friction:.4f} {phys.torsional_friction:.5f} {phys.rolling_friction:.5f}"
    if binding.object_shape == "sphere":
        obj_geom = (
            f'<geom name="cube_geom" type="sphere" size="{hz:.6f}" '
            f'mass="{binding.cube_mass_kg:.6f}" friction="{fric_str}" rgba="0.82 0.14 0.14 1"/>'
        )
    elif binding.object_shape == "cylinder":
        obj_geom = (
            f'<geom name="cube_geom" type="cylinder" size="{hx:.6f} {hz:.6f}" '
            f'mass="{binding.cube_mass_kg:.6f}" friction="{fric_str}" rgba="0.82 0.14 0.14 1"/>'
        )
    else:
        obj_geom = (
            f'<geom name="cube_geom" type="box" size="{hx:.6f} {hy:.6f} {hz:.6f}" '
            f'mass="{binding.cube_mass_kg:.6f}" friction="{fric_str}" rgba="0.82 0.14 0.14 1"/>'
        )

    distractor_xml = ""
    if vis.distractor_green_cube or binding.task_type == "move_next_to_green":
        gx, gy = vis.distractor_xy
        distractor_xml = f"""
    <body name="green_cube" pos="{gx:.6f} {gy:.6f} 0.020000">
      <freejoint name="green_cube_free"/>
      <geom name="green_cube_geom" type="box" size="0.020000 0.020000 0.020000"
            mass="0.064000" friction="{fric_str}" rgba="0.12 0.62 0.28 1"/>
    </body>"""

    # Table visual material (warm oak wood vs flat gray vs dark slate)
    if vis.table_style == "wood":
        table_asset = """
    <texture name="wood_tex" type="2d" builtin="gradient" rgb1="0.76 0.57 0.36" rgb2="0.69 0.50 0.31"
             width="256" height="256" mark="random" markrgb="0.58 0.40 0.23" random="0.08"/>
    <material name="table_mat" texture="wood_tex" texrepeat="2 6" texuniform="true" reflectance="0.05" shininess="0.15" specular="0.12"/>"""
        table_rgba = "1 1 1 1"
    elif vis.table_style == "dark_slate":
        table_asset = """
    <material name="table_mat" rgba="0.24 0.26 0.29 1" reflectance="0.03" shininess="0.1" specular="0.08"/>"""
        table_rgba = "0.24 0.26 0.29 1"
    else:
        table_asset = """
    <material name="table_mat" rgba="0.82 0.80 0.76 1" reflectance="0.02" shininess="0.08" specular="0.06"/>"""
        table_rgba = "0.82 0.80 0.76 1"

    lg = float(vis.lighting_gain)
    d_main = f"{min(1.0, 0.72 * lg):.3f} {min(1.0, 0.70 * lg):.3f} {min(1.0, 0.66 * lg):.3f}"
    d_fill = f"{min(1.0, 0.32 * lg):.3f} {min(1.0, 0.33 * lg):.3f} {min(1.0, 0.35 * lg):.3f}"
    amb = f"{min(0.6, 0.32 * lg):.3f} {min(0.6, 0.31 * lg):.3f} {min(0.6, 0.30 * lg):.3f}"

    pad_z = FLANGE_TO_PAD_CENTER_Z
    pad_fric = f"{binding.pad_friction:.4f} {phys.torsional_friction * 2.0:.5f} {phys.rolling_friction:.5f}"
    table_fric = f"{binding.table_friction:.4f} {phys.torsional_friction:.5f} {phys.rolling_friction:.5f}"
    solref_s = f"{phys.solref[0]:.5f} {phys.solref[1]:.4f}"
    solimp_s = f"{phys.solimp[0]:.4f} {phys.solimp[1]:.4f} {phys.solimp[2]:.5f}"
    f_lim = phys.flange_force_limit
    g_lim = phys.gripper_force_limit

    extra_qpos = ""
    if distractor_xml:
        gx, gy = vis.distractor_xy
        extra_qpos = f" {gx:.6f} {gy:.6f} 0.020000 1 0 0 0"

    return f"""<mujoco model="dexlab_roboapi_grasp_hold_v2">
  <compiler angle="radian" autolimits="true"/>
  <option timestep="{binding.sim_dt:.17g}" gravity="0 0 -{binding.gravity_m_s2:.6f}"
          integrator="{phys.integrator}" cone="{phys.cone}" impratio="{phys.impratio:.4f}"
          iterations="{int(phys.iterations)}" tolerance="1e-10"/>
  <visual>
    <global offwidth="{max(cam.width, 320)}" offheight="{max(cam.height, 320)}"/>
    <headlight ambient="{amb}" diffuse="0 0 0" specular="0 0 0"/>
  </visual>
  <asset>
    <texture name="bg_floor_tex" type="2d" builtin="checker" rgb1="0.28 0.30 0.33" rgb2="0.22 0.24 0.27" width="128" height="128"/>
    <material name="bg_floor_mat" texture="bg_floor_tex" texrepeat="12 12" reflectance="0.02"/>
    <material name="robotiq_dark" rgba="0.11 0.12 0.13 1" specular="0.25" shininess="0.3"/>
    <material name="robotiq_pad" rgba="0.18 0.19 0.21 1" specular="0.12" shininess="0.15"/>
    <material name="flange_blue" rgba="0.56 0.62 0.80 1" specular="0.2" shininess="0.25"/>
    {table_asset}
  </asset>
  <default>
    <geom solref="{solref_s}" solimp="{solimp_s}" condim="{int(phys.condim)}"/>
  </default>
  <worldbody>
    <light pos="0.15 -0.25 1.10" dir="-0.10 0.15 -0.98" diffuse="{d_main}" specular="0.06 0.06 0.06" castshadow="false"/>
    <light pos="-0.40 0.35 0.90" dir="0.30 -0.25 -0.90" diffuse="{d_fill}" specular="0.03 0.03 0.03" castshadow="false"/>
    <geom name="room_floor" type="plane" size="2.5 2.5 0.05" pos="0 0 -0.05"
          contype="0" conaffinity="0" material="bg_floor_mat"/>
    <!-- Tabletop slab with top surface at z = 0 (matches Poke wooden table proportions) -->
    <geom name="table_visual" type="box" size="0.44 0.23 0.015" pos="0 -0.09 -0.015"
          contype="0" conaffinity="0" material="table_mat" rgba="{table_rgba}"/>
    <geom name="table" type="plane" size="1.5 1.5 0.05" pos="0 0 0"
          friction="{table_fric}" rgba="0 0 0 0"/>
    <!-- Decorative cable grommet & UR base cue near +Y edge to match wrist-camera landmarks -->
    <geom name="table_grommet" type="cylinder" size="0.020 0.001" pos="0.32 -0.22 0.0005"
          contype="0" conaffinity="0" rgba="0.14 0.14 0.14 1"/>
    <geom name="ur_base_cue" type="cylinder" size="0.055 0.045" pos="0.0 0.24 0.045"
          contype="0" conaffinity="0" rgba="0.62 0.65 0.69 1"/>
    <geom name="ur_cap_cue" type="cylinder" size="0.038 0.02" pos="0.0 0.24 0.095"
          contype="0" conaffinity="0" rgba="0.22 0.56 0.80 1"/>

    <body name="cube" pos="{cx:.6f} {cy:.6f} {cz:.6f}">
      <freejoint name="cube_free"/>
      {obj_geom}
    </body>{distractor_xml}

    <body name="flange_pos" pos="0 0 0" gravcomp="1">
      <joint name="flange_x" type="slide" axis="1 0 0" range="-0.45 0.45" damping="12"/>
      <joint name="flange_y" type="slide" axis="0 1 0" range="-0.45 0.45" damping="12"/>
      <joint name="flange_z" type="slide" axis="0 0 1" range="0.12 0.65" damping="15"/>
      <inertial pos="0 0 0" mass="0.05" diaginertia="1e-4 1e-4 1e-4"/>
      <!-- Child flange body aligned to R_HOME (quat wxyz = 0 0 1 0 => +Z_EE down, +X_EE cam right, +Y_EE cam down) -->
      <body name="flange" pos="0 0 0" quat="0 0 1 0" gravcomp="1">
        <joint name="flange_rx" type="hinge" axis="1 0 0" range="-1.57 1.57" damping="3"/>
        <joint name="flange_ry" type="hinge" axis="0 1 0" range="-1.57 1.57" damping="3"/>
        <joint name="flange_rz" type="hinge" axis="0 0 1" range="-3.14 3.14" damping="3"/>
        <inertial pos="0 0 0.04" mass="0.8" diaginertia="0.002 0.002 0.002"/>
        <site name="flange_center" pos="0 0 0" size="0.006" rgba="0.1 0.6 0.2 1"/>
        <camera name="{cam.name}" pos="{cam_pos}" xyaxes="{_fmt_xyaxes(cx_vec, cy_vec)}" fovy="{pinhole_fovy:.2f}"/>
{cm_cams_xml}
        <!-- Flange collar + Robotiq 2F-85 housing (visual only, non-colliding) -->
        <geom name="flange_collar" type="cylinder" size="0.036 0.012" pos="0 0 0.012"
              contype="0" conaffinity="0" material="flange_blue"/>
        <geom name="gripper_body" type="cylinder" size="0.037 0.030" pos="0 0 0.054"
              contype="0" conaffinity="0" material="robotiq_dark"/>
        <geom name="palm_bridge" type="box" size="0.042 0.016 0.012" pos="0 0 0.084"
              contype="0" conaffinity="0" material="robotiq_dark"/>

        <!-- Right-side finger in image (+X_EE) -->
        <body name="right_finger" pos="0 0 {pad_z:.6f}" gravcomp="1">
          <joint name="right_finger_slide" type="slide" axis="1 0 0" range="0.0 0.0425" damping="4"/>
          <inertial pos="0.008 0 0" mass="0.08" diaginertia="0.0001 0.0001 0.0001"/>
          <geom name="right_finger_strut" type="box" size="0.009 0.011 0.026" pos="0.011 0 -0.034"
                contype="0" conaffinity="0" material="robotiq_dark"/>
          <geom name="right_finger_pad" type="box"
                size="{FINGER_HALF_THICKNESS_X:.6f} {FINGER_HALF_DEPTH_Y:.6f} {FINGER_HALF_HEIGHT_Z:.6f}"
                pos="{FINGER_HALF_THICKNESS_X:.6f} 0 0"
                friction="{pad_fric}" material="robotiq_pad"/>
        </body>

        <!-- Left-side finger in image (-X_EE) -->
        <body name="left_finger" pos="0 0 {pad_z:.6f}" gravcomp="1">
          <joint name="left_finger_slide" type="slide" axis="-1 0 0" range="0.0 0.0425" damping="4"/>
          <inertial pos="-0.008 0 0" mass="0.08" diaginertia="0.0001 0.0001 0.0001"/>
          <geom name="left_finger_strut" type="box" size="0.009 0.011 0.026" pos="-0.011 0 -0.034"
                contype="0" conaffinity="0" material="robotiq_dark"/>
          <geom name="left_finger_pad" type="box"
                size="{FINGER_HALF_THICKNESS_X:.6f} {FINGER_HALF_DEPTH_Y:.6f} {FINGER_HALF_HEIGHT_Z:.6f}"
                pos="-{FINGER_HALF_THICKNESS_X:.6f} 0 0"
                friction="{pad_fric}" material="robotiq_pad"/>
        </body>
      </body>
    </body>
  </worldbody>
  <actuator>
    <position name="act_x" joint="flange_x" kp="{phys.flange_kp_xy:.1f}" kv="{phys.flange_kv_xy:.1f}" forcerange="-{f_lim:.1f} {f_lim:.1f}"/>
    <position name="act_y" joint="flange_y" kp="{phys.flange_kp_xy:.1f}" kv="{phys.flange_kv_xy:.1f}" forcerange="-{f_lim:.1f} {f_lim:.1f}"/>
    <position name="act_z" joint="flange_z" kp="{phys.flange_kp_z:.1f}" kv="{phys.flange_kv_z:.1f}" forcerange="-{f_lim * 1.25:.1f} {f_lim * 1.25:.1f}"/>
    <position name="act_rx" joint="flange_rx" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_ry" joint="flange_ry" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_rz" joint="flange_rz" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_left_finger" joint="left_finger_slide" kp="{phys.gripper_kp:.1f}" kv="15" forcerange="-{g_lim:.1f} {g_lim:.1f}"/>
    <position name="act_right_finger" joint="right_finger_slide" kp="{phys.gripper_kp:.1f}" kv="15" forcerange="-{g_lim:.1f} {g_lim:.1f}"/>
  </actuator>
  <keyframe>
    <key name="home" qpos="{cx:.6f} {cy:.6f} {cz:.6f} 1 0 0 0{extra_qpos} {home[0]:.6f} {home[1]:.6f} {home[2]:.6f} 0 0 0 0.0425 0.0425"/>
  </keyframe>
</mujoco>
"""


class EquidistantFisheyeLUT:
    """Precomputed 5-face cubemap -> equidistant fisheye (r = f * theta) sampler."""

    def __init__(self, width: int, height: int, hfov_deg: float, face_size: int = 256):
        self.width = int(width)
        self.height = int(height)
        self.face_size = int(face_size)

        # Equidistant model: theta = r / f, with r = width/2 at theta = hfov/2
        half_hfov = math.radians(hfov_deg) * 0.5
        f = (self.width * 0.5) / half_hfov

        xs = (np.arange(self.width, dtype=np.float64) + 0.5) - self.width * 0.5
        ys = self.height * 0.5 - (np.arange(self.height, dtype=np.float64) + 0.5)  # +y is image UP
        gx, gy = np.meshgrid(xs, ys)
        r = np.hypot(gx, gy)
        theta = np.minimum(r / f, math.radians(88.0))
        phi = np.arctan2(gy, gx)

        # Ray direction in camera frame: +X right, +Y up, +Z forward
        sin_t = np.sin(theta)
        dx = sin_t * np.cos(phi)
        dy = sin_t * np.sin(phi)
        dz = np.cos(theta)

        ax, ay, az = np.abs(dx), np.abs(dy), np.abs(dz)
        face = np.zeros((self.height, self.width), dtype=np.int32)
        u = np.zeros((self.height, self.width), dtype=np.float64)
        v = np.zeros((self.height, self.width), dtype=np.float64)

        # Face 0: front (dz dominant) -> right=+X, up=+Y
        m_front = (az >= ax) & (az >= ay)
        face[m_front] = 0
        u[m_front] = dx[m_front] / dz[m_front]
        v[m_front] = dy[m_front] / dz[m_front]

        # Face 1: left (-dx dominant) -> cam_x=+fwd (+Z), cam_y=+Y
        m_left = (~m_front) & (ax >= ay) & (dx < 0.0)
        face[m_left] = 1
        u[m_left] = dz[m_left] / (-dx[m_left])
        v[m_left] = dy[m_left] / (-dx[m_left])

        # Face 2: right (+dx dominant) -> cam_x=-fwd (-Z), cam_y=+Y
        m_right = (~m_front) & (ax >= ay) & (dx >= 0.0)
        face[m_right] = 2
        u[m_right] = -dz[m_right] / dx[m_right]
        v[m_right] = dy[m_right] / dx[m_right]

        # Face 3: up (+dy dominant) -> cam_x=+X, cam_y=-fwd (-Z)
        m_up = (~m_front) & (ay > ax) & (dy >= 0.0)
        face[m_up] = 3
        u[m_up] = dx[m_up] / dy[m_up]
        v[m_up] = -dz[m_up] / dy[m_up]

        # Face 4: down (-dy dominant) -> cam_x=+X, cam_y=+fwd (+Z)
        m_down = (~m_front) & (ay > ax) & (dy < 0.0)
        face[m_down] = 4
        u[m_down] = dx[m_down] / (-dy[m_down])
        v[m_down] = dz[m_down] / (-dy[m_down])

        # Map u, v in [-1, 1] to pixel indices [0, face_size - 1] (row 0 = top = v=+1)
        px = np.clip((u + 1.0) * 0.5 * (face_size - 1), 0.0, face_size - 1)
        py = np.clip((1.0 - v) * 0.5 * (face_size - 1), 0.0, face_size - 1)
        self.face = face
        self.px = np.rint(px).astype(np.int32)
        self.py = np.rint(py).astype(np.int32)

    def warp(self, faces: list[np.ndarray]) -> np.ndarray:
        stack = np.stack(faces, axis=0)  # (5, S, S, 3)
        return stack[self.face, self.py, self.px]


def _write_fallback_image(path: Path, width: int, height: int, image_format: str) -> None:
    """Write a minimal valid RGB image when headless OpenGL is unavailable."""
    if image_format == "jpeg":
        try:
            from PIL import Image

            arr = np.full((height, width, 3), (64, 72, 80), dtype=np.uint8)
            Image.fromarray(arr).save(path, format="JPEG", quality=85)
            return
        except Exception:
            pass
    import struct
    import zlib

    raw_rows = b"".join(b"\x00" + b"\x40\x48\x50" * width for _ in range(height))
    compressed = zlib.compress(raw_rows)

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", compressed) + _chunk(b"IEND", b"")
    path.write_bytes(png)


class MuJoCoGraspHoldEnv:
    """Headless MuJoCo grasp-and-hold physics backend with fisheye/pinhole wrist RGB + contacts."""

    def __init__(self, binding: RoboApiTaskBinding, *, seed: int = 0):
        if "MUJOCO_GL" not in os.environ and not os.environ.get("DISPLAY"):
            os.environ["MUJOCO_GL"] = "egl"
        import mujoco

        self._mujoco = mujoco
        self.binding = binding
        self.seed = int(seed)
        rng = np.random.default_rng(self.seed)
        # Seeded initial cube XY perturbation (keep inside wrist FOV above table and clear of green distractor)
        has_green = bool(binding.visual.distractor_green_cube or binding.task_type == "move_next_to_green")
        if self.seed == 0:
            self.cube_initial_xy = (-0.02, -0.06) if has_green else (0.0, -0.05)
        else:
            hx, hy, _ = binding.effective_half_extents()
            min_sep_xy = max(hx, hy) + 0.020 + 0.015  # red half + green half (20mm) + 15mm margin
            gx, gy = binding.visual.distractor_xy
            jx = float(rng.uniform(-0.06, 0.06))
            jy = float(rng.uniform(-0.10, -0.01))
            if has_green:
                for _ in range(32):
                    if max(abs(jx - gx), abs(jy - gy)) >= min_sep_xy:
                        break
                    jx = float(rng.uniform(-0.06, 0.06))
                    jy = float(rng.uniform(-0.10, -0.01))
                if max(abs(jx - gx), abs(jy - gy)) < min_sep_xy:
                    jx = gx - min_sep_xy
            self.cube_initial_xy = (jx, jy)
        self.xml = _build_grasp_hold_mjcf(binding, self.cube_initial_xy)
        self.model = mujoco.MjModel.from_xml_string(self.xml)
        self.data = mujoco.MjData(self.model)
        self.renderer = None
        self.cm_renderer = None
        self.fisheye_lut: EquidistantFisheyeLUT | None = None
        self.renderer_backend = "none"
        self._delay_queue: list[list[float]] = []
        self._init_renderer()
        self._cache_ids()
        self.reset()

    def _init_renderer(self) -> None:
        cam = self.binding.camera
        try:
            if cam.projection == "fisheye_equidistant":
                face_size = 320
                self.cm_renderer = self._mujoco.Renderer(self.model, height=face_size, width=face_size)
                self.fisheye_lut = EquidistantFisheyeLUT(
                    cam.width, cam.height, cam.hfov_deg, face_size=face_size
                )
                self.renderer_backend = f"mujoco_{os.environ.get('MUJOCO_GL', 'default')}_fisheye"
            else:
                self.renderer = self._mujoco.Renderer(self.model, height=cam.height, width=cam.width)
                self.renderer_backend = f"mujoco_{os.environ.get('MUJOCO_GL', 'default')}_{cam.projection}"
        except Exception:
            self.renderer = None
            self.cm_renderer = None
            self.fisheye_lut = None
            self.renderer_backend = "fallback_synthetic_image"

    def _cache_ids(self) -> None:
        mj = self._mujoco
        self._table_geom = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "table")
        self._cube_geom = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "cube_geom")
        self._green_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "green_cube")
        self._left_geom = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "left_finger_pad")
        self._right_geom = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "right_finger_pad")
        self._cube_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "cube")
        self._flange_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "flange")
        self._flange_site = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_SITE, "flange_center")
        self._left_jnt = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_JOINT, "left_finger_slide")
        self._right_jnt = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_JOINT, "right_finger_slide")
        self._left_qadr = int(self.model.jnt_qposadr[self._left_jnt])
        self._right_qadr = int(self.model.jnt_qposadr[self._right_jnt])

    def reset(self) -> dict[str, Any]:
        mj = self._mujoco
        mj.mj_resetDataKeyframe(self.model, self.data, 0)
        home = list(self.binding.calibration.home_pose)
        self._delay_queue = []
        self._set_ctrl_from_target(home)
        mj.mj_forward(self.model, self.data)
        self.control_steps = 0
        self.physics_steps = 0
        self.origin_time_s = float(self.data.time)
        return self.readback()

    def qualification_readback(self) -> dict[str, Any]:
        """Read back native model parameters to verify environment qualification."""
        cube_mass = float(self.model.body_mass[self._cube_body])
        gravity_z = float(-self.model.opt.gravity[2])
        timestep = float(self.model.opt.timestep)
        cube_friction = float(self.model.geom_friction[self._cube_geom, 0])
        pad_friction = float(self.model.geom_friction[self._left_geom, 0])
        table_friction = float(self.model.geom_friction[self._table_geom, 0])
        condim = int(self.model.geom_condim[self._cube_geom])
        b = self.binding
        checks = {
            "timestep_matches": math.isclose(timestep, b.sim_dt, rel_tol=0.0, abs_tol=1e-12),
            "gravity_matches": math.isclose(gravity_z, b.gravity_m_s2, rel_tol=0.0, abs_tol=1e-9),
            "cube_mass_matches": math.isclose(cube_mass, b.cube_mass_kg, rel_tol=0.0, abs_tol=1e-9),
            "cube_friction_matches": math.isclose(cube_friction, b.cube_friction, rel_tol=0.0, abs_tol=1e-9),
            "pad_friction_matches": math.isclose(pad_friction, b.pad_friction, rel_tol=0.0, abs_tol=1e-9),
            "table_friction_matches": math.isclose(table_friction, b.table_friction, rel_tol=0.0, abs_tol=1e-9),
            "condim_matches": condim == int(b.physics.condim),
        }
        return {
            "qualified": all(checks.values()),
            "mujoco_version": str(self._mujoco.__version__),
            "renderer_backend": self.renderer_backend,
            "cube_initial_xy_m": list(self.cube_initial_xy),
            "native_readback": {
                "timestep_s": timestep,
                "gravity_m_s2": gravity_z,
                "cube_mass_kg": cube_mass,
                "cube_friction": cube_friction,
                "pad_friction": pad_friction,
                "table_friction": table_friction,
                "condim": condim,
                "cone": b.physics.cone,
                "integrator": b.physics.integrator,
            },
            "checks": checks,
        }

    def _set_ctrl_from_target(self, target_8d: Sequence[float]) -> list[float]:
        """Convert validated 8D target to actuator controls; return clamped/normalized target."""
        x = max(-0.45, min(0.45, float(target_8d[0])))
        y = max(-0.45, min(0.45, float(target_8d[1])))
        z = max(0.12, min(0.65, float(target_8d[2])))
        q_norm = _normalize_quat_xyzw(target_8d[QUATERNION_SLICE])
        rx, ry, rz = _quat_xyzw_to_rel_euler_xyz(q_norm)
        rx = max(-1.57, min(1.57, rx))
        ry = max(-1.57, min(1.57, ry))
        rz = max(-3.14, min(3.14, rz))
        grip = max(0.0, min(1.0, float(target_8d[GRIPPER_INDEX])))
        half_opening = 0.5 * GRIPPER_MAX_OPENING_M * grip
        self.data.ctrl[0] = x
        self.data.ctrl[1] = y
        self.data.ctrl[2] = z
        self.data.ctrl[3] = rx
        self.data.ctrl[4] = ry
        self.data.ctrl[5] = rz
        self.data.ctrl[6] = half_opening
        self.data.ctrl[7] = half_opening
        return [x, y, z, *q_norm, grip]

    def _contact_summary(self) -> dict[str, float]:
        mj = self._mujoco
        left_n = 0.0
        right_n = 0.0
        table_n = 0.0
        other_n = 0.0
        max_pen = 0.0
        wrench = np.zeros(6, dtype=np.float64)
        for i in range(int(self.data.ncon)):
            con = self.data.contact[i]
            g1, g2 = int(con.geom1), int(con.geom2)
            pen = max(0.0, float(-con.dist))
            if pen > max_pen:
                max_pen = pen
            if self._cube_geom not in (g1, g2):
                continue
            other = g2 if g1 == self._cube_geom else g1
            mj.mj_contactForce(self.model, self.data, i, wrench)
            normal_force = max(0.0, float(wrench[0]))
            if other == self._left_geom:
                left_n += normal_force
            elif other == self._right_geom:
                right_n += normal_force
            elif other == self._table_geom:
                table_n += normal_force
            else:
                other_n += normal_force
        return {
            "left_normal_n": left_n,
            "right_normal_n": right_n,
            "table_normal_n": table_n,
            "other_normal_n": other_n,
            "max_penetration_m": max_pen,
            "ncon": int(self.data.ncon),
        }

    def flange_state_8d(self) -> list[float]:
        pos = [float(v) for v in self.data.site_xpos[self._flange_site]]
        quat = _quat_wxyz_to_xyzw(
            self.data.xquat[self._flange_body],
            canonical_ref=self.binding.calibration.home_pose[QUATERNION_SLICE],
        )
        opening_m = float(self.data.qpos[self._left_qadr] + self.data.qpos[self._right_qadr])
        grip = max(0.0, min(1.0, opening_m / GRIPPER_MAX_OPENING_M))
        return pos + quat + [grip]

    def readback(self) -> dict[str, Any]:
        flange_state = self.flange_state_8d()
        cube_pos = [float(v) for v in self.data.xpos[self._cube_body]]
        cube_quat = _quat_wxyz_to_xyzw(self.data.xquat[self._cube_body])
        cube_vel = [float(v) for v in self.data.qvel[0:3]]
        contacts = self._contact_summary()
        hz = self.binding.effective_half_extents()[2]
        green_pos = (
            [float(v) for v in self.data.xpos[self._green_body]]
            if self._green_body >= 0
            else [float("nan"), float("nan"), float("nan")]
        )
        return {
            "time_s": float(self.data.time) - self.origin_time_s,
            "control_step": self.control_steps,
            "physics_steps": self.physics_steps,
            "flange_state": flange_state,
            "cube_pos": cube_pos,
            "cube_quat_xyzw": cube_quat,
            "cube_vel": cube_vel,
            "green_pos": green_pos,
            "cube_clearance_m": cube_pos[2] - hz,
            **contacts,
        }

    def render_wrist_image(self, image_path: Path) -> str:
        """Render a synchronized wrist RGB image (fisheye or pinhole) from current state."""
        image_path.parent.mkdir(parents=True, exist_ok=True)
        cam = self.binding.camera
        rgb: np.ndarray | None = None
        if self.cm_renderer is not None and self.fisheye_lut is not None:
            faces = []
            for cname in (
                "wrist_cm_front",
                "wrist_cm_left",
                "wrist_cm_right",
                "wrist_cm_up",
                "wrist_cm_down",
            ):
                self.cm_renderer.update_scene(self.data, camera=cname)
                faces.append(self.cm_renderer.render().copy())
            rgb = self.fisheye_lut.warp(faces)
        elif self.renderer is not None:
            self.renderer.update_scene(self.data, camera=cam.name)
            rgb = self.renderer.render().copy()

        if rgb is not None:
            from PIL import Image

            if self.binding.visual.occlusion_patch:
                h, w = rgb.shape[:2]
                rgb[int(h * 0.35) : int(h * 0.62), int(w * 0.38) : int(w * 0.62)] = 20
            img = Image.fromarray(rgb)
            if cam.image_format == "jpeg":
                img.save(image_path, format="JPEG", quality=cam.jpeg_quality)
            else:
                img.save(image_path, format="PNG")
        else:
            _write_fallback_image(image_path, cam.width, cam.height, cam.image_format)
        return _file_sha256(image_path)

    def step_control(self, target_8d: Sequence[float]) -> dict[str, Any]:
        """Apply one 30 Hz absolute target via real MuJoCo substeps and read back contacts."""
        delay = int(self.binding.physics.action_delay_steps)
        if delay > 0:
            self._delay_queue.append([float(v) for v in target_8d])
            if len(self._delay_queue) <= delay:
                applied_raw = self.flange_state_8d()
            else:
                applied_raw = self._delay_queue.pop(0)
        else:
            applied_raw = target_8d

        executed_target = self._set_ctrl_from_target(applied_raw)
        mj = self._mujoco
        max_pen_substep = 0.0
        for _ in range(self.binding.substeps_per_control):
            mj.mj_step(self.model, self.data)
            self.physics_steps += 1
            for i in range(int(self.data.ncon)):
                pen = max(0.0, float(-self.data.contact[i].dist))
                if pen > max_pen_substep:
                    max_pen_substep = pen
        self.control_steps += 1
        rb = self.readback()
        rb["executed_target"] = executed_target
        rb["max_penetration_m"] = max(rb["max_penetration_m"], max_pen_substep)
        pos_err = math.sqrt(
            sum((a - b) ** 2 for a, b in zip(rb["flange_state"][:3], executed_target[:3]))
        )
        rot_err = _quat_angular_distance_rad(
            rb["flange_state"][QUATERNION_SLICE], executed_target[QUATERNION_SLICE]
        )
        rb["tracking_pos_error_m"] = pos_err
        rb["tracking_rot_error_rad"] = rot_err
        return rb

    def close(self) -> None:
        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None
        if self.cm_renderer is not None:
            self.cm_renderer.close()
            self.cm_renderer = None


def score_closed_loop_episode(
    trace: dict[str, np.ndarray],
    binding: RoboApiTaskBinding,
    qualification: dict[str, Any],
    execution: dict[str, Any],
) -> dict[str, Any]:
    """Independently score an executed RoboAPI episode across four distinct layers.

    Never counts RoboAPI ``completed`` status as physical validity or task success.
    """
    th = binding.thresholds
    env_qualified = bool(qualification.get("qualified", False))

    exec_error_layer = execution.get("error_layer")
    execution_valid = (
        exec_error_layer is None
        and int(execution.get("total_physics_steps", 0)) > 0
        and int(execution.get("total_control_steps", 0)) > 0
    )

    times = np.asarray(trace["time_s"], dtype=np.float64)
    flange = np.asarray(trace["actual_flange_state"], dtype=np.float64)
    cube_pos = np.asarray(trace["cube_pos"], dtype=np.float64)
    cube_vel = np.asarray(trace["cube_vel"], dtype=np.float64)
    left_n = np.asarray(trace["left_normal_n"], dtype=np.float64)
    right_n = np.asarray(trace["right_normal_n"], dtype=np.float64)
    table_n = np.asarray(trace["table_normal_n"], dtype=np.float64)
    other_n = np.asarray(trace["other_normal_n"], dtype=np.float64)
    max_pen = np.asarray(trace["max_penetration_m"], dtype=np.float64)

    n_steps = len(times)
    all_finite = bool(
        n_steps > 0
        and np.isfinite(times).all()
        and np.isfinite(flange).all()
        and np.isfinite(cube_pos).all()
        and np.isfinite(cube_vel).all()
        and np.isfinite(left_n).all()
        and np.isfinite(right_n).all()
        and np.isfinite(table_n).all()
        and np.isfinite(other_n).all()
        and np.isfinite(max_pen).all()
    )

    expected_times = np.arange(1, n_steps + 1, dtype=np.float64) / binding.control_hz
    max_clock_error = float(np.max(np.abs(times - expected_times))) if n_steps > 0 else float("inf")
    peak_penetration_m = float(np.max(max_pen)) if n_steps > 0 else float("inf")

    # Check hidden/non-finger support only once object COM is geometrically above any tilted
    # corner-contact height on the table (circumradius - hz + 5 mm margin).
    hx, hy, hz = binding.effective_half_extents()
    circumradius = math.sqrt(hx * hx + hy * hy + hz * hz)
    clear_of_table_margin_m = (circumradius - hz) + 0.005
    clearance = cube_pos[:, 2] - hz if n_steps > 0 else np.array([], dtype=np.float64)
    speeds = np.linalg.norm(cube_vel, axis=1) if n_steps > 0 else np.array([], dtype=np.float64)
    max_clearance_m = float(np.max(clearance)) if n_steps > 0 else 0.0

    lifted_mask = clearance > clear_of_table_margin_m if n_steps > 0 else np.array([], dtype=bool)
    hidden_support_steps = (
        int(
            np.sum(
                lifted_mask
                & (
                    (table_n > th.max_table_contact_force_lifted_n)
                    | (other_n > th.max_table_contact_force_lifted_n)
                )
            )
        )
        if n_steps > 0
        else 0
    )

    physics_checks = {
        "has_recorded_steps": n_steps > 0,
        "all_states_finite": all_finite,
        "clock_progression_exact": max_clock_error <= th.max_clock_error_s,
        "penetration_within_limit": peak_penetration_m <= th.max_penetration_m,
        "no_hidden_support_while_lifted": hidden_support_steps == 0,
    }
    physics_valid = all(physics_checks.values())

    # Contact & reach progression metrics (useful even on failed trials)
    min_flange_to_cube_xy_m = (
        float(np.min(np.linalg.norm(flange[:, :2] - cube_pos[:, :2], axis=1)))
        if n_steps > 0
        else float("inf")
    )
    two_finger_contact_steps = (
        int(np.sum((left_n >= th.min_finger_normal_force_n) & (right_n >= th.min_finger_normal_force_n)))
        if n_steps > 0
        else 0
    )
    cube_displacement_m = (
        float(np.linalg.norm(cube_pos[-1, :2] - cube_pos[0, :2])) if n_steps > 1 else 0.0
    )

    # Sustained grasp-and-hold window check
    hold_step_mask = (
        (clearance >= th.min_lift_clearance_m)
        & (left_n >= th.min_finger_normal_force_n)
        & (right_n >= th.min_finger_normal_force_n)
        & (table_n <= th.max_table_contact_force_lifted_n)
        & (speeds <= th.max_hold_speed_m_s)
    ) if n_steps > 0 else np.array([], dtype=bool)

    min_hold_steps = int(round(th.min_hold_duration_s * binding.control_hz))
    best_run_len = 0
    best_run_start = -1
    cur_len = 0
    cur_start = -1
    for i, ok in enumerate(hold_step_mask):
        if ok:
            if cur_len == 0:
                cur_start = i
            cur_len += 1
            if cur_len > best_run_len:
                best_run_len = cur_len
                best_run_start = cur_start
        else:
            cur_len = 0

    sustained_hold_s = best_run_len / binding.control_hz
    if best_run_len > 0:
        seg = cube_pos[best_run_start : best_run_start + best_run_len]
        hold_drift_m = float(np.max(np.linalg.norm(seg - seg[0], axis=1)))
        hold_min_left_n = float(np.min(left_n[best_run_start : best_run_start + best_run_len]))
        hold_min_right_n = float(np.min(right_n[best_run_start : best_run_start + best_run_len]))
    else:
        hold_drift_m = float("inf")
        hold_min_left_n = 0.0
        hold_min_right_n = 0.0

    final_dist_to_green_m = None
    if binding.task_type == "move_next_to_green" and "green_pos" in trace and n_steps > 0:
        green_pos = np.asarray(trace["green_pos"], dtype=np.float64)
        if np.isfinite(green_pos[-1]).all():
            final_dist_to_green_m = float(np.linalg.norm(cube_pos[-1, :2] - green_pos[-1, :2]))
        task_checks = {
            "grasped_and_lifted": max_clearance_m >= 0.03 and two_finger_contact_steps >= 5,
            "placed_near_green_cube": (
                final_dist_to_green_m is not None
                and final_dist_to_green_m <= th.place_target_xy_tol_m
            ),
            "released_on_table": bool(clearance[-1] <= 0.015 and speeds[-1] <= th.max_hold_speed_m_s),
        }
    else:
        task_checks = {
            "lift_clearance_met": max_clearance_m >= th.min_lift_clearance_m,
            "sustained_hold_duration_met": best_run_len >= min_hold_steps,
            "hold_drift_within_limit": hold_drift_m <= th.max_hold_drift_m,
        }

    task_success = bool(
        env_qualified and execution_valid and physics_valid and all(task_checks.values())
    )

    if not env_qualified:
        failure_layer = "environment_unqualified"
    elif exec_error_layer is not None:
        failure_layer = str(exec_error_layer)
    elif not execution_valid:
        failure_layer = "control_failure"
    elif not physics_valid:
        failure_layer = "physics_invalid"
    elif not task_success:
        failure_layer = "task_failure"
    else:
        failure_layer = "none"

    return {
        "scorer_version": "dexlab-roboapi-scorer-v2",
        "environment_qualified": env_qualified,
        "execution_valid": execution_valid,
        "physics_valid": physics_valid,
        "task_success": task_success,
        "failure_layer": failure_layer,
        "physics_checks": physics_checks,
        "task_checks": task_checks,
        "metrics": {
            "recorded_control_steps": n_steps,
            "recorded_physics_steps": int(execution.get("total_physics_steps", 0)),
            "max_clock_error_s": max_clock_error if math.isfinite(max_clock_error) else None,
            "peak_penetration_m": peak_penetration_m if math.isfinite(peak_penetration_m) else None,
            "hidden_support_steps": hidden_support_steps,
            "min_flange_to_cube_xy_m": (
                min_flange_to_cube_xy_m if math.isfinite(min_flange_to_cube_xy_m) else None
            ),
            "two_finger_contact_steps": two_finger_contact_steps,
            "cube_displacement_m": cube_displacement_m,
            "max_cube_clearance_m": max_clearance_m,
            "sustained_hold_s": sustained_hold_s,
            "hold_drift_m": hold_drift_m if math.isfinite(hold_drift_m) else None,
            "hold_min_left_normal_n": hold_min_left_n,
            "hold_min_right_normal_n": hold_min_right_n,
            "final_dist_to_green_m": final_dist_to_green_m,
        },
        "api_completed_is_not_task_success": True,
    }


def _git_revision_or_unknown() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[2],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
    except Exception:
        return "unknown"


def _infer_with_retry(
    session: PokeSession,
    state: Sequence[float],
    image_path: Path,
    *,
    max_retries: int = 2,
) -> tuple[list[list[float]], float]:
    """Call session.infer with bounded exponential backoff only on HTTP 429/502/503/504."""
    attempt = 0
    while True:
        t0 = time.monotonic()
        try:
            actions = session.infer(state, image_path)
            return actions, time.monotonic() - t0
        except PokeProtocolError:
            raise
        except RoboApiError as exc:
            if exc.status in (429, 502, 503, 504) and attempt < max_retries:
                attempt += 1
                time.sleep(min(15.0, 2.0 * (2 ** (attempt - 1))))
                continue
            raise


def run_closed_loop_episode(
    *,
    client: RoboApiClient,
    model_id: str,
    instruction: str,
    output_dir: str | Path,
    binding: RoboApiTaskBinding | None = None,
    budget: EpisodeBudget | None = None,
    seed: int = 0,
    evaluation_tier: str = "local_unverified",
    preloaded_schema: dict[str, Any] | None = None,
    retry_transient: bool = False,
) -> dict[str, Any]:
    """Execute one headless RoboAPI -> controller -> MuJoCo -> scorer closed-loop episode."""
    binding = binding or RoboApiTaskBinding()
    budget = budget or EpisodeBudget()
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    obs_dir = out_dir / "observations"
    obs_dir.mkdir(parents=True, exist_ok=True)

    started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    wall_start = time.monotonic()

    env = MuJoCoGraspHoldEnv(binding, seed=seed)
    qualification = env.qualification_readback()

    attempts: list[dict[str, Any]] = []
    time_s_list: list[float] = []
    req_targets: list[list[float]] = []
    exec_targets: list[list[float]] = []
    actual_flange: list[list[float]] = []
    cube_pos_list: list[list[float]] = []
    cube_quat_list: list[list[float]] = []
    cube_vel_list: list[list[float]] = []
    green_pos_list: list[list[float]] = []
    left_n_list: list[float] = []
    right_n_list: list[float] = []
    table_n_list: list[float] = []
    other_n_list: list[float] = []
    max_pen_list: list[float] = []
    track_pos_err_list: list[float] = []
    track_rot_err_list: list[float] = []

    schema_payload: dict[str, Any] | None = preloaded_schema
    session_id: str | None = None
    error_layer: str | None = None
    error_detail: str | None = None
    termination_reason = "budget_exhausted"
    session_close_reason = "stopped"
    session = PokeSession(client, model_id)
    session_started = False
    api_calls_made = 0
    img_ext = "jpg" if binding.camera.image_format == "jpeg" else "png"

    try:
        # 1. Schema discovery & binding compatibility check
        if schema_payload is None:
            try:
                schema_payload = client.model_schema(model_id)
            except PokeProtocolError as exc:
                error_layer = "schema_error"
                error_detail = str(exc)
                termination_reason = "schema_error"
            except RoboApiError as exc:
                error_layer = "api_error"
                error_detail = str(exc)
                termination_reason = "api_error"

        if error_layer is None:
            schema_errors = validate_binding_against_schema(binding, instruction, schema_payload or {})
            if schema_errors:
                error_layer = "schema_error"
                error_detail = "; ".join(schema_errors)
                termination_reason = "schema_error"

        # 2. Start PokeSession
        if error_layer is None:
            try:
                session_id = session.start(instruction)
                session_started = True
            except (RoboApiError, PokeProtocolError, ValueError) as exc:
                error_layer = "session_error"
                error_detail = str(exc)
                termination_reason = "session_error"

        # 3. Multi-turn closed-loop inference and 30 Hz physics execution
        turn_index = 0
        while (
            error_layer is None
            and turn_index < budget.max_turns
            and env.control_steps < budget.max_control_steps
        ):
            if (time.monotonic() - wall_start) >= budget.wall_timeout_s:
                error_layer = "timeout"
                error_detail = f"wall timeout {budget.wall_timeout_s}s reached before turn {turn_index + 1}"
                termination_reason = "timeout"
                break

            turn_index += 1
            obs_state = validate_state(env.flange_state_8d())
            obs_time_s = float(env.data.time) - env.origin_time_s
            img_path = obs_dir / f"turn-{turn_index:03d}.{img_ext}"
            img_sha = env.render_wrist_image(img_path)

            attempt: dict[str, Any] = {
                "turn": turn_index,
                "obs_time_s": obs_time_s,
                "obs_state": obs_state,
                "obs_image": str(img_path.relative_to(out_dir)),
                "obs_image_sha256": img_sha,
                "request_id": None,
                "infer_latency_s": None,
                "warnings": [],
                "returned_action_rows": 0,
                "raw_actions": None,
                "executed_steps": 0,
                "reported_status": None,
                "error_layer": None,
                "error_detail": None,
            }

            try:
                if retry_transient:
                    raw_actions, infer_s = _infer_with_retry(session, obs_state, img_path)
                else:
                    t0 = time.monotonic()
                    raw_actions = session.infer(obs_state, img_path)
                    infer_s = time.monotonic() - t0
                api_calls_made += 1
                actions = validate_output(raw_actions)
                attempt["request_id"] = session.last_request_id
                attempt["infer_latency_s"] = round(infer_s, 4)
                attempt["warnings"] = list(session.last_warnings)
                attempt["returned_action_rows"] = len(actions)
                attempt["raw_actions"] = actions
            except PokeProtocolError as exc:
                error_layer = "invalid_action"
                error_detail = str(exc)
                termination_reason = "invalid_action"
                attempt["error_layer"] = error_layer
                attempt["error_detail"] = error_detail
                attempts.append(attempt)
                break
            except RoboApiError as exc:
                error_layer = "api_error"
                error_detail = str(exc)
                termination_reason = "api_error"
                attempt["error_layer"] = error_layer
                attempt["error_detail"] = error_detail
                attempts.append(attempt)
                break

            remaining_steps = budget.max_control_steps - env.control_steps
            horizon_cap = (
                min(remaining_steps, budget.execute_steps_per_turn)
                if budget.execute_steps_per_turn is not None
                else remaining_steps
            )
            chunk_to_run = actions[:horizon_cap]

            limits_ok, limit_reason = validate_action_chunk_limits(
                chunk_to_run, obs_state, binding.workspace
            )
            if not limits_ok:
                error_layer = "workspace_violation"
                error_detail = limit_reason
                termination_reason = "workspace_violation"
                attempt["error_layer"] = error_layer
                attempt["error_detail"] = error_detail
                attempt["reported_status"] = "interrupted"
                session.report_execution(executed_steps=0, status="interrupted")
                attempts.append(attempt)
                break

            executed_in_turn = 0
            interrupted = len(chunk_to_run) < len(actions)

            for target in chunk_to_run:
                if (time.monotonic() - wall_start) >= budget.wall_timeout_s:
                    error_layer = "timeout"
                    error_detail = f"wall timeout {budget.wall_timeout_s}s reached during turn {turn_index}"
                    termination_reason = "timeout"
                    interrupted = True
                    break
                try:
                    rb = env.step_control(target)
                except Exception as exc:
                    error_layer = "control_failure"
                    error_detail = str(exc)
                    termination_reason = "control_failure"
                    interrupted = True
                    break

                executed_in_turn += 1
                time_s_list.append(rb["time_s"])
                req_targets.append([float(v) for v in target])
                exec_targets.append(rb["executed_target"])
                actual_flange.append(rb["flange_state"])
                cube_pos_list.append(rb["cube_pos"])
                cube_quat_list.append(rb["cube_quat_xyzw"])
                cube_vel_list.append(rb["cube_vel"])
                green_pos_list.append(rb["green_pos"])
                left_n_list.append(rb["left_normal_n"])
                right_n_list.append(rb["right_normal_n"])
                table_n_list.append(rb["table_normal_n"])
                other_n_list.append(rb["other_normal_n"])
                max_pen_list.append(rb["max_penetration_m"])
                track_pos_err_list.append(rb["tracking_pos_error_m"])
                track_rot_err_list.append(rb["tracking_rot_error_rad"])

            status = "interrupted" if interrupted else "completed"
            session.report_execution(executed_steps=executed_in_turn, status=status)
            attempt["executed_steps"] = executed_in_turn
            attempt["reported_status"] = status
            attempt["error_layer"] = error_layer
            attempt["error_detail"] = error_detail
            attempts.append(attempt)

            if error_layer is not None:
                break
            if env.control_steps >= budget.max_control_steps:
                termination_reason = "max_control_steps"
                break

        if (
            error_layer is None
            and turn_index >= budget.max_turns
            and env.control_steps < budget.max_control_steps
        ):
            termination_reason = "max_turns"
        if error_layer is None:
            session_close_reason = "completed"
    finally:
        if session_started:
            try:
                session.close(reason=session_close_reason)
            except Exception:
                pass
        env.close()

    wall_elapsed_s = time.monotonic() - wall_start
    finished_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()

    trace_arrays = {
        "time_s": np.asarray(time_s_list, dtype=np.float64),
        "requested_targets": np.asarray(req_targets, dtype=np.float64).reshape(-1, STATE_LENGTH),
        "executed_targets": np.asarray(exec_targets, dtype=np.float64).reshape(-1, STATE_LENGTH),
        "actual_flange_state": np.asarray(actual_flange, dtype=np.float64).reshape(-1, STATE_LENGTH),
        "cube_pos": np.asarray(cube_pos_list, dtype=np.float64).reshape(-1, 3),
        "cube_quat_xyzw": np.asarray(cube_quat_list, dtype=np.float64).reshape(-1, 4),
        "cube_vel": np.asarray(cube_vel_list, dtype=np.float64).reshape(-1, 3),
        "green_pos": np.asarray(green_pos_list, dtype=np.float64).reshape(-1, 3),
        "left_normal_n": np.asarray(left_n_list, dtype=np.float64),
        "right_normal_n": np.asarray(right_n_list, dtype=np.float64),
        "table_normal_n": np.asarray(table_n_list, dtype=np.float64),
        "other_normal_n": np.asarray(other_n_list, dtype=np.float64),
        "max_penetration_m": np.asarray(max_pen_list, dtype=np.float64),
        "tracking_pos_error_m": np.asarray(track_pos_err_list, dtype=np.float64),
        "tracking_rot_error_rad": np.asarray(track_rot_err_list, dtype=np.float64),
    }
    trace_path = out_dir / "trace.npz"
    np.savez_compressed(trace_path, **trace_arrays)
    trace_sha = _file_sha256(trace_path)

    execution_summary = {
        "session_id": session_id,
        "turns_attempted": len(attempts),
        "api_calls_made": api_calls_made,
        "total_control_steps": int(len(time_s_list)),
        "total_physics_steps": int(len(time_s_list) * binding.substeps_per_control),
        "termination_reason": termination_reason,
        "error_layer": error_layer,
        "error_detail": error_detail,
        "wall_elapsed_s": round(wall_elapsed_s, 6),
        "max_tracking_pos_error_m": (
            float(np.max(track_pos_err_list)) if track_pos_err_list else None
        ),
    }

    attempts_path = out_dir / "attempts.json"
    attempts_text = json.dumps(attempts, ensure_ascii=False, indent=2)
    _assert_no_secret_and_write(attempts_path, attempts_text, client.api_key)
    attempts_sha = _file_sha256(attempts_path)

    score = score_closed_loop_episode(trace_arrays, binding, qualification, execution_summary)
    score_path = out_dir / "score.json"
    score_text = json.dumps(score, ensure_ascii=False, indent=2)
    _assert_no_secret_and_write(score_path, score_text, client.api_key)
    score_sha = _file_sha256(score_path)

    manifest = {
        "manifest_version": "dexlab-roboapi-manifest-v2",
        "evaluation_tier": evaluation_tier,
        "official_leaderboard_eligible": False,
        "task_id": binding.task_id,
        "task_type": binding.task_type,
        "binding_version": binding.binding_version,
        "embodiment_id": binding.embodiment_id,
        "backend": {
            "engine": "mujoco",
            "version": qualification["mujoco_version"],
            "renderer_backend": qualification["renderer_backend"],
            "sim_dt_s": binding.sim_dt,
            "control_hz": binding.control_hz,
            "substeps_per_control": binding.substeps_per_control,
            "physics": asdict(binding.physics),
            "visual": asdict(binding.visual),
            "camera": asdict(binding.camera),
        },
        "controller": {
            "type": "cartesian_6dof_flange_pd_plus_robotiq_2f85_parallel_gripper",
            "control_point": binding.calibration.control_point,
            "workspace_limits": asdict(binding.workspace),
        },
        "model": {
            "model_id": model_id,
            "base_url": client.base_url,
            "schema_sha256": _canonical_json_sha256(schema_payload) if schema_payload else None,
        },
        "instruction": instruction,
        "seed": int(seed),
        "budget": asdict(budget),
        "timestamps": {
            "started_utc": started_utc,
            "finished_utc": finished_utc,
            "wall_elapsed_s": round(wall_elapsed_s, 6),
        },
        "runtime": {
            "python": platform.python_version(),
            "numpy": str(np.__version__),
            "platform": platform.platform(),
            "git_revision": _git_revision_or_unknown(),
        },
        "hashes": {
            "binding_sha256": binding.sha256(),
            "trace_npz_sha256": trace_sha,
            "attempts_json_sha256": attempts_sha,
            "score_json_sha256": score_sha,
        },
        "qualification": qualification,
        "execution": execution_summary,
        "score": score,
        "artifacts": {
            "trace_npz": "trace.npz",
            "attempts_json": "attempts.json",
            "score_json": "score.json",
            "observations_dir": "observations",
        },
        "credential_safety": {
            "api_key_persisted": False,
            "api_key_source": "runtime_only",
        },
    }
    manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2)
    manifest_path = out_dir / "manifest.json"
    _assert_no_secret_and_write(manifest_path, manifest_text, client.api_key)
    return manifest
