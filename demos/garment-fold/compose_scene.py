"""Compose the immutable Isaac Sim table and the common initial garment in OpenUSD."""

import argparse
from hashlib import sha256
import os
from pathlib import Path

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, Vt

from dexlab.garment_fold import GarmentFold


TABLE = Path(__file__).resolve().parent / "assets/oak-table.usdc"
TABLE_SHA256 = "ac2007bbef473a6d69e653afc17581ca3ee2e90c820d6bb66b168d6508e70c66"
TABLE_COLLIDER = "Links/table/Collisions/table_top/Geom/mesh"


def author(output):
    if sha256(TABLE.read_bytes()).hexdigest() != TABLE_SHA256:
        raise ValueError("Isaac Sim asset bytes changed")
    case = GarmentFold("fold")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    if output.suffix != ".usda":
        raise ValueError("Save the reusable scene as ASCII OpenUSD (.usda)")
    stage = Usd.Stage.CreateNew(str(output.resolve()))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    world = UsdGeom.Xform.Define(stage, "/World")
    stage.SetDefaultPrim(world.GetPrim())
    table = UsdGeom.Xform.Define(stage, "/World/Table")
    reference = os.path.relpath(TABLE, output.resolve().parent)
    table.GetPrim().GetReferences().AddReference(reference, Sdf.Path("/Asset"))
    collider_path = f"/World/Table/{TABLE_COLLIDER}"
    collider = UsdGeom.Mesh.Get(stage, collider_path)
    if not collider.GetPrim().HasAPI(UsdPhysics.CollisionAPI):
        raise ValueError("Missing original tabletop collider")
    matrix = collider.ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    coordinates = tuple(zip(*(matrix.Transform(point) for point in collider.GetPointsAttr().Get())))
    for axis, values in enumerate(coordinates):
        center, half_size = case.table_center[axis], case.table_half_size[axis]
        if abs(min(values) - (center - half_size)) > 1e-5 or abs(max(values) - (center + half_size)) > 1e-5:
            raise ValueError("Common collider bounds do not match the original asset")
    stage.OverridePrim("/World/Table/Links/table/Collisions").SetActive(False)
    support = UsdGeom.Cube.Define(stage, "/World/TabletopCollider")
    support.CreateSizeAttr(2.0)
    support.AddTranslateOp().Set(Gf.Vec3d(*case.table_center))
    support.AddScaleOp().Set(Gf.Vec3f(*case.table_half_size))
    support.CreateVisibilityAttr(UsdGeom.Tokens.invisible)
    UsdPhysics.CollisionAPI.Apply(support.GetPrim())
    positions, triangles, _ = case.mesh()
    garment = UsdGeom.Mesh.Define(stage, "/World/TShirt")
    garment.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    garment.CreateDoubleSidedAttr(True)
    garment.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(positions.astype("float32")))
    garment.CreateFaceVertexCountsAttr([3] * len(triangles))
    garment.CreateFaceVertexIndicesAttr(triangles.ravel().tolist())
    garment.CreateDisplayColorAttr([(0.08, 0.37, 0.48)])
    overhead = UsdGeom.Camera.Define(stage, "/World/Overhead")
    overhead.AddTranslateOp().Set(Gf.Vec3d(0., 0., 2.0))
    overhead.CreateProjectionAttr(UsdGeom.Tokens.orthographic)
    overhead.CreateHorizontalApertureAttr(11.)
    overhead.CreateVerticalApertureAttr(9.)
    light = UsdLux.DomeLight.Define(stage, "/World/Light")
    light.CreateIntensityAttr(500.)
    if not stage.GetRootLayer().Save():
        raise RuntimeError("Unable to export the composed garment scene")
    output.write_text(output.read_text().rstrip() + "\n")
    reopened = Usd.Stage.Open(str(output))
    if not reopened.GetPrimAtPath("/World/Table/Links/table/Visuals/table_top/Geom/mesh").IsValid():
        raise RuntimeError("Exported scene did not resolve the original Isaac Sim table")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    author(parser.parse_args().output)
