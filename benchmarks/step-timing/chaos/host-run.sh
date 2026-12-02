#!/usr/bin/env bash
# Run under the host-wide sampling lock. Every writable path belongs to this run.
set -euo pipefail
engine=$(realpath "$1")
prior=$(realpath "$2")
runtime=$(realpath "$3")
out=$(realpath "$4")
image=$5
mode=${6:-measure}
upstream=${7:-}

mkdir -p "$out/project" "$out/cache" "$out/report"
cp -a "$prior/project/." "$out/project/"
mkdir -p "$out/project/Intermediate"
cp -a "$runtime/project/Intermediate/TargetInfo.json" "$out/project/Intermediate/"
if [[ "$mode" != import ]]; then
    cp "$out/ChaosBench.cpp" "$out/project/Source/ChaosDrop/ChaosDrop.cpp"
    cp "$out/"*.tsv "$out/project/"
fi
if [[ "$mode" == humanoid || "$mode" == humanoid100 ]]; then
    cp "$out/Humanoid.inl" "$out/project/Source/ChaosDrop/"
    printf '\n#include "Humanoid.inl"\n' >> "$out/project/Source/ChaosDrop/ChaosDrop.cpp"
    cp "$out/$mode.bin" "$out/project/"
    if [[ "$mode" == humanoid100 ]]; then cp "$out/Humanoid100Geometry.inl" "$out/project/Source/ChaosDrop/"; fi
fi
python3 - "$prior" "$out" <<'PY'
from pathlib import Path
import sys
old, new = sys.argv[1:]
for rsp in (Path(new)/"project/Intermediate").rglob("*.rsp"):
    text=rsp.read_text()
    rsp.write_text(text.replace(f"{old}/project/",f"{new}/project/"))
PY
inter=$(realpath "$engine/Engine/Intermediate")
binds=(
    --mount "type=bind,source=$engine,target=$engine,readonly"
    --mount "type=bind,source=$prior/cache-engine-binaries-linux,target=$engine/Engine/Binaries/Linux,readonly"
    --mount "type=bind,source=$prior/cache-intermediate,target=$inter,readonly"
    --mount "type=bind,source=$out,target=$out"
)
for lib in libatk-1.0.so.0 libatk-bridge-2.0.so.0 libXcomposite.so.1 libXdamage.so.1 libatspi.so.0; do
    path=$(ldconfig -p | awk -v n="$lib" '$1==n && $0~/x86-64/{p=$NF} END{print p}')
    binds+=(--mount "type=bind,source=$(realpath "$path"),target=/chaos-extra-libs/$lib,readonly")
done
if [[ "$mode" == import ]]; then
    test -d "$upstream/.cache/scenes"
    binds+=(--mount "type=bind,source=$upstream,target=$upstream,readonly" -e "MJBENCH_SOURCE=$upstream")
fi
docker run --rm --pull never --init --network none --read-only --device-read-bps /dev/sda:64mb --device-write-bps /dev/sda:32mb --device-read-bps /dev/nvme0n1:64mb --device-write-bps /dev/nvme0n1:32mb --cpus 4 --cpuset-cpus 8,10,12,14 --memory 16g --memory-swap 16g --pids-limit 192 --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,exec,nosuid,nodev,mode=1777,size=1g "${binds[@]}" --entrypoint /usr/bin/timeout "$image" -k 10 900 /bin/bash "$out/in-container.sh" "$engine" "$out" "$mode"
