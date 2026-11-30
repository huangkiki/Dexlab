"""Render native MuJoCo states without stepping or modifying the garment."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from dexlab.garment_fold import GarmentFold


def render_frame(state, faces, moving, label, time_s):
    canvas = Image.new("RGB", (400, 365), "#f4f0e7")
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((8, 8, 392, 357), radius=10, fill="#fbf9f4")
    font = ImageFont.truetype("DejaVuSans.ttf", 22)
    small = ImageFont.truetype("DejaVuSans.ttf", 17)
    draw.text((28, 24), label, fill="#242925", font=font)
    draw.text((28, 54), f"{time_s:.3f} s", fill="#516052", font=small)

    def project(points):
        x, y, z = points.T
        height = z - GarmentFold.table_top
        return list(zip(200 + 465 * (.82*x + .57*y), 226 + 465 * (.27*x - .42*y - .86*height)))

    corners = np.array([[-.29, -.29, .75], [.29, -.29, .75], [.29, .29, .75], [-.29, .29, .75]])
    draw.polygon(project(corners), fill="#dfc49c", outline="#b29772", width=2)
    draw.line(project(np.array([[0, -.29, .7501], [0, .29, .7501]])), fill="#9c7a55", width=3)
    view = np.array([-.49, .71, .60])
    for j in np.argsort(state[faces].mean(axis=1) @ view):
        points = state[faces[j]]
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        lighting = abs(float(normal @ view)) / max(np.linalg.norm(normal), 1e-12)
        color = np.array([46, 132, 151] if moving[j] else [87, 165, 150])
        shade = tuple(int(x) for x in color * (.73 + .27 * min(lighting, 1.0)))
        draw.polygon(project(points), fill=shade, outline="#285e60")
    return canvas


def render(directory, output):
    case = GarmentFold("fold")
    positions, faces, _ = case.mesh()
    moving = positions[faces, 0].mean(axis=1) < 0.
    receipt = json.loads((directory / "receipt.json").read_text())
    record = directory / "record.npz"
    engine = receipt["engine"]
    if (receipt["case"] != case.name or receipt.get("failure")
            or (engine["engine"], engine["version"]) != ("mujoco", "4.0.1")
            or sha256(record.read_bytes()).hexdigest() != receipt["record_sha256"]):
        raise ValueError("Expected a complete MuJoCo 4.0.1 fold recording with its original hash")
    output.parent.mkdir(parents=True, exist_ok=True)
    with np.load(record, allow_pickle=False) as evidence:
        states, times = evidence["positions"], evidence["time_s"]

    if output.suffix.lower() == ".gif":
        frames = [render_frame(states[i], faces, moving, "MuJoCo 4.0.1", times[i])
                  for i in range(0, case.steps + 1, 100)]
        frames[0].save(output, save_all=True, append_images=frames[1:], duration=100, loop=0)
        return

    stages = (("Before lifting", 0), ("Across the fold line", 2052), ("After release", case.steps))
    collage = Image.new("RGB", (1200, 365))
    for column, (label, index) in enumerate(stages):
        frame = render_frame(states[index], faces, moving, label, times[index])
        collage.paste(frame, (column * 400, 0))
    collage.save(output, optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.record, args.output)
