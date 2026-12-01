"""Render saved garment vertices on the original USD table with OVRTX."""

import argparse
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from render_studio_replay import add_studio, camera_matrix, digest, sample_indices

SCENE = Path(__file__).with_name("scene.usda")
TABLE = SCENE.parent / "assets/oak-table.usdc"
FPS = 20
WIDTH, HEIGHT = 960, 600
SAMPLES, PASSES = 64, 2
POSTER_FRAME = 34
CAMERA = "/World/StudioCamera"
GARMENT = "/World/TShirt"
TABLETOP = "/World/Table/Links/table/Visuals/table_top/Geom/mesh"
PRODUCT = "/Render/Camera"


def fabric_texture(path, uv, faces):
    """Author a cotton weave and a low-contrast hem in fixed material coordinates."""
    size = 768
    y, x = np.mgrid[:size, :size]
    warp = np.cos(x * 2 * np.pi / 4)
    weft = np.cos(y * 2 * np.pi / 4)
    weave = (warp + weft) * 7.0 + (warp * weft) * 3.0
    weave += np.random.default_rng(19).normal(0, 3., (size, size))
    texture = np.clip(np.array([45., 91., 107.]) + weave[..., None], 0, 255)
    image = Image.fromarray(texture.astype("uint8"))
    draw = ImageDraw.Draw(image)
    edges = np.sort(faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    _, first, counts = np.unique(edges, axis=0, return_index=True, return_counts=True)
    for index in first[counts == 1]:
        start, end = uv[edges[index]]
        tangent = end - start
        tangent /= np.linalg.norm(tangent)
        inward = uv[faces[index // 3]].mean(axis=0) - (start + end) / 2
        inward -= tangent * (inward @ tangent)
        inward *= .012 / np.linalg.norm(inward)
        line = (np.array([start, end]) + inward) * np.array([1., -1.]) + [0., 1.]
        a, b = line * (size - 1)
        draw.line([tuple(a), tuple(b)], fill=(35, 73, 86), width=4)
        for t in np.arange(.04, .98, .12):
            draw.line([tuple(a + (b-a)*t), tuple(a + (b-a)*(t+.045))],
                      fill=(75, 119, 129), width=2)
    image.save(path)


def wood_texture(path):
    """Create matte, fine-grained oak for the original table's display surface."""
    y, x = np.mgrid[:768, :1024]
    x, y = x / 1024, y / 768
    drift = .008 * np.sin(14 * x + 12 * y) + .004 * np.sin(47 * x - 15 * y)
    flow = y + drift
    grain = 5.2 * np.sin(660 * flow) + 2.4 * np.sin(1711 * flow + 15 * x)
    grain += 2.0 * np.sin(390 * flow - 25 * x) + 1.5 * np.sin(58 * y + 11 * x)
    grain += np.random.default_rng(41).normal(0, 1.35, grain.shape)
    texture = np.clip(np.array([167., 123., 78.]) + grain[..., None], 0, 255)
    Image.fromarray(texture.astype("uint8")).save(path)


def bind_surface(stage, mesh, uv, path, texture, roughness):
    from pxr import Sdf, UsdGeom, UsdShade, Vt

    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
        "st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex,
    )
    st.Set(Vt.Vec2fArray.FromNumpy(uv.astype("float32")))
    material = UsdShade.Material.Define(stage, path)
    reader = UsdShade.Shader.Define(stage, path + "/UV")
    reader.CreateIdAttr("UsdPrimvarReader_float2")
    reader.CreateInput("varname", Sdf.ValueTypeNames.String).Set("st")
    reader.CreateOutput("result", Sdf.ValueTypeNames.Float2)
    tex = UsdShade.Shader.Define(stage, path + "/Weave")
    tex.CreateIdAttr("UsdUVTexture")
    tex.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(texture.name))
    tex.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
    for direction in ("wrapS", "wrapT"):
        tex.CreateInput(direction, Sdf.ValueTypeNames.Token).Set("clamp")
    tex.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(
        reader.ConnectableAPI(), "result",
    )
    tex.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
    surface = UsdShade.Shader.Define(stage, path + "/Surface")
    surface.CreateIdAttr("UsdPreviewSurface")
    surface.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(tex.ConnectableAPI(), "rgb")
    surface.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    surface.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    material.CreateSurfaceOutput().ConnectToSource(surface.ConnectableAPI(), "surface")
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)


def export_stage(output, positions, indices):
    from pxr import Gf, Usd, UsdGeom, Vt

    stage = Usd.Stage.CreateNew(str(output / "replay.usdc"))
    stage.GetRootLayer().subLayerPaths = [str(SCENE)]
    stage.SetTimeCodesPerSecond(FPS)
    stage.SetStartTimeCode(0.)
    stage.SetEndTimeCode(len(indices) - 1)
    stage.OverridePrim("/World/Light").SetActive(False)
    mesh = UsdGeom.Mesh.Get(stage, GARMENT)
    if not np.allclose(np.asarray(mesh.GetPointsAttr().Get()), positions[0], rtol=0, atol=1e-7):
        raise ValueError("USD garment does not match recorded initial vertices")
    faces = np.asarray(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1, 3)
    uv = (positions[0, :, :2] + .24) / .48
    fabric = output / "fabric.png"
    fabric_texture(fabric, uv, faces)
    bind_surface(stage, mesh, uv, "/World/Fabric", fabric, .89)
    table = UsdGeom.Mesh.Get(stage, TABLETOP)
    matrix = table.ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    table_points = np.array([matrix.Transform(point) for point in table.GetPointsAttr().Get()])
    table_uv = (table_points[:, :2] + [.8, .45]) / [1.6, .9]
    grain = output / "oak.png"
    wood_texture(grain)
    bind_surface(stage, table, table_uv, "/World/Oak", grain, .67)
    # Change display normals only. The mesh points come directly from every saved state.
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    normals_attr = mesh.CreateNormalsAttr()
    for frame, sample in enumerate(indices):
        points = positions[sample].astype("float32")
        normals = np.zeros_like(points)
        edge1 = points[faces[:, 1]] - points[faces[:, 0]]
        edge2 = points[faces[:, 2]] - points[faces[:, 0]]
        cross = np.cross(edge1, edge2)
        np.add.at(normals, faces.ravel(), np.repeat(cross, 3, axis=0))
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        normals_attr.Set(Vt.Vec3fArray.FromNumpy(normals), frame)
        mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(points), frame)
    floor = UsdGeom.Cube.Define(stage, "/World/StudioFloor")
    floor.AddTranslateOp().Set(Gf.Vec3d(0., 0., -.025))
    floor.AddScaleOp().Set(Gf.Vec3f(3., 3., .02))
    floor.CreateDisplayColorAttr([(0.64, .62, .59)])
    center = np.array([.035, 0., .82])
    eye = np.array([-.68, -.53, 1.62])
    camera = add_studio(stage, center, .58, WIDTH, HEIGHT, SAMPLES)
    camera.CreateFocalLengthAttr().Set(35.)
    transform = camera.AddTransformOp()
    transform.Set(Gf.Matrix4d(camera_matrix(eye, center - eye, [0., 0., 1.]).tolist()))
    stage.GetRootLayer().Save()
    return Path(stage.GetRootLayer().realPath)


def read_frames(path, frames, output, preview):
    import imageio.v2 as imageio
    import ovrtx
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.Open(str(path))
    mesh = UsdGeom.Mesh.Get(stage, GARMENT)
    expected_camera = np.asarray(UsdGeom.Xformable(stage.GetPrimAtPath(CAMERA)).GetLocalTransformation())
    camera_error = vertex_error = 0.
    renderer = ovrtx.Renderer(ovrtx.RendererConfig(
        log_level="error", log_file_path=str(output / "renderer.log"), active_cuda_gpus="0",
    ))
    try:
        renderer.open_usd(str(path))
        with imageio.get_writer(output / "replay.mp4", fps=FPS, codec="libx264",
                               macro_block_size=1, pixelformat="yuv420p",
                               ffmpeg_params=["-crf", "17", "-threads", "1", "-movflags", "+faststart"]) as writer:
            for row in frames:
                frame = row["frame"]
                renderer.update_from_usd_time(frame / FPS)
                renderer.reset()
                for _ in range(PASSES):
                    products = renderer.step(render_products={PRODUCT}, delta_time=1 / FPS)
                readback = renderer.read_array_attribute("points", [GARMENT])
                vertices = np.from_dlpack(readback[GARMENT])
                vertex_error = max(vertex_error, float(np.max(abs(vertices - np.asarray(mesh.GetPointsAttr().Get(frame))))))
                actual_camera = np.from_dlpack(renderer.read_attribute("omni:xform", [CAMERA])).reshape(4, 4)
                camera_error = max(camera_error, float(np.max(abs(actual_camera - expected_camera))))
                if vertex_error > 1e-7 or camera_error > 3e-6:
                    raise ValueError(f"Renderer sample differs from USD at frame {frame}")
                del vertices, actual_camera, readback
                product = products[PRODUCT]
                mapped = product.frames[-1].render_vars["LdrColor"].map(device=ovrtx.Device.CPU)
                view = np.from_dlpack(mapped)
                rgb = view[:, :, :3].copy()
                del view
                mapped.unmap()
                del mapped, products, product
                writer.append_data(rgb)
                image = Image.fromarray(rgb)
                if preview or frame in (0, POSTER_FRAME, len(frames) - 1):
                    image.save(output / f"frame-{frame:03}.png")
                if not preview and frame == POSTER_FRAME:
                    image.save(output / "poster.webp", quality=91)
                if frame % 20 == 0:
                    print(f"Rendered frame {frame + 1} / {len(frames)}", flush=True)
    finally:
        renderer.destroy()

    return vertex_error, camera_error


def encode_gif(output):
    filters = (
        r"[0:v]select=not(mod(n\,2)),setpts=N/(10*TB),scale=528:-2:flags=lanczos,split[frames][analysis];"
        "[analysis]palettegen=max_colors=64:stats_mode=diff[palette];"
        "[frames][palette]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    )
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-i",
                    str(output / "replay.mp4"), "-filter_complex_threads", "1",
                    "-filter_complex", filters, "-r", "10", "-loop", "0",
                    str(output / "replay.gif")], check=True)


def render(record_dir, output, preview=False):
    record = record_dir / "record.npz"
    native = json.loads((record_dir / "receipt.json").read_text())
    sources = {path: digest(path) for path in (record, SCENE, TABLE)}
    source_hash = sources[record]
    if (source_hash != native["record_sha256"] or native.get("failure")
            or (native["engine"]["engine"], native["engine"]["version"], native["case"])
            != ("mujoco", "4.0.1", "fold")):
        raise ValueError("Expected the complete, hash-checked MuJoCo 4.0.1 fold")
    with np.load(record, allow_pickle=False) as data:
        positions, times = data["positions"], data["time_s"]
    if (positions.shape != (4501, 217, 3) or times.shape != (4501,) or not np.isfinite(positions).all()
            or not np.allclose(times, np.arange(4501) / 1000, rtol=0, atol=1e-9)):
        raise ValueError("Invalid garment position or timestamp record")
    indices = sample_indices(times, FPS)
    if preview:
        indices = indices[[0, 34, -1]]
    frames = [{"frame": i, "sample": int(index), "time_s": float(times[index])}
              for i, index in enumerate(indices)]
    output.mkdir(parents=True, exist_ok=False)
    stage = export_stage(output, positions, indices)
    vertex_error, camera_error = read_frames(stage, frames, output, preview)
    if not preview:
        encode_gif(output)
    if any(digest(path) != expected for path, expected in sources.items()):
        raise RuntimeError("Replay input changed while rendering")
    receipt = {
        "renderer": "OVRTX " + importlib.metadata.version("ovrtx"),
        "mode": "PathTracing", "physics_steps": 0, "interpolated_frames": 0,
        "source_engine": "MuJoCo 4.0.1", "source_record_sha256": source_hash,
        "scene_sha256": sources[SCENE], "original_table_sha256": sources[TABLE],
        "appearance": "Authored cloth weave and seams, oak grain and studio lighting. Smooth display normals from recorded triangles.",
        "render_script_sha256": digest(__file__), "usd_sha256": digest(stage),
        "size_px": [WIDTH, HEIGHT], "fps": FPS, "samples_per_pixel": SAMPLES,
        "passes_per_frame": PASSES, "frames": frames, "preview": preview,
        "poster": None if preview else frames[POSTER_FRAME],
        "gif_source_frames": [] if preview else list(range(0, len(frames), 2)),
        "max_float32_position_error_m": float(np.max(abs(positions[indices] - positions[indices].astype("float32")))),
        "renderer_point_readback_max_error_m": vertex_error,
        "renderer_camera_readback_max_error": camera_error,
        "media_sha256": {p.name: digest(p) for p in sorted(output.iterdir())
                         if p.suffix in (".mp4", ".webp", ".gif")},
    }
    (output / "provenance.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    render(args.record, args.output.resolve(), args.preview)
