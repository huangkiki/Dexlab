#!/usr/bin/env bash
set -euo pipefail
engine=$1
out=$2
mode=${3:-measure}
export DOTNET_CLI_HOME="$out/cache/dotnet" HOME="$out/cache/home" XDG_CACHE_HOME="$out/cache"
export LD_LIBRARY_PATH=/chaos-extra-libs
mkdir -p "$HOME/Documents" "$DOTNET_CLI_HOME" "$out/project/Saved" "$out/report"
cd "$engine/Engine/Source"
for sig in memory.max memory.swap.max cpu.max pids.max; do cat "/sys/fs/cgroup/$sig"; done > "$out/limits.txt"
trap 's=$?; for key in memory.max memory.peak memory.events memory.swap.max cpu.max cpu.stat pids.max pids.peak io.max io.stat; do echo "$key"; cat "/sys/fs/cgroup/$key"; done > "$out/counters.txt"; exit "$s"' EXIT
if [[ "$mode" == import ]]; then
    cd "$engine"
    Engine/Binaries/Linux/UnrealEditor "$out/project/ChaosDrop.uproject" "-ExecutePythonScript=$out/probe_imports.py" -EnablePlugins=PythonScriptPlugin -DDC-ForceMemoryCache -NullRHI -NoSound -Unattended -NoSplash -NoP4 -NoLiveCoding "-AbsLog=$out/import-editor.log" -stdout >"$out/import.stdout" 2>&1
    exit
fi
comp="$out/project/Intermediate/Build/Linux/x64/UnrealEditor/Development/ChaosDrop"
clang=$(find ../Extras/ThirdPartyNotUE/SDKs/HostLinux/Linux_x64 -path '*/bin/clang++' -print -quit)
test -x "$clang"
compile_args=()
link_args=()
editor_args=()
if [[ "$mode" == humanoid100 ]]; then
    plugin="$engine/Engine/Plugins/Runtime/ProceduralMeshComponent"
    compile_args=(-DDEXLAB_HUMANOID100 -DPROCEDURALMESHCOMPONENT_API=DLLIMPORT "-I$plugin/Source/ProceduralMeshComponent/Public" "-I$plugin/Intermediate/Build/Linux/UnrealEditor/Inc/ProceduralMeshComponent/UHT")
    link_args=("-L$plugin/Binaries/Linux" "-Wl,-rpath,$plugin/Binaries/Linux" -lUnrealEditor-ProceduralMeshComponent)
    editor_args=(-MjbenchHumanoid100 -EnablePlugins=ProceduralMeshComponent)
fi
"$clang" @"$comp/ChaosDrop.cpp.o.rsp" "${compile_args[@]}"
"$clang" @"$comp/libUnrealEditor-ChaosDrop.so.link.rsp" -lUnrealEditor-Chaos "${link_args[@]}"
cd "$engine"
test_name=DexLab.Mjbench
if [[ "$mode" == humanoid || "$mode" == humanoid100 ]]; then test_name=DexLab.Humanoid; fi
Engine/Binaries/Linux/UnrealEditor "$out/project/ChaosDrop.uproject" -DDC-ForceMemoryCache -NullRHI -NoSound -Unattended -NoSplash -NoP4 -NoLiveCoding -NoAnalytics "${editor_args[@]}" "-ExecCmds=Automation RunTests $test_name;SoftQuit" "-ReportExportPath=$out/report" "-AbsLog=$out/editor.log" -stdout >"$out/editor.stdout" 2>&1
