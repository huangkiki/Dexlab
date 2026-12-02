"""Translate the pinned ALOHA mesh encodings to Drake-readable OBJ geometry."""

import argparse
import shutil
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull


def geometry(mesh, assets):
    if "vertex" in mesh.attrib:
        vertices = np.fromstring(mesh.attrib.pop("vertex"), sep=" ").reshape(-1, 3)
        # MJCF uses the convex hull of the inline vertex cloud for contact.
        hull = ConvexHull(vertices)
        faces = hull.simplices.copy()
        for index, (a, b, c) in enumerate(faces):
            normal = np.cross(vertices[b] - vertices[a], vertices[c] - vertices[a])
            if np.dot(normal, hull.equations[index, :3]) < 0:
                faces[index] = [a, c, b]
    else:
        raw = (assets / mesh.attrib["file"]).read_bytes()
        count = struct.unpack_from("<I", raw, 80)[0]
        if len(raw) != 84 + 50 * count:
            raise ValueError("Expected binary STL length from the triangle count")
        dtype = np.dtype(
            [("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("flags", "<u2")]
        )
        triangles = np.frombuffer(raw, dtype, offset=84)["vertices"].reshape(-1, 3)
        vertices, indices = np.unique(triangles, axis=0, return_inverse=True)
        faces = indices.reshape(-1, 3)
    return vertices, faces


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path)
    parser.add_argument("out", type=Path)
    opts = parser.parse_args()
    root = ET.parse(opts.xml)
    compiler = root.find("compiler")
    assets = (opts.xml.parent / compiler.attrib["meshdir"]).resolve()
    compiler.set("meshdir", "obj")
    directory = opts.out / "obj"
    directory.mkdir(parents=True, exist_ok=True)
    for mesh in root.findall("asset/mesh"):
        source = mesh.get("file", "")
        dest = directory / (mesh.attrib["name"] + ".obj")
        if source.lower().endswith(".obj"):
            shutil.copyfile(assets / source, dest)
        else:
            vertices, faces = geometry(mesh, assets)
            with dest.open("w") as stream:
                np.savetxt(stream, vertices, fmt="v %.17g %.17g %.17g")
                np.savetxt(stream, faces + 1, fmt="f %d %d %d")
        mesh.set("file", dest.name)
    root.write(opts.out / "pot.xml", encoding="utf-8")


if __name__ == "__main__":
    main()
