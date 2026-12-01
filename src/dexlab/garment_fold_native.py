"""Exchange the garment controller's force and state arrays with native SDKs."""

import os
from pathlib import Path
import subprocess

import numpy as np


class NativeGarmentProcess:
    def __init__(self, case, dt, *, workdir, backend):
        self.backend = backend
        binary = Path(os.environ[f"DEXLAB_{backend.upper()}_GARMENT_WORKER"]).resolve(strict=True)
        workdir.mkdir()
        with (workdir / f"{backend}-native.log").open("wb") as errors:
            self.worker = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors)
        points, faces, masses = case.mesh()
        self.size = len(points)
        settings = [dt, *case.gravity, *case.table_center, *case.table_half_size, case.radius]
        try:
            self.worker.stdin.write(np.array([len(points), len(faces)], dtype="<u4").tobytes())
            self.worker.stdin.write(np.asarray(settings, dtype="<f8").tobytes())
            for array, dtype in ((points, "<f8"), (masses, "<f8"), (faces, "<i4")):
                self.worker.stdin.write(array.astype(dtype, copy=False).tobytes())
            self.worker.stdin.flush()
            header = self.worker.stdout.read(8)
            if len(header) != 8:
                raise RuntimeError(f"{backend} failed before reading back native version")
            version, scalar_size = np.frombuffer(header, dtype="<u4")
            expected_version = {"bullet": 325, "raisim": 2190}[backend]
            if (version, scalar_size) != (expected_version, 8):
                raise ValueError(f"Unexpected native {backend} SDK or precision")
            self.state = self.read_state()
            if not np.array_equal(self.state[:, :3], points) or np.any(self.state[:, 3:]):
                raise RuntimeError(f"{backend} readback differs from the declared initial state")
        except Exception:
            self.close()
            raise
        self.metadata = {
            "engine": backend, "device": "cpu", "precision": "float64",
            "friction": .5, "margin_m": case.radius,
            "table_center_m": case.table_center, "table_half_size_m": case.table_half_size,
            "worker": binary.name,
        }
        if backend == "bullet":
            self.metadata.update({
                "version": "3.25", "cloth": "triangle cloth with stretch and distance-two bending links",
                "stretch_stiffness": .8, "bending_stiffness": .05, "velocity_damping": .005,
                "position_iterations": 20, "contact": "SDF rigid-soft and cluster soft self-contact",
                "actuation": "native btSoftBody.addForce per vertex",
            })
        else:
            self.metadata.update({
                "version": "2.19.0", "cloth": "XPBD corotated triangular membrane and shell bending",
                "young_pa": 20000., "poisson": 0., "thickness_m": .0005, "bending_modulus_nm": .0001,
                "stiffness_damping_s": .001, "iterations": 10, "self_contact": True,
                "actuation": "native DeformableObject.setExternalForce per particle",
                "native_total_mass_kg": float(masses.sum()),
            })

    def read_state(self):
        width = 6 * self.size * 8
        raw = self.worker.stdout.read(width)
        if len(raw) != width:
            raise RuntimeError(f"{self.backend} rejected the native integration interval")
        return np.frombuffer(raw, dtype="<f8").reshape(self.size, 6)

    def observe(self):
        return self.state[:, :3].copy(), self.state[:, 3:].copy()

    def step(self, forces):
        try:
            self.worker.stdin.write(forces.astype("<f8", copy=False).tobytes())
            self.worker.stdin.flush()
        except BrokenPipeError as error:
            raise RuntimeError(f"{self.backend} stopped accepting native force inputs") from error
        self.state = self.read_state()

    def close(self):
        try:
            self.worker.stdin.close()
        except BrokenPipeError:
            pass
        self.worker.stdout.close()
        try:
            self.worker.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.worker.kill()
            self.worker.wait()
