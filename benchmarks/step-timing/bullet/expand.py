"""Expand frozen MJCF includes and model replication for an additional importer check."""

import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import mujoco


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshots", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if mujoco.__version__ != "4.0.1":
        parser.error("Use the frozen model compiler 4.0.1")
    args.output.mkdir(parents=True, exist_ok=True)
    for snapshot in sorted(args.snapshots.glob("*.json")):
        if snapshot.stem in {"boxpile", "stonehenge"}:
            continue
        source = Path(json.loads(snapshot.read_text())["path"])
        model = mujoco.MjModel.from_xml_path(str(source))
        dest = args.output / (snapshot.stem + ".xml")
        mujoco.mj_saveLastXML(str(dest), model)
        tree = ET.parse(dest)
        compiler = tree.getroot().find("compiler")
        # Resolve assets in the same source directories after moving the expanded file.
        for asset in tree.getroot().findall("asset/*[@file]"):
            key = {"mesh": "meshdir", "texture": "texturedir"}.get(asset.tag, "assetdir")
            directory = compiler.get(key, compiler.get("assetdir", ""))
            asset.set("file", str((source.parent / directory / asset.attrib["file"]).resolve()))
        tree.write(dest, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
