"""Run original mjbench effort traces through native Drake SAP or Newton XPBD."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np


class Drake:
    def __init__(self, model_path, spec, ref):
        from pydrake.all import (
            AddMultibodyPlantSceneGraph,
            ContactModel,
            DiagramBuilder,
            Parser,
            Quaternion,
            RigidTransform,
            RotationMatrix,
            Simulator,
        )

        builder = DiagramBuilder()
        self.plant, _graph = AddMultibodyPlantSceneGraph(builder, spec["dt"])
        self.plant.set_contact_model(ContactModel.kPoint)
        Parser(self.plant).AddModels(str(model_path))
        self.plant.Finalize()
        self.diagram = builder.Build()
        self.sim = Simulator(self.diagram)
        self.context = self.plant.GetMyMutableContextFromRoot(
            self.sim.get_mutable_context()
        )
        self.bodies = [self.plant.GetBodyByName(n) for n in spec["bodies"]]
        self.channels = []
        for name in ref["joints"]:
            act = self.plant.GetJointActuatorByName(name)
            if act.joint().name() != name:
                raise ValueError(f"Unmatched transmission {name}")
            self.channels.append(act.input_start())
        for i, (name, bodyname, jtype, start) in enumerate(
            zip(spec["jname"], spec["jbody"], spec["jtype"], spec["qadr"])
        ):
            q = np.asarray(spec["qpos"])
            if jtype == 0:
                pose = RigidTransform(
                    RotationMatrix(Quaternion(q[start + 3 : start + 7])),
                    q[start : start + 3],
                )
                self.plant.SetFreeBodyPose(
                    self.context, self.plant.GetBodyByName(bodyname), pose
                )
            elif jtype == 3:
                joint = self.plant.GetJointByName(name)
                joint.set_angle(self.context, q[start])
            else:
                raise ValueError(f"Unexpected joint {i}")
        self.sim.Initialize()
        self.u = np.zeros(self.plant.num_actuated_dofs())
        self.step_count = 0
        self.dt = spec["dt"]
        self.nv = self.plant.num_velocities()
        self.masses = [b.default_mass() for b in self.bodies]
        self.backend = "MultibodyPlant discrete SAP, point contacts"

    def set_control(self, command):
        self.u[self.channels] = command
        self.plant.get_actuation_input_port().FixValue(self.context, self.u)

    def step(self):
        self.step_count += 1
        self.sim.AdvanceTo(self.step_count * self.dt)

    def xyz(self):
        return np.array(
            [b.EvalPoseInWorld(self.context).translation() for b in self.bodies]
        )

    def count(self):
        return (
            self.plant.get_contact_results_output_port()
            .Eval(self.context)
            .num_point_pair_contacts()
        )


class Newton:
    def __init__(self, model_path, spec, ref):
        import newton
        import warp as wp

        wp.config.kernel_cache_dir = os.environ["WARP_CACHE_PATH"]
        self.device = os.environ.get("PORT_DEVICE", "cpu")
        wp.set_device(self.device)
        b = newton.ModelBuilder()
        b.add_mjcf(str(model_path))
        bodies = {n.rsplit("/", 1)[-1]: i for i, n in enumerate(b.body_label)}
        self.body_ids = [bodies[n] for n in spec["bodies"]]
        self.masses = [float(b.body_mass[i]) for i in self.body_ids]
        joints = {n: i for i, n in enumerate(spec["jname"]) if n}
        self.channels = []
        for name, axis in zip(ref["joints"], ref["axes"]):
            body = bodies[spec["jbody"][joints[name]]]
            joint = b.joint_child.index(body)
            start = b.joint_qd_start[joint]
            axes = np.asarray(b.joint_axis[start : start + sum(b.joint_dof_dim[joint])])
            matches = np.flatnonzero(np.max(np.abs(axes - axis), axis=1) < 1e-5)
            if len(matches) != 1:
                raise ValueError(f"Ambiguous axis for {name}: {matches}")
            self.channels.append(start + int(matches[0]))
        q = np.asarray(spec["qpos"])
        for name, bodyname, jtype, start in zip(
            spec["jname"], spec["jbody"], spec["jtype"], spec["qadr"]
        ):
            j = b.joint_child.index(bodies[bodyname])
            dest = b.joint_q_start[j]
            if jtype == 0:
                b.joint_q[dest : dest + 7] = [
                    *q[start : start + 3],
                    *q[start + 4 : start + 7],
                    q[start + 3],
                ]
            elif jtype == 3:
                offset = self.channels[ref["joints"].index(name)] - b.joint_qd_start[j]
                b.joint_q[dest + offset] = q[start]
        self.model = b.finalize(device=self.device)
        self.state, self.output = self.model.state(), self.model.state()
        newton.eval_fk(self.model, self.model.joint_q, self.model.joint_qd, self.state)
        self.solve = newton.solvers.SolverXPBD(self.model, iterations=10)
        self.collision = newton.CollisionPipeline(self.model)
        self.contacts = self.collision.contacts()
        self.control = self.model.control()
        self.u = np.zeros(self.model.joint_dof_count, dtype=np.float32)
        self.wp = wp
        self.dt = spec["dt"]
        self.nv = self.model.joint_dof_count
        self.backend = "Warp SolverXPBD, 10 position sweeps"

    def set_control(self, command):
        self.u[self.channels] = command
        self.control.joint_f.assign(self.u)
        self.wp.synchronize_device(self.device)

    def step(self):
        self.state.clear_forces()
        self.collision.collide(self.state, self.contacts)
        self.solve.step(self.state, self.output, self.control, self.contacts, self.dt)
        self.state, self.output = self.output, self.state
        self.wp.synchronize_device(self.device)

    def xyz(self):
        return self.state.body_q.numpy()[self.body_ids, :3]

    def count(self):
        return int(self.contacts.rigid_contact_count.numpy()[0])


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, allow_nan=False, indent=2))
    tmp.replace(path)


def run(engine, root, scene, dest, repeats):
    spec = json.loads((root / f"{scene}.model.json").read_text())
    ref = json.loads((root / f"{scene}.ref.json").read_text())
    raw = (root / f"{scene}.bin").read_bytes()
    if hashlib.sha256(raw).hexdigest() != ref["control_sha256"]:
        raise ValueError("Mismatched controls")
    controls = (
        np.frombuffer(raw, dtype="<f8").reshape(-1, len(ref["joints"])) * ref["gears"]
    )
    torso = next(i for i, name in enumerate(spec["bodies"]) if name.endswith("torso"))
    assert spec["max_abs_initial_velocity"] == 0
    frames = {f["step"]: f for f in ref["frames"]}
    out = {
        "engine": engine,
        "scene": scene,
        "status": "blocked",
        "samples_us": [],
        "source_sha256": spec["source_sha256"],
        "normalized_sha256": spec["normalized_sha256"],
        "control_sha256": ref["control_sha256"],
        "steps": len(controls),
        "dt": spec["dt"],
        "trace": [],
        "reference_tendon_active_steps": ref["tendon_active_steps"],
        "compiled_model_checks": spec["compiled_model_checks"],
    }
    write(dest, out)
    for repeat in range(repeats + 1):
        try:
            port = {"drake": Drake, "newton": Newton}[engine](
                root / f"{scene}.xml", spec, ref
            )
            out.update(
                native_nv=port.nv,
                mapped_control_channels=port.channels,
                native_backend=port.backend,
            )
            xyz = port.xyz()
            errors = np.linalg.norm(xyz - np.asarray(spec["xyz"]), axis=1)
            mass_error = np.abs(np.asarray(port.masses) - spec["masses"])
            out.update(
                max_origin_error_m=float(max(errors)),
                max_mass_error_kg=float(max(mass_error)),
                max_error_body=spec["bodies"][int(np.argmax(errors))],
            )
            if port.nv != spec["nv"] or max(errors) > 0.0002 or max(mass_error) > 0.005:
                raise ValueError("Initial dimensions, body mass or pose mismatch")
            write(dest, out)
            total_ns = 0
            contacts = 0
            first_gap = None
            first_floor = None
            for step, act in enumerate(controls, 1):
                port.set_control(act)
                if repeat:
                    started = time.perf_counter_ns()
                port.step()
                if repeat:
                    total_ns += time.perf_counter_ns() - started
                else:
                    contacts += port.count()
                    if step not in frames:
                        continue
                    xyz = port.xyz()
                    if not np.all(np.isfinite(xyz)):
                        out.update(status="diverged", first_nonfinite_checkpoint=step)
                        write(dest, out)
                        return
                    torso_xyz = xyz[torso]
                    ref_xyz = frames[step]["torso_xyz_m"]
                    gap = float(np.linalg.norm(torso_xyz - ref_xyz))
                    out["trace"].append(
                        {
                            "step": step,
                            "torso_xyz_m": torso_xyz.tolist(),
                            "reference_torso_xyz_m": ref_xyz,
                            "gap_m": gap,
                        }
                    )
                    if first_gap is None and gap > 0.05:
                        first_gap = step
                    if first_floor is None and torso_xyz[2] < 0.4:
                        first_floor = step
                    write(dest, out)
            if repeat:
                out["samples_us"].append(total_ns / len(controls) / 1000)
            else:
                out.update(
                    mean_contacts=contacts / len(controls),
                    first_sample_gap_over_5cm=first_gap,
                    first_sample_torso_below_40cm=first_floor,
                )
            write(dest, out)
        except Exception as exc:  # noqa: BLE001 -- Preserve native runtime failures as evidence.
            out.update(error=type(exc).__name__ + ": " + str(exc))
            write(dest, out)
            return
    out["status"] = "approximate"
    write(dest, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", choices=["drake", "newton"])
    p.add_argument("root", type=Path)
    p.add_argument("scene")
    p.add_argument("dest", type=Path)
    p.add_argument("--repeats", default=3, type=int)
    a = p.parse_args()
    run(a.engine, a.root, a.scene, a.dest, a.repeats)
