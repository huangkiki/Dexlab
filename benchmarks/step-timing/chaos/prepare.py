"""Convert the two compiled MuJoCo primitive records to tab-separated SI inputs."""

import argparse
import json
from pathlib import Path


def prepare(source, output):
    spec = json.loads(source.read_text())
    rows = [[spec["steps"], spec["timestep_s"], *spec["gravity"]]]
    for item in spec["bodies"]:
        assert item["type"] in {"box", "sphere", "plane"}
        rows.append(
            [
                item["id"],
                item["type"],
                item["mass"],
                item["friction"][0],
                *item["half_sizes"],
                *item["position"],
                *item["quaternion_xyzw"],
                *item["linear_velocity"],
                *item["angular_velocity"],
                *item["inertia"],
            ]
        )
    output.write_text("".join("\t".join(map(str, row)) + "\n" for row in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.output)
