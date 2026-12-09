"""Run the shared garment experiment with libuipc's native FEM vertex loads."""

from importlib.metadata import PackageNotFoundError, version

import numpy as np


class LibuipcGarment:
    def __init__(self, case, dt, *, workdir):
        import trimesh
        import uipc
        from uipc import Engine, Logger, Scene, World, builtin, view
        from uipc.constitution import (
            AffineBodyConstitution, DiscreteShellBending, ElasticModuli2D,
            FiniteElementExternalForce, StrainLimitingBaraffWitkinShell,
        )
        from uipc.core import FiniteElementStateAccessorFeature
        from uipc.geometry import label_surface, trimesh as uipc_mesh

        package = getattr(uipc, "__version__", None)
        if not package:
            try:
                package = version("pyuipc")
            except PackageNotFoundError:
                package = ""
        if package != "0.0.30" and not str(package).startswith("1.0."):
            raise ValueError(
                "The fold uses pyuipc 0.0.30 or libuipc 1.0.x with the upstream zero-force buffer fix"
            )
        Logger.set_level(Logger.Level.Warn)
        workdir.mkdir()
        self.engine = Engine("cuda", str(workdir))
        self.world = World(self.engine)
        config = Scene.default_config()
        config["dt"] = dt
        config["gravity"] = [[value] for value in case.gravity]
        config["contact"]["constitution"] = "ipc"
        config["contact"]["d_hat"] = .0015
        self.scene = Scene(config)
        self.scene.contact_tabular().default_model(.5, 1e7)
        contact = self.scene.contact_tabular().default_element()
        points, faces, masses = case.mesh()
        cloth = uipc_mesh(points, faces.astype(np.int32))
        label_surface(cloth)
        modulus = 20000.
        shear = 500.
        thickness = .0005
        StrainLimitingBaraffWitkinShell().apply_to(
            cloth, ElasticModuli2D.youngs_poisson(modulus, 0.),
            ElasticModuli2D.youngs_poisson(shear, 0.), case.areal_density / thickness, thickness / 2, 100.,
        )
        DiscreteShellBending().apply_to(cloth, modulus, 0.)
        contact.apply_to(cloth)
        FiniteElementExternalForce().apply_to(cloth, np.zeros(3))
        garment = self.scene.objects().create("garment")
        garment.geometries().create(cloth)

        box = trimesh.creation.box(extents=2 * np.asarray(case.table_half_size))
        tabletop = uipc_mesh(box.vertices + case.table_center, box.faces.astype(np.int32))
        label_surface(tabletop)
        AffineBodyConstitution().apply_to(tabletop, 1e8, 600.)
        view(tabletop.instances().find(builtin.is_fixed))[:] = 1
        contact.apply_to(tabletop)
        self.scene.objects().create("table").geometries().create(tabletop)
        self.forces = np.zeros_like(points)

        def update_load(info):
            geom = info.geo_slots()[0].geometry()
            force = view(geom.vertices().find("external_force")).reshape(-1, 3)
            active = view(geom.vertices().find("external_force/is_constrained")).reshape(-1)
            force[:] = self.forces
            active[:] = np.any(self.forces != 0., axis=1)

        self.scene.animator().insert(garment, update_load)
        self.world.init(self.scene)
        if not self.world.is_valid():
            raise RuntimeError("libuipc did not initialize the garment scene")
        self.reader = self.world.features().find(FiniteElementStateAccessorFeature)
        self.state = self.reader.create_geometry()
        for field in (builtin.position, builtin.velocity):
            self.state.vertices().create(field, np.zeros(3))
        self.position = view(self.state.vertices().find(builtin.position)).reshape(-1, 3)
        self.velocity = view(self.state.vertices().find(builtin.velocity)).reshape(-1, 3)
        p, v = self.observe()
        if p.shape != points.shape or not np.allclose(p, points, atol=1e-9, rtol=0) or np.any(v):
            raise RuntimeError("libuipc FEM readback differs from the declared initial state")
        self.metadata = {
            "engine": "libuipc", "version": package, "solver": "IPC", "device": "cuda",
            "precision": "float64", "cloth": "Baraff-Witkin membrane and discrete shell bending",
            "density_kg_m3": case.areal_density / thickness, "thickness_m": thickness,
            "nominal_garment_mass_kg": float(masses.sum()), "young_pa": modulus, "shear_young_pa": shear,
            "friction": .5, "contact_stiffness_pa": 1e7, "contact_activation_distance_m": .0015,
            "table_center_m": case.table_center, "table_half_size_m": case.table_half_size,
            "actuation": "native FEM external vertex force and separate per-interval activation mask",
        }

    def observe(self):
        self.reader.copy_to(self.state)
        return self.position.copy(), self.velocity.copy()

    def step(self, forces):
        self.forces[:] = forces
        frame = self.world.frame()
        self.world.advance()
        self.world.retrieve()
        if not self.world.is_valid() or self.world.frame() != frame + 1:
            raise RuntimeError("libuipc rejected the native integration interval")
