"""Property-based and formal-invariant tests derived from every historical workflow bug.

Covers historical Issues #12, #27, #43, #183, #184, #202, #241, #243, #244, #245,
#246, #253, #394 plus all security, idempotency, concurrency, and isolation
counterexamples discovered during the workflow audit. Uses zero external
dependencies (deterministic seeded RNG; override with DEXLAB_PROP_SEED).
"""

import importlib.util
import json
import os
from pathlib import Path
import random
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
SEED = int(os.environ.get("DEXLAB_PROP_SEED", "20261209"))


def _load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, ROOT / relpath)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ar = _load("prop_autoresearch", "scripts/autoresearch.py")
intake = _load("prop_research_intake", "scripts/research_intake.py")
guard = _load("prop_research_guard", "scripts/research_guard.py")
bounded = _load("prop_bounded_run", "scripts/bounded_run.py")
coverage = _load("prop_task_coverage", "scripts/task_coverage.py")
run_tests = _load("prop_run_tests", "scripts/run_tests.py")


class HistoricalBugPropertyTests(unittest.TestCase):
    """Randomized property tests mapping 1-to-1 to closed bugs and formal invariants."""

    # ── #27 & Counterexample 2: Queue DAG, priority total order, cycle termination, fork PR isolation ──
    def test_prop_bug27_queue_dag_priority_and_fork_pr_isolation(self):
        rng = random.Random(SEED + 27)
        for trial in range(150):
            n_issues = rng.randint(1, 14)
            nums = list(range(1, n_issues + 1))
            integrated = {n for n in nums if rng.random() < 0.4}
            claimed = {n for n in nums if rng.random() < 0.15}
            issues = []
            for n in nums:
                state = "OPEN" if rng.random() < 0.65 else "CLOSED"
                labels = []
                if rng.random() < 0.65:
                    labels.append({"name": ar.APPROVAL})
                for p in ar.PRIORITIES:
                    if rng.random() < 0.35:
                        labels.append({"name": p})
                if rng.random() < 0.15:
                    labels.append({"name": rng.choice(["blocked", "needs-input"])})
                admitted = rng.random() < 0.8
                # Randomly inject valid deps, self-cycles, mutual cycles, or malformed lines.
                dep_mode = rng.random()
                if dep_mode < 0.45:
                    body = "Depends on: none\n"
                elif dep_mode < 0.85:
                    k = rng.randint(1, min(3, n_issues))
                    deps = rng.sample(nums, k)
                    body = "Depends on: " + ", ".join(f"#{d}" for d in deps) + "\n"
                else:
                    body = "no dependency line\n"
                day = rng.randint(1, 28)
                issues.append({
                    "number": n, "state": state, "labels": labels, "body": body,
                    "createdAt": f"2026-10-{day:02d}T00:00:00Z" if rng.random() < 0.95 else "",
                    "author_admission": {"allowed": admitted, "author": "huangkiki", "author_id": 45757984},
                })
            # Inject both same-repo PRs (must claim) and cross-repo fork PRs (must NEVER claim).
            pulls = []
            fork_only_targets = set()
            same_repo_claimed = set(claimed)
            for idx in range(rng.randint(0, 6)):
                target = rng.choice(nums)
                is_fork = rng.random() < 0.5
                pulls.append({
                    "number": 500 + idx, "state": "OPEN",
                    "headRefName": f"autoresearch/issue-{target}" if rng.random() < 0.5 else f"feat/{idx}",
                    "body": f"Refs #{target}", "closingIssuesReferences": [],
                    "isCrossRepository": is_fork,
                    "headRepository": {"name": "Dexlab"},
                    "headRepositoryOwner": {"login": "outsider" if is_fork else "huangkiki"},
                })
                if is_fork:
                    fork_only_targets.add(target)
                else:
                    same_repo_claimed.add(target)

            paused = rng.random() < 0.2
            report = ar.queue_report(issues, pulls, integrated=integrated, claimed=claimed, paused=paused)

            # Invariant 1: paused never selects a task.
            if paused:
                self.assertIsNone(report["selected"], f"trial {trial}: selected while paused")

            # Invariant 2: every eligible item satisfies all safety & transitive-integration preconditions.
            by_num = {i["number"]: i for i in issues}
            for item in report["eligible"]:
                num = item["number"]
                lset = {l["name"] for l in item["labels"]}
                self.assertEqual(item["state"], "OPEN")
                self.assertIn(ar.APPROVAL, lset)
                self.assertEqual(len(lset & set(ar.PRIORITIES)), 1)
                self.assertFalse(lset & {"blocked", "needs-input"})
                self.assertNotIn(num, same_repo_claimed)
                self.assertTrue(item["author_admission"]["allowed"])
                # Transitive closure of dependencies must be acyclic, admitted, CLOSED, and integrated.
                stack, visited = list(ar.dependencies(item)), {num}
                while stack:
                    d = stack.pop()
                    self.assertNotIn(d, visited, f"trial {trial}: cycle leaked into eligible")
                    visited.add(d)
                    dep_item = by_num[d]
                    self.assertEqual(dep_item["state"], "CLOSED")
                    self.assertIn(d, integrated)
                    self.assertTrue(dep_item["author_admission"]["allowed"])
                    stack.extend(ar.dependencies(dep_item))

            # Invariant 3: selected item is strictly minimal in (priority, createdAt, number).
            if report["eligible"] and not paused:
                def rank(it):
                    ls = {l["name"] for l in it["labels"]}
                    return (next(i for i, p in enumerate(ar.PRIORITIES) if p in ls), it["createdAt"], it["number"])
                self.assertEqual(report["selected"]["number"], min(report["eligible"], key=rank)["number"])

            # Invariant 4: fork PRs alone NEVER exclude an otherwise eligible item.
            for target in fork_only_targets - same_repo_claimed:
                excl = next((e for e in report["excluded"] if e["number"] == target), None)
                if excl:
                    self.assertNotIn("existing PR or worktree; recover it before new dispatch", excl["reasons"])

    # ── #184 & Counterexamples 2, 3: Submission fork-PR immunity & moved-main 3-way merge prevention ──
    def test_prop_bug184_submission_fork_pr_and_moved_main_invariants(self):
        rng = random.Random(SEED + 184)
        for trial in range(25):
            with tempfile.TemporaryDirectory() as tmp:
                wt = Path(tmp)
                def git(*a):
                    return subprocess.check_output(["git", *a], cwd=wt, text=True, stderr=subprocess.PIPE).strip()
                git("init", "-q", "-b", "main")
                git("config", "user.name", "Prop")
                git("config", "user.email", "prop@example.invalid")
                (wt / "a.txt").write_text("base\n")
                git("add", ".")
                git("commit", "-qm", "base")
                git("remote", "add", "origin", "git@github.com:huangkiki/Dexlab.git")
                git("update-ref", "refs/remotes/origin/main", "HEAD")
                branch = "autoresearch/issue-9" if rng.random() < 0.5 else f"fix/nonstandard-{trial}"
                git("checkout", "-qb", branch)
                (wt / "b.txt").write_text(f"work {trial}\n")
                git("add", ".")
                git("commit", "-qm", "work")

                # Advance origin/main independently (simulating concurrent interactive push to main).
                git("checkout", "-q", "main")
                (wt / "unrelated.txt").write_text(f"main move {trial}\n")
                git("add", ".")
                git("commit", "-qm", "main advanced")
                git("update-ref", "refs/remotes/origin/main", "HEAD")
                git("checkout", "-q", branch)

                # Invariant (Counterexample 3): submission_checkout MUST reject moved origin/main before merge.
                with self.assertRaisesRegex(SystemExit, "origin/main has advanced"):
                    ar.submission_checkout(wt, branch, None, clean=False)

                # After rebasing onto origin/main, submission_checkout succeeds.
                git("rebase", "-q", "origin/main")
                head = ar.submission_checkout(wt, branch, None, clean=True)
                self.assertEqual(head, git("rev-parse", "HEAD"))

        # Invariant (Counterexample 2): fork PRs mentioning Refs #9 or same branch NEVER DoS submission_pull.
        fork_pr = {
            "number": 999, "url": "https://github.com/huangkiki/Dexlab/pull/999",
            "state": "OPEN", "body": "Refs #9", "closingIssuesReferences": [],
            "baseRefName": "main", "headRefName": "autoresearch/issue-9",
            "headRefOid": "a" * 40, "isCrossRepository": True,
            "headRepository": {"name": "Dexlab"}, "headRepositoryOwner": {"login": "attacker"},
        }
        own_pr = {
            **fork_pr, "number": 100, "url": "https://github.com/huangkiki/Dexlab/pull/100",
            "isCrossRepository": False, "headRepositoryOwner": {"login": "huangkiki"},
        }
        with patch.object(ar, "gh_json", return_value=[fork_pr]):
            self.assertIsNone(ar.submission_pull(9, "autoresearch/issue-9", None))
        with patch.object(ar, "gh_json", return_value=[fork_pr, own_pr]):
            self.assertEqual(ar.submission_pull(9, "autoresearch/issue-9", None)["number"], 100)
        with patch.object(ar, "gh_json", return_value=[fork_pr]):
            with self.assertRaises(SystemExit):
                ar.submission_pull(9, "autoresearch/issue-9", 999)

    # ── #202 & #253 & #243: Preflight-before-episodes & pairwise disjoint attempt outputs ──
    def test_prop_bug202_253_243_preflight_and_attempt_isolation(self):
        rng = random.Random(SEED + 253)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seen_outputs = set()
            seen_ids = set()
            for trial in range(25):
                is_qual = rng.random() < 0.5
                profile = f"qualification-3.{rng.randint(14, 18)}.0" if is_qual else "historical-3.11.0"
                has_wheels = rng.random() < 0.6
                preflight_fails = rng.random() < 0.4
                env = {"DEXLAB_MUJOCO_PROFILE": profile}
                if has_wheels:
                    env["DEXLAB_QUALIFICATION_WHEELS"] = str(root / "wheels")
                cmds = []
                def fake_run(*c, **kw):
                    cmds.append(c)
                    if preflight_fails and "--preflight" in c:
                        raise subprocess.CalledProcessError(1, c)
                with patch.dict(os.environ, env, clear=True), patch.object(ar, "run", side_effect=fake_run):
                    if is_qual and not has_wheels:
                        with self.assertRaisesRegex(ValueError, "DEXLAB_QUALIFICATION_WHEELS"):
                            ar.check_native(root, backends=("mujoco",))
                        self.assertEqual(cmds, [])
                    elif has_wheels and preflight_fails:
                        with self.assertRaises(subprocess.CalledProcessError):
                            ar.check_native(root, backends=("mujoco",))
                        self.assertFalse(any("run.sh" in c for c in cmds))
                    else:
                        res = ar.check_native(root, backends=("mujoco", "superdex"))
                        self.assertNotIn(res["run_id"], seen_ids)
                        seen_ids.add(res["run_id"])
                        for out in res["outputs"].values():
                            self.assertNotIn(out, seen_outputs)
                            seen_outputs.add(out)

    # ── #244 & Formal Invariant #2: Fail-closed pause & out-of-repo author admission ──
    def test_prop_bug244_fail_closed_pause_and_author_gate(self):
        rng = random.Random(SEED + 244)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / ".git").mkdir()
            state_file = base / ".git/dexlab-dispatch-state.json"
            with patch.object(ar, "ROOT", base), patch.object(ar, "run", return_value=".git"):
                # 120 random malformed / unexpected payloads MUST all yield paused=True.
                corrupt_cases = [
                    "", "{", "[]", "null", "true", '{"schema_version": 2, "paused": false}',
                    '{"schema_version": true, "paused": false}',
                    '{"schema_version": 1, "paused": "false"}',
                    '{"schema_version": 1, "paused": 0}',
                    '{"schema_version": 1, "paused": false, "extra": 1}',
                ]
                for i in range(120):
                    if i < len(corrupt_cases):
                        text = corrupt_cases[i]
                    else:
                        obj = {
                            "schema_version": rng.choice([0, 1, 2, "1", True, None]),
                            "paused": rng.choice([True, False, 0, 1, "false", None]),
                        }
                        if rng.random() < 0.3:
                            obj["unexpected"] = i
                        if obj == {"schema_version": 1, "paused": False} and type(obj["schema_version"]) is int and type(obj["paused"]) is bool:
                            continue
                        text = json.dumps(obj)
                    state_file.write_text(text)
                    self.assertTrue(ar.dispatch_state()["paused"], f"failed closed violated for {text!r}")

                # Only exact valid payload enables dispatch.
                state_file.write_text('{"schema_version": 1, "paused": false}\n')
                self.assertFalse(ar.dispatch_state()["paused"])

            # Author gate: 100 random incomplete/tampered payloads MUST fail closed.
            home = base / "home"
            gate = home / ".codex/skills/autodev/scripts/check_issue_author.py"
            gate.parent.mkdir(parents=True)
            gate.write_text("# stub\n")
            with patch.object(ar.Path, "home", return_value=home), patch.object(ar, "ROOT", base / "repo"):
                for _ in range(100):
                    payload = {
                        "allowed": rng.choice([True, False, 1, "true", None]),
                        "repository": rng.choice([ar.REPO, "other/repo", "", None]),
                        "issue": rng.choice([42, 43, "42", True, None]),
                        "author": rng.choice(["huangkiki", "", None, 123]),
                        "author_id": rng.choice([45757984, 0, -1, True, "45757984", None]),
                    }
                    rc = rng.choice([0, 0, 1])
                    valid = (
                        rc == 0 and payload["allowed"] is True and payload["repository"] == ar.REPO
                        and type(payload["issue"]) is int and payload["issue"] == 42
                        and isinstance(payload["author"], str) and bool(payload["author"])
                        and type(payload["author_id"]) is int and payload["author_id"] > 0
                    )
                    with patch.object(ar.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(payload), returncode=rc)):
                        self.assertEqual(ar.author_admission(42)["allowed"], valid)

    # ── #43 & Counterexample 7: setsid() descendant escape caught + adaptive resource cap monotonicity ──
    def test_prop_bug43_guard_catches_setsid_escape_and_bounded_profiles(self):
        # 1. Real subprocess test: child spawns a grandchild calling os.setsid() that outlives child.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lock = root / "window.lock"
            pid_file = root / "escaped.pid"
            release = root / "release"
            grandchild = (
                "import os, time\n"
                "from pathlib import Path\n"
                "os.setsid()\n"
                f"Path({str(pid_file)!r}).write_text(str(os.getpid()))\n"
                "t = time.monotonic() + 8\n"
                f"while not Path({str(release)!r}).exists() and time.monotonic() < t:\n"
                "    time.sleep(0.02)\n"
            )
            spawner = (
                "import subprocess, sys, time\n"
                "from pathlib import Path\n"
                f"subprocess.Popen([sys.executable, '-c', {grandchild!r}], "
                "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                "t = time.monotonic() + 5\n"
                f"while not Path({str(pid_file)!r}).exists() and time.monotonic() < t:\n"
                "    time.sleep(0.01)\n"
                "time.sleep(0.05)\n"
            )
            res = subprocess.run(
                [sys.executable, str(ROOT / "scripts/research_guard.py"), "run",
                 "--lock", str(lock), "--kind", "timing", "--receipt", str(root / "r1.json"),
                 "--", sys.executable, "-c", spawner],
                capture_output=True, text=True, timeout=15,
            )
            try:
                self.assertEqual(res.returncode, 75, f"setsid escape was NOT caught: {res.stderr}")
                active = json.loads(lock.with_name(lock.name + ".active.json").read_text())
                escaped_pid = int(pid_file.read_text())
                self.assertIn(escaped_pid, active.get("escaped_pids", []))
                # A second window MUST stay blocked while the escaped process is alive.
                blocked = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/research_guard.py"), "run",
                     "--lock", str(lock), "--kind", "archive", "--receipt", str(root / "r2.json"),
                     "--", sys.executable, "-c", "pass"],
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(blocked.returncode, 75)
            finally:
                release.touch()
                if pid_file.exists():
                    try:
                        os.kill(int(pid_file.read_text()), signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                time.sleep(0.1)

        # 2. Property test on bounded_run.select_profile: 100 random peak MiB values obey 1.5x margin & monotonicity.
        rng = random.Random(SEED + 43)
        for _ in range(100):
            peak = rng.uniform(1.0, 45000.0)
            cores = rng.choice((4, 8))
            tasks = rng.choice(bounded.TASK_TIERS)
            if peak * 1.5 > 40 * 1024:
                with self.assertRaises(ValueError):
                    bounded.select_profile(peak, cores=cores, task_limit=tasks)
            else:
                prof = bounded.select_profile(peak, cores=cores, task_limit=tasks)
                self.assertGreaterEqual(bounded.PROFILES[prof]["memory"], peak * 1.5)
                self.assertEqual(bounded.PROFILES[prof]["cpu"], cores * 100)
                self.assertEqual(bounded.PROFILES[prof]["tasks"], tasks)

    # ── #12 & #183: Evidence summary / raw record consistency (zero false passes) ──
    def test_prop_bug12_183_evidence_consistency_rejects_tampering(self):
        rng = random.Random(SEED + 183)
        expected_cases = {"case_a": "task_1", "case_b": "task_1"}
        for _ in range(80):
            verdicts = {c: rng.choice([True, False]) for c in expected_cases}
            bundle = {
                "profiles": ["p1"],
                "records": [
                    {
                        "job": {"solver": "p1", "case": c, "protocol_checks_passed": v,
                                "status": "completed", "exit_code": 0},
                        "summary": {"protocol_checks_passed": v},
                    }
                    for c, v in verdicts.items()
                ],
            }
            self.assertEqual(coverage.cloth_counts(bundle, expected_cases),
                             {("p1", "task_1"): (sum(verdicts.values()), 2)})
            # Single-bit tampering MUST be rejected: contradictory summary, non-zero exit on pass, or omitted case.
            tamper = rng.choice(["flip_summary", "bad_exit", "drop_case"])
            if tamper == "flip_summary":
                bundle["records"][0]["summary"]["protocol_checks_passed"] = not bundle["records"][0]["job"]["protocol_checks_passed"]
            elif tamper == "bad_exit":
                bundle["records"][0]["job"]["protocol_checks_passed"] = True
                bundle["records"][0]["summary"]["protocol_checks_passed"] = True
                bundle["records"][0]["job"]["exit_code"] = rng.randint(1, 9)
            else:
                bundle["records"].pop()
            with self.assertRaises(ValueError):
                coverage.cloth_counts(bundle, expected_cases)

    # ── #394 & Counterexamples 1, 5, 6: Intake marker auth, schema invariants & strict idempotency ──
    def test_prop_bug394_intake_security_and_idempotency(self):
        rng = random.Random(SEED + 394)
        # 1. Randomized schema fuzzing: watch/reject never carry candidates; bad paths always rejected.
        for i in range(100):
            dec = rng.choice(sorted(intake.DECISIONS))
            bad_path = rng.choice(["/etc/passwd", "../secret.json", "~/priv.json", "docs/ok.json"])
            cand = {
                "slug": f"slice-{i:03d}", "kind": rng.choice(sorted(intake.CANDIDATE_KINDS)),
                "goal": "Test goal", "entrypoints": [bad_path], "first_slice": "First slice",
                "acceptance": ["Measured check"], "depends_on": [1, 2], "non_goals": ["No rerun"],
            }
            has_cands = rng.random() < 0.5
            raw = {
                "schema_version": 1, "discussion": 388, "slug": f"topic-{i:03d}",
                "title": "Decision title", "decision": dec, "summary": "Summary",
                "current_work_impact": "Impact", "candidates": [cand] if has_cands else [],
            }
            should_pass = (
                (dec in {"watch", "reject"} and not has_cands)
                or (dec not in {"watch", "reject"} and has_cands and bad_path == "docs/ok.json")
            )
            if should_pass:
                norm = intake.validate_payload(raw, 388)
                self.assertEqual(norm["decision"], dec)
            else:
                with self.assertRaises(intake.IntakeError):
                    intake.validate_payload(raw, 388)

        # 2. Counterexample 1: external user issue with identical marker MUST be ignored by _find_issue.
        marker = "<!-- dexlab-intake-issue:v1 discussion=388 slug=topic-001 -->"
        gql_resp = {
            "search": {
                "issueCount": 2,
                "nodes": [
                    {"number": 901, "state": "CLOSED", "title": "spoof", "body": marker,
                     "url": "https://github.com/huangkiki/Dexlab/issues/901",
                     "author": {"login": "attacker"}, "labels": {"nodes": []}},
                    {"number": 392, "state": "OPEN", "title": "real", "body": marker,
                     "url": "https://github.com/huangkiki/Dexlab/issues/392",
                     "author": {"login": "huangkiki"}, "labels": {"nodes": []}},
                ],
            }
        }
        with patch.object(intake, "graphql", return_value=gql_resp):
            found = intake._find_issue(marker)
        self.assertEqual(found["number"], 392)

        # 3. Counterexample 1B: promote rejects external-authored or closed umbrella.
        for bad_umbrella in (
            {"number": 50, "state": "OPEN", "body": marker + "\n" + intake.NON_EXECUTABLE_MARKER,
             "author": {"login": "attacker"}, "id": "I_bad", "labels": []},
            {"number": 51, "state": "CLOSED", "body": marker + "\n" + intake.NON_EXECUTABLE_MARKER,
             "author": {"login": "huangkiki"}, "id": "I_closed", "labels": []},
        ):
            with patch.object(intake, "gh_json", return_value=bad_umbrella):
                with self.assertRaises(intake.IntakeError):
                    intake.promote(bad_umbrella["number"], "slice-001", "P2")

        # 4. Counterexample 5: promote is strictly idempotent even after maintainer adds auto:approved!
        valid_payload = {
            "schema_version": 1, "discussion": 388, "slug": "topic-001", "title": "T",
            "decision": "pilot", "summary": "S", "current_work_impact": "I",
            "candidates": [{
                "slug": "slice-001", "kind": "experiment", "goal": "G", "entrypoints": ["docs/a.md"],
                "first_slice": "F", "acceptance": ["A"], "depends_on": [], "non_goals": [],
            }],
        }
        disc_obj = {
            "id": "D_1", "number": 388, "title": "T", "url": "https://github.com/huangkiki/Dexlab/discussions/388",
            "author": {"login": "huangkiki"},
            "body": f"{intake.INTAKE_START}\n```json\n{json.dumps(valid_payload)}\n```\n{intake.INTAKE_END}",
            "comments": {"totalCount": 0, "nodes": []},
        }
        umb = {
            "number": 392, "state": "OPEN", "title": "[Research intake] T", "id": "I_u",
            "url": "https://github.com/huangkiki/Dexlab/issues/392",
            "body": intake.render_umbrella(valid_payload, disc_obj["url"]),
            "labels": [], "author": {"login": "huangkiki"},
        }
        existing_approved_child = {
            "number": 408, "state": "OPEN", "title": "[Research execution] G", "id": "I_c",
            "url": "https://github.com/huangkiki/Dexlab/issues/408", "body": "",
            "labels": [{"name": "experiment"}, {"name": "priority:P2"}, {"name": "auto:approved"}],
        }
        with patch.object(intake, "gh_json", side_effect=[umb, existing_approved_child]), \
             patch.object(intake, "load_discussion", return_value=disc_obj), \
             patch.object(intake, "_find_issue", return_value=existing_approved_child), \
             patch.object(intake, "_project_context", return_value={"project_id": "P", "field_id": "F", "option_id": "O"}), \
             patch.object(intake, "ensure_project_status", return_value={"id": "PI", "status": "In Progress"}) as proj, \
             patch.object(intake, "_issue_parent", return_value={"id": "I_u"}):
            res = intake.promote(392, "slice-001", "P2")
        self.assertEqual(res["action"], "reused")
        self.assertTrue(res["execution_authorized"])
        self.assertEqual(res["project_status"], "In Progress")
        self.assertTrue(proj.call_args.kwargs["preserve_existing"])

    # ── Counterexample 4 & Formal Invariant #1: source_tree Merkle invariance, AST test inference & cache ──
    def test_prop_source_tree_merkle_ast_inference_and_check_cache(self):
        rng = random.Random(SEED + 4)
        with tempfile.TemporaryDirectory() as tmp:
            wt = Path(tmp)
            def git(*a):
                return subprocess.check_output(["git", *a], cwd=wt, text=True).strip()
            git("init", "-q", "-b", "main")
            git("config", "user.name", "Prop")
            git("config", "user.email", "prop@example.invalid")
            (wt / "src/dexlab").mkdir(parents=True)
            (wt / "tests").mkdir()
            (wt / "src/dexlab/__init__.py").write_text("")
            (wt / "src/dexlab/alpha.py").write_text("X = 1\n")
            (wt / "tests/test_alpha.py").write_text("import dexlab.alpha\n")
            (wt / "tests/test_bounded_run.py").write_text("# stub\n")
            (wt / "README.md").write_text("readme\n")
            git("add", ".")
            git("commit", "-qm", "base")
            git("update-ref", "refs/remotes/origin/main", "HEAD")

            # 1. source_tree Merkle sensitivity & index preservation across 30 random edits.
            seen_trees = {ar.source_tree(wt)}
            for i in range(30):
                (wt / "src/dexlab/alpha.py").write_text(f"X = {rng.randint(10, 999999)}_{i}\n")
                staged_before = git("diff", "--cached", "--name-only")
                sha = ar.source_tree(wt)
                self.assertEqual(git("diff", "--cached", "--name-only"), staged_before)
                self.assertNotIn(sha, seen_trees)
                seen_trees.add(sha)

            # 2. AST import inference auto-selects test_alpha.py for src/dexlab/alpha.py AND skips docs build!
            plan = ar.validation_plan(wt)
            self.assertIn("test_alpha.py", plan["tests"])
            self.assertFalse(plan["docs"])

            # 3. Content-addressed check cache: 2nd run is cached; 1-byte mutation invalidates cache immediately!
            calls = []
            real_run = ar.run
            def spy_run(*a, **kw):
                calls.append(a)
                return real_run(*a, **kw) if a[0] == "git" else None
            with patch.object(ar, "run", side_effect=spy_run):
                r1 = ar.check(wt, use_cache=True)
                self.assertNotIn("cached", r1)
                n1 = sum(1 for c in calls if c[0] != "git")
                self.assertEqual(n1, 1)
                r2 = ar.check(wt, use_cache=True)
                self.assertTrue(r2.get("cached"))
                self.assertEqual(sum(1 for c in calls if c[0] != "git"), n1)
                # Mutate 1 byte -> cache MUST miss and rerun!
                (wt / "src/dexlab/alpha.py").write_text("X = 0\n")
                r3 = ar.check(wt, use_cache=True)
                self.assertNotIn("cached", r3)
                self.assertEqual(sum(1 for c in calls if c[0] != "git"), n1 + 1)

    # ── #241 & #245: run_tests repeatable --pattern & offline native isolation ──
    def test_prop_bug241_245_run_tests_multi_pattern_and_isolation(self):
        with patch.dict(os.environ, {}, clear=True), \
             patch.dict(sys.modules, {"mujoco": None, "dexlab.engine_versions": None}), \
             patch.object(run_tests, "version", side_effect=AssertionError("native metadata queried")), \
             patch.object(run_tests.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as runner:
            code = run_tests.main([
                "--offline", "--pattern", "test_autoresearch.py", "--pattern", "test_research_intake.py",
            ])
        self.assertEqual(code, 0)
        cmd = runner.call_args.args[0]
        self.assertEqual(cmd[1:3], ["-m", "unittest"])
        self.assertIn("tests.test_autoresearch", cmd)
        self.assertIn("tests.test_research_intake", cmd)


if __name__ == "__main__":
    unittest.main()
