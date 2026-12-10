"""Dual-arm YAM closed-loop Poke RoboAPI runner and independent scorer (#279 / #259 / #424 / #447).

Connects ``dexlab.roboapi_poke`` (20D dual-arm rot6d state, 3 RGB views in
``[head, left_wrist, right_wrist]`` order, ``robot="yam"``) to a headless
MuJoCo dual-arm manipulation backend covering four contact-rich bimanual tasks:
``bimanual_box_lift``, ``bimanual_handoff``, ``bimanual_cloth_fold``, and
``bimanual_two_block_sort``.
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
    DUAL_ARM_STRIDE,
    DUAL_STATE_LENGTH,
    PokeProtocolError,
    PokeSession,
    RoboApiClient,
    RoboApiError,
    validate_dual_output,
    validate_dual_state,
)

DUAL_BINDING_SCHEMA_VERSION = "dexlab-roboapi-dual-binding-v1"
CONTROL_HZ = 30.0
SUBSTEPS_PER_CONTROL = 20
SIM_DT = 1.0 / (CONTROL_HZ * SUBSTEPS_PER_CONTROL)
GRIPPER_MAX_OPENING_M = 0.085
FINGER_PAD_X_OFFSET = 0.105  # Forward from wrist flange along +X_EE


@dataclass(frozen=True)
class DualWorkspaceLimits:
    left_xyz_min: tuple[float, float, float] = (-0.10, -0.15, 0.02)
    left_xyz_max: tuple[float, float, float] = (0.65, 0.60, 0.60)
    right_xyz_min: tuple[float, float, float] = (-0.10, -0.60, 0.02)
    right_xyz_max: tuple[float, float, float] = (0.65, 0.15, 0.60)
    max_step_translation_m: float = 0.08
    max_step_rotation_rad: float = 0.60
    gripper_min: float = -0.05
    gripper_max: float = 1.05


@dataclass(frozen=True)
class DualTaskBinding:
    binding_version: str = DUAL_BINDING_SCHEMA_VERSION
    task_id: str = "roboapi-yam-bimanual-box-lift-v1"
    task_type: str = "bimanual_box_lift"  # bimanual_box_lift | bimanual_handoff | bimanual_cloth_fold | bimanual_two_block_sort
    robot: str = "yam"
    embodiment_id: str = "mujoco-yam-dual-6dof-parallel-grippers"
    control_hz: float = CONTROL_HZ
    sim_dt: float = SIM_DT
    substeps_per_control: int = SUBSTEPS_PER_CONTROL
    image_width: int = 640
    image_height: int = 480
    image_format: str = "jpeg"
    jpeg_quality: int = 85
    head_camera_fovy_deg: float = 58.0
    head_camera_pos_m: tuple[float, float, float] = (-0.42, 0.0, 0.74)
    left_home_pose: tuple[float, ...] = (0.18, 0.26, 0.26, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0)
    right_home_pose: tuple[float, ...] = (0.18, -0.26, 0.26, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0)
    workspace: DualWorkspaceLimits = field(default_factory=DualWorkspaceLimits)
    condim: int = 4
    cone: str = "elliptic"
    object_friction: float = 0.9
    pad_friction: float = 1.1
    table_friction: float = 0.7
    gravity_m_s2: float = 9.81
    max_penetration_m: float = 0.004

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def sha256(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class DualEpisodeBudget:
    max_turns: int = 12
    max_control_steps: int = 300
    wall_timeout_s: float = 180.0
    execute_steps_per_turn: int | None = 25
    action_start_index: int = 0


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_json_sha256(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _assert_no_secret_and_write(path: Path, text: str, secret: str | None) -> None:
    if secret and secret in text:
        raise RuntimeError(f"Refusing to write {path.name} containing API key material")
    path.write_text(text, encoding="utf-8")


def _rot6d_to_rotmat(rot6d: Sequence[float]) -> np.ndarray:
    c1 = np.array(rot6d[0:3], dtype=np.float64)
    c2 = np.array(rot6d[3:6], dtype=np.float64)
    c1 = c1 / max(1e-12, float(np.linalg.norm(c1)))
    c2 = c2 - float(np.dot(c1, c2)) * c1
    c2 = c2 / max(1e-12, float(np.linalg.norm(c2)))
    c3 = np.cross(c1, c2)
    return np.column_stack([c1, c2, c3])


def _rotmat_to_rot6d(R: np.ndarray) -> list[float]:
    return [
        float(R[0, 0]),
        float(R[1, 0]),
        float(R[2, 0]),
        float(R[0, 1]),
        float(R[1, 1]),
        float(R[2, 1]),
    ]


def _rotmat_to_intrinsic_xyz(R: np.ndarray) -> tuple[float, float, float]:
    sy = max(-1.0, min(1.0, float(R[0, 2])))
    ry = math.asin(sy)
    if abs(abs(sy) - 1.0) > 1e-6:
        rx = math.atan2(float(-R[1, 2]), float(R[2, 2]))
        rz = math.atan2(float(-R[0, 1]), float(R[0, 0]))
    else:
        rx = math.atan2(float(R[2, 1]), float(R[1, 1]))
        rz = 0.0
    return rx, ry, rz


def _rotmat_angular_distance_rad(R1: np.ndarray, R2: np.ndarray) -> float:
    tr = float(np.trace(R1.T @ R2))
    cos_a = max(-1.0, min(1.0, 0.5 * (tr - 1.0)))
    return math.acos(cos_a)


def validate_dual_action_chunk_limits(
    actions: Sequence[Sequence[float]],
    current_state: Sequence[float],
    limits: DualWorkspaceLimits,
) -> tuple[bool, str | None]:
    prev_l_pos = np.array(current_state[0:3], dtype=np.float64)
    prev_l_rot = _rot6d_to_rotmat(current_state[3:9])
    prev_r_pos = np.array(current_state[10:13], dtype=np.float64)
    prev_r_rot = _rot6d_to_rotmat(current_state[13:19])

    for idx, row in enumerate(actions):
        for side, offset, prev_pos, prev_rot, xyz_min, xyz_max in (
            ("left", 0, prev_l_pos, prev_l_rot, limits.left_xyz_min, limits.left_xyz_max),
            ("right", DUAL_ARM_STRIDE, prev_r_pos, prev_r_rot, limits.right_xyz_min, limits.right_xyz_max),
        ):
            pos = np.array(row[offset : offset + 3], dtype=np.float64)
            rot = _rot6d_to_rotmat(row[offset + 3 : offset + 9])
            grip = float(row[offset + 9])
            for axis, (val, lo, hi) in enumerate(zip(pos, xyz_min, xyz_max)):
                if val < lo or val > hi:
                    axis_name = ("x", "y", "z")[axis]
                    return (
                        False,
                        f"row {idx} {side} {axis_name}={val:.4f} outside [{lo:.4f}, {hi:.4f}]",
                    )
            dist = float(np.linalg.norm(pos - prev_pos))
            if dist > limits.max_step_translation_m:
                return (
                    False,
                    f"row {idx} {side} step {dist:.4f} m exceeds {limits.max_step_translation_m:.4f} m",
                )
            ang = _rotmat_angular_distance_rad(rot, prev_rot)
            if ang > limits.max_step_rotation_rad:
                return (
                    False,
                    f"row {idx} {side} rotation {ang:.4f} rad exceeds {limits.max_step_rotation_rad:.4f} rad",
                )
            if grip < limits.gripper_min or grip > limits.gripper_max:
                return (
                    False,
                    f"row {idx} {side} gripper={grip:.4f} outside [{limits.gripper_min}, {limits.gripper_max}]",
                )
            if side == "left":
                prev_l_pos, prev_l_rot = pos, rot
            else:
                prev_r_pos, prev_r_rot = pos, rot
    return True, None


def _build_arm_xml(side: str, pad_fric: str) -> str:
    sign = 1.0 if side == "left" else -1.0
    # Wrist camera looks forward (+X_EE) and slightly down (-Z_EE):
    # MuJoCo cam_x = -Y_EE (image right), cam_y = +Z_EE tilted forward (image up), -cam_z = +X_EE tilted down
    return f"""
    <body name="{side}_pos" pos="0 0 0" gravcomp="1">
      <joint name="{side}_x" type="slide" axis="1 0 0" range="-0.15 0.65" damping="12"/>
      <joint name="{side}_y" type="slide" axis="0 1 0" range="-0.55 0.55" damping="12"/>
      <joint name="{side}_z" type="slide" axis="0 0 1" range="0.01 0.65" damping="15"/>
      <inertial pos="0 0 0" mass="0.05" diaginertia="1e-4 1e-4 1e-4"/>
      <body name="{side}_flange" pos="0 0 0" gravcomp="1">
        <joint name="{side}_rx" type="hinge" axis="1 0 0" range="-2.5 2.5" damping="3"/>
        <joint name="{side}_ry" type="hinge" axis="0 1 0" range="-1.57 1.57" damping="3"/>
        <joint name="{side}_rz" type="hinge" axis="0 0 1" range="-3.14 3.14" damping="3"/>
        <inertial pos="0.03 0 0" mass="0.7" diaginertia="0.002 0.002 0.002"/>
        <site name="{side}_flange_center" pos="0 0 0" size="0.006" rgba="0.1 0.7 0.2 1"/>
        <camera name="{side}_wrist" pos="0.058 0 0.046" xyaxes="0 -1 0 0.50 0 0.866" fovy="76"/>
        <!-- White YAM forearm cue + black wrist housing (visual only) -->
        <geom name="{side}_forearm" type="box" size="0.09 0.026 0.024" pos="-0.10 {0.015 * sign:.3f} -0.01"
              contype="0" conaffinity="0" material="yam_white"/>
        <geom name="{side}_wrist_box" type="box" size="0.032 0.030 0.024" pos="0.020 0 0"
              contype="0" conaffinity="0" material="yam_dark"/>
        <body name="{side}_jaw_l" pos="{FINGER_PAD_X_OFFSET:.4f} 0 0" gravcomp="1">
          <joint name="{side}_jaw_l_slide" type="slide" axis="0 1 0" range="0.0 0.0425" damping="4"/>
          <inertial pos="0 0.006 0" mass="0.06" diaginertia="0.0001 0.0001 0.0001"/>
          <geom name="{side}_jaw_l_arm" type="box" size="0.032 0.005 0.014" pos="-0.026 0.010 0"
                contype="0" conaffinity="0" material="yam_dark"/>
          <geom name="{side}_jaw_l_pad" type="box" size="0.022 0.006 0.016" pos="0 0.006 0"
                friction="{pad_fric}" material="yam_pad"/>
        </body>
        <body name="{side}_jaw_r" pos="{FINGER_PAD_X_OFFSET:.4f} 0 0" gravcomp="1">
          <joint name="{side}_jaw_r_slide" type="slide" axis="0 -1 0" range="0.0 0.0425" damping="4"/>
          <inertial pos="0 -0.006 0" mass="0.06" diaginertia="0.0001 0.0001 0.0001"/>
          <geom name="{side}_jaw_r_arm" type="box" size="0.032 0.005 0.014" pos="-0.026 -0.010 0"
                contype="0" conaffinity="0" material="yam_dark"/>
          <geom name="{side}_jaw_r_pad" type="box" size="0.022 0.006 0.016" pos="0 -0.006 0"
                friction="{pad_fric}" material="yam_pad"/>
        </body>
      </body>
    </body>"""


def _build_dual_mjcf(binding: DualTaskBinding, jitter_xy: tuple[float, float]) -> str:
    jx, jy = jitter_xy
    obj_fric = f"{binding.object_friction:.4f} 0.005 0.0005"
    pad_fric = f"{binding.pad_friction:.4f} 0.010 0.0005"
    tbl_fric = f"{binding.table_friction:.4f} 0.005 0.0005"
    lh = binding.left_home_pose
    rh = binding.right_home_pose
    hp = binding.head_camera_pos_m
    head_pos = f"{hp[0]:.4f} {hp[1]:.4f} {hp[2]:.4f}"

    if binding.task_type == "bimanual_box_lift":
        # Wide blue box (22 cm wide along Y -> requires bilateral compression/lift)
        bx, by, bz = 0.25 + jx, jy, 0.045
        obj_xml = f"""
    <body name="target_obj" pos="{bx:.4f} {by:.4f} {bz:.4f}">
      <freejoint name="target_free"/>
      <geom name="target_geom" type="box" size="0.055 0.110 0.045"
            mass="0.28" friction="{obj_fric}" rgba="0.18 0.42 0.78 1"/>
    </body>"""
        obj_qpos = f"{bx:.4f} {by:.4f} {bz:.4f} 1 0 0 0"
    elif binding.task_type == "bimanual_handoff":
        # Red block starts on the left side (+Y) to pass to right arm (-Y)
        bx, by, bz = 0.24 + jx, 0.14 + jy * 0.5, 0.022
        obj_xml = f"""
    <body name="target_obj" pos="{bx:.4f} {by:.4f} {bz:.4f}">
      <freejoint name="target_free"/>
      <geom name="target_geom" type="box" size="0.022 0.022 0.022"
            mass="0.064" friction="{obj_fric}" rgba="0.82 0.16 0.16 1"/>
    </body>"""
        obj_qpos = f"{bx:.4f} {by:.4f} {bz:.4f} 1 0 0 0"
    elif binding.task_type == "bimanual_cloth_fold":
        # Articulated 4-panel flexible blue cloth strip along Y (total 28 cm x 18 cm x 4 mm)
        bx, by, bz = 0.25 + jx, jy * 0.5, 0.004
        obj_xml = f"""
    <body name="cloth_root" pos="{bx:.4f} {by - 0.105:.4f} {bz:.4f}">
      <freejoint name="cloth_free"/>
      <geom name="cloth_p0" type="box" size="0.090 0.035 0.004" mass="0.025" friction="{obj_fric}" rgba="0.22 0.45 0.78 1"/>
      <body name="cloth_b1" pos="0 0.070 0">
        <joint name="cloth_h1" type="hinge" axis="1 0 0" range="-3.05 3.05" stiffness="0.002" damping="0.015"/>
        <geom name="cloth_p1" type="box" size="0.090 0.035 0.004" mass="0.025" friction="{obj_fric}" rgba="0.26 0.50 0.82 1"/>
        <body name="cloth_b2" pos="0 0.070 0">
          <joint name="cloth_h2" type="hinge" axis="1 0 0" range="-3.05 3.05" stiffness="0.002" damping="0.015"/>
          <geom name="cloth_p2" type="box" size="0.090 0.035 0.004" mass="0.025" friction="{obj_fric}" rgba="0.22 0.45 0.78 1"/>
          <body name="cloth_b3" pos="0 0.070 0">
            <joint name="cloth_h3" type="hinge" axis="1 0 0" range="-3.05 3.05" stiffness="0.002" damping="0.015"/>
            <geom name="cloth_p3" type="box" size="0.090 0.035 0.004" mass="0.025" friction="{obj_fric}" rgba="0.26 0.50 0.82 1"/>
          </body>
        </body>
      </body>
    </body>"""
        obj_qpos = f"{bx:.4f} {by - 0.105:.4f} {bz:.4f} 1 0 0 0 0 0 0"
    else:
        # bimanual_two_block_sort: red block on left (+Y), green block on right (-Y)
        rx, ry = 0.24 + jx, 0.14 + jy * 0.4
        gx, gy = 0.24 - jx, -0.14 + jy * 0.4
        obj_xml = f"""
    <body name="target_obj" pos="{rx:.4f} {ry:.4f} 0.0200">
      <freejoint name="target_free"/>
      <geom name="target_geom" type="box" size="0.020 0.020 0.020"
            mass="0.064" friction="{obj_fric}" rgba="0.82 0.16 0.16 1"/>
    </body>
    <body name="second_obj" pos="{gx:.4f} {gy:.4f} 0.0200">
      <freejoint name="second_free"/>
      <geom name="second_geom" type="box" size="0.020 0.020 0.020"
            mass="0.064" friction="{obj_fric}" rgba="0.14 0.64 0.28 1"/>
    </body>
    <geom name="center_tray" type="box" size="0.07 0.07 0.001" pos="0.25 0 0.0005"
          contype="0" conaffinity="0" rgba="0.86 0.86 0.88 1"/>"""
        obj_qpos = f"{rx:.4f} {ry:.4f} 0.0200 1 0 0 0 {gx:.4f} {gy:.4f} 0.0200 1 0 0 0"

    left_arm_xml = _build_arm_xml("left", pad_fric)
    right_arm_xml = _build_arm_xml("right", pad_fric)

    return f"""<mujoco model="dexlab_roboapi_yam_dual_v1">
  <compiler angle="radian" autolimits="true"/>
  <option timestep="{binding.sim_dt:.17g}" gravity="0 0 -{binding.gravity_m_s2:.6f}"
          integrator="implicitfast" cone="{binding.cone}" impratio="5" iterations="80" tolerance="1e-10"/>
  <visual>
    <global offwidth="{binding.image_width}" offheight="{binding.image_height}"/>
    <headlight ambient="0.34 0.34 0.35" diffuse="0.16 0.16 0.16" specular="0.04 0.04 0.04"/>
  </visual>
  <asset>
    <material name="yam_white" rgba="0.90 0.91 0.92 1" specular="0.18" shininess="0.25"/>
    <material name="yam_dark" rgba="0.12 0.13 0.15 1" specular="0.20" shininess="0.25"/>
    <material name="yam_pad" rgba="0.18 0.19 0.21 1" specular="0.10" shininess="0.15"/>
    <material name="white_table" rgba="0.90 0.90 0.89 1" reflectance="0.01" specular="0.02"/>
  </asset>
  <default>
    <geom solref="0.004 1.0" solimp="0.95 0.99 0.001" condim="{int(binding.condim)}"/>
  </default>
  <worldbody>
    <light pos="0.20 0.0 1.25" dir="0.0 0.0 -1.0" diffuse="0.72 0.72 0.72" specular="0.06 0.06 0.06" castshadow="true"/>
    <light pos="-0.40 0.35 0.95" dir="0.35 -0.25 -0.90" diffuse="0.28 0.28 0.30" castshadow="false"/>
    <!-- Head ego camera looking forward (+X) and down (-Z) onto white YAM worktable -->
    <camera name="head" pos="{head_pos}" xyaxes="0 -1 0 0.70 0 0.714" fovy="{binding.head_camera_fovy_deg:.1f}"/>
    <geom name="room_bg" type="plane" size="2.5 2.5 0.05" pos="0 0 -0.06"
          contype="0" conaffinity="0" rgba="0.18 0.19 0.21 1"/>
    <!-- White YAM tabletop matching reference photo -->
    <geom name="table_vis" type="box" size="0.32 0.42 0.015" pos="0.26 0.0 -0.015"
          contype="0" conaffinity="0" material="white_table"/>
    <geom name="table_rail" type="box" size="0.025 0.44 0.025" pos="-0.08 0.0 0.02"
          contype="0" conaffinity="0" rgba="0.76 0.78 0.80 1"/>
    <geom name="table_hole_l" type="cylinder" size="0.018 0.001" pos="0.48 0.14 0.0005"
          contype="0" conaffinity="0" rgba="0.16 0.16 0.16 1"/>
    <geom name="table" type="plane" size="1.5 1.5 0.05" pos="0 0 0"
          friction="{tbl_fric}" rgba="0 0 0 0"/>
{obj_xml}
{left_arm_xml}
{right_arm_xml}
  </worldbody>
  <actuator>
    <position name="act_l_x" joint="left_x" kp="600" kv="45" forcerange="-80 80"/>
    <position name="act_l_y" joint="left_y" kp="600" kv="45" forcerange="-80 80"/>
    <position name="act_l_z" joint="left_z" kp="800" kv="55" forcerange="-100 100"/>
    <position name="act_l_rx" joint="left_rx" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_l_ry" joint="left_ry" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_l_rz" joint="left_rz" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_l_jl" joint="left_jaw_l_slide" kp="650" kv="15" forcerange="-25 25"/>
    <position name="act_l_jr" joint="left_jaw_r_slide" kp="650" kv="15" forcerange="-25 25"/>
    <position name="act_r_x" joint="right_x" kp="600" kv="45" forcerange="-80 80"/>
    <position name="act_r_y" joint="right_y" kp="600" kv="45" forcerange="-80 80"/>
    <position name="act_r_z" joint="right_z" kp="800" kv="55" forcerange="-100 100"/>
    <position name="act_r_rx" joint="right_rx" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_r_ry" joint="right_ry" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_r_rz" joint="right_rz" kp="120" kv="15" forcerange="-20 20"/>
    <position name="act_r_jl" joint="right_jaw_l_slide" kp="650" kv="15" forcerange="-25 25"/>
    <position name="act_r_jr" joint="right_jaw_r_slide" kp="650" kv="15" forcerange="-25 25"/>
  </actuator>
  <keyframe>
    <key name="home" qpos="{obj_qpos} {lh[0]:.4f} {lh[1]:.4f} {lh[2]:.4f} 0 0 0 0.0425 0.0425 {rh[0]:.4f} {rh[1]:.4f} {rh[2]:.4f} 0 0 0 0.0425 0.0425"/>
  </keyframe>
</mujoco>
"""


class MuJoCoYamDualEnv:
    """Headless MuJoCo dual-arm YAM backend with 3 synced 4:3 RGB cameras and contact readback."""

    def __init__(self, binding: DualTaskBinding, *, seed: int = 0):
        if "MUJOCO_GL" not in os.environ and not os.environ.get("DISPLAY"):
            os.environ["MUJOCO_GL"] = "egl"
        import mujoco

        self._mujoco = mujoco
        self.binding = binding
        self.seed = int(seed)
        rng = np.random.default_rng(self.seed)
        self.jitter_xy = (
            (0.0, 0.0)
            if self.seed == 0
            else (float(rng.uniform(-0.04, 0.04)), float(rng.uniform(-0.04, 0.04)))
        )
        self.xml = _build_dual_mjcf(binding, self.jitter_xy)
        self.model = mujoco.MjModel.from_xml_string(self.xml)
        self.data = mujoco.MjData(self.model)
        self.renderer = None
        self.renderer_backend = "none"
        try:
            self.renderer = mujoco.Renderer(
                self.model, height=binding.image_height, width=binding.image_width
            )
            self.renderer_backend = f"mujoco_{os.environ.get('MUJOCO_GL', 'default')}_3cam"
        except Exception:
            self.renderer = None
            self.renderer_backend = "fallback_synthetic_image"
        self._cache_ids()
        self.reset()

    def _cache_ids(self) -> None:
        mj = self._mujoco
        self._table_geom = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "table")
        self._left_site = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_SITE, "left_flange_center")
        self._right_site = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_SITE, "right_flange_center")
        self._left_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "left_flange")
        self._right_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "right_flange")
        self._left_pads = {
            mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "left_jaw_l_pad"),
            mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "left_jaw_r_pad"),
        }
        self._right_pads = {
            mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "right_jaw_l_pad"),
            mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "right_jaw_r_pad"),
        }
        self._qadr = {
            name: int(self.model.jnt_qposadr[mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_JOINT, name)])
            for name in ("left_jaw_l_slide", "left_jaw_r_slide", "right_jaw_l_slide", "right_jaw_r_slide")
        }
        if self.binding.task_type == "bimanual_cloth_fold":
            self._obj_geoms = {
                mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, f"cloth_p{i}") for i in range(4)
            }
            self._obj_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "cloth_root")
            self._cloth_tip_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "cloth_b3")
            self._second_body = -1
        else:
            self._obj_geoms = {mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "target_geom")}
            self._obj_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "target_obj")
            self._cloth_tip_body = -1
            self._second_body = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "second_obj")
            if self._second_body >= 0:
                self._obj_geoms.add(mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_GEOM, "second_geom"))

    def reset(self) -> dict[str, Any]:
        mj = self._mujoco
        mj.mj_resetDataKeyframe(self.model, self.data, 0)
        home_20d = list(self.binding.left_home_pose) + list(self.binding.right_home_pose)
        self._set_ctrl(home_20d)
        mj.mj_forward(self.model, self.data)
        self.control_steps = 0
        self.physics_steps = 0
        self.origin_time_s = float(self.data.time)
        return self.readback()

    def qualification_readback(self) -> dict[str, Any]:
        timestep = float(self.model.opt.timestep)
        gravity_z = float(-self.model.opt.gravity[2])
        checks = {
            "timestep_matches": math.isclose(timestep, self.binding.sim_dt, rel_tol=0.0, abs_tol=1e-12),
            "gravity_matches": math.isclose(gravity_z, self.binding.gravity_m_s2, rel_tol=0.0, abs_tol=1e-9),
            "three_cameras_present": self.model.ncam >= 3,
        }
        return {
            "qualified": all(checks.values()),
            "mujoco_version": str(self._mujoco.__version__),
            "renderer_backend": self.renderer_backend,
            "jitter_xy_m": list(self.jitter_xy),
            "checks": checks,
        }

    def _set_ctrl(self, target_20d: Sequence[float]) -> list[float]:
        executed: list[float] = []
        for idx, offset in ((0, 0), (8, DUAL_ARM_STRIDE)):
            x = max(-0.15, min(0.65, float(target_20d[offset + 0])))
            y = max(-0.55, min(0.55, float(target_20d[offset + 1])))
            z = max(0.01, min(0.65, float(target_20d[offset + 2])))
            R = _rot6d_to_rotmat(target_20d[offset + 3 : offset + 9])
            rx, ry, rz = _rotmat_to_intrinsic_xyz(R)
            rx = max(-2.5, min(2.5, rx))
            ry = max(-1.57, min(1.57, ry))
            rz = max(-3.14, min(3.14, rz))
            grip = max(0.0, min(1.0, float(target_20d[offset + 9])))
            half_open = 0.5 * GRIPPER_MAX_OPENING_M * grip
            self.data.ctrl[idx + 0] = x
            self.data.ctrl[idx + 1] = y
            self.data.ctrl[idx + 2] = z
            self.data.ctrl[idx + 3] = rx
            self.data.ctrl[idx + 4] = ry
            self.data.ctrl[idx + 5] = rz
            self.data.ctrl[idx + 6] = half_open
            self.data.ctrl[idx + 7] = half_open
            executed.extend([x, y, z, *_rotmat_to_rot6d(R), grip])
        return executed

    def state_20d(self) -> list[float]:
        out: list[float] = []
        for site_id, body_id, jl, jr in (
            (self._left_site, self._left_body, "left_jaw_l_slide", "left_jaw_r_slide"),
            (self._right_site, self._right_body, "right_jaw_l_slide", "right_jaw_r_slide"),
        ):
            pos = [float(v) for v in self.data.site_xpos[site_id]]
            R = self.data.xmat[body_id].reshape(3, 3)
            open_m = float(self.data.qpos[self._qadr[jl]] + self.data.qpos[self._qadr[jr]])
            grip = max(0.0, min(1.0, open_m / GRIPPER_MAX_OPENING_M))
            out.extend(pos + _rotmat_to_rot6d(R) + [grip])
        return out

    def _contact_summary(self) -> dict[str, float]:
        mj = self._mujoco
        left_arm_n = 0.0
        right_arm_n = 0.0
        table_n = 0.0
        max_pen = 0.0
        wrench = np.zeros(6, dtype=np.float64)
        for i in range(int(self.data.ncon)):
            con = self.data.contact[i]
            g1, g2 = int(con.geom1), int(con.geom2)
            pen = max(0.0, float(-con.dist))
            if pen > max_pen:
                max_pen = pen
            if g1 not in self._obj_geoms and g2 not in self._obj_geoms:
                continue
            other = g2 if g1 in self._obj_geoms else g1
            mj.mj_contactForce(self.model, self.data, i, wrench)
            nf = max(0.0, float(wrench[0]))
            if other in self._left_pads:
                left_arm_n += nf
            elif other in self._right_pads:
                right_arm_n += nf
            elif other == self._table_geom:
                table_n += nf
        return {
            "left_arm_normal_n": left_arm_n,
            "right_arm_normal_n": right_arm_n,
            "table_normal_n": table_n,
            "max_penetration_m": max_pen,
        }

    def readback(self) -> dict[str, Any]:
        obj_pos = [float(v) for v in self.data.xpos[self._obj_body]]
        aux_pos = (
            [float(v) for v in self.data.xpos[self._cloth_tip_body]]
            if self._cloth_tip_body >= 0
            else (
                [float(v) for v in self.data.xpos[self._second_body]]
                if self._second_body >= 0
                else [float("nan"), float("nan"), float("nan")]
            )
        )
        return {
            "time_s": float(self.data.time) - self.origin_time_s,
            "control_step": self.control_steps,
            "physics_steps": self.physics_steps,
            "state_20d": self.state_20d(),
            "obj_pos": obj_pos,
            "aux_pos": aux_pos,
            **self._contact_summary(),
        }

    def render_three_views(self, out_dir: Path, turn_index: int) -> tuple[list[Path], list[str]]:
        out_dir.mkdir(parents=True, exist_ok=True)
        ext = "jpg" if self.binding.image_format == "jpeg" else "png"
        paths: list[Path] = []
        shas: list[str] = []
        from PIL import Image

        for cam_name in ("head", "left_wrist", "right_wrist"):
            p = out_dir / f"turn-{turn_index:03d}-{cam_name}.{ext}"
            if self.renderer is not None:
                self.renderer.update_scene(self.data, camera=cam_name)
                rgb = self.renderer.render().copy()
                img = Image.fromarray(rgb)
            else:
                img = Image.fromarray(
                    np.full((self.binding.image_height, self.binding.image_width, 3), 80, dtype=np.uint8)
                )
            if self.binding.image_format == "jpeg":
                img.save(p, format="JPEG", quality=self.binding.jpeg_quality)
            else:
                img.save(p, format="PNG")
            paths.append(p)
            shas.append(_file_sha256(p))
        return paths, shas

    def step_control(self, target_20d: Sequence[float]) -> dict[str, Any]:
        executed = self._set_ctrl(target_20d)
        mj = self._mujoco
        max_pen_sub = 0.0
        for _ in range(self.binding.substeps_per_control):
            mj.mj_step(self.model, self.data)
            self.physics_steps += 1
            for i in range(int(self.data.ncon)):
                pen = max(0.0, float(-self.data.contact[i].dist))
                if pen > max_pen_sub:
                    max_pen_sub = pen
        self.control_steps += 1
        rb = self.readback()
        rb["executed_target"] = executed
        rb["max_penetration_m"] = max(rb["max_penetration_m"], max_pen_sub)
        return rb

    def close(self) -> None:
        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None


def score_dual_episode(
    trace: dict[str, np.ndarray],
    binding: DualTaskBinding,
    qualification: dict[str, Any],
    execution: dict[str, Any],
) -> dict[str, Any]:
    env_qualified = bool(qualification.get("qualified", False))
    exec_error_layer = execution.get("error_layer")
    execution_valid = (
        exec_error_layer is None
        and int(execution.get("total_physics_steps", 0)) > 0
        and int(execution.get("total_control_steps", 0)) > 0
    )

    times = np.asarray(trace["time_s"], dtype=np.float64)
    state = np.asarray(trace["actual_state_20d"], dtype=np.float64)
    obj_pos = np.asarray(trace["obj_pos"], dtype=np.float64)
    aux_pos = np.asarray(trace["aux_pos"], dtype=np.float64)
    left_n = np.asarray(trace["left_arm_normal_n"], dtype=np.float64)
    right_n = np.asarray(trace["right_arm_normal_n"], dtype=np.float64)
    table_n = np.asarray(trace["table_normal_n"], dtype=np.float64)
    max_pen = np.asarray(trace["max_penetration_m"], dtype=np.float64)
    n_steps = len(times)

    all_finite = bool(
        n_steps > 0
        and np.isfinite(times).all()
        and np.isfinite(state).all()
        and np.isfinite(obj_pos).all()
        and np.isfinite(left_n).all()
        and np.isfinite(right_n).all()
        and np.isfinite(table_n).all()
        and np.isfinite(max_pen).all()
    )
    peak_pen = float(np.max(max_pen)) if n_steps > 0 else float("inf")
    physics_checks = {
        "has_recorded_steps": n_steps > 0,
        "all_states_finite": all_finite,
        "penetration_within_limit": peak_pen <= binding.max_penetration_m,
    }
    physics_valid = all(physics_checks.values())

    left_contact_steps = int(np.sum(left_n >= 0.15)) if n_steps > 0 else 0
    right_contact_steps = int(np.sum(right_n >= 0.15)) if n_steps > 0 else 0
    bilateral_contact_steps = int(np.sum((left_n >= 0.15) & (right_n >= 0.15))) if n_steps > 0 else 0
    max_obj_z = float(np.max(obj_pos[:, 2])) if n_steps > 0 else 0.0
    obj_disp = float(np.linalg.norm(obj_pos[-1, :2] - obj_pos[0, :2])) if n_steps > 1 else 0.0

    extra_metrics: dict[str, Any] = {}
    if binding.task_type == "bimanual_box_lift":
        clearance = obj_pos[:, 2] - 0.045 if n_steps > 0 else np.array([])
        lifted_bilateral = (clearance >= 0.06) & (left_n >= 0.2) & (right_n >= 0.2) & (table_n <= 0.05)
        hold_s = float(np.sum(lifted_bilateral)) / binding.control_hz if n_steps > 0 else 0.0
        extra_metrics["max_box_clearance_m"] = float(np.max(clearance)) if n_steps > 0 else 0.0
        extra_metrics["bilateral_lifted_hold_s"] = hold_s
        task_checks = {
            "bilateral_contact_established": bilateral_contact_steps >= 10,
            "lifted_above_60mm": extra_metrics["max_box_clearance_m"] >= 0.06,
            "sustained_bilateral_hold": hold_s >= 0.8,
        }
    elif binding.task_type == "bimanual_handoff":
        left_held = (obj_pos[:, 2] >= 0.05) & (left_n >= 0.15) & (table_n <= 0.05)
        right_held = (obj_pos[:, 2] >= 0.05) & (right_n >= 0.15) & (table_n <= 0.05)
        l_idx = np.where(left_held)[0]
        r_idx = np.where(right_held)[0]
        handed_off = bool(len(l_idx) >= 5 and len(r_idx) >= 5 and int(r_idx[-1]) > int(l_idx[0]))
        extra_metrics["left_air_steps"] = int(len(l_idx))
        extra_metrics["right_air_steps"] = int(len(r_idx))
        task_checks = {
            "left_picked_from_table": len(l_idx) >= 5,
            "right_received_in_air": len(r_idx) >= 5,
            "sequential_left_to_right_transfer": handed_off,
        }
    elif binding.task_type == "bimanual_cloth_fold":
        init_span = float(np.linalg.norm(aux_pos[0, :2] - obj_pos[0, :2])) if n_steps > 0 else 0.21
        final_span = float(np.linalg.norm(aux_pos[-1, :2] - obj_pos[-1, :2])) if n_steps > 0 else init_span
        fold_ratio = 1.0 - (final_span / max(1e-6, init_span))
        extra_metrics["initial_cloth_span_m"] = init_span
        extra_metrics["final_cloth_span_m"] = final_span
        extra_metrics["fold_reduction_ratio"] = fold_ratio
        task_checks = {
            "cloth_manipulated": (left_contact_steps + right_contact_steps) >= 5,
            "cloth_folded_over_50pct": fold_ratio >= 0.50,
        }
    else:
        center = np.array([0.25, 0.0], dtype=np.float64)
        d1 = float(np.linalg.norm(obj_pos[-1, :2] - center)) if n_steps > 0 else float("inf")
        d2 = float(np.linalg.norm(aux_pos[-1, :2] - center)) if n_steps > 0 else float("inf")
        extra_metrics["red_dist_to_center_m"] = d1 if math.isfinite(d1) else None
        extra_metrics["green_dist_to_center_m"] = d2 if math.isfinite(d2) else None
        task_checks = {
            "red_moved_to_center": d1 <= 0.08,
            "green_moved_to_center": d2 <= 0.08,
        }

    task_success = bool(env_qualified and execution_valid and physics_valid and all(task_checks.values()))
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
        "scorer_version": "dexlab-roboapi-dual-scorer-v1",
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
            "peak_penetration_m": peak_pen if math.isfinite(peak_pen) else None,
            "left_contact_steps": left_contact_steps,
            "right_contact_steps": right_contact_steps,
            "bilateral_contact_steps": bilateral_contact_steps,
            "max_obj_z_m": max_obj_z,
            "obj_displacement_m": obj_disp,
            **extra_metrics,
        },
        "api_completed_is_not_task_success": True,
    }


def _infer_dual_with_retry(
    session: PokeSession,
    state: Sequence[float],
    image_paths: Sequence[Path],
    *,
    max_retries: int = 2,
) -> tuple[list[list[float]], float]:
    attempt = 0
    while True:
        t0 = time.monotonic()
        try:
            actions = session.infer(state, image_paths)
            return actions, time.monotonic() - t0
        except PokeProtocolError:
            raise
        except RoboApiError as exc:
            if exc.status in (429, 502, 503, 504) and attempt < max_retries:
                attempt += 1
                time.sleep(min(15.0, 2.0 * (2 ** (attempt - 1))))
                continue
            raise


def run_dual_closed_loop_episode(
    *,
    client: RoboApiClient,
    model_id: str,
    instruction: str,
    output_dir: str | Path,
    binding: DualTaskBinding | None = None,
    budget: DualEpisodeBudget | None = None,
    seed: int = 0,
    evaluation_tier: str = "local_unverified",
    preloaded_schema: dict[str, Any] | None = None,
    retry_transient: bool = True,
) -> dict[str, Any]:
    binding = binding or DualTaskBinding()
    budget = budget or DualEpisodeBudget()
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    obs_dir = out_dir / "observations"
    obs_dir.mkdir(parents=True, exist_ok=True)

    started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    wall_start = time.monotonic()

    env = MuJoCoYamDualEnv(binding, seed=seed)
    qualification = env.qualification_readback()

    attempts: list[dict[str, Any]] = []
    time_s_list: list[float] = []
    req_targets: list[list[float]] = []
    exec_targets: list[list[float]] = []
    actual_state: list[list[float]] = []
    obj_pos_list: list[list[float]] = []
    aux_pos_list: list[list[float]] = []
    left_n_list: list[float] = []
    right_n_list: list[float] = []
    table_n_list: list[float] = []
    max_pen_list: list[float] = []

    schema_payload = preloaded_schema
    session_id: str | None = None
    error_layer: str | None = None
    error_detail: str | None = None
    termination_reason = "budget_exhausted"
    session_close_reason = "stopped"
    session = PokeSession(client, model_id, robot=binding.robot, state_dim=DUAL_STATE_LENGTH)
    session_started = False
    api_calls_made = 0

    try:
        if schema_payload is None:
            try:
                schema_payload = client.model_schema(model_id)
            except PokeProtocolError as exc:
                error_layer, error_detail, termination_reason = "schema_error", str(exc), "schema_error"
            except RoboApiError as exc:
                error_layer, error_detail, termination_reason = "api_error", str(exc), "api_error"

        if error_layer is None:
            try:
                session_id = session.start(instruction)
                session_started = True
            except (RoboApiError, PokeProtocolError, ValueError) as exc:
                error_layer, error_detail, termination_reason = "session_error", str(exc), "session_error"

        turn_index = 0
        while (
            error_layer is None
            and turn_index < budget.max_turns
            and env.control_steps < budget.max_control_steps
        ):
            if (time.monotonic() - wall_start) >= budget.wall_timeout_s:
                error_layer = "timeout"
                error_detail = f"wall timeout {budget.wall_timeout_s}s reached"
                termination_reason = "timeout"
                break

            turn_index += 1
            obs_state = validate_dual_state(env.state_20d())
            obs_time_s = float(env.data.time) - env.origin_time_s
            img_paths, img_shas = env.render_three_views(obs_dir, turn_index)

            attempt: dict[str, Any] = {
                "turn": turn_index,
                "obs_time_s": obs_time_s,
                "obs_state": obs_state,
                "obs_images": [str(p.relative_to(out_dir)) for p in img_paths],
                "obs_image_sha256s": img_shas,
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
                    raw_actions, infer_s = _infer_dual_with_retry(session, obs_state, img_paths)
                else:
                    t0 = time.monotonic()
                    raw_actions = session.infer(obs_state, img_paths)
                    infer_s = time.monotonic() - t0
                api_calls_made += 1
                actions = validate_dual_output(raw_actions)
                attempt["request_id"] = session.last_request_id
                attempt["infer_latency_s"] = round(infer_s, 4)
                attempt["warnings"] = list(session.last_warnings)
                attempt["returned_action_rows"] = len(actions)
                attempt["raw_actions"] = actions
            except PokeProtocolError as exc:
                error_layer, error_detail, termination_reason = "invalid_action", str(exc), "invalid_action"
                attempt["error_layer"], attempt["error_detail"] = error_layer, error_detail
                attempts.append(attempt)
                break
            except RoboApiError as exc:
                error_layer, error_detail, termination_reason = "api_error", str(exc), "api_error"
                attempt["error_layer"], attempt["error_detail"] = error_layer, error_detail
                attempts.append(attempt)
                break

            remaining = budget.max_control_steps - env.control_steps
            start_idx = min(max(0, int(budget.action_start_index)), max(0, len(actions) - 1))
            sliced = actions[start_idx:]
            cap = (
                min(remaining, budget.execute_steps_per_turn)
                if budget.execute_steps_per_turn is not None
                else remaining
            )
            chunk = sliced[:cap]
            limits_ok, limit_reason = validate_dual_action_chunk_limits(
                chunk, obs_state, binding.workspace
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
            interrupted = len(chunk) < len(actions)
            for target in chunk:
                if (time.monotonic() - wall_start) >= budget.wall_timeout_s:
                    error_layer, error_detail, termination_reason = "timeout", "wall timeout", "timeout"
                    interrupted = True
                    break
                rb = env.step_control(target)
                executed_in_turn += 1
                time_s_list.append(rb["time_s"])
                req_targets.append([float(v) for v in target])
                exec_targets.append(rb["executed_target"])
                actual_state.append(rb["state_20d"])
                obj_pos_list.append(rb["obj_pos"])
                aux_pos_list.append(rb["aux_pos"])
                left_n_list.append(rb["left_arm_normal_n"])
                right_n_list.append(rb["right_arm_normal_n"])
                table_n_list.append(rb["table_normal_n"])
                max_pen_list.append(rb["max_penetration_m"])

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

        if error_layer is None and turn_index >= budget.max_turns and env.control_steps < budget.max_control_steps:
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
        "requested_targets": np.asarray(req_targets, dtype=np.float64).reshape(-1, DUAL_STATE_LENGTH),
        "executed_targets": np.asarray(exec_targets, dtype=np.float64).reshape(-1, DUAL_STATE_LENGTH),
        "actual_state_20d": np.asarray(actual_state, dtype=np.float64).reshape(-1, DUAL_STATE_LENGTH),
        "obj_pos": np.asarray(obj_pos_list, dtype=np.float64).reshape(-1, 3),
        "aux_pos": np.asarray(aux_pos_list, dtype=np.float64).reshape(-1, 3),
        "left_arm_normal_n": np.asarray(left_n_list, dtype=np.float64),
        "right_arm_normal_n": np.asarray(right_n_list, dtype=np.float64),
        "table_normal_n": np.asarray(table_n_list, dtype=np.float64),
        "max_penetration_m": np.asarray(max_pen_list, dtype=np.float64),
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
    }

    attempts_path = out_dir / "attempts.json"
    _assert_no_secret_and_write(
        attempts_path, json.dumps(attempts, ensure_ascii=False, indent=2), client.api_key
    )
    attempts_sha = _file_sha256(attempts_path)

    score = score_dual_episode(trace_arrays, binding, qualification, execution_summary)
    score_path = out_dir / "score.json"
    _assert_no_secret_and_write(
        score_path, json.dumps(score, ensure_ascii=False, indent=2), client.api_key
    )
    score_sha = _file_sha256(score_path)

    manifest = {
        "manifest_version": "dexlab-roboapi-dual-manifest-v1",
        "evaluation_tier": evaluation_tier,
        "official_leaderboard_eligible": False,
        "task_id": binding.task_id,
        "task_type": binding.task_type,
        "robot": binding.robot,
        "binding_version": binding.binding_version,
        "embodiment_id": binding.embodiment_id,
        "backend": {
            "engine": "mujoco",
            "version": qualification["mujoco_version"],
            "renderer_backend": qualification["renderer_backend"],
            "sim_dt_s": binding.sim_dt,
            "control_hz": binding.control_hz,
            "substeps_per_control": binding.substeps_per_control,
            "condim": binding.condim,
            "cone": binding.cone,
            "object_friction": binding.object_friction,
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
        "credential_safety": {"api_key_persisted": False, "api_key_source": "runtime_only"},
    }
    _assert_no_secret_and_write(
        out_dir / "manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2), client.api_key
    )
    return manifest
