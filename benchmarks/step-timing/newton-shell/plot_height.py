"""Plot shell height and plate contact from both 600-step diagnostic replays."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    record = json.loads(args.record.read_text())
    evidence = record["evidence"]
    observations = evidence["observations"]
    height = evidence["trace_columns"].index("shell_height_m")
    contacts = evidence["trace_columns"].index("plate_contact_points")
    steps = range(1, record["steps"] + 1)
    fig, ax = plt.subplots(figsize=(7.8, 3.2), layout="constrained")
    for key, label, color in [
        ("mujoco", "MuJoCo 4.0.1", "#357051"),
        ("newton", "Newton VBD 1.8.0", "#a05d25"),
    ]:
        series = observations[key]["series"]
        ax.plot(
            steps,
            [1000 * frame[height] for frame in series],
            label=label,
            color=color,
            lw=2,
        )
    loaded = [frame[contacts] > 0 for frame in observations["mujoco"]["series"]]
    ax.fill_between(
        steps,
        0,
        1,
        where=loaded,
        transform=ax.get_xaxis_transform(),
        color="#e2e7db",
        step="mid",
        label="MuJoCo plate contact",
        zorder=0,
    )
    ax.set(
        xlim=(1, len(steps)),
        ylim=(0, 165),
        xlabel="Simulation step",
        ylabel="Shell height (mm)",
    )
    ax.grid(axis="y", color="#d5d5ca", lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    fig.savefig(args.output, dpi=165)
    plt.close(fig)


if __name__ == "__main__":
    main()
