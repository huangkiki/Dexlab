"""Render the seven-engine garment-fold evidence comparison as static SVG."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from html import escape
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "docs/evidence/garment-fold"
ENGINE_ORDER = (
    "mujoco",
    "newton",
    "superdex",
    "sofa",
    "libuipc",
    "bullet",
    "raisim",
)
ENGINE_NAMES = {
    "mujoco": "MuJoCo 4.0.1",
    "newton": "Newton Physics 1.8.0",
    "superdex": "SuperDex 1.0.1",
    "sofa": "SOFA 26.06.00",
    "libuipc": "libuipc 0.0.30",
    "bullet": "Bullet 3.25",
    "raisim": "RaiSim 2.19.0",
}

COPY = {
    "zh-CN": {
        "title": "七引擎同条件时序",
        "description": (
            "七行分别表示一个引擎。横轴为 0 到 4.5 秒；圆点为下摆抬起和下摆越线，"
            "三角为桌面穿透，菱形为布面自交，叉号为求解中止。右侧是末态验收与关键量。"
        ),
        "mobile_legend": (
            "圆点：抬起／越线 · 三角：穿桌",
            "菱形：自交 · 叉号：中止",
        ),
        "lift": "抬起",
        "carry": "越线",
        "table": "穿桌",
        "surface": "自交",
        "abort": "中止",
        "release": "3.0 s 撤辅助力",
        "pass": "通过",
        "fail": "失败",
        "invalid": "无效",
        "legend": "事件：",
        "source": "源：pilot.json · expanded.json；按逻辑步时间生成，不是几何回放。",
        "outcomes": {
            "mujoco": "5.34 mm",
            "newton": "295.34 mm",
            "superdex": "2.986 s 中止",
            "sofa": "0.389 s 穿桌",
            "libuipc": "53.12 mm",
            "bullet": "0% 折区质量",
            "raisim": "383 对自交",
        },
    },
    "en": {
        "title": "Seven engines on one timeline",
        "description": (
            "Seven rows, 0–4.5 s. Circles: lift/carry. Triangles: table. "
            "Diamonds: self-intersection. Crosses: abort."
        ),
        "mobile_legend": (
            "Circles: lift/carry · Triangles: table",
            "Diamonds: intersection · Crosses: abort",
        ),
        "lift": "lift",
        "carry": "carry",
        "table": "table",
        "surface": "surface",
        "abort": "abort",
        "release": "3.0 s assist removed",
        "pass": "PASS",
        "fail": "FAIL",
        "invalid": "INVALID",
        "legend": "Events:",
        "source": (
            "Source: pilot.json · expanded.json. Logical-step times; not a geometry replay."
        ),
        "outcomes": {
            "mujoco": "5.34 mm",
            "newton": "295.34 mm",
            "superdex": "2.986 s abort",
            "sofa": "0.389 s table",
            "libuipc": "53.12 mm",
            "bullet": "0% folded mass",
            "raisim": "383 crossing pairs",
        },
    },
}


@dataclass(frozen=True)
class EngineEvidence:
    key: str
    status: str
    lift_s: float | None
    carry_s: float | None
    table_s: float | None
    surface_s: float | None
    abort_s: float | None
    outcome: str


def _load_cases() -> dict[str, dict]:
    cases = {}
    for filename in ("pilot.json", "expanded.json"):
        payload = json.loads((EVIDENCE_DIR / filename).read_text(encoding="utf-8"))
        cases.update(payload["cases"])
    return cases


def _event_time(
    events: dict,
    chronology: dict,
    event_name: str,
) -> float | None:
    value = events.get(event_name)
    if value is not None:
        return float(value)
    chronology_name = {
        "first_hem_lift_s": "first_hem_lift",
        "first_hem_over_chest_s": "first_carry",
        "first_table_depth_violation_s": "first_table_violation",
        "first_sampled_surface_violation_s": "first_sampled_surface_violation",
    }[event_name]
    value = chronology.get(chronology_name, {}).get("time_s")
    return None if value is None else float(value)


def _extract_engine(key: str, case: dict, outcome: str) -> EngineEvidence:
    run = case["runs"]["fold"]
    audit = run.get("requirement_audit") or run.get("score") or {}
    events = audit.get("events", {})
    chronology = run.get("chronology", {})
    if audit.get("valid") is False or audit.get("failure"):
        status = "invalid"
    elif audit.get("passed") is True:
        status = "pass"
    else:
        status = "fail"

    abort_s = None
    if audit.get("failure"):
        abort_s = float(audit.get("last_state_s", run["observations"] / 1000))
    return EngineEvidence(
        key=key,
        status=status,
        lift_s=_event_time(events, chronology, "first_hem_lift_s"),
        carry_s=_event_time(events, chronology, "first_hem_over_chest_s"),
        table_s=_event_time(events, chronology, "first_table_depth_violation_s"),
        surface_s=_event_time(events, chronology, "first_sampled_surface_violation_s"),
        abort_s=abort_s,
        outcome=outcome,
    )


def _text(
    x: float,
    y: float,
    value: str,
    *,
    css_class: str = "label",
    anchor: str = "start",
) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" class="{css_class}" '
        f'text-anchor="{anchor}">{escape(value)}</text>'
    )


def _marker(
    kind: str,
    x: float,
    y: float,
    time_s: float,
    label: str,
) -> str:
    if kind == "table":
        shape = (
            f'<path d="M{x:.1f} {y - 6:.1f} L{x + 6:.1f} {y + 5:.1f} '
            f'L{x - 6:.1f} {y + 5:.1f} Z" class="table-marker"/>'
        )
    elif kind == "surface":
        shape = (
            f'<path d="M{x:.1f} {y - 7:.1f} L{x + 7:.1f} {y:.1f} '
            f'L{x:.1f} {y + 7:.1f} L{x - 7:.1f} {y:.1f} Z" class="surface-marker"/>'
        )
    elif kind == "abort":
        shape = (
            f'<path d="M{x - 5:.1f} {y - 5:.1f} L{x + 5:.1f} {y + 5:.1f} '
            f'M{x + 5:.1f} {y - 5:.1f} L{x - 5:.1f} {y + 5:.1f}" class="abort-marker"/>'
        )
    else:
        shape = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" class="stage-marker"/>'
    return (
        f"{shape}<title>{escape(label)} · {time_s:.3f} s</title>"
    )


def _render_row(engine: EngineEvidence, row: int, language: str) -> list[str]:
    copy = COPY[language]
    x0, x1 = 205.0, 718.0
    row_top = 126.0 + row * 82.0
    baseline = row_top + 48.0
    duration = 4.5

    def x_at(time_s: float) -> float:
        return x0 + (x1 - x0) * max(0.0, min(duration, time_s)) / duration

    status_class = engine.status
    parts = [
        f'<g class="engine-row" role="group" aria-label="{escape(ENGINE_NAMES[engine.key])}">',
        f'<rect x="12" y="{row_top:.1f}" width="916" height="72" rx="10" '
        f'class="row-bg {"alternate" if row % 2 else ""}"/>',
        _text(28, row_top + 29, ENGINE_NAMES[engine.key], css_class="engine-name"),
        _text(28, row_top + 50, copy[engine.status], css_class=f"status {status_class}"),
        f'<line x1="{x0}" y1="{baseline}" x2="{x1}" y2="{baseline}" class="timeline"/>',
        f'<rect x="{x_at(0.5):.1f}" y="{baseline - 5:.1f}" '
        f'width="{x_at(3.0) - x_at(0.5):.1f}" height="10" rx="5" class="drive-band"/>',
        f'<line x1="{x_at(3.0):.1f}" y1="{row_top + 16:.1f}" '
        f'x2="{x_at(3.0):.1f}" y2="{row_top + 63:.1f}" class="release-line"/>',
        _text(x_at(3.0), row_top + 14, copy["release"], css_class="release-label", anchor="middle"),
        _text(x0, row_top + 68, "0", css_class="tick", anchor="middle"),
        _text(x_at(2.0), row_top + 68, "2.0", css_class="tick", anchor="middle"),
        _text(x_at(4.5), row_top + 68, "4.5 s", css_class="tick", anchor="middle"),
    ]
    for kind, time_s, label in (
        ("lift", engine.lift_s, copy["lift"]),
        ("carry", engine.carry_s, copy["carry"]),
        ("table", engine.table_s, copy["table"]),
        ("surface", engine.surface_s, copy["surface"]),
        ("abort", engine.abort_s, copy["abort"]),
    ):
        if time_s is not None:
            parts.append(_marker(kind, x_at(time_s), baseline, time_s, label))

    parts.extend(
        [
            f'<rect x="748" y="{row_top + 16:.1f}" width="164" height="40" rx="7" '
            f'class="outcome-box {status_class}"/>',
            _text(
                830,
                row_top + 34,
                copy[engine.status],
                css_class=f"outcome-status {status_class}",
                anchor="middle",
            ),
            _text(
                830,
                row_top + 50,
                engine.outcome,
                css_class="outcome-value",
                anchor="middle",
            ),
            "</g>",
        ]
    )
    return parts


def _render_mobile_row(engine: EngineEvidence, row: int, language: str) -> list[str]:
    copy = COPY[language]
    x0, x1 = 22.0, 398.0
    row_top = 88.0 + row * 102.0
    baseline = row_top + 50.0
    duration = 4.5

    def x_at(time_s: float) -> float:
        return x0 + (x1 - x0) * max(0.0, min(duration, time_s)) / duration

    parts = [
        f'<g class="engine-row" role="group" aria-label="{escape(ENGINE_NAMES[engine.key])}">',
        f'<rect x="8" y="{row_top:.1f}" width="404" height="92" rx="9" '
        f'class="row-bg {"alternate" if row % 2 else ""}"/>',
        _text(18, row_top + 24, ENGINE_NAMES[engine.key], css_class="engine-name"),
        _text(
            402,
            row_top + 24,
            copy[engine.status],
            css_class=f"status {engine.status}",
            anchor="end",
        ),
        f'<line x1="{x0}" y1="{baseline}" x2="{x1}" y2="{baseline}" class="timeline"/>',
        f'<rect x="{x_at(0.5):.1f}" y="{baseline - 4:.1f}" '
        f'width="{x_at(3.0) - x_at(0.5):.1f}" height="8" rx="4" class="drive-band"/>',
        f'<line x1="{x_at(3.0):.1f}" y1="{row_top + 30:.1f}" '
        f'x2="{x_at(3.0):.1f}" y2="{row_top + 63:.1f}" class="release-line"/>',
        _text(x_at(3.0), row_top + 30, "3.0 s", css_class="tick", anchor="middle"),
        _text(x0, row_top + 66, "0", css_class="tick", anchor="middle"),
        _text(x_at(2.0), row_top + 66, "2.0", css_class="tick", anchor="middle"),
        _text(x1, row_top + 66, "4.5 s", css_class="tick", anchor="end"),
        _text(18, row_top + 84, engine.outcome, css_class="outcome-mobile"),
    ]
    for kind, time_s, label in (
        ("lift", engine.lift_s, copy["lift"]),
        ("carry", engine.carry_s, copy["carry"]),
        ("table", engine.table_s, copy["table"]),
        ("surface", engine.surface_s, copy["surface"]),
        ("abort", engine.abort_s, copy["abort"]),
    ):
        if time_s is not None:
            parts.append(_marker(kind, x_at(time_s), baseline, time_s, label))
    parts.append("</g>")
    return parts


def _svg_style() -> list[str]:
    return [
        "<style>",
        "text{font-family:'Noto Sans CJK SC','Source Han Sans SC','PingFang SC',"
        "ui-sans-serif,sans-serif;fill:#242925}",
        ".title{font-size:24px;font-weight:700}.subtitle{font-size:12px;fill:#6a746c}",
        ".row-bg{fill:transparent}.row-bg.alternate{fill:#f5f2eb}",
        ".engine-name{font-size:16px;font-weight:650}",
        ".status{font-size:10px;font-weight:700;letter-spacing:.08em}",
        ".status.pass{fill:#2f6f52}.status.fail,.status.invalid{fill:#b64c37}",
        ".timeline{stroke:#d8d6cf;stroke-width:2}",
        ".drive-band{fill:#dfeae2}",
        ".release-line{stroke:#242925;stroke-width:1;stroke-dasharray:3 3}",
        ".release-label,.tick{font-size:10px;fill:#6a746c}",
        ".stage-marker{fill:#fbf9f4;stroke:#2f6f52;stroke-width:2}",
        ".table-marker{fill:#b64c37}.surface-marker{fill:#b77a2a}",
        ".abort-marker{stroke:#b64c37;stroke-width:2.5}",
        ".outcome-box{fill:#eef4ef;stroke:#c8dbce}.outcome-box.fail,.outcome-box.invalid{"
        "fill:#f8ece8;stroke:#e5c5bc}",
        ".outcome-status{font-size:11px;font-weight:750;letter-spacing:.08em}",
        ".outcome-status.pass{fill:#2f6f52}.outcome-status.fail,"
        ".outcome-status.invalid{fill:#b64c37}",
        ".outcome-value{font-size:13px;font-weight:650}",
        ".outcome-mobile{font-size:11px;font-weight:650;fill:#6a746c}",
        ".legend{font-size:11px;fill:#6a746c}.source{font-size:11px;fill:#6a746c}",
        "</style>",
    ]


def render_svg(language: str, cases: dict[str, dict]) -> str:
    if language not in COPY:
        raise ValueError(f"Unsupported language: {language}")
    copy = COPY[language]
    evidence = [
        _extract_engine(key, cases[key], copy["outcomes"][key])
        for key in ENGINE_ORDER
    ]
    legend_y = 99
    footer_y = 126 + len(evidence) * 82 + 22
    height = footer_y + 26
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="940" height="{height}" '
            f'viewBox="0 0 940 {height}" role="img" aria-labelledby="title desc">'
        ),
        *_svg_style(),
        f'<title id="title">{escape(copy["title"])}</title>',
        f'<desc id="desc">{escape(copy["description"])}</desc>',
        '<rect width="100%" height="100%" fill="#fbf9f4"/>',
        _text(24, 34, copy["title"], css_class="title"),
        _text(24, 54, copy["description"], css_class="subtitle"),
        _text(24, legend_y, copy["legend"], css_class="legend"),
        f'<circle cx="78" cy="{legend_y - 4}" r="4.5" class="stage-marker"/>',
        _text(88, legend_y, copy["lift"], css_class="legend"),
        f'<circle cx="133" cy="{legend_y - 4}" r="4.5" class="stage-marker"/>',
        _text(143, legend_y, copy["carry"], css_class="legend"),
        f'<path d="M210 {legend_y - 10} L216 {legend_y + 1} L204 {legend_y + 1} Z" '
        'class="table-marker"/>',
        _text(224, legend_y, copy["table"], css_class="legend"),
        f'<path d="M267 {legend_y - 11} L274 {legend_y - 4} L267 {legend_y + 3} '
        f'L260 {legend_y - 4} Z" class="surface-marker"/>',
        _text(282, legend_y, copy["surface"], css_class="legend"),
        f'<path d="M330 {legend_y - 10} L340 {legend_y} M340 {legend_y - 10} '
        f'L330 {legend_y}" class="abort-marker"/>',
        _text(348, legend_y, copy["abort"], css_class="legend"),
    ]
    for row, engine in enumerate(evidence):
        lines.extend(_render_row(engine, row, language))
    lines.extend(
        [
            f'<line x1="24" y1="{footer_y - 10}" x2="916" y2="{footer_y - 10}" class="timeline"/>',
            _text(24, footer_y + 8, copy["source"], css_class="source"),
            "</svg>",
        ]
    )
    return "\n".join(lines) + "\n"


def render_mobile_svg(language: str, cases: dict[str, dict]) -> str:
    if language not in COPY:
        raise ValueError(f"Unsupported language: {language}")
    copy = COPY[language]
    evidence = [
        _extract_engine(key, cases[key], copy["outcomes"][key])
        for key in ENGINE_ORDER
    ]
    footer_y = 88 + len(evidence) * 102 + 4
    height = footer_y + 28
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="420" height="{height}" '
            f'viewBox="0 0 420 {height}" role="img" aria-labelledby="title desc">'
        ),
        *_svg_style(),
        f'<title id="title">{escape(copy["title"])}</title>',
        f'<desc id="desc">{escape(copy["description"])}</desc>',
        '<rect width="420" height="100%" fill="#fbf9f4"/>',
        _text(16, 28, copy["title"], css_class="title"),
        _text(16, 48, copy["mobile_legend"][0], css_class="subtitle"),
        _text(16, 64, copy["mobile_legend"][1], css_class="subtitle"),
    ]
    for row, engine in enumerate(evidence):
        lines.extend(_render_mobile_row(engine, row, language))
    lines.extend(
        [
            f'<line x1="16" y1="{footer_y}" x2="404" y2="{footer_y}" class="timeline"/>',
            _text(16, footer_y + 18, copy["source"], css_class="source"),
            "</svg>",
        ]
    )
    return "\n".join(lines) + "\n"


def _expected_outputs() -> dict[Path, str]:
    cases = _load_cases()
    outputs = {}
    for language in COPY:
        outputs[EVIDENCE_DIR / f"engine-comparison.{language}.svg"] = render_svg(
            language,
            cases,
        )
        outputs[EVIDENCE_DIR / f"engine-comparison-mobile.{language}.svg"] = (
            render_mobile_svg(language, cases)
        )
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Fail when checked-in comparison SVGs differ from the evidence ledgers.",
    )
    args = parser.parse_args()

    changed = []
    for path, content in _expected_outputs().items():
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                changed.append(path)
            continue
        path.write_text(content, encoding="utf-8")
    if changed:
        raise SystemExit(
            "Garment-fold comparison is stale: "
            + ", ".join(str(path.relative_to(ROOT)) for path in changed)
        )


if __name__ == "__main__":
    main()
