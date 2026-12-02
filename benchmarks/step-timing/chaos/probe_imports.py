"""Run in UnrealEditor's initialized PythonScriptPlugin on the checked-out frozen scene files."""

import hashlib
import json
import os
from pathlib import Path

import unreal


def probe(scene, roots):
    origin, relative = scene["path"].split(":", 1)
    path = (roots[origin] / relative).resolve(strict=True)
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    source = manager.create_source_data(str(path))
    result = {
        "scene": scene["name"],
        "source": scene["path"],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "interchange_can_translate_asset": manager.can_translate_source_data(
            source, False
        ),
        "interchange_can_translate_scene": manager.can_translate_source_data(
            source, True
        ),
    }
    return result, path


def import_asset(result, path):
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = "/Game/DexLabAdmission/" + result["scene"]
    task.automated = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    result["returned_assets"] = [a.get_class().get_name() for a in task.get_objects()]
    result["imported_paths"] = list(task.imported_object_paths)


root = Path(os.environ["MJBENCH_SOURCE"])
roots = {
    "repo": root,
    "mj": root / ".cache/scenes",
    "menagerie": root / ".cache/menagerie",
}
output = []
destination = (
    Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()))
    / "mjbench-imports.json"
)
workloads = [
    s
    for s in json.loads((root / "config/scenes.json").read_text())["scenes"]
    if s["kind"] == "workload"
]
readbacks = [probe(s, roots) for s in workloads]
output = [item for item, _ in readbacks]
destination.write_text(json.dumps(output, indent=2) + "\n")
for row, source_path in readbacks:
    import_asset(row, source_path)
    destination.write_text(json.dumps(output, indent=2) + "\n")
