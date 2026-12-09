"""Synchronize versioned research decisions from Discussions into GitHub Issues.

The Discussion owns the machine-readable decision block. This module validates
that contract, maintains one Triage umbrella issue per Discussion, and can
promote a selected candidate into a linked execution issue. It never grants
``auto:approved``.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

OWNER = "huangkiki"
REPO = f"{OWNER}/Dexlab"
PROJECT_NUMBER = 4
INTAKE_VERSION = 1
INTAKE_START = "<!-- dexlab-intake:v1:start -->"
INTAKE_END = "<!-- dexlab-intake:v1:end -->"
NON_EXECUTABLE_MARKER = "<!-- dexlab-intake-non-executable:v1 -->"
TRIAGE_STATUS = "Triage"
TODO_STATUS = "Todo"
DECISIONS = {"adopt-existing", "pilot", "experiment", "watch", "reject"}
CANDIDATE_KINDS = {"experiment", "enhancement", "bug", "documentation", "infrastructure"}
PRIORITIES = {"P0", "P1", "P2"}
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{2,63}")
BLOCK_RE = re.compile(
    re.escape(INTAKE_START) + r"\s*```json\s*(.*?)\s*```\s*" + re.escape(INTAKE_END),
    re.DOTALL,
)
MARKER_RE = re.compile(r"<!-- dexlab-intake-issue:v1 discussion=(\d+) slug=([a-z0-9-]+) -->")


class IntakeError(ValueError):
    """A malformed or non-idempotent research-intake operation."""


def run(*args: str, input: str | None = None) -> str:
    return subprocess.run(
        args, check=True, text=True, input=input, stdout=subprocess.PIPE
    ).stdout.strip()


def gh_json(*args: str) -> Any:
    return json.loads(run("gh", *args, "--repo", REPO))


def graphql(query: str) -> dict[str, Any]:
    return json.loads(run("gh", "api", "graphql", "-f", f"query={query}"))["data"]


def _nonempty(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise IntakeError(f"{field} must be a nonempty string")
    return value.strip()


def _str_list(value: Any, field: str, *, required: bool = True) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise IntakeError(f"{field} must be a list of nonempty strings")
    items = [x.strip() for x in value]
    if required and not items:
        raise IntakeError(f"{field} must not be empty")
    return items


def _check_relpath(value: str, field: str) -> None:
    if Path(value).is_absolute() or ".." in Path(value).parts or value.startswith(("/", "~")):
        raise IntakeError(f"{field} must use repository-relative paths: {value}")


def _trusted_author(record: dict[str, Any]) -> bool:
    author = record.get("author")
    if author is None:
        return True  # Offline unit-test fixture without author metadata.
    login = author.get("login", "") if isinstance(author, dict) else str(author)
    return login.lower() == OWNER.lower()


def parse_discussion_body(body: str, discussion: int) -> dict[str, Any]:
    """Extract and strictly validate the single intake block in a Discussion."""
    if body.count(INTAKE_START) != 1 or body.count(INTAKE_END) != 1:
        raise IntakeError("Discussion must contain exactly one dexlab-intake:v1 block")
    matches = BLOCK_RE.findall(body)
    if len(matches) != 1:
        raise IntakeError("Intake markers must wrap exactly one fenced json block")
    try:
        payload = json.loads(matches[0])
    except json.JSONDecodeError as error:
        raise IntakeError(f"Invalid intake JSON: {error}") from error
    return validate_payload(payload, discussion)


def validate_payload(payload: Any, discussion: int) -> dict[str, Any]:
    """Validate the public intake schema without inventing missing research choices."""
    if not isinstance(payload, dict):
        raise IntakeError("Intake payload must be an object")
    required = {
        "schema_version", "discussion", "slug", "title", "decision",
        "summary", "current_work_impact", "candidates",
    }
    if missing := sorted(required - set(payload)):
        raise IntakeError("Missing intake fields: " + ", ".join(missing))
    if type(payload["schema_version"]) is not int or payload["schema_version"] != INTAKE_VERSION:
        raise IntakeError(f"schema_version must be {INTAKE_VERSION}")
    if type(payload["discussion"]) is not int or payload["discussion"] != discussion:
        raise IntakeError("discussion must match the Discussion being imported")
    slug = _nonempty(payload["slug"], "slug")
    if not SLUG.fullmatch(slug):
        raise IntakeError("slug must contain 3-64 lowercase letters, digits or hyphens")
    title = _nonempty(payload["title"], "title")
    if len(title) > 120:
        raise IntakeError("title must be at most 120 characters")
    decision = _nonempty(payload["decision"], "decision")
    if decision not in DECISIONS:
        raise IntakeError("decision must be one of: " + ", ".join(sorted(DECISIONS)))
    summary = _nonempty(payload["summary"], "summary")
    impact = _nonempty(payload["current_work_impact"], "current_work_impact")
    candidates = payload["candidates"]
    if not isinstance(candidates, list):
        raise IntakeError("candidates must be a list")
    if decision in {"watch", "reject"} and candidates:
        raise IntakeError("watch/reject decisions must not contain executable candidates")
    if decision not in {"watch", "reject"} and not candidates:
        raise IntakeError("actionable decisions require at least one candidate")

    seen: set[str] = set()
    normalized: list[dict[str, Any]] = []
    cand_req = {"slug", "kind", "goal", "entrypoints", "first_slice", "acceptance", "depends_on", "non_goals"}
    for i, cand in enumerate(candidates):
        p = f"candidates[{i}]"
        if not isinstance(cand, dict):
            raise IntakeError(f"{p} must be an object")
        if missing := sorted(cand_req - set(cand)):
            raise IntakeError(f"{p} is missing: " + ", ".join(missing))
        cslug = _nonempty(cand["slug"], f"{p}.slug")
        if not SLUG.fullmatch(cslug) or cslug in seen:
            raise IntakeError(f"{p}.slug must be unique and URL-safe")
        seen.add(cslug)
        kind = _nonempty(cand["kind"], f"{p}.kind")
        if kind not in CANDIDATE_KINDS:
            raise IntakeError(f"{p}.kind must be one of: " + ", ".join(sorted(CANDIDATE_KINDS)))
        entrypoints = _str_list(cand["entrypoints"], f"{p}.entrypoints")
        for ep in entrypoints:
            _check_relpath(ep, f"{p}.entrypoints")
        deps = cand["depends_on"]
        if (not isinstance(deps, list) or any(type(n) is not int or n <= 0 for n in deps)
                or len(set(deps)) != len(deps)):
            raise IntakeError(f"{p}.depends_on must contain unique positive Issue numbers")
        target = cand.get("target_issue")
        if target is not None and (type(target) is not int or target <= 0):
            raise IntakeError(f"{p}.target_issue must be a positive Issue number")
        entry: dict[str, Any] = {
            "slug": cslug, "kind": kind, "goal": _nonempty(cand["goal"], f"{p}.goal"),
            "entrypoints": entrypoints, "first_slice": _nonempty(cand["first_slice"], f"{p}.first_slice"),
            "acceptance": _str_list(cand["acceptance"], f"{p}.acceptance"),
            "depends_on": deps, "non_goals": _str_list(cand["non_goals"], f"{p}.non_goals", required=False),
        }
        if target is not None:
            entry["target_issue"] = target
        normalized.append(entry)
    return {
        "schema_version": INTAKE_VERSION, "discussion": discussion, "slug": slug,
        "title": title, "decision": decision, "summary": summary,
        "current_work_impact": impact, "candidates": normalized,
    }


def load_discussion(number: int) -> dict[str, Any]:
    if type(number) is not int or number <= 0:
        raise IntakeError("Discussion number must be positive")
    data = graphql(f"""
query {{
  repository(owner: "{OWNER}", name: "Dexlab") {{
    discussion(number: {number}) {{
      id number title body url author {{ login }}
      comments(first: 100) {{ totalCount nodes {{ body }} }}
    }}
  }}
}}""")
    disc = (data.get("repository") or {}).get("discussion")
    if not disc:
        raise IntakeError(f"Discussion #{number} was not found")
    if disc["number"] != number:
        raise IntakeError("Discussion identity changed during lookup")
    if not _trusted_author(disc):
        raise IntakeError(f"Discussion #{number} author is not trusted ({OWNER})")
    return disc


def _umbrella_marker(payload: dict[str, Any]) -> str:
    return f"<!-- dexlab-intake-issue:v1 discussion={payload['discussion']} slug={payload['slug']} -->"


def _child_marker(umbrella: int, payload: dict[str, Any], candidate: dict[str, Any]) -> str:
    return f"<!-- dexlab-intake-child:v1 umbrella={umbrella} discussion={payload['discussion']} slice={candidate['slug']} -->"


def _link_marker(discussion: int, slug: str) -> str:
    return f"<!-- dexlab-intake-link:v1 discussion={discussion} slug={slug} -->"


def _bullets(values: list[str], empty: str = "none", indent: str = "") -> str:
    return "\n".join(f"{indent}- {v}" for v in values) if values else f"{indent}- {empty}"


def render_umbrella(payload: dict[str, Any], discussion_url: str) -> str:
    slices = [
        f"### {i}. `{c['slug']}`\n\n"
        f"- Type: `{c['kind']}`\n- Goal: {c['goal']}\n- First slice: {c['first_slice']}\n"
        f"- Entry points:\n{_bullets(c['entrypoints'], indent='  ')}\n"
        f"- Acceptance:\n{_bullets(c['acceptance'], indent='  ')}\n"
        f"- Dependencies: {', '.join(f'#{n}' for n in c['depends_on']) or 'none'}\n"
        f"- Explicit non-goals:\n{_bullets(c['non_goals'], indent='  ')}\n"
        for i, c in enumerate(payload["candidates"], 1)
    ]
    return (
        f"{_umbrella_marker(payload)}\n{NON_EXECUTABLE_MARKER}\n"
        f"## Research source / 研究来源\n\n"
        f"- Discussion #{payload['discussion']}: {discussion_url}\n"
        f"- Decision: `{payload['decision']}`\n- Summary: {payload['summary']}\n\n"
        f"## Candidate slices / 候选切片\n\n{''.join(slices)}"
        f"## Planning impact / 开发计划影响\n\n{payload['current_work_impact']}\n\n"
        f"This umbrella issue is a Triage container. It is not authorized for execution\n"
        f"without a promoted child issue and a separate `auto:approved` label.\n\n"
        f"## Dependencies / 依赖\n\nDepends on: none\n"
    )


def render_child(
    payload: dict[str, Any], candidate: dict[str, Any], umbrella: int, discussion_url: str,
) -> str:
    deps = ", ".join(f"#{n}" for n in candidate["depends_on"]) or "none"
    return (
        f"{_child_marker(umbrella, payload, candidate)}\n"
        f"## Problem and evidence / 问题与证据\n\n"
        f"- Parent intake: #{umbrella}\n- Source Discussion: {discussion_url}\n"
        f"- Decision: `{payload['decision']}`\n- Goal: {candidate['goal']}\n\n"
        f"## Deliverable and exclusions / 交付与范围外内容\n\n"
        f"**First slice:** {candidate['first_slice']}\n\n"
        f"**Entry points:**\n{_bullets(candidate['entrypoints'])}\n\n"
        f"**Explicit non-goals:**\n{_bullets(candidate['non_goals'])}\n\n"
        f"## Acceptance and commands / 验收与命令\n\n{_bullets(candidate['acceptance'])}\n\n"
        f"Suggested validation entrypoint (adjust `--test` / `--backend` to match modified files):\n"
        f"```bash\npython3 scripts/autoresearch.py check . --base origin/main\n```\n\n"
        f"## Dependencies / 依赖\n\nDepends on: {deps}\n\n"
        f"## Resources and blockers / 资源与阻塞\n\n"
        f"Use only the resources already permitted by the parent intake and the current\n"
        f"execution record. Promotion does not grant execution authorization.\n"
    )


def _find_issue(marker: str) -> dict[str, Any] | None:
    """Locate the unique owner-authored intake issue via O(1) GraphQL search (no 1000-item cliff)."""
    term = marker.removeprefix("<!-- ").removesuffix(" -->")
    search_q = f'repo:{REPO} is:issue author:{OWNER} in:body "{term}"'
    data = graphql(f"""
query {{
  search(type: ISSUE, query: {json.dumps(search_q)}, first: 20) {{
    issueCount
    nodes {{
      ... on Issue {{
        number state title body url
        author {{ login }}
        labels(first: 20) {{ nodes {{ name }} }}
      }}
    }}
  }}
}}""")
    search = data.get("search") or {}
    if search.get("issueCount", 0) > 20:
        raise IntakeError(f"Ambiguous intake marker search overflow: {marker}")
    matches = [
        {**node, "labels": (node.get("labels") or {}).get("nodes", [])}
        for node in search.get("nodes", [])
        if node and marker in node.get("body", "") and _trusted_author(node)
    ]
    if len(matches) > 1:
        raise IntakeError(f"Multiple Issues contain the same intake marker: {marker}")
    return matches[0] if matches else None


def _project_context(status: str) -> dict[str, str]:
    data = graphql(f"""
query {{
  user(login: "{OWNER}") {{
    projectV2(number: {PROJECT_NUMBER}) {{
      id fields(first: 50) {{
        nodes {{ ... on ProjectV2SingleSelectField {{ id name options {{ id name }} }} }}
      }}
    }}
  }}
}}""")
    project = (data.get("user") or {}).get("projectV2")
    if not project:
        raise IntakeError(f"Project {PROJECT_NUMBER} was not found")
    field = next((f for f in project["fields"]["nodes"] if f and f.get("name") == "Status"), None)
    opt = next((o for o in field.get("options", []) if o["name"] == status), None) if field else None
    if not field or not opt:
        raise IntakeError(f"Project {PROJECT_NUMBER} has no Status option {status!r}")
    return {"project_id": project["id"], "field_id": field["id"], "option_id": opt["id"]}


def _project_item(url: str) -> dict[str, Any] | None:
    """Direct GraphQL lookup of a single issue's ProjectV2 item (O(1), no 1000-item limit)."""
    data = graphql(f"""
query {{
  resource(url: {json.dumps(url)}) {{
    ... on Issue {{
      projectItems(first: 20) {{
        nodes {{
          id
          project {{ number }}
          fieldValueByName(name: "Status") {{
            ... on ProjectV2ItemFieldSingleSelectValue {{ name }}
          }}
        }}
      }}
    }}
  }}
}}""")
    nodes = ((data.get("resource") or {}).get("projectItems") or {}).get("nodes", [])
    matches = [n for n in nodes if (n.get("project") or {}).get("number") == PROJECT_NUMBER]
    if len(matches) > 1:
        raise IntakeError(f"Project {PROJECT_NUMBER} contains multiple items for {url}")
    if not matches:
        return None
    status_val = (matches[0].get("fieldValueByName") or {}).get("name")
    return {"id": matches[0]["id"], "status": status_val}


def ensure_project_status(url: str, status: str, *, preserve_existing: bool = False) -> dict[str, Any]:
    context = _project_context(status)
    item = _project_item(url)
    if item is None:
        item = json.loads(run(
            "gh", "project", "item-add", str(PROJECT_NUMBER),
            "--owner", "@me", "--url", url, "--format", "json",
        ))
    elif preserve_existing and item.get("status"):
        return item
    if item.get("status") != status:
        run(
            "gh", "project", "item-edit",
            "--id", item["id"], "--project-id", context["project_id"],
            "--field-id", context["field_id"], "--single-select-option-id", context["option_id"],
        )
    readback = _project_item(url)
    if readback is None or readback.get("status") != status:
        raise IntakeError(f"Project status readback for {url} is not {status!r}")
    return readback


def _create_issue(title: str, body: str, labels: tuple[str, ...] = ()) -> str:
    args = ["gh", "issue", "create", "--repo", REPO, "--title", title, "--body-file", "-"]
    for label in labels:
        args += ["--label", label]
    url = run(*args, input=body)
    if not re.fullmatch(rf"https://github\.com/{re.escape(REPO)}/issues/\d+", url):
        raise IntakeError(f"Issue creation returned an unexpected URL: {url!r}")
    return url


def _comment_link(discussion: dict[str, Any], issue_url: str, slug: str) -> bool:
    marker = _link_marker(discussion["number"], slug)
    comments = (discussion.get("comments") or {}).get("nodes", [])
    if any(marker in c.get("body", "") for c in comments):
        return False
    if (discussion.get("comments") or {}).get("totalCount", 0) >= 100:
        raise IntakeError("Discussion comment count reached 100; refusing duplicate link comment")
    body = f"{marker}\n研究 intake 已登记为 {issue_url}。"
    graphql(f"""
mutation {{
  addDiscussionComment(input: {{discussionId: {json.dumps(discussion["id"])}, body: {json.dumps(body)}}}) {{
    comment {{ url }}
  }}
}}""")
    return True


def _issue_parent(number: int) -> dict[str, Any] | None:
    data = graphql(f"""
query {{
  repository(owner: "{OWNER}", name: "Dexlab") {{
    issue(number: {number}) {{ parent {{ id number url }} }}
  }}
}}""")
    return ((data.get("repository") or {}).get("issue") or {}).get("parent")


def check(number: int) -> dict[str, Any]:
    disc = load_discussion(number)
    return {"discussion": number, "url": disc["url"], "payload": parse_discussion_body(disc["body"], number)}


def sync(number: int, *, dry_run: bool = False) -> dict[str, Any]:
    disc = load_discussion(number)
    payload = parse_discussion_body(disc["body"], number)
    if payload["decision"] in {"watch", "reject"}:
        return {"discussion": number, "action": "none", "reason": "watch/reject decisions do not create Triage Issues"}
    context = _project_context(TRIAGE_STATUS)
    existing = _find_issue(_umbrella_marker(payload))
    title = f"[Research intake] {payload['title']}"
    body = render_umbrella(payload, disc["url"])
    if existing is not None and existing["state"] == "CLOSED":
        raise IntakeError("The existing intake umbrella is closed; reopen it explicitly or use a new Discussion decision")
    if dry_run:
        return {
            "discussion": number, "action": "update" if existing else "create",
            "issue": existing["number"] if existing else None, "title": title, "body": body,
            "payload": payload, "project_status": TRIAGE_STATUS, "project_context": context,
        }
    if existing is None:
        url = _create_issue(title, body)
        issue_number, action = int(url.rsplit("/", 1)[1]), "created"
    else:
        issue_number, url, action = existing["number"], existing["url"], "updated"
        run("gh", "issue", "edit", str(issue_number), "--repo", REPO, "--title", title, "--body-file", "-", input=body)
    project_item = ensure_project_status(url, TRIAGE_STATUS, preserve_existing=(action == "updated"))
    commented = _comment_link(disc, url, payload["slug"])
    readback = gh_json("issue", "view", str(issue_number), "--json", "number,state,title,body,url,labels")
    if readback["body"] != body or readback["title"] != title or readback["url"] != url:
        raise IntakeError("Umbrella Issue readback does not match the written intake")
    return {
        "discussion": number, "action": action, "issue": readback["number"], "url": readback["url"],
        "state": readback["state"], "project_status": project_item.get("status", TRIAGE_STATUS),
        "discussion_comment_added": commented,
    }


def _parse_issue_marker(body: str) -> tuple[int, str]:
    match = MARKER_RE.search(body)
    if not match:
        raise IntakeError("Issue is not a dexlab intake umbrella")
    return int(match.group(1)), match.group(2)


def promote(umbrella: int, slice_slug: str, priority: str, *, dry_run: bool = False) -> dict[str, Any]:
    priority = priority.upper()
    if priority not in PRIORITIES:
        raise IntakeError("priority must be P0, P1 or P2")
    umbrella_issue = gh_json("issue", "view", str(umbrella), "--json", "number,state,title,body,url,id,labels,author")
    if not _trusted_author(umbrella_issue):
        raise IntakeError(f"Umbrella issue #{umbrella} author is not trusted ({OWNER})")
    if umbrella_issue.get("state") == "CLOSED":
        raise IntakeError(f"Umbrella issue #{umbrella} is closed; reopen it explicitly before promoting")
    disc_num, umbrella_slug = _parse_issue_marker(umbrella_issue["body"])
    body_text = umbrella_issue["body"]
    if NON_EXECUTABLE_MARKER not in body_text and "not authorized" not in body_text.lower():
        raise IntakeError("Umbrella body is missing the non-executable intake marker")
    disc = load_discussion(disc_num)
    payload = parse_discussion_body(disc["body"], disc_num)
    if payload["slug"] != umbrella_slug:
        raise IntakeError("Umbrella slug does not match the source Discussion")
    cand = next((c for c in payload["candidates"] if c["slug"] == slice_slug), None)
    if cand is None:
        raise IntakeError(f"Slice {slice_slug!r} is not present in Discussion #{disc_num}")
    existing = _find_issue(_child_marker(umbrella, payload, cand))
    project = _project_context(TODO_STATUS)
    title = f"[Research execution] {cand['goal']}"
    body = render_child(payload, cand, umbrella, disc["url"])
    if dry_run:
        return {
            "action": "reuse" if existing else "create", "issue": existing["number"] if existing else None,
            "title": title, "body": body, "labels": [cand["kind"], f"priority:{priority}"],
            "project_status": TODO_STATUS, "project_context": project,
        }
    if existing is None:
        url = _create_issue(title, body, (cand["kind"], f"priority:{priority}"))
        child_number, action = int(url.rsplit("/", 1)[1]), "created"
    else:
        child_number, url, action = existing["number"], existing["url"], "reused"
    child = gh_json("issue", "view", str(child_number), "--json", "number,state,title,body,url,id,labels")
    has_approval = "auto:approved" in {l["name"] for l in child["labels"]}
    if action == "created" and has_approval:
        raise IntakeError("Promotion must not grant auto:approved")
    project_item = ensure_project_status(url, TODO_STATUS, preserve_existing=(action == "reused"))
    parent = _issue_parent(child_number)
    if parent is not None and parent["id"] != umbrella_issue["id"]:
        raise IntakeError(f"Issue #{child_number} already belongs to a different parent intake")
    if parent is None:
        graphql(f"""
mutation {{
  addSubIssue(input: {{issueId: {json.dumps(umbrella_issue["id"])}, subIssueId: {json.dumps(child["id"])}, replaceParent: false}}) {{
    issue {{ id }}
  }}
}}""")
    return {
        "action": action, "issue": child["number"], "url": child["url"], "state": child["state"],
        "project_status": project_item.get("status", TODO_STATUS), "execution_authorized": has_approval,
    }
