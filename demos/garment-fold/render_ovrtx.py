"""Render saved garment vertices on the original USD table with OVRTX."""

import argparse
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

from display_garment import build_display_garment, fabric_texture, normals


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from render_studio_replay import add_studio, camera_matrix, digest, sample_indices

SCENE = Path(__file__).with_name("scene.usda")
TABLE = SCENE.parent / "assets/oak-table.usdc"
TABLE_TEXTURE = TABLE.with_name("table-diffuse.jpg")
FPS = 20
WIDTH, HEIGHT = 960, 600
SAMPLES, PASSES = 64, 2
POSTER_FRAME = 24
ENGINE_LABELS = {
    "mujoco": "MuJoCo",
    "newton": "Newton Physics",
    "superdex": "SuperDex",
    "sofa": "SOFA",
    "libuipc": "libuipc",
    "bullet": "Bullet",
    "raisim": "RaiSim",
}
CAMERA = "/World/StudioCamera"
NATIVE_GARMENT = "/World/TShirt"
GARMENT = "/World/GarmentDisplay"
TABLETOP = "/World/Table/Links/table/Visuals/table_top/Geom/mesh"
PRODUCT = "/Render/Camera"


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
    source_mesh = UsdGeom.Mesh.Get(stage, NATIVE_GARMENT)
    if not np.allclose(np.asarray(source_mesh.GetPointsAttr().Get()), positions[0], rtol=0, atol=1e-7):
        raise ValueError("USD garment does not match recorded initial vertices")
    source_faces = np.asarray(source_mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1, 3)
    display = build_display_garment(positions[0], source_faces)
    source_mesh.CreateVisibilityAttr().Set(UsdGeom.Tokens.invisible)
    mesh = UsdGeom.Mesh.Define(stage, GARMENT)
    mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    mesh.CreateDoubleSidedAttr(True)
    mesh.CreateFaceVertexCountsAttr(np.full(len(display.triangles), 3).tolist())
    mesh.CreateFaceVertexIndicesAttr(display.triangles.ravel().tolist())
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    normals_attr = mesh.CreateNormalsAttr()
    points_attr = mesh.CreatePointsAttr()
    export_error = 0.
    for frame, sample in enumerate(indices):
        points = display.deform(positions[sample], source_faces)
        exported = points.astype("float32")
        export_error = max(export_error, float(np.max(abs(points - exported))))
        points_attr.Set(Vt.Vec3fArray.FromNumpy(exported), frame)
        normals_attr.Set(Vt.Vec3fArray.FromNumpy(normals(points, display.triangles).astype("float32")), frame)
    fabric = output / "fabric.png"
    fabric_texture(fabric, display.outline)
    bind_surface(stage, mesh, (display.xy + .24) / .48, "/World/Fabric", fabric, .91)
    table = UsdGeom.Mesh.Get(stage, TABLETOP)
    matrix = table.ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    table_points = np.array([matrix.Transform(point) for point in table.GetPointsAttr().Get()])
    # Apply the scanned colour to the original table geometry.
    table_uv = (table_points[:, [1, 0]] + [.45, .80]) / [.9, 1.6]
    texture = output / TABLE_TEXTURE.name
    texture.write_bytes(TABLE_TEXTURE.read_bytes())
    bind_surface(stage, table, table_uv, "/World/Oak", texture, .69)
    attachment = output / "display-attachment.npz"
    np.savez_compressed(attachment, xy=display.xy, faces=display.triangles,
                        parents=display.parent_vertices, weights=display.weights, relief_m=display.relief)
    display_proof = {
        "display_vertices": len(display.xy), "display_triangles": len(display.triangles),
        "max_surface_relief_m": float(display.relief.max()), "minimum_barycentric_weight": float(display.weights.min()),
        "display_attachment_sha256": digest(attachment), "usd_float32_export_max_error_m": export_error,
    }
    floor = UsdGeom.Cube.Define(stage, "/World/StudioFloor")
    floor.AddTranslateOp().Set(Gf.Vec3d(0., 0., -.025))
    floor.AddScaleOp().Set(Gf.Vec3f(3., 3., .02))
    floor.CreateDisplayColorAttr([(0.64, .62, .59)])
    center = np.array([.035, 0., .82])
    eye = np.array([-.76, -.37, 1.64])
    camera = add_studio(stage, center, .58, WIDTH, HEIGHT, SAMPLES)
    camera.CreateFocalLengthAttr().Set(35.)
    transform = camera.AddTransformOp()
    transform.Set(Gf.Matrix4d(camera_matrix(eye, center - eye, [0., 0., 1.]).tolist()))
    stage.GetRootLayer().Save()
    return Path(stage.GetRootLayer().realPath), display_proof


def read_frames(path, frames, output, preview):
    import ovrtx
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.Open(str(path))
    mesh = UsdGeom.Mesh.Get(stage, GARMENT)
    expected_camera = np.asarray(UsdGeom.Xformable(stage.GetPrimAtPath(CAMERA)).GetLocalTransformation())
    camera_error = vertex_error = 0.
    renderer = ovrtx.Renderer(ovrtx.RendererConfig(
        log_level="error", log_file_path=str(output / "renderer.log"), active_cuda_gpus="0",
    ))
    writer = subprocess.Popen(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}",
            "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-crf", "17",
            "-threads", "1", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(output / "replay.mp4"),
        ],
        stdin=subprocess.PIPE,
    )
    try:
        renderer.open_usd(str(path))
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
            writer.stdin.write(np.ascontiguousarray(rgb).tobytes())
            image = Image.fromarray(rgb)
            if preview or frame in (0, POSTER_FRAME, len(frames) - 1):
                image.save(output / f"frame-{frame:03}.png")
            if not preview and frame == POSTER_FRAME:
                image.save(output / "poster.webp", quality=91)
            if frame % 20 == 0:
                print(f"Rendered frame {frame + 1} / {len(frames)}", flush=True)
    finally:
        renderer.destroy()
        writer.stdin.close()
        if writer.wait() != 0:
            raise RuntimeError("FFmpeg failed to encode the replay video")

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
    appearance_code = Path(__file__).with_name("display_garment.py")
    sources = {path: digest(path) for path in (record, SCENE, TABLE, TABLE_TEXTURE, appearance_code)}
    source_hash = sources[record]
    engine = native["engine"]["engine"]
    engine_version = native["engine"]["version"]
    if source_hash != native["record_sha256"] or native["case"] != "fold":
        raise ValueError("Expected a hash-checked garment-fold recording")
    if engine not in ENGINE_LABELS:
        raise ValueError(f"Unsupported garment-fold engine: {engine}")
    with np.load(record, allow_pickle=False) as data:
        positions, times = data["positions"], data["time_s"]
    count = len(times)
    if (positions.ndim != 3 or positions.shape[1:] != (217, 3) or positions.shape[0] != count
            or count < 2 or not np.isfinite(positions).all()
            or not np.allclose(times, np.arange(count) / 1000, rtol=0, atol=1e-9)):
        raise ValueError("Invalid garment position or timestamp record")
    indices = sample_indices(times, FPS)
    if preview:
        indices = indices[[0, 34, -1]]
    frames = [{"frame": i, "sample": int(index), "time_s": float(times[index])}
              for i, index in enumerate(indices)]
    output.mkdir(parents=True, exist_ok=False)
    stage, display_proof = export_stage(output, positions, indices)
    vertex_error, camera_error = read_frames(stage, frames, output, preview)
    if not preview:
        encode_gif(output)
    if any(digest(path) != expected for path, expected in sources.items()):
        raise RuntimeError("Replay input changed while rendering")
    receipt = {
        "renderer": "OVRTX " + importlib.metadata.version("ovrtx"),
        "mode": "PathTracing", "physics_steps": 0, "interpolated_frames": 0,
        "source_engine": f"{ENGINE_LABELS[engine]} {engine_version}",
        "source_completed": bool(native.get("completed", not native.get("failure"))),
        "source_observations": count,
        "source_failure": native.get("failure"),
        "source_record_sha256": source_hash,
        "scene_sha256": sources[SCENE], "original_table_sha256": sources[TABLE],
        "appearance": "Tailored round-neck display mesh bound to the recorded triangles, with decorative seams and sub-2 mm surface relief.",
        "display": display_proof,
        "display_source_sha256": sources[appearance_code], "table_texture_sha256": sources[TABLE_TEXTURE],
        "table_texture_source": "https://polyhaven.com/a/wood_table_001",
        "render_script_sha256": digest(__file__), "usd_sha256": digest(stage),
        "size_px": [WIDTH, HEIGHT], "fps": FPS, "samples_per_pixel": SAMPLES,
        "passes_per_frame": PASSES, "frames": frames, "preview": preview,
        "poster": None if preview else frames[POSTER_FRAME],
        "gif_source_frames": [] if preview else list(range(0, len(frames), 2)),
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
