#!/usr/bin/env python3
"""Issue queue and verified PR delivery for the Codex/Antigravity research worker.

This tool does not invent a policy or invoke a hidden model. The worker reads
the selected issue, implements it, and uses these commands to keep work isolated
and run scoped checks before submission.
"""

import argparse
import ast
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import uuid

try:
    from scripts.research_intake import check as intake_check
    from scripts.research_intake import promote as intake_promote
    from scripts.research_intake import sync as intake_sync
except ModuleNotFoundError:
    from research_intake import check as intake_check
    from research_intake import promote as intake_promote
    from research_intake import sync as intake_sync

REPO = "huangkiki/Dexlab"
ROOT = Path(__file__).resolve().parents[1]
APPROVAL = "auto:approved"
PRIORITIES = ("priority:P0", "priority:P1", "priority:P2")
DOC_EXTENSIONS = {".md", ".rst", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
DOC_GENERATOR_SCRIPTS = {
    "scripts/build_docs.py", "scripts/concept_atlas.py", "scripts/learning_docs.py",
    "scripts/paper_sharing.py", "scripts/performance_board.py", "scripts/task_coverage.py",
    "scripts/research_experience.py", "scripts/build_visual_research.py",
    "scripts/render_garment_fold_evidence.py", "scripts/visual_research.py",
}
TOOL_TESTS = {
    "scripts/autoresearch.py": "test_autoresearch.py",
    "scripts/research_intake.py": "test_research_intake.py",
    "scripts/research_guard.py": "test_research_guard.py",
    "scripts/bounded_run.py": "test_bounded_run.py",
    "scripts/archive_run.py": "test_archive_integrity.py",
    "scripts/run_tests.py": "test_test_entrypoint.py",
    "scripts/build_docs.py": "test_docs_workflow.py",
    "scripts/concept_atlas.py": "test_concept_atlas.py",
    "docs/concept-atlas.json": "test_concept_atlas.py",
    "docs/topic-taxonomy.json": "test_concept_atlas.py",
    "scripts/learning_docs.py": "test_learning_docs.py",
    "scripts/task_coverage.py": "test_task_coverage.py",
    "docs/task-coverage.json": "test_task_coverage.py",
    "scripts/solver_taxonomy.py": "test_solver_taxonomy.py",
    "docs/solver-taxonomy.json": "test_solver_taxonomy.py",
    "scripts/research_experience.py": "test_research_experience.py",
    "scripts/visual_research.py": "test_visual_research.py",
    "scripts/build_visual_research.py": "test_visual_research.py",
}


def run(*args, cwd=None, capture=False, input=None):
    env = {**os.environ, "GIT_PAGER": "cat", "PAGER": "cat"} if args and args[0] == "git" else None
    result = subprocess.run(
        args, cwd=ROOT if cwd is None else cwd, check=True, text=True,
        input=input, env=env, stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout.strip() if capture else None


def gh_json(*args):
    return json.loads(run("gh", *args, "--repo", REPO, capture=True))


def _same_repo_pull(pull):
    """Reject cross-repository fork PRs so external users cannot claim or DoS maintainer issues."""
    if pull.get("isCrossRepository") is True:
        return False
    owner = (pull.get("headRepositoryOwner") or {}).get("login")
    repo = (pull.get("headRepository") or {}).get("name")
    if owner is not None and repo is not None and f"{owner}/{repo}".lower() != REPO.lower():
        return False
    return True


def _author_gate_candidates():
    """Search trusted out-of-repo skill installations across Antigravity and Codex."""
    home = Path.home()
    override = os.environ.get("AUTODEV_SKILL_DIR", "").strip()
    return [
        *([Path(override) / "scripts/check_issue_author.py"] if override else []),
        home / ".gemini/config/skills/autodev/scripts/check_issue_author.py",
        home / ".agents/skills/autodev/scripts/check_issue_author.py",
        home / ".codex/skills/autodev/scripts/check_issue_author.py",
    ]


def _resolve_author_gate():
    checkout = ROOT.resolve()
    for candidate in _author_gate_candidates():
        try:
            resolved = candidate.resolve(strict=True)
        except OSError:
            continue
        if resolved.is_relative_to(checkout):
            raise ValueError("author gate must be installed outside the checkout")
        return candidate, resolved
    raise FileNotFoundError("installed author gate not found")


def author_admission(number):
    """Invoke installed policy before reading task text; never trust repository policy."""
    try:
        gate, _ = _resolve_author_gate()
        res = subprocess.run(
            [sys.executable, "-I", str(gate), "--repo", REPO, "--issue", str(number)],
            cwd=gate.parent, text=True, capture_output=True, timeout=45,
        )
        decision = json.loads(res.stdout)
        if (res.returncode != 0 or not isinstance(decision, dict)
                or decision.get("allowed") is not True
                or not isinstance(decision.get("repository"), str)
                or decision["repository"].lower() != REPO.lower()
                or type(decision.get("issue")) is not int or decision["issue"] != number
                or not isinstance(decision.get("author"), str) or not decision["author"]
                or type(decision.get("author_id")) is not int or decision["author_id"] <= 0):
            return {"allowed": False, "reason": "installed author gate rejected or returned incomplete identity"}
        return decision
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"allowed": False, "reason": "installed author gate unavailable or invalid"}


def _list_all(kind, fields, *, state="all"):
    """Fetch issues/PRs; paginate via GraphQL only if the fast 1000-item page fills."""
    rows = gh_json(kind, "list", "--state", state, "--limit", "1000", "--json", fields)
    if len(rows) < 1000:
        return rows
    conn = "issues" if kind == "issue" else "pullRequests"
    owner, name = REPO.split("/", 1)
    states_arg = f", states: [{state.upper()}]" if state != "all" else ""
    gql_fields = (
        "number state url createdAt author { login } labels(first: 20) { nodes { name } }"
        if kind == "issue" else
        "number headRefName state baseRefName body url isCrossRepository "
        "headRepository { name } headRepositoryOwner { login } "
        "mergeCommit { oid } closingIssuesReferences(first: 20) { nodes { number } }"
    )
    items, cursor = [], None
    while True:
        after = f', after: "{cursor}"' if cursor else ""
        data = json.loads(run(
            "gh", "api", "graphql", "-f",
            f'query={{ repository(owner: "{owner}", name: "{name}") {{ '
            f'{conn}(first: 100{states_arg}{after}) {{ pageInfo {{ hasNextPage endCursor }} nodes {{ {gql_fields} }} }} }} }}',
            capture=True,
        ))["data"]["repository"][conn]
        for node in data["nodes"]:
            if kind == "issue":
                node["labels"] = (node.get("labels") or {}).get("nodes", [])
            else:
                node["closingIssuesReferences"] = (node.get("closingIssuesReferences") or {}).get("nodes", [])
            items.append(node)
        if not data["pageInfo"]["hasNextPage"]:
            return items
        cursor = data["pageInfo"]["endCursor"]


def queue_issues(target=None):
    """Fetch OPEN metadata first (O(open)); admit candidates & fetch dependencies on demand."""
    fields = "number,state,labels,url,createdAt,author"
    issues = _list_all("issue", fields, state="open")
    by_number = {item["number"]: dict(item) for item in issues}
    pending = {
        item["number"] for item in issues
        if item["state"] == "OPEN" and APPROVAL in {l["name"] for l in item["labels"]}
    }
    if target is not None:
        pending.add(target)
    inspected = set()
    while pending:
        number = min(pending)
        pending.remove(number)
        if number in inspected:
            continue
        inspected.add(number)
        item = by_number.get(number)
        decision = author_admission(number)
        if decision["allowed"] is not True:
            if item is not None:
                item["author_admission"] = decision
            continue
        if item is not None and (item.get("author") or {}).get("login", "").lower() != decision["author"].lower():
            item["author_admission"] = {"allowed": False, "reason": "metadata author differs from live admission"}
            continue
        try:
            body = gh_json("issue", "view", str(number), "--json", fields + ",title,body")
        except subprocess.CalledProcessError:
            continue
        if (body.get("number") != number
                or body.get("url", "").lower() != f"https://github.com/{REPO}/issues/{number}".lower()
                or (body.get("author") or {}).get("login", "").lower() != decision["author"].lower()):
            raise SystemExit(f"Issue #{number} changed identity during author admission")
        item = by_number[number] = {**body, "author_admission": decision}
        try:
            pending.update(dependencies(item))
        except ValueError:
            pass
    return list(by_number.values())


def _git_common_dir(worktree=None):
    base = ROOT if worktree is None else worktree
    common = Path(run("git", "rev-parse", "--git-common-dir", cwd=base, capture=True))
    return common if common.is_absolute() else base / common


def dispatch_path():
    return _git_common_dir() / "dexlab-dispatch-state.json"


def dispatch_state():
    """Missing or damaged state never enables dispatch after checkout or restart."""
    path = dispatch_path()
    report = {"path": str(path.resolve()), "paused": True, "reason": "not initialized"}
    try:
        if path.is_symlink():
            raise ValueError("symlink state")
        state = json.loads(path.read_text())
        if (not isinstance(state, dict) or set(state) != {"schema_version", "paused"}
                or type(state["schema_version"]) is not int or state["schema_version"] != 1
                or type(state["paused"]) is not bool):
            raise ValueError("invalid state")
        report.update(paused=state["paused"], reason="explicit pause" if state["paused"] else "explicit resume")
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        report["reason"] = "invalid or unreadable state; dispatch remains paused"
    return report


def set_dispatch(paused):
    """Atomically set local dispatch state; never alter the host's scheduler."""
    path = dispatch_path()
    if path.is_symlink():
        raise SystemExit("Preserve the symlinked dispatch state; resolve its ownership before writing")
    if path.exists() and dispatch_state()["reason"].startswith("invalid"):
        raise SystemExit("Preserve the invalid dispatch state; inspect it before changing authorization")
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=path.name + ".", delete=False) as stream:
        tmp = Path(stream.name)
        try:
            json.dump({"schema_version": 1, "paused": paused}, stream)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return dispatch_state()


def dependencies(issue):
    """Parse one explicit, human-readable dependency declaration."""
    lines = re.findall(r"^Depends on:[ \t]*(.*)$", issue.get("body", ""), re.M)
    if not lines and issue["state"] == "CLOSED":
        return ()
    if len(lines) != 1:
        raise ValueError("exactly one 'Depends on: none' or 'Depends on: #N, #M' is required")
    value = lines[0].strip()
    if value == "none":
        return ()
    if not re.fullmatch(r"#[1-9]\d*(?:,\s*#[1-9]\d*)*", value):
        raise ValueError("malformed dependency declaration")
    numbers = tuple(int(n) for n in re.findall(r"#(\d+)", value))
    if len(set(numbers)) != len(numbers):
        raise ValueError("duplicate dependency")
    return numbers


def linked_issues(pull):
    """Recognize explicit PR associations even on a nonstandard branch."""
    numbers = {item["number"] for item in pull.get("closingIssuesReferences", [])}
    if match := re.fullmatch(r"autoresearch/issue-(\d+)", pull.get("headRefName", "")):
        numbers.add(int(match[1]))
    for match in re.finditer(
        r"\b(?:Refs|Fix(?:es|ed)?|Close(?:s|d)?|Resolve(?:s|d)?)\s+(#\d+(?:,\s*#\d+)*)",
        pull.get("body", ""), re.I,
    ):
        numbers.update(int(n) for n in re.findall(r"#(\d+)", match[1]))
    return numbers


def queue_report(issues, pulls, *, integrated=(), claimed=(), paused=False):
    """Explain eligibility without claiming work or accepting labels as evidence."""
    by_number = {item["number"]: item for item in issues}
    active = set(claimed)
    for pull in pulls:
        if pull.get("state", "OPEN") == "OPEN" and _same_repo_pull(pull):
            active.update(linked_issues(pull))
    integrated = set(integrated)
    eligible, excluded = [], []

    def dependency_errors(number, path=()):
        if number in path:
            return ["dependency cycle: " + " -> ".join(map(str, (*path, number)))]
        item = by_number.get(number)
        if item is None:
            return [f"unknown dependency #{number}"]
        if item.get("author_admission", {}).get("allowed") is not True:
            return [f"#{number}: author admission required or rejected"]
        try:
            required = dependencies(item)
        except ValueError as error:
            return [f"#{number}: {error}"]
        errors = []
        for dep in required:
            errors.extend(dependency_errors(dep, (*path, number)))
            target = by_number.get(dep)
            if target is not None and (target["state"] != "CLOSED" or dep not in integrated):
                errors.append(f"dependency #{dep} is not closed and verified integrated")
        return errors

    for item in issues:
        if item["state"] != "OPEN":
            continue
        number = item["number"]
        labels = {label["name"] for label in item["labels"]}
        reasons = []
        if APPROVAL not in labels:
            reasons.append(f"missing {APPROVAL}")
        reasons.extend(b for b in ("needs-input", "blocked") if b in labels)
        if len(labels.intersection(PRIORITIES)) != 1:
            reasons.append("exactly one priority label is required")
        if not item.get("createdAt"):
            reasons.append("creation time is missing")
        reasons.extend(dependency_errors(number))
        if number in active:
            reasons.append("existing PR or worktree; recover it before new dispatch")
        if reasons:
            excluded.append({"number": number, "reasons": list(dict.fromkeys(reasons))})
        else:
            eligible.append(item)
    eligible.sort(key=lambda item: (
        next(i for i, l in enumerate(PRIORITIES) if l in {e["name"] for e in item["labels"]}),
        item["createdAt"], item["number"],
    ))
    return {"paused": paused, "selected": eligible[0] if eligible and not paused else None,
            "eligible": eligible, "excluded": excluded}


def select_issue(issues, pulls, **context):
    return queue_report(issues, pulls, **context)["selected"]


def _main_ancestors():
    """Build O(1) commit-ancestry set for origin/main in one git call (replaces M forks)."""
    out = subprocess.run(
        ["git", "rev-list", "origin/main"], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    ancestors = set(out.stdout.splitlines()) if out.returncode == 0 else set()
    shallow = subprocess.run(
        ["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    return ancestors, shallow.returncode == 0 and shallow.stdout.strip() == "true"


def _is_in_main(commit, ancestors, is_shallow):
    if commit in ancestors:
        return True
    if not is_shallow:
        return False
    # Shallow clones omit older commits locally; verify ancestry against GitHub compare API.
    try:
        status = run("gh", "api", f"repos/{REPO}/compare/{commit}...main", "--jq", ".status", capture=True)
        return status in {"behind", "identical"}
    except subprocess.CalledProcessError:
        return False


def manual_integrations(issues, pulls, *, _ancestors=None):
    """Verify reviewed manual deliveries recorded in the fetched base only."""
    path = "docs/issue-deliveries.json"
    if not run("git", "ls-tree", "origin/main", "--", path, capture=True):
        return set()
    ancestors, is_shallow = _main_ancestors() if _ancestors is None else _ancestors
    try:
        entries = json.loads(run("git", "show", f"origin/main:{path}", capture=True))
        if not isinstance(entries, list):
            raise ValueError("expected a list")
        issue_by_num = {item["number"]: item for item in issues}
        pull_by_num = {item["number"]: item for item in pulls if "number" in item}
        integrated = set()
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != {"issue", "pr", "merge_commit", "audit_url"}:
                raise ValueError("invalid entry fields")
            number, pr, commit, audit = entry["issue"], entry["pr"], entry["merge_commit"], entry["audit_url"]
            if any(type(v) is not int or v < 1 for v in (number, pr)):
                raise ValueError("issue and PR must be positive integers")
            if number in integrated:
                raise ValueError(f"duplicate issue #{number}")
            if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
                raise ValueError(f"invalid commit for #{number}")
            if not isinstance(audit, str) or not re.fullmatch(
                rf"https://github\.com/{re.escape(REPO)}/issues/{number}#issuecomment-[0-9]+", audit
            ):
                raise ValueError(f"invalid acceptance audit link for #{number}")
            if issue_by_num.get(number, {}).get("state") != "CLOSED":
                raise ValueError(f"issue #{number} is missing or reopened")
            pull = pull_by_num.get(pr, {})
            if (pull.get("state") != "MERGED" or pull.get("baseRefName") != "main"
                    or (pull.get("mergeCommit") or {}).get("oid") != commit):
                raise ValueError(f"PR #{pr} does not match the recorded main merge for #{number}")
            if not _is_in_main(commit, ancestors, is_shallow):
                raise ValueError(f"delivery of #{number} is not in origin/main")
            integrated.add(number)
        return integrated
    except (ValueError, TypeError, KeyError) as error:
        raise SystemExit(f"Invalid {path} in origin/main: {error}; review the delivery evidence") from error


def queue_context(target=None):
    """Refresh base and verify merged dependency commits in O(1) without wasted history calls."""
    run("git", "fetch", "origin", "main")
    issues = queue_issues(target)
    needed_deps = set()
    for item in issues:
        if "body" in item:
            try:
                needed_deps.update(dependencies(item))
            except ValueError:
                pass
    pr_fields = (
        "number,headRefName,state,baseRefName,mergeCommit,closingIssuesReferences,"
        "body,url,isCrossRepository,headRepository,headRepositoryOwner"
    )
    pulls = _list_all("pr", pr_fields, state="all" if needed_deps else "open")
    ancestors, is_shallow = _main_ancestors()
    integrated = set()
    for pull in pulls:
        commit = (pull.get("mergeCommit") or {}).get("oid", "")
        if not (pull["state"] == "MERGED" and pull["baseRefName"] == "main"
                and re.fullmatch(r"[0-9a-f]{40}", commit)):
            continue
        closed_nums = {item["number"] for item in pull.get("closingIssuesReferences", [])}
        if commit in ancestors or (is_shallow and (closed_nums & needed_deps)
                                   and _is_in_main(commit, ancestors, is_shallow)):
            integrated.update(closed_nums)
    if needed_deps or not is_shallow:
        integrated.update(manual_integrations(issues, pulls, _ancestors=(ancestors, is_shallow)))
    claimed = {
        int(m[1]) for line in run("git", "worktree", "list", "--porcelain", capture=True).splitlines()
        if (m := re.fullmatch(r"branch refs/heads/autoresearch/issue-(\d+)", line))
    }
    return issues, pulls, {"integrated": integrated, "claimed": claimed, "paused": dispatch_state()["paused"]}


def next_issue(explain=False):
    issues, pulls, context = queue_context()
    report = queue_report(issues, pulls, **context)
    return report if explain else report["selected"]


def authorized_issue(number):
    """Authorization/dependencies also apply to resuming and submitting work."""
    issues, _, context = queue_context(number)
    item = next((i for i in issues if i["number"] == number), None)
    report = queue_report(issues, [], integrated=context["integrated"])
    if item is None or number not in {i["number"] for i in report["eligible"]}:
        reasons = next((r["reasons"] for r in report["excluded"] if r["number"] == number),
                       ["issue is missing or closed"])
        raise SystemExit(f"Issue #{number} is not eligible: {'; '.join(reasons)}")
    return item


def start(number, *, interactive=False):
    issue = authorized_issue(number)
    branch = f"autoresearch/issue-{number}"
    worktree = ROOT / ".autoresearch" / "worktrees" / f"issue-{number}"
    if not worktree.exists():
        issues, pulls, context = queue_context(number)
        report = queue_report(issues, pulls, **context)
        if (report["paused"] and not interactive) or number not in {i["number"] for i in report["eligible"]}:
            raise SystemExit("New dispatch is paused or work already exists; inspect next --dry-run")
        exists = subprocess.run(
            ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=ROOT, check=False,
        ).returncode == 0
        if not interactive and dispatch_state()["paused"]:
            raise SystemExit("Dispatch was paused before worktree creation")
        run("git", "worktree", "add", *(("",) if False else ()),
            *([str(worktree), branch] if exists else ["-b", branch, str(worktree), "origin/main"]))
    if run("git", "branch", "--show-current", cwd=worktree, capture=True) != branch:
        raise SystemExit("Unexpected branch in existing worktree; leaving it unchanged")
    return {"issue": issue, "branch": branch, "worktree": str(worktree)}


def source_tree(worktree):
    """Hash the submit tree in O(changed_files) without mutating the user's index."""
    env = {**os.environ, "GIT_PAGER": "cat"}
    status = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "-z", "-uall"], cwd=worktree, env=env,
    )
    if not status:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=worktree, env=env, text=True,
        ).strip()
    # Parse only dirty/untracked paths so we avoid re-scanning thousands of unchanged files.
    dirty_paths, entries, idx = [], status.split(b"\0"), 0
    while idx < len(entries) and entries[idx]:
        entry = entries[idx]
        code, path = entry[:2].decode("ascii", "replace"), entry[3:].decode("utf-8", "surrogateescape")
        dirty_paths.append(path)
        idx += 1
        if code[0] in ("R", "C") or code[1] in ("R", "C"):
            if idx < len(entries) and entries[idx]:
                dirty_paths.append(entries[idx].decode("utf-8", "surrogateescape"))
                idx += 1
    with tempfile.TemporaryDirectory(prefix="dexlab-index-") as directory:
        idx_env = {**env, "GIT_INDEX_FILE": str(Path(directory) / "index")}
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=worktree, env=idx_env, text=True).strip()
        git("read-tree", "HEAD")
        git("add", "-A", "--", *dirty_paths)
        git("--no-pager", "diff", "--cached", "--check")
        return git("write-tree")


def check_remote(worktree, destination, remote_state=None, **selection):
    """Run the same gate on a prepared SSH checkout, bound to the local source tree."""
    host, sep, directory = destination.partition(":")
    if not sep or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", host) or not directory.startswith("/") or "\n" in directory:
        raise SystemExit("Expected SSH_ALIAS:/absolute/check-out; use an SSH config alias")
    expected = source_tree(worktree)
    plan = validation_plan(worktree, **selection)
    args = ["python3", "scripts/autoresearch.py", "check", ".", "--expected-tree", expected, "--base", plan["base"]]
    if plan["full"]:
        args.append("--full")
    else:
        for p in plan["tests"]:
            args += ["--test", p]
        for b in plan["backends"]:
            args += ["--backend", b]
    if remote_state is not None:
        state = Path(remote_state)
        if not state.is_absolute():
            raise SystemExit("Remote research state must use an absolute private path")
        receipt = state / "receipts" / (uuid.uuid4().hex + "-gate.json")
        args = ["python3", "scripts/research_guard.py", "run", "--lock", str(state / "window.lock"),
                "--kind", "qualification", "--receipt", str(receipt), "--", *args, "--resource-dir", str(state / "receipts")]
    run("ssh", "-o", "BatchMode=yes", "-o", "ForwardAgent=no", "-o", "ConnectTimeout=15",
        host, "cd " + shlex.quote(directory) + " && " + shlex.join(args), cwd=worktree)
    if source_tree(worktree) != expected:
        raise SystemExit("Local source changed during remote verification; rerun the gate")
    return {"source_tree": expected, "checks": plan["checks"], "execution": "remote"}


def _infer_imported_tests(worktree, module_paths):
    """AST-scan tests/test_*.py for direct imports of modified src/dexlab modules."""
    targets = set()
    for name in module_paths:
        if name.startswith("src/dexlab/") and name.endswith(".py"):
            stem = Path(name).stem
            if stem != "__init__":
                targets.add(f"dexlab.{stem}")
    if not targets or not (worktree / "tests").is_dir():
        return set()
    matched = set()
    for test_file in (worktree / "tests").glob("test_*.py"):
        try:
            tree = ast.parse(test_file.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if any(node.module == t or node.module.startswith(t + ".") for t in targets) or (
                    node.module == "dexlab" and any(f"dexlab.{a.name}" in targets for a in node.names)
                ):
                    matched.add(test_file.name)
                    break
            elif isinstance(node, ast.Import):
                if any(a.name == t or a.name.startswith(t + ".") for a in node.names for t in targets):
                    matched.add(test_file.name)
                    break
    return matched


def _touches_docs(paths):
    return any(
        p.startswith(("docs/", "README", "AGENTS", "web/", ".github/workflows/docs.yml"))
        or Path(p).suffix.lower() in DOC_EXTENSIONS
        or p in DOC_GENERATOR_SCRIPTS
        for p in paths
    )


def validation_plan(worktree, *, base="origin/main", tests=(), backends=(), full=False, docs=None, _tree=None):
    """Compare the complete candidate tree, including committed and untracked work."""
    base = run("git", "merge-base", base, "HEAD", cwd=worktree, capture=True)
    tree_sha = source_tree(worktree) if _tree is None else _tree
    paths = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", base, tree_sha],
        cwd=worktree,
    ).decode().split("\0")[:-1]
    selected, unknown = set(tests), []
    inferred = _infer_imported_tests(worktree, paths)
    selected.update(inferred)
    for name in paths:
        path = Path(name)
        if name in TOOL_TESTS:
            selected.add(TOOL_TESTS[name])
        elif name.startswith("tests/test_") and path.suffix == ".py":
            (selected.add(path.name) if (worktree / path).is_file() else unknown.append(name))
        elif path.suffix.lower() in DOC_EXTENSIONS:
            continue
        elif name.startswith("src/dexlab/") and path.suffix == ".py" and inferred:
            continue
        else:
            unknown.append(name)
    if full and (tests or backends):
        raise ValueError("Use --full alone, or select --test / --backend")
    if unknown and not (tests or full):
        raise ValueError("Select affected --test patterns (and --backend for native apple changes), "
                         "or --full. Unmapped changes: " + ", ".join(unknown))
    run_docs = full or (True if docs is True else (False if docs is False else (not paths or _touches_docs(paths))))
    checks = ["git diff --check", *(["strict bilingual documentation build"] if run_docs else [])]
    if full:
        selected, backends = {"test_*.py"}, ("mujoco", "superdex")
    elif backends and not selected:
        selected = {"test_*.py"}
    for pattern in sorted(selected):
        if Path(pattern).name != pattern or not pattern.startswith("test_") or not pattern.endswith(".py"):
            raise ValueError("Test patterns must be test_*.py filenames inside tests/")
        if not any((worktree / "tests").glob(pattern)):
            raise ValueError("No test files match: " + pattern)
        checks.append("tests: " + pattern)
    backends = sorted(set(backends))
    if set(backends) - {"mujoco", "superdex"}:
        raise ValueError("Unknown native apple backend")
    checks += [b + " full 14 s apple episode + independent acceptance" for b in backends]
    return {"base": base, "tests": sorted(selected), "backends": backends,
            "full": full, "docs": run_docs, "checks": checks}


def _cache_path(worktree):
    return _git_common_dir(worktree) / "dexlab-check-cache.json"


def _cache_key(tree_sha, plan):
    return json.dumps({
        "tree": tree_sha, "base": plan["base"], "tests": plan["tests"],
        "backends": plan["backends"], "full": plan["full"], "docs": plan["docs"],
    }, sort_keys=True)


def check(worktree, resource_dir=None, *, use_cache=False, _tree=None, **selection):
    """Run reviewed, scoped checks; native episodes require an explicit selection."""
    tree_sha = _tree if _tree is not None else (source_tree(worktree) if use_cache else None)
    plan = validation_plan(worktree, _tree=tree_sha, **selection)
    print("Validation plan: " + json.dumps(plan), flush=True)
    key = _cache_key(tree_sha, plan) if (use_cache and tree_sha and not plan["backends"]) else None
    if key:
        try:
            cache = json.loads(_cache_path(worktree).read_text())
            if cache.get(key) is True:
                return {"checks": plan["checks"], "cached": True}
        except (OSError, ValueError):
            pass
    python = os.environ.get("SUPERDEX_PYTHON") or sys.executable
    run("git", "--no-pager", "diff", "--check", cwd=worktree)
    result = {}
    if plan["backends"]:
        result = check_native(worktree, resource_dir, backends=plan["backends"],
                              tests=plan["tests"] or ("test_*.py",))
    elif plan["tests"]:
        pattern_args = [x for p in plan["tests"] for x in ("--pattern", p)]
        run(python, "scripts/run_tests.py", "--offline", *pattern_args, cwd=worktree)
    if plan["docs"]:
        run(python, "scripts/build_docs.py", cwd=worktree)
    if key and source_tree(worktree) == tree_sha:
        try:
            cpath = _cache_path(worktree)
            cache = json.loads(cpath.read_text()) if cpath.exists() else {}
            cache[key] = True
            cpath.write_text(json.dumps(dict(list(cache.items())[-64:]), indent=2) + "\n")
        except (OSError, ValueError):
            pass
    return {**result, "checks": plan["checks"]}


def check_native(worktree, resource_dir=None, *, backends=("mujoco", "superdex"), tests=("test_*.py",)):
    """Explicit native acceptance, with isolated output attempts and source binding."""
    python = os.environ.get("SUPERDEX_PYTHON") or str(worktree / ".venv/bin/python")
    wheel_dir = os.environ.get("DEXLAB_QUALIFICATION_WHEELS")
    if os.environ.get("DEXLAB_MUJOCO_PROFILE", "").startswith("qualification-") and not wheel_dir:
        raise ValueError("Candidate submission requires DEXLAB_QUALIFICATION_WHEELS")
    run(python, "-I", "-c",
        "from pathlib import Path; import dexlab; "
        "assert Path(dexlab.__file__).resolve().is_relative_to(Path.cwd().resolve()), "
        "'Editable install points outside this worktree; rerun setup here'", cwd=worktree)
    run_id = uuid.uuid4().hex
    output_root = Path(os.environ.get("DEXLAB_RUN_ROOT") or worktree / "demos/apple-stem-grasp/runs")
    if not output_root.is_absolute():
        raise ValueError("DEXLAB_RUN_ROOT must be an absolute output directory")
    run(python, "scripts/run_tests.py", "--check-only", cwd=worktree)
    if wheel_dir:
        output_root.mkdir(parents=True, exist_ok=True)
        baseline = os.environ.get("DEXLAB_RUNTIME_PREFLIGHT")
        run(python, "-m", "dexlab.apple_admission", "--preflight", "--wheel-dir", wheel_dir,
            "--output", str(output_root / f"autoresearch-preflight-{run_id}.json"),
            *(["--runtime-preflight", baseline] if baseline else []), cwd=worktree)
    run("git", "--no-pager", "diff", "--check", cwd=worktree)
    run(python, "-m", "compileall", "-q", "src/dexlab", "demos/apple-stem-grasp/src", cwd=worktree)
    for pattern in tests:
        run(python, "scripts/run_tests.py", "--pattern", pattern, cwd=worktree)
    rdir = None if resource_dir is None else Path(resource_dir)
    if rdir is not None:
        rdir.mkdir(parents=True, exist_ok=True)
    def measured(backend, phase, *command):
        if rdir is None:
            return run(*command, cwd=worktree)
        receipt = rdir / f"{run_id}-{backend}-{phase}.json"
        layout = '{"whole_command_wall_s":%e,"user_cpu_s":%U,"system_cpu_s":%S,"maximum_child_rss_kib":%M,"returncode":%x}'
        return run("env", "LC_ALL=C", "/usr/bin/time", "-q", "-f", layout, "-o", str(receipt), "--", *command, cwd=worktree)
    outputs = {}
    for backend in backends:
        out = output_root / f"autoresearch-{backend}-{run_id}"
        outputs[backend] = str(out)
        measured(backend, "episode", "bash", "demos/apple-stem-grasp/run.sh", "--backend", backend, "--headless", "--output", str(out))
        measured(backend, "verify", python, "demos/apple-stem-grasp/src/verify_sdf_grasp.py", str(out))
    result = {"run_id": run_id, "outputs": outputs}
    if wheel_dir and set(backends) == {"mujoco", "superdex"}:
        adm = output_root / f"autoresearch-admission-{run_id}.json"
        run(python, "-m", "dexlab.apple_admission", "--mujoco", outputs["mujoco"], "--superdex", outputs["superdex"],
            "--wheel-dir", wheel_dir, "--runtime-preflight", str(output_root / f"autoresearch-preflight-{run_id}.json"),
            "--output", str(adm), cwd=worktree)
        result["admission"] = str(adm)
    if rdir is not None:
        (rdir / f"{run_id}-outputs.json").write_text(json.dumps(result, indent=2))
    return result


def submission_pull(number, branch, existing_pr):
    """Resolve one same-repository PR without letting cross-repo fork PRs claim or DoS it."""
    pulls = gh_json(
        "pr", "list", "--state", "open", "--limit", "1000", "--json",
        "number,url,state,body,closingIssuesReferences,baseRefName,headRefName,"
        "headRefOid,isCrossRepository,headRepository,headRepositoryOwner",
    )
    related = [
        p for p in pulls
        if (number in linked_issues(p) or p["headRefName"] == branch)
        and (_same_repo_pull(p) or (existing_pr is not None and p["number"] == existing_pr))
    ]
    if len(related) > 1:
        raise SystemExit("Multiple PRs claim this issue or branch; resolve the ambiguity first")
    pull = related[0] if related else None
    if existing_pr is not None and (pull is None or pull["number"] != existing_pr):
        raise SystemExit("The requested existing PR does not own this issue and branch")
    if pull is not None:
        owner = (pull.get("headRepositoryOwner") or {}).get("login", "")
        repository = (pull.get("headRepository") or {}).get("name", "")
        if (pull["state"] != "OPEN" or pull["baseRefName"] != "main" or pull["headRefName"] != branch
                or number not in linked_issues(pull) or pull.get("isCrossRepository") is not False
                or f"{owner}/{repository}".lower() != REPO.lower()):
            raise SystemExit("Existing PR repository, base, branch or issue identity differs")
    return pull


def submission_checkout(worktree, branch, pull, *, clean):
    """Validate destination, up-to-date origin/main ancestry, and exact recovery commit."""
    if run("git", "branch", "--show-current", cwd=worktree, capture=True) != branch:
        raise SystemExit("Refusing to submit from a different branch")
    allowed = {u.lower() for u in (f"git@github.com:{REPO}", f"https://github.com/{REPO}", f"ssh://git@github.com/{REPO}")}
    for opts in ((), ("--push",)):
        urls = run("git", "remote", "get-url", *opts, "--all", "origin", cwd=worktree, capture=True).splitlines()
        if len(urls) != 1 or urls[0].removesuffix(".git").lower() not in allowed:
            raise SystemExit("Origin must fetch and push only the declared repository")
    if clean and run("git", "status", "--porcelain", "--untracked-files=all", cwd=worktree, capture=True):
        raise SystemExit("Existing-PR recovery requires a clean, reviewed commit; preserve dirty work")
    head = run("git", "rev-parse", "HEAD", cwd=worktree, capture=True)
    # Prevent unvalidated 3-way squash merges onto a moved main branch.
    try:
        run("git", "merge-base", "--is-ancestor", "origin/main", head, cwd=worktree)
    except subprocess.CalledProcessError as error:
        raise SystemExit("Base origin/main has advanced; integrate origin/main and revalidate before submitting") from error
    if pull is not None:
        try:
            run("git", "merge-base", "--is-ancestor", pull["headRefOid"], head, cwd=worktree)
        except subprocess.CalledProcessError as error:
            raise SystemExit("Local head does not contain the existing PR head") from error
    return head


def submit(number, summary_file, check_remote_at=None, remote_state=None, *, existing_pr=None, **selection):
    worktree = ROOT / ".autoresearch/worktrees" / f"issue-{number}"
    if not worktree.is_dir():
        raise SystemExit("Run start first, or restore the existing issue worktree")
    branch = run("git", "branch", "--show-current", cwd=worktree, capture=True) if existing_pr is not None else f"autoresearch/issue-{number}"
    summary = Path(summary_file).read_text().strip()
    if not summary:
        raise SystemExit("Provide a concrete implementation and validation summary")
    issue = authorized_issue(number)
    pull = submission_pull(number, branch, existing_pr)
    validated_head = submission_checkout(worktree, branch, pull, clean=existing_pr is not None)
    validated_tree = source_tree(worktree)
    validation = check_remote(worktree, check_remote_at, remote_state, **selection) if check_remote_at else check(worktree, **selection)
    if source_tree(worktree) != validated_tree:
        raise SystemExit("Source changed during verification; rerun the gate")
    issue = authorized_issue(number)
    current_pull = submission_pull(number, branch, existing_pr)
    ident = lambda p: None if p is None else (p["number"], p["headRefOid"])
    if ident(current_pull) != ident(pull):
        raise SystemExit("PR changed during verification; inspect it before publishing")
    if submission_checkout(worktree, branch, current_pull, clean=existing_pr is not None) != validated_head:
        raise SystemExit("Local commit changed during verification; rerun the gate")
    body = summary + "\n\nValidation completed:\n" + "\n".join("- " + i for i in validation["checks"]) + f"\n\nRefs #{number}\n"
    run("git", "add", "-A", cwd=worktree)
    staged = run("git", "diff", "--cached", "--name-only", cwd=worktree, capture=True)
    if run("git", "write-tree", cwd=worktree, capture=True) != validated_tree:
        raise SystemExit("Staged tree differs from the validated tree")
    if staged:
        run("git", "--no-pager", "diff", "--cached", "--check", cwd=worktree)
        run("git", "commit", "-m", f"research: {issue['title']} (#{number})", "-m", body, cwd=worktree)
    if not int(run("git", "rev-list", "--count", f"origin/main..{branch}", cwd=worktree, capture=True)):
        raise SystemExit("No implementation commit to submit")
    run("git", "push", "--set-upstream", "origin", branch, cwd=worktree)
    expected = run("git", "rev-parse", "HEAD", cwd=worktree, capture=True)
    if pull is not None:
        run("gh", "pr", "edit", str(pull["number"]), "--repo", REPO, "--body-file", "-", input=body)
        url = pull["url"]
    else:
        url = json.loads(run(
            "gh", "api", f"repos/{REPO}/pulls", "--input", "-",
            input=json.dumps({"base": "main", "head": branch, "title": issue["title"], "body": body}), capture=True,
        ))["html_url"]
    result = gh_json("pr", "view", url, "--json", "number,url,state,baseRefName,headRefName,headRefOid,mergeCommit")
    if result["state"] != "OPEN" or result["baseRefName"] != "main" or result["headRefName"] != branch or result["headRefOid"] != expected:
        raise SystemExit("PR readback does not match the submitted commit")
    run("gh", "pr", "merge", str(result["number"]), "--repo", REPO, "--squash", "--match-head-commit", expected)
    result = gh_json("pr", "view", url, "--json", "number,url,state,baseRefName,headRefName,headRefOid,mergeCommit")
    merge_commit = (result.get("mergeCommit") or {}).get("oid", "")
    if result["state"] != "MERGED" or result["baseRefName"] != "main" or result["headRefName"] != branch or not re.fullmatch(r"[0-9a-f]{40}", merge_commit):
        raise SystemExit("PR merge readback does not match the submitted branch")
    merged_tree = json.loads(run("gh", "api", f"repos/{REPO}/git/commits/{merge_commit}", "--jq", "{tree: .tree.sha}", capture=True)).get("tree")
    if merged_tree != validated_tree:
        raise SystemExit("Merged tree differs from the validated candidate tree")
    if run("git", "ls-remote", "--heads", "origin", f"refs/heads/{branch}", cwd=worktree, capture=True):
        run("gh", "api", "--method", "DELETE", f"repos/{REPO}/git/refs/heads/{branch}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("next").add_argument("--dry-run", action="store_true")
    sp = sub.add_parser("start")
    sp.add_argument("issue", type=int)
    sp.add_argument("--interactive", action="store_true")
    sub.add_parser("dispatch").add_argument("action", choices=("status", "pause", "resume"))
    ip = sub.add_parser("intake", help="Synchronize Discussion research decisions")
    isub = ip.add_subparsers(dest="intake_command", required=True)
    ic = isub.add_parser("check"); ic.add_argument("--discussion", type=int, required=True)
    isy = isub.add_parser("sync"); isy.add_argument("--discussion", type=int, required=True); isy.add_argument("--dry-run", action="store_true")
    ipr = isub.add_parser("promote"); ipr.add_argument("--umbrella", type=int, required=True)
    ipr.add_argument("--slice", required=True); ipr.add_argument("--priority", choices=("P0", "P1", "P2"), required=True); ipr.add_argument("--dry-run", action="store_true")
    cp = sub.add_parser("check")
    cp.add_argument("worktree", type=Path); cp.add_argument("--expected-tree"); cp.add_argument("--resource-dir", type=Path)
    cp.add_argument("--no-cache", action="store_true", help="Bypass the content-addressed tree check cache")
    subp = sub.add_parser("submit")
    subp.add_argument("issue", type=int); subp.add_argument("--summary-file", required=True, type=Path)
    subp.add_argument("--check-remote", metavar="SSH_ALIAS:/CHECKOUT"); subp.add_argument("--remote-state", type=Path)
    subp.add_argument("--existing-pr", type=int)
    for p in (cp, subp):
        p.add_argument("--base", default="origin/main")
        p.add_argument("--test", dest="tests", action="append", default=[])
        p.add_argument("--backend", dest="backends", action="append", default=[], choices=("mujoco", "superdex"))
        p.add_argument("--full", action="store_true")
        p.add_argument("--docs", action=argparse.BooleanOptionalAction, default=None, help="Force/skip strict bilingual docs build")
    args = parser.parse_args()
    if args.command == "next":
        result = next_issue(explain=args.dry_run)
    elif args.command == "start":
        result = start(args.issue, interactive=args.interactive)
    elif args.command == "dispatch":
        result = dispatch_state() if args.action == "status" else set_dispatch(args.action == "pause")
    elif args.command == "intake":
        result = (intake_check(args.discussion) if args.intake_command == "check"
                  else intake_sync(args.discussion, dry_run=args.dry_run) if args.intake_command == "sync"
                  else intake_promote(args.umbrella, args.slice, args.priority, dry_run=args.dry_run))
    elif args.command == "check":
        wt = args.worktree.resolve()
        before = source_tree(wt)
        if args.expected_tree and before != args.expected_tree:
            raise SystemExit("Remote checkout does not match the expected source tree")
        docs_kw = {"docs": args.docs} if args.docs is not None else {}
        checks = check(wt, args.resource_dir, use_cache=not args.no_cache, _tree=before, base=args.base,
                       tests=args.tests, backends=args.backends, full=args.full, **docs_kw)
        if source_tree(wt) != before:
            raise SystemExit("Source changed during verification; rerun the gate")
        result = {"source_tree": before, **checks}
    else:
        docs_kw = {"docs": args.docs} if args.docs is not None else {}
        result = submit(args.issue, args.summary_file, args.check_remote, args.remote_state,
                        existing_pr=args.existing_pr, base=args.base, tests=args.tests,
                        backends=args.backends, full=args.full, **docs_kw)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
