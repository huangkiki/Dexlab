"""Generate detailed experiment pages from the coverage and experience indexes."""

import argparse
import html
import json
import re
from pathlib import Path

from visual_research import ROOT, check, read_bundle

MARKERS = ("<!-- visual-research:start -->", "<!-- visual-research:end -->")
ENGINE_MARKERS = ("<!-- stable-engines:start -->", "<!-- stable-engines:end -->")
CATALOGUE_GROUPS = {
    "rigid-contact": {"zh": "刚体接触与摩擦", "en": "Rigid contact and friction"},
    "grasping": {"zh": "夹持与灵巧操作", "en": "Grasping and manipulation"},
    "deformables": {"zh": "布料与软体操作", "en": "Cloth and soft manipulation"},
    "cutting": {"zh": "切割与刀面推动", "en": "Cutting and blade-driven pushing"},
    "execution": {"zh": "仿真运行路径", "en": "Simulation execution paths"},
}
HIGHLIGHT_ANCHORS = {
    "six-engine-incline": "incline",
    "normal-response": "normal",
    "pinch-load": "pinch",
    "libero-workflow": "libero",
}


def task_rankings(comparisons, language):
    zh = language == "zh"
    for comparison in comparisons:
        profiles = comparison["profiles"]
        if len(profiles) < 2:
            raise ValueError("A task ranking requires at least two profiles")
        cases = set(profiles[0]["cases"])
        if not cases or any(set(p["cases"]) != cases for p in profiles):
            raise ValueError("Only profiles with the same complete case set can be ranked")
        if any(status not in ("pass", "fail", "invalid")
               for p in profiles for status in p["cases"].values()):
            raise ValueError("Unexpected task verdict")
        scored = sorted(
            ((sum(status == "pass" for status in p["cases"].values()), p) for p in profiles),
            key=lambda row: -row[0],
        )
        yield '<div class="task-register-ranking">'
        yield '<table><caption>' + html.escape(comparison["title"][language]) + '</caption>'
        headers = ("名次", "配置与实测版本", "通过 / 总数", "无效") if zh else (
            "Rank", "Configuration and tested version", "Passed / total", "Invalid"
        )
        yield "<thead><tr>" + "".join(f'<th scope="col">{title}</th>' for title in headers) + "</tr></thead><tbody>"
        previous_score = None
        for position, (score, profile) in enumerate(scored, 1):
            if score != previous_score:
                rank = position
                previous_score = score
            label = html.escape(profile["label"])
            invalid = sum(status == "invalid" for status in profile["cases"].values())
            yield (f'<tr><td>{rank}</td><th scope="row">{label}</th>'
                   f"<td>{score} / {len(cases)}</td><td>{invalid}</td></tr>")
        yield "</tbody></table>"
        yield "<p>" + html.escape(comparison["method"][language]) + "</p>"
        yield "</div>"


def incline_with_retests(report, retests):
    profile_updates = retests.get("incline_profiles", {})
    if profile_updates.keys() - {profile["engine"] for profile in report["profiles"]}:
        raise ValueError("Incline update refers to an unknown profile")
    profiles = []
    for profile in report["profiles"]:
        replacement = profile_updates.get(profile["engine"], {})
        if replacement.get("engine", profile["engine"]) != profile["engine"]:
            raise ValueError("Incline update changed the engine identity")
        profiles.append(profile | replacement)
    return report | {"profiles": profiles, "results_updated_at": (
        retests["date"] if profile_updates else report["stable_versions_verified_at"]
    )}


def incline_catalogue_result(report):
    profiles = []
    for profile in report["profiles"]:
        cases = [dict(row, timestep=row["timestep_s"]) for row in profile["cases"]]
        incline_case_cells(cases, profile["engine"])
        version = f'UE {profile["version"]}' if profile["engine"] == "Chaos" else profile["version"]
        profiles.append({
            "label": f'{profile["engine"]} {version}',
            "cases": {
                f'{case["regime"]}/{case["timestep_s"]}': case["status"] for case in profile["cases"]
            },
        })
    note = {
        "zh": "同一斜面、三类运动、三档步长。每通过一例得 1 分。同分并列，禁碰撞对照单独报告。",
        "en": "Same incline, three motion regimes and three timesteps. One point per pass. Ties share rank. Collision-disabled controls are reported separately.",
    }
    return {
        "runtime": " · ".join(p["label"] for p in profiles),
        "outcome": {
            "zh": "10 个实测版本各跑 9 个计分工况，另加 1 个禁碰撞对照。",
            "en": "All 10 tested versions ran nine scored cases plus one collision-disabled control each.",
        },
        "detail": "incline-latest.html",
        "comparisons": [{
            "title": {"zh": "斜面复测排名", "en": "Incline retest ranking"},
            "method": note,
            "profiles": profiles,
        }],
    }


def catalogue(index, language, latest_incline, retests):
    rows = index["catalogue"]
    ids = {row["id"] for row in rows}
    if len(ids) != len(rows) or {row["group"] for row in rows} != set(CATALOGUE_GROUPS):
        raise ValueError("Expected unique catalogue entries in the published task groups")
    updates = retests["tasks"] | {
        "six-engine-incline": incline_catalogue_result(latest_incline),
    }
    if updates.keys() - ids:
        raise ValueError("Retest refers to an unknown catalogue task")
    zh = language == "zh"
    links = " · ".join(
        f"[{titles[language]}](#tasks-{key})" for key, titles in CATALOGUE_GROUPS.items()
    )
    lines = ["(full-experiment-catalogue)=", links, ""]
    labels = ["任务与实测版本", "实验结果"] if zh else ["Task and tested versions", "Observed outcome"]
    for key, titles in CATALOGUE_GROUPS.items():
        lines += [f"(tasks-{key})=", "## " + titles[language], "", "```{raw} html",
                  '<div class="task-register">',
                  '<div class="task-register-labels" aria-hidden="true">'
                  + "".join(f"<span>{label}</span>" for label in labels) + "</div>"]
        for row in rows:
            if row["group"] != key:
                continue
            current = updates.get(row["id"])
            engine = current["runtime"] if current else row["historical_runtime"]
            if isinstance(engine, dict):
                engine = engine[language]
            link = row["link"]
            if isinstance(link, dict):
                link = link[language]
            alias = HIGHLIGHT_ANCHORS.get(row["id"])
            anchor = f' id="experiment-highlight-{alias}"' if alias else ""
            if current:
                default_label = {"zh": "近期复测", "en": "Recent retest"}
                status = current.get("label", default_label)[language]
            else:
                status = row.get(
                    "status", {"zh": "历史证据", "en": "Historical evidence"}
                )[language]
            finding = (current["outcome"] if current else row["finding"])[language]
            lines.extend([
                f'<article class="task-register-entry"{anchor}>',
                '<div><h3><a href="' + html.escape(link) + '">'
                + html.escape(row["title"][language]) + "</a></h3>",
                '<p class="task-register-engines">' + html.escape(engine) + "</p></div>",
                '<div class="task-register-result"><p><strong>' + html.escape(status) + "</strong> · "
                + html.escape(finding) + "</p>",
            ])
            detail = current["detail"] if current else row.get("detail")
            if detail:
                detail = html.escape(detail, quote=True)
                detail_label = (
                    current.get("detail_label") if current else row.get("detail_label")
                ) or ({"zh": "复测记录与判据", "en": "Retest evidence and criteria"})
                lines.append(
                    f'<p><a href="{detail}">'
                    f'{html.escape(detail_label[language])}</a></p>'
                )
            lines.append("</div>")
            if current:
                lines.extend(task_rankings(current.get("comparisons", []), language))
            lines.append("</article>")
        lines += ["</div>", "```", ""]
    lines += [
        "[切割任务全集](cutting-experiments.md) · [完整任务盘点](https://github.com/huangkiki/Dexlab/blob/main/docs/inventory/README.zh-CN.md)"
        if language == "zh"
        else "[All cutting tasks](cutting-experiments.md) · [Complete task inventory](https://github.com/huangkiki/Dexlab/blob/main/docs/inventory/README.md)",
        "",
    ]
    return "\n".join(lines)


def replay_html(case, language):
    variants = [
        {
            "label": v["label"][language],
            "url": "_static/"
            + Path(v["data"]["path"]).relative_to("docs/evidence").as_posix(),
        }
        for v in case["variants"]
    ]
    first = case["variants"][0]["data"]["path"]
    stem = Path(first).name.removesuffix(".json.gz")
    previews = {
        "incline": "_static/visual/incline-sliding-0.001.gif",
        "normal": "_static/visual/normal-calibration.gif",
        "pinch": "_static/force-limit/comparison.gif",
        "libero": "_static/visual/libero-demo0-baseline.gif",
    }
    caption = (
        "静态图表与完整数据（无需 JavaScript）"
        if language == "zh"
        else "Static figures and full data (no JavaScript required)"
    )
    downloads = []
    for variant, _ in zip(variants, case["variants"]):
        curve = variant["url"].removesuffix(".json.gz") + (
            "-curves.zh.svg" if language == "zh" else "-curves.svg"
        )
        links = [
            f'<a href="{variant["url"]}">JSON.gz</a>',
            f'<a href="{curve}">SVG</a>',
        ]
        downloads.append(
            f"<li>{html.escape(variant['label'])}: " + " · ".join(links) + "</li>"
        )
    return "\n".join(
        [
            "```{raw} html",
            '<div class="gif-evidence">',
            f'<div class="visual-hero"><img loading="lazy" src="{previews[case["id"]]}" alt="{html.escape(case["title"][language])}"></div>',
            f'<details class="replay-fallback"><summary>{caption}</summary><img loading="lazy" src="_static/visual/{stem}-curves{".zh" if language == "zh" else ""}.svg" alt="{caption}"><ul>{"".join(downloads)}</ul></details>',
            "</div>",
            "```",
            "",
        ]
    )


COMPARISON_CLAIMS = {
    "incline": {
        "zh": "十种公开配置各跑九例，最高通过数为 8/9。RaiSim 通过全部静止与名义零摩擦工况。三档有摩擦滑动都有可核对的接触冲量，方块均沿斜面转了约 48°。",
        "en": "Ten published profiles ran nine cases each, with a best score of 8/9. RaiSim passed all static and nominal-zero-friction cases. All three frictional sliding records had verifiable contact impulses and the cube turned about 48° in the plane.",
    },
    "normal": {
        "zh": "参数校准可以把这组夹具的加载响应带到合成目标附近，但固定参数直接迁移到其他质量时会失效；明确写出质量补偿后，两个迁移载荷才重新接近目标。",
        "en": "Parameter calibration brings this fixture's loaded response close to the synthetic target, but fixed parameters do not transfer to other masses. A predeclared mass conversion restores both transfer loads.",
    },
    "pinch": {
        "zh": "在同一夹具中，保持边界位于 0.4 N 与 0.8 N 之间；±2 mm 初态偏移没有改变这条边界。",
        "en": "In this fixture, the retention boundary lies between 0.4 N and 0.8 N. A ±2 mm initial offset does not move that boundary.",
    },
    "libero": {
        "zh": "1 ms 没有改善原任务成功率，反而让物理诊断从 5/10 降到 3/10，并使原生步进成本约翻倍。",
        "en": "A 1 ms step does not improve native task success. It reduces physical screens from 5/10 to 3/10 and roughly doubles native stepping cost.",
    },
}

COMPARISON_GUIDES = {
    "incline": {
        "watch": {
            "zh": "在同一两秒窗口内，看方块是否保持、转动或失去支撑；每个画面同时标出运行状态。",
            "en": "In the same two-second window, see whether the cube holds, rotates or loses support; each pane also reports its outcome.",
        },
        "limit": {
            "zh": "GIF 相似不等于物理等价；通过或失败仍由同时间轴的力、位移和速度判据决定。",
            "en": "A similar GIF does not establish physical equivalence; force, displacement and velocity criteria on the shared clock decide the result.",
        },
    },
    "normal": {
        "watch": {
            "zh": "先看加载窗的压入量，再看卸载、离面段和其他质量下的响应是否仍接近目标。",
            "en": "Inspect indentation during loading, then whether unloading, separation and other masses remain close to the target.",
        },
        "limit": {
            "zh": "GIF 不能证明材料真实刚度；有效响应只在声明的夹具、载荷和合成目标内成立。",
            "en": "The GIF does not establish real material stiffness; the response is limited to the declared fixture, loads and synthetic target.",
        },
    },
    "pinch": {
        "watch": {
            "zh": "依次看闭合、抬升、保持和释放，重点确认物体相对指面是否持续滑移。",
            "en": "Watch closing, lift, hold and release in order, focusing on continued object slip relative to the fingers.",
        },
        "limit": {
            "zh": "抬起或离开画面不等于完成保持；张开负例与原生物体运动共同防止错误成功。",
            "en": "Lifting or leaving the frame is not valid retention; the open negative and native object motion prevent false success.",
        },
    },
    "libero": {
        "watch": {
            "zh": "先确认两种步长都完成原任务，再对照同一动作下的接触重叠、相对高度和法向力。",
            "en": "First verify both timesteps complete the native task, then compare overlap, relative height and normal force under the same actions.",
        },
        "limit": {
            "zh": "原任务成功不能替代物理筛查；GIF 也不能唯一解释 5/10 到 3/10 的退化。",
            "en": "Native task success does not replace physical screening, and the GIF does not uniquely explain the 5/10 → 3/10 regression.",
        },
    },
}

REPLAY_SERIES_LABELS = {
    "mujoco": ("MuJoCo", "MuJoCo"),
    "superdex": ("SuperDex", "SuperDex"),
    "genesis": ("Genesis", "Genesis"),
    "newton": ("Newton Physics", "Newton Physics"),
    "physx": ("PhysX", "PhysX"),
    "drake": ("Drake", "Drake"),
    "initial-mujoco": ("初始 MuJoCo", "Initial MuJoCo"),
    "validation-mujoco-reference": ("校准后 MuJoCo", "Calibrated MuJoCo"),
    "dev-cap-0.4": ("0.4 N 力限额", "0.4 N limit"),
    "dev-cap-0.8": ("0.8 N 力限额", "0.8 N limit"),
    "dev-open": ("张开负例", "Open negative"),
    "baseline": ("原版 2 ms", "Original 2 ms"),
    "step-1000us": ("对照 1 ms", "1 ms control"),
}


def comparison_summary(case, row, language):
    zh = language == "zh"
    claim = COMPARISON_CLAIMS[case["id"]][language]
    condition = row[language]["condition"]
    if case["id"] == "incline":
        condition = (
            "15° 静止、35° 滑动、15° 名义零摩擦，各跑 2、1 和 0.5 ms。"
            if zh else
            "15° static, 35° sliding and 15° nominal zero friction at 2, 1 and 0.5 ms each."
        )
    return "\n".join(
        [
            '<div class="comparison-summary">',
            f'  <p class="comparison-claim"><strong>{"结论" if zh else "Conclusion"}</strong> {html.escape(claim)}</p>',
            '  <div class="comparison-terms">',
            f'    <p><strong>{"实验条件" if zh else "Setup"}</strong> {html.escape(condition)}</p>',
            f'    <p><strong>{"结论边界" if zh else "Scope"}</strong> {html.escape(row[language]["boundary"])}</p>',
            "  </div>",
            "</div>",
            "",
        ]
    )


def replay_guide(case, language):
    zh = language == "zh"
    first = case["variants"][0]["data"]["path"]
    bundle = read_bundle(ROOT / first)
    names = []
    for video in bundle["videos"]:
        for name in video["series"]:
            pair = REPLAY_SERIES_LABELS.get(name.lower())
            names.append(pair[0 if zh else 1] if pair else name.replace("-", " "))
    return "\n".join(
        [
            '<div class="replay-guide" aria-label="'
            + ("GIF 阅读说明" if zh else "Recorded GIF guide")
            + '">',
            f'  <p><strong>{"画面顺序" if zh else "Pane order"}</strong> {html.escape(" / ".join(names))}</p>',
            f'  <p><strong>{"看什么" if zh else "What to watch"}</strong> {html.escape(COMPARISON_GUIDES[case["id"]]["watch"][language])}</p>',
            f'  <p><strong>{"不要直接推出" if zh else "Do not infer"}</strong> {html.escape(COMPARISON_GUIDES[case["id"]]["limit"][language])}</p>',
            "</div>",
            "",
        ]
    )


def incline_case_cells(rows, engine):
    groups = [[row for row in rows if row["regime"] == name]
              for name in ("static", "sliding", "frictionless")]
    if len(rows) != 9 or any(
        len(group) != 3 or {row["timestep"] for row in group} != {.002, .001, .0005}
        for group in groups
    ) or any(row["status"] not in ("pass", "fail", "invalid") for row in rows):
        raise ValueError(f"Incomplete published incline profile: {engine}")
    cells = []
    for group in [*groups, rows]:
        passed = sum(row["status"] == "pass" for row in group)
        invalid = sum(row["status"] == "invalid" for row in group)
        if passed == len(group):
            state = "pass"
        elif invalid == len(group):
            state = "invalid"
        else:
            state = "mixed" if passed else "fail"
        cells.append((passed, state, bool(invalid)))
    return cells


def incline_extension_rows(root):
    evidence = root / "docs/evidence/incline-extension"
    profiles = [
        ("chaos", "Chaos", "UE 5.7.1 · Linux Editor"),
        ("bullet", "Bullet", "PyBullet 3.2.7 · CPU DIRECT"),
        ("sofa", "SOFA", "26.06.00 · rigid OBB / block GS"),
        ("raisim", "RaiSim", "2.16.0 · CPU FP64 / bisection"),
    ]
    for key, label, configuration in profiles:
        rows = json.loads((evidence / f"{key}-results.json").read_text())["cases"]
        positive = [row for row in rows if row["id"] != "negative-no-floor-1ms"]
        yield label, configuration, incline_case_cells(positive, key)


def latest_incline_rows(report, expected_engines):
    profiles = report["profiles"]
    found_engines = {profile["engine"] for profile in profiles}
    if (report["complete"] is not True or report["pending"] or len(profiles) != len(expected_engines)
            or found_engines != expected_engines
            or any(row["negative_control"] not in ("rejected", "invalid") for row in profiles)):
        raise ValueError("The latest incline ranking requires a complete ten-engine retest")
    for profile in profiles:
        cases = [dict(row, timestep=row["timestep_s"]) for row in profile["cases"]]
        detail = f'{profile["version"]} · {profile["profile"]}'
        yield profile["engine"], detail, incline_case_cells(cases, profile["engine"])


def ranked_incline_rows(rows):
    rows.sort(key=lambda row: row[2][-1][0], reverse=True)
    rank = 0
    previous_score = None
    for position, (name, configuration, results) in enumerate(rows, start=1):
        score = results[-1][0]
        if score != previous_score:
            rank = position
            previous_score = score
        cells = [
            (f"{passed} / {total}" + ("†" if invalid else ""), state)
            for (passed, state, invalid), total in zip(results, (3, 3, 3, 9), strict=True)
        ]
        yield f"{rank}. {name}", configuration, [cells[-1], *cells[:-1]]


def _incline_solver_tag(engine, profile):
    """Short verified solver label derived strictly from the recorded incline profile."""
    text = (profile or "").lower()
    if engine == "MuJoCo" and "pgs" in text:
        return "PGS"
    if engine == "SuperDex" and "newton" in text:
        return "Newton"
    if engine == "PhysX" and "pgs" in text:
        return "PGS"
    if engine == "Genesis" and "newton" in text:
        return "Newton"
    if engine == "Newton Physics" and "xpbd" in text:
        return "XPBD"
    if engine == "Drake" and "sap" in text:
        return "SAP"
    if engine == "RaiSim" and "bisection" in text:
        return "bisection"
    if engine == "SOFA" and "gauss-seidel" in text:
        return "block GS"
    return ""


def stable_engine_summary(report, language, *, website, root=ROOT):
    profiles = report["profiles"]
    count = len(profiles)
    if count != 10:
        raise ValueError("Expected ten versions in the published incline retest")
    versions = [(row["engine"], f'UE {row["version"]}' if row["engine"] == "Chaos" else row["version"])
                for row in profiles]
    checked = report["results_updated_at"][:10]
    cases = sum(len(row["cases"]) for row in profiles)
    zh = language == "zh"
    heading = f"斜面复测 · {count} 个物理引擎" if zh else f"Incline retest · {count} physics engines"
    coverage = (f"{cases} 个计分工况，{count} 个禁碰撞对照。结果更新于 {checked}。"
                if zh else f"{cases} scored cases and {count} disabled-collision controls. Results updated on {checked}.")
    ranking, details = ("查看排名", "查看逐例结果") if zh else ("See ranking", "See case results")
    paths = ("visual-comparisons.html#incline-results", "incline-latest.html")
    if website:
        incline_by_engine = {}
        for row in profiles:
            name = row["engine"]
            ver = f'UE {row["version"]}' if name == "Chaos" else row["version"]
            norm_cases = [dict(c, timestep=c["timestep_s"]) for c in row["cases"]]
            passed, _state, invalid = incline_case_cells(norm_cases, name)[-1]
            prof = row.get("profile", "")
            incline_by_engine[name] = (
                ver,
                f"{passed}/9" + ("†" if invalid else ""),
                _incline_solver_tag(name, prof),
                prof,
            )
        qual_path = root / "docs/evidence/garment-fold/qualification-status.json"
        fold_updated = ""
        if qual_path.exists():
            fold_updated = json.loads(qual_path.read_text()).get("checked_at", "")[:10]
        latest_updated = max(d for d in (checked, fold_updated) if d)
        # Source-backed solver tags for garment-fold (pilot.json, expanded.json, libuipc-v1.0.0.json)
        # and soft/deformable coverage (coverage.md, solver-taxonomy.json).
        fold_solvers = {
            "MuJoCo": ("Newton", "Newton · flex"),
            "SuperDex": ("shell", "experimental-shell · NEWTON"),
            "Newton Physics": ("VBD", "VBD · 10 iterations"),
            "RaiSim": ("XPBD", "XPBD corotated membrane"),
            "Bullet": ("SoftBody", "btSoftBody · SequentialImpulse"),
            "SOFA": ("FEM", "corotational triangular FEM · implicit Euler"),
            "libuipc": ("IPC", "IPC · Baraff-Witkin + discrete shell"),
        }
        soft_solvers = {
            "MuJoCo": "flex",
            "SuperDex": "shell",
            "PhysX": "surface cloth",
            "Genesis": "PBD",
            "Newton Physics": "XPBD / VBD / Style3D",
            "libuipc": "IPC",
        }
        # Multi-domain coverage matrix (non-ranked): prevents reading one rigid incline test as a universal score.
        # Columns: (incline_9, garment_fold, grasp_or_contact, soft_or_cut)
        domain_rows = [
            ("MuJoCo", incline_by_engine["MuJoCo"], "pass", "tested", "tested"),
            ("SuperDex", incline_by_engine["SuperDex"], "abort", "tested", "tested"),
            ("PhysX", incline_by_engine["PhysX"], "none", "tested", "tested"),
            ("Genesis", incline_by_engine["Genesis"], "none", "tested", "tested"),
            ("Newton Physics", incline_by_engine["Newton Physics"], "bound", "tested", "tested"),
            ("Drake", incline_by_engine["Drake"], "none", "tested", "none"),
            ("RaiSim", incline_by_engine["RaiSim"], "bound", "none", "none"),
            ("Chaos", incline_by_engine["Chaos"], "none", "tested", "none"),
            ("Bullet", incline_by_engine["Bullet"], "bound", "none", "none"),
            ("SOFA", incline_by_engine["SOFA"], "bound", "none", "none"),
            ("libuipc", ("1.0.0", "—", "", ""), "bound", "none", "tested"),
        ]
        fold_copy = {
            "pass": ("1/1", "1/1", "is-pass"),
            "bound": ("0/1", "0/1", "is-bound"),
            "abort": ("中止", "Abort", "is-bound"),
            "none": ("—", "—", "is-none"),
        }
        dot_copy = {
            "tested": ("已测", "Tested", "is-tested"),
            "none": ("—", "—", "is-none"),
        }
        matrix_heading = (
            "已测 11 个引擎 · 多任务覆盖" if zh else "11 tested engines · multi-task coverage"
        )
        updated_label = (
            f"更新于 {latest_updated}" if zh else f"Updated {latest_updated}"
        )
        headers = (
            ("引擎", "斜面", "折衣", "接触", "软体")
            if zh else
            ("Engine", "Incline", "Fold", "Contact", "Soft")
        )
        lines = [
            '  <aside class="home-engine-retest" aria-labelledby="home-engine-heading">',
            '    <div class="home-engine-head">',
            f'      <h2 id="home-engine-heading">{matrix_heading}</h2>',
            f'      <time class="home-engine-updated" datetime="{html.escape(latest_updated)}">{html.escape(updated_label)}</time>',
            '    </div>',
            '    <table class="home-engine-matrix">',
            f'      <thead><tr><th scope="col">{headers[0]}</th><th scope="col">{headers[1]}</th>'
            f'<th scope="col">{headers[2]}</th><th scope="col">{headers[3]}</th><th scope="col">{headers[4]}</th></tr></thead>',
            '      <tbody>',
        ]
        for name, (ver, inc_val, inc_tag, inc_prof), fold_key, contact_key, soft_key in domain_rows:
            f_zh, f_en, f_cls = fold_copy[fold_key]
            c_zh, c_en, c_cls = dot_copy[contact_key]
            s_zh, s_en, s_cls = dot_copy[soft_key]
            f_txt = f_zh if zh else f_en
            c_txt = "●" if contact_key == "tested" else "—"
            s_txt = "●" if soft_key == "tested" else "—"
            c_lbl = c_zh if zh else c_en
            s_lbl = s_zh if zh else s_en
            if soft_key == "tested" and name in soft_solvers:
                s_lbl = f"{s_lbl} · {soft_solvers[name]}"
            inc_cls = "is-none" if inc_val == "—" else "is-score"
            inc_cell = html.escape(inc_val)
            if inc_tag:
                inc_cell += f'<small class="cell-solver">{html.escape(inc_tag)}</small>'
            inc_title = f' title="{html.escape(inc_prof)}"' if inc_prof else ""
            f_cell = html.escape(f_txt)
            f_title = ""
            if fold_key != "none" and name in fold_solvers:
                f_tag, f_prof = fold_solvers[name]
                f_cell += f'<small class="cell-solver">{html.escape(f_tag)}</small>'
                f_title = f' title="{html.escape(f_prof)}"'
            lines.append(
                f'        <tr>'
                f'<th scope="row">{html.escape(name)} <small>{html.escape(ver)}</small></th>'
                f'<td class="{inc_cls}"{inc_title}>{inc_cell}</td>'
                f'<td class="{f_cls}"{f_title}>{f_cell}</td>'
                f'<td class="{c_cls}" title="{html.escape(c_lbl)}" aria-label="{html.escape(c_lbl)}">{c_txt}</td>'
                f'<td class="{s_cls}" title="{html.escape(s_lbl)}" aria-label="{html.escape(s_lbl)}">{s_txt}</td>'
                '</tr>'
            )
        lines.extend([
            '      </tbody>',
            '    </table>',
        ])
        if zh:
            solver_routes = [
                ("XPBD", '<a href="incline-latest.html">Newton 斜面 1/9†</a> · <a href="coverage.html">接触 / 布料</a> · <a href="garment-fold.html#solver-raisim">RaiSim 折衣 0/1</a>'),
                ("VBD", '<a href="garment-fold.html#solver-newton">Newton 折衣 0/1</a> · <a href="coverage.html">斜面 / 布料</a> · <a href="pd-soft-materials.html#pd-experiments">柔性梁对照</a>'),
                ("PD", '<a href="pd-soft-materials.html">投影动力学 5 组柔性体对照（PD · PD-LBFGS · DiffPD）</a> · <a href="coverage.html">Newton Style3D</a>'),
                ("IPC", '<a href="garment-fold.html#solver-libuipc-v1">libuipc 1.0.0 折衣 0/1</a> · <a href="libuipc-fem-convergence.html">FEM 压痕与收敛</a>'),
            ]
            routes_aria = "主要求解器路线实测入口"
        else:
            solver_routes = [
                ("XPBD", '<a href="incline-latest.html">Newton incline 1/9†</a> · <a href="coverage.html">contact / cloth</a> · <a href="garment-fold.html#solver-raisim">RaiSim fold 0/1</a>'),
                ("VBD", '<a href="garment-fold.html#solver-newton">Newton fold 0/1</a> · <a href="coverage.html">incline / cloth</a> · <a href="pd-soft-materials.html#pd-experiments">beam comparison</a>'),
                ("PD", '<a href="pd-soft-materials.html">5 soft-material benchmarks (PD · PD-LBFGS · DiffPD)</a> · <a href="coverage.html">Newton Style3D</a>'),
                ("IPC", '<a href="garment-fold.html#solver-libuipc-v1">libuipc 1.0.0 fold 0/1</a> · <a href="libuipc-fem-convergence.html">FEM press &amp; convergence</a>'),
            ]
            routes_aria = "Measured solver-family routes"
        lines.append(f'    <dl class="home-solver-routes" aria-label="{routes_aria}">')
        for fam, desc in solver_routes:
            lines.append(f'      <div><dt>{fam}</dt><dd>{desc}</dd></div>')
        lines.append('    </dl>')
        cov_label = "完整矩阵" if zh else "Full matrix"
        tax_label = "求解器分层" if zh else "Solver taxonomy"
        fold_label = "折衣实测" if zh else "Garment fold"
        incline_label = "斜面逐例" if zh else "Incline cases"
        date_parts = (
            f'斜面 <time datetime="{checked}">{checked}</time>'
            + (f' · 折衣 <time datetime="{fold_updated}">{fold_updated}</time>' if fold_updated else "")
            if zh else
            f'Incline <time datetime="{checked}">{checked}</time>'
            + (f' · Fold <time datetime="{fold_updated}">{fold_updated}</time>' if fold_updated else "")
        )
        note = (
            f"单任务不代表总分 · ● 已测 · † 含无效 · {date_parts}"
            if zh else
            f"Not an overall rank · ● tested · † invalid · {date_parts}"
        )
        links = (
            f'<a href="coverage.html">{cov_label}</a> · '
            f'<a href="solver-taxonomy.html">{tax_label}</a> · '
            f'<a href="incline-latest.html">{incline_label}</a> · '
            f'<a href="garment-fold.html">{fold_label}</a>'
        )
        lines.extend([
            f'    <p><span>{note}</span> <span>{links}</span></p>',
            "  </aside>",
        ])
        return "\n".join(lines)
    route = "zh-cn" if zh else "en"
    base = f"https://huangkiki.github.io/Dexlab/{route}/latest/"
    links = " · ".join(f"[{label}]({base}{path})" for label, path in zip((ranking, details), paths))
    engine, version = ("引擎", "实测版本") if zh else ("Engine", "Tested version")
    entries = [f"| {engine} | {version} | {engine} | {version} |", "| --- | --- | --- | --- |"]
    for first, second in zip(versions[:5], versions[5:], strict=True):
        entries.append(f"| {first[0]} | {first[1]} | {second[0]} | {second[1]} |")
    return "\n".join([f"## {heading}", "", *entries, "", f"{coverage} {links}"])


def comparison_table(case, language, root, latest_incline):
    zh = language == "zh"
    if case["id"] == "incline":
        caption = (
            "固定配置的斜面九例排名"
            if zh
            else "Fixed configurations ranked on the nine incline cases"
        )
        headers = (
            ["名次与引擎配置", "总分", "静止", "滑动", "名义零摩擦"]
            if zh
            else ["Rank and configuration", "Score", "Static", "Sliding", "Nominal zero friction"]
        )
        rows = [
            ("MuJoCo", "3.15 · PGS / elliptic", [
                (0, "fail", False), (0, "fail", False), (3, "pass", False), (3, "fail", False),
            ]),
            ("SuperDex", "1.0 · Newton / AUTO / C1", [
                (2, "mixed", False), (3, "pass", False), (3, "pass", False), (8, "mixed", False),
            ]),
            ("Genesis", "1.4.3 · Newton / elliptic / Signorini", [
                (3, "pass", False), (3, "pass", False), (0, "fail", False), (6, "mixed", False),
            ]),
            ("Newton Physics", "1.6.1 · XPBD / 100 sweeps", [
                (1, "mixed", False), (0, "invalid", True), (0, "invalid", True), (1, "invalid", True),
            ]),
            ("PhysX", "5.9.0 · PGS / patch friction", [
                (3, "pass", False), (2, "mixed", True), (2, "mixed", False), (7, "mixed", True),
            ]),
            ("Drake", "1.57 · SAP / kLagged / hydroelastic", [
                (3, "pass", False), (0, "fail", False), (3, "pass", False), (6, "mixed", False),
            ]),
        ]
        rows.extend(incline_extension_rows(root))
        if latest_incline is not None:
            rows = list(latest_incline_rows(latest_incline, {row[0] for row in rows}))
            checked = latest_incline["results_updated_at"][:10]
            caption = f"最新版斜面九例排名（{checked}）" if zh else f"Latest stable incline results ({checked})"
        rows = ranked_incline_rows(rows)
        note = (
            "每通过一例得 1 分，满分 9 分，同分并列。† 表示含无效记录，仍计入分母并得 0 分。"
            if zh
            else "Each pass earns one point out of nine. Equal scores share a rank. † marks invalid records that count toward the denominator and earn zero points."
        )
        if latest_incline is not None and any(row["negative_control"] == "invalid" for row in latest_incline["profiles"]):
            note += (
                " Chaos 的禁碰撞对照在自由落体速度检查中判为无效，另行报告。"
                if zh else " The Chaos disabled-collision control was invalidated by the separate free-fall velocity check."
            )
    elif case["id"] == "normal":
        caption = "加载窗口的有效响应（合成目标 20 kN/m）" if zh else "Effective loaded-window response against the synthetic 20 kN/m target"
        headers = ["阶段", "实测响应", "目标或检查", "读法"] if zh else ["Stage", "Measured response", "Target or check", "Reading"]
        rows = [
            ("初始配置", "MuJoCo · 0.2 kg", [("≈80 kN/m", "plain"), ("20 kN/m", "plain"), ("未校准", "fail")]),
            ("校准后", "同一夹具与载荷", [("≈20 kN/m", "plain"), ("20 kN/m", "plain"), ("目标区间", "pass")]),
            ("直接迁移", "0.1 kg / 0.4 kg", [("10.01 / 40.04 kN/m", "plain"), ("20 kN/m", "plain"), ("迁移失败", "fail")]),
            ("质量补偿", "预声明规则", [("20.04 / 19.93 kN/m", "plain"), ("20 kN/m", "plain"), ("重新接近", "pass")]),
        ] if zh else [
            ("Initial", "MuJoCo · 0.2 kg", [("≈80 kN/m", "plain"), ("20 kN/m", "plain"), ("uncalibrated", "fail")]),
            ("Calibrated", "same fixture and load", [("≈20 kN/m", "plain"), ("20 kN/m", "plain"), ("target range", "pass")]),
            ("Direct transfer", "0.1 kg / 0.4 kg", [("10.01 / 40.04 kN/m", "plain"), ("20 kN/m", "plain"), ("transfer fails", "fail")]),
            ("Mass conversion", "predeclared rule", [("20.04 / 19.93 kN/m", "plain"), ("20 kN/m", "plain"), ("restored", "pass")]),
        ]
        note = ""
    elif case["id"] == "pinch":
        caption = "指关节驱动力限额与保持结果" if zh else "Finger-joint force limit and retention outcome"
        headers = ["力限额", "保持", "释放检查", "读法"] if zh else ["Force limit", "Retention", "Release check", "Reading"]
        rows = [
            ("0.2 N", "", [("滑脱", "plain"), ("无有效保持", "plain"), ("失败", "fail")]),
            ("0.4 N", "", [("滑脱", "plain"), ("无有效保持", "plain"), ("失败", "fail")]),
            ("0.8 N", "", [("保持", "plain"), ("完成释放", "plain"), ("通过", "pass")]),
            ("10 N", "", [("保持", "plain"), ("完成释放", "plain"), ("通过", "pass")]),
        ] if zh else [
            ("0.2 N", "", [("slips", "plain"), ("no valid hold", "plain"), ("fail", "fail")]),
            ("0.4 N", "", [("slips", "plain"), ("no valid hold", "plain"), ("fail", "fail")]),
            ("0.8 N", "", [("holds", "plain"), ("released", "plain"), ("pass", "pass")]),
            ("10 N", "", [("holds", "plain"), ("released", "plain"), ("pass", "pass")]),
        ]
        note = ""
    else:
        caption = "原版 2 ms 与 1 ms 的同动作对照" if zh else "Original 2 ms and 1 ms execution under the same actions"
        headers = ["指标", "原版 2 ms", "对照 1 ms", "读法"] if zh else ["Measure", "Original 2 ms", "1 ms control", "Reading"]
        rows = [
            ("留出原任务", "", [("10 / 10", "plain"), ("10 / 10", "plain"), ("无法区分", "mixed")]),
            ("物理诊断", "", [("5 / 10", "plain"), ("3 / 10", "plain"), ("退化", "fail")]),
            ("原生步进成本", "", [("2.239 s", "plain"), ("4.481 s", "plain"), ("约翻倍", "fail")]),
        ] if zh else [
            ("Heldout native task", "", [("10 / 10", "plain"), ("10 / 10", "plain"), ("not discriminating", "mixed")]),
            ("Physical screen", "", [("5 / 10", "plain"), ("3 / 10", "plain"), ("regression", "fail")]),
            ("Native stepping cost", "", [("2.239 s", "plain"), ("4.481 s", "plain"), ("≈2×", "fail")]),
        ]
        note = ""
    anchor = ' id="incline-results"' if case["id"] == "incline" else ""
    lines = ['<div class="comparison-matrix">', f"<table{anchor}>", f"<caption>{html.escape(caption)}</caption>", "<thead><tr>"]
    lines += [f'<th scope="col">{html.escape(h)}</th>' for h in headers]
    lines += ["</tr></thead>", "<tbody>"]
    for name, detail, cells in rows:
        label = f"<strong>{html.escape(name)}</strong>"
        if detail:
            label += f"<small>{html.escape(detail)}</small>"
        lines.append("<tr><th scope=\"row\">" + label + "</th>")
        for text, state in cells:
            cls = "matrix-result" if state != "plain" else ""
            value = f'<span class="{cls} {state}">{html.escape(text)}</span>' if cls else html.escape(text)
            lines.append(f"<td>{value}</td>")
        lines.append("</tr>")
    lines += ["</tbody>", "</table>", "</div>"]
    if note:
        lines += [f'<p class="matrix-note">{html.escape(note)}</p>']
    lines.append("")
    return "\n".join(lines)


def comparisons(index, experiences, language, root, latest_incline):
    zh = language == "zh"
    has_latest_incline = latest_incline is not None
    lines = [
        "# "
        + ("对比实验：从画面到判据" if zh else "Comparative experiments: from visible motion to criteria"),
        "",
        (
            "每个实验按同一顺序阅读：先看结论与判据，再看同条件的记录 GIF，随后用结果矩阵定位差异。最后才进入协议、解释和边界。"
            if zh
            else "Read every experiment in the same order: conclusion and criteria first, then the recorded GIF under shared conditions, then a result matrix that locates the differences. Protocols, explanation and limits follow."
        ),
        "",
        (
            "画面采用实物比例；微小变化看局部曲线。虚线是案例声明的解析／工程参照，并不代表真实材料测量。不同历史协议的结果不汇总为引擎排行榜。"
            if zh
            else "Replay geometry keeps physical proportions; inspect small changes in the curves. Dashed lines are the declared analytical/engineering references, not measured material truth. Historical protocols do not form a universal engine ranking."
        ),
        "",
    ]
    labels = [
        ("condition", "条件", "Conditions"),
        ("observation", "观察", "Observation"),
        ("explanation", "解释", "Explanation"),
        ("advice", "建议", "Advice"),
        ("boundary", "边界", "Limits"),
    ]
    for case in index["cases"]:
        row = next(e for e in experiences if e["id"] == case["experience_id"])
        lines += [
            f"({case['id']})=",
            "## " + case["title"][language],
            "",
            case["intro"][language],
            "",
            comparison_summary(case, row, language),
        ]
        if case["id"] == "incline":
            lines += [
                '<p><a href="#incline-results">十引擎斜面排名</a> · <a href="raisim-incline.html">RaiSim 九例与原始数据</a></p>'
                if zh else
                '<p><a href="#incline-results">Ten-engine incline ranking</a> · <a href="raisim-incline.html">RaiSim cases and native data</a></p>',
                "",
            ]
        lines += [
            replay_guide(case, language),
            replay_html(case, language),
            comparison_table(case, language, root, latest_incline),
        ]
        if case["id"] == "incline":
            if has_latest_incline:
                lines += [
                    "[最新版逐例结果和原始数据](incline-latest.md)" if zh
                    else "[Latest case results and native data](incline-latest.md)",
                    "",
                ]
            lines += [
                (
                    ("历史批次中，" if has_latest_incline else "")
                    + "评分器先核对状态与力的时间和数值，再评估运动是否达标。Chaos 三条滑动在状态与冲量的核对中超限。"
                    " {ref}`为什么判无效，查看首次越界和逐步对账 <incline-invalid-records>`。"
                    " 表中历史无效项另见 [Newton Physics 的位置与速度检查](https://github.com/huangkiki/Dexlab/blob/main/docs/newton-incline-results.zh-CN.md)"
                    " 和 [PhysX 的法向冲量方向检查](https://github.com/huangkiki/Dexlab/blob/main/docs/physx-incline-results.zh-CN.md)。"
                    if zh else
                    ("In the historical batch, the scorer" if has_latest_incline else "The scorer")
                    + " checks the timing and numerical agreement of state and force before evaluating motion against the limits. "
                    "The three Chaos sliding records exceeded that consistency limit. {ref}`Why they were invalid, including the first step over the limit <incline-invalid-records>`. "
                    "For historical rows, see [Newton Physics position and velocity checks](https://github.com/huangkiki/Dexlab/blob/main/docs/newton-incline-results.md) "
                    "and [PhysX normal-impulse direction checks](https://github.com/huangkiki/Dexlab/blob/main/docs/physx-incline-results.md)."
                ),
                "",
                (
                    ("历史 " if has_latest_incline else "")
                    + "GIF 展示原六引擎回放。十引擎曲线使用同一 1 ms 工况，点线标记数值记录无效。"
                    if zh else
                    ("The historical GIF" if has_latest_incline else "The GIF")
                    + " shows the original six-engine replay. The ten-engine curves use the same 1 ms conditions. Dotted lines mark invalid records."
                ),
                "",
                (
                    "```{raw} html\n"
                    '<p><a href="_static/incline-extension/static-1ms-curves.zh.svg">静止曲线</a> · '
                    '<a href="_static/incline-extension/sliding-1ms-curves.zh.svg">滑动曲线</a> · '
                    '<a href="_static/incline-extension/frictionless-1ms-curves.zh.svg">名义零摩擦曲线</a></p>\n'
                    "```\n\n[RaiSim 九例与原始数据](raisim-incline.md) · [Chaos、Bullet、SOFA 的报告与原始数据](incline-extension.md)"
                    if zh else
                    "```{raw} html\n"
                    '<p><a href="_static/incline-extension/static-1ms-curves.svg">Static curves</a> · '
                    '<a href="_static/incline-extension/sliding-1ms-curves.svg">Sliding curves</a> · '
                    '<a href="_static/incline-extension/frictionless-1ms-curves.svg">Nominal-zero-friction curves</a></p>\n'
                    "```\n\n[RaiSim's nine cases and native data](raisim-incline.md) · [Chaos, Bullet and SOFA reports and native data](incline-extension.md)"
                ),
                "",
            ]
        for key, z, e in labels:
            lines += ["**" + (z if zh else e) + "：** " + row[language][key], ""]
        for key in ("selection", "reference", "parameters"):
            if key in case:
                lines += [case[key][language], ""]
        lines += [
            ("**证据与全部配置：** " if zh else "**Evidence and all configurations:** ")
            + re.sub(
                r"\(([^)]+)\.html(?:#([^)]+))?\)",
                lambda m: (
                    "(" + m[2] + ")"
                    if m[2] in ("mass-size-transfer", "transient-cost")
                    else "(" + m[1] + ".md)"
                ),
                case["evidence"][language],
            ),
            "",
        ]
        if case["id"] == "normal":
            lines += [
                "![Response and cost](../../evidence/response-cost-v1.png)",
                "",
                "![Mass / size transfer failures](../../evidence/contact-transfer-v1.png)",
                "",
            ]
    return "\n".join(lines)


def update(root=ROOT, check_only=False):
    manifest = json.loads((root / "docs/research-experiences.json").read_text())
    index = check(root)
    stale = []

    def save(path, content):
        old = path.read_text() if path.exists() else ""
        if content != old:
            stale.append(str(path.relative_to(root)))
            if not check_only:
                path.write_text(content)

    def replace_block(path, markers, content):
        text = path.read_text()
        start, end = markers
        if text.count(start) != 1 or text.count(end) != 1:
            raise ValueError(f"Expected one generated marker pair in {path}")
        before, rest = text.split(start)
        _, after = rest.split(end)
        save(path, before + start + "\n" + content + "\n" + end + after)

    latest = json.loads((root / "docs/evidence/incline-latest/summary.json").read_text())
    retests = json.loads((root / "docs/evidence/history-retests/summary.json").read_text())
    latest = incline_with_retests(latest, retests)
    for lang, readme in (("zh", "README.zh-CN.md"), ("en", "README.md")):
        readme_summary = stable_engine_summary(latest, lang, website=False, root=root)
        home_summary = stable_engine_summary(latest, lang, website=True, root=root)
        replace_block(root / readme, ENGINE_MARKERS, f"\n{readme_summary}\n")
        replace_block(root / f"docs/site/{lang}/index.md", ENGINE_MARKERS, home_summary)
        replace_block(root / f"docs/site/{lang}/experiments.md", MARKERS,
                      catalogue(index, lang, latest, retests))
        save(
            root / f"docs/site/{lang}/visual-comparisons.md",
            comparisons(index, manifest["experiences"], lang, root, latest),
        )
    if check_only and stale:
        raise ValueError("Stale visual pages: " + ", ".join(stale))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    update(check_only=args.check)
