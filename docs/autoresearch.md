# Autoresearch and releases

[English](autoresearch.md) | [简体中文](autoresearch.zh-CN.md)

**Current ordering lives in [current work](current-work.md); machine dispatch state uses the persistent file below. Scheduled development remains PAUSED.** The historical 2026-10-10 guide is preserved immutably in Git history at [`5006435`](https://github.com/huangkiki/Dexlab/blob/5006435/docs/autoresearch-2026-10-10.md).

<a id="research-loop"></a>
## Research loop

Each cycle answers one decision-changing question using existing Issues, experiment directories, and reports:

1. **Frame the question**: current finding, one competing explanation, discriminating observation, exclusions; rescore existing records before rerunning.
2. **Audit scoring semantics**: freeze start/completion/failure windows and run positive/negative controls before interpreting policy or physics gains.
3. **Minimal discriminating comparison**: fix actions/policy and unrelated physics; execute every applicable protocol cell; stop if incomparable or budget-exhausted.
4. **Repair from measurements**: change only the earliest failing layer with units and verify affected behavior.
5. **Publish**: report conclusion, conditions, denominator, failures, limits, and rescore entry.

<a id="research-intake"></a>
## Discussion-to-Triage intake

Distilled Discussions follow [distill-contract.md](distill-contract.md) with one `dexlab-intake:v1` JSON block (`watch`/`reject` create no issue).

```bash
python3 scripts/autoresearch.py intake check --discussion 388
python3 scripts/autoresearch.py intake sync --discussion 388 [--dry-run]
python3 scripts/autoresearch.py intake promote --umbrella ISSUE --slice SLUG --priority P2 [--dry-run]
```

- `intake sync` queries owner-authored issues via O(1) GraphQL search (immune to external marker spoofing and the 1,000-item ceiling) and preserves maintainer board moves on idempotent updates.
- `intake promote` verifies an open, owner-authored umbrella, creates or reuses one linked child issue in `Todo` without ever granting `auto:approved`, and remains strictly idempotent even after the maintainer later approves the child.

## Queue selection, admission, and pause

```bash
python3 scripts/autoresearch.py dispatch status|pause|resume
python3 scripts/autoresearch.py next --dry-run
python3 scripts/autoresearch.py start ISSUE [--interactive]
```

- **Fail-closed out-of-repo author gate**: before reading candidate or dependency bodies, the runner invokes `check_issue_author.py` from an installed skill directory outside the checkout using `python -I`, checking repo, issue number, login, and numeric `author_id`.
- **Fail-closed persistent pause**: only `<git-common-dir>/dexlab-dispatch-state.json` (`{"schema_version": 1, "paused": false}`, non-symlink) enables dispatch. Missing, malformed, or symlinked state means paused. `start ISSUE --interactive` bypasses only that pause for one named start without changing persisted state.
- **Same-repo PR isolation & O(1) ancestry**: cross-repository fork PRs are ignored when computing active claims and submission ownership. Dependency integration is verified against `origin/main` ancestry in one `git rev-list` pass (with shallow-clone fallback) plus `origin/main:docs/issue-deliveries.json`.

<a id="local-first-execution-and-recovery"></a>
## Local-first execution and resource isolation

Run qualified local workloads inside `scripts/bounded_run.py` (`systemd-run` cgroup v2: `MemoryMax/High`, `MemorySwapMax=0`, `CPUQuota`, `TasksMax`, `RuntimeMaxSec`, I/O limits, 8 GiB desktop reserve, optional sampled GPU budget) and serialize windows with `scripts/research_guard.py` (session lock + `flock` + `boot_id` + descendant PID-tree tracking that catches `setsid`/`setpgid` escapes + orphan `dexlab-bounded-*` unit checks). Freeze per-batch plans (`--resource-plan`) and preserve all attempt directories and failure receipts.

<a id="select-the-test-runtime-explicitly"></a>
## Select the test runtime explicitly

`check` diffs the complete candidate tree (`git write-tree` via isolated index, including untracked/deleted paths) against `merge-base(origin/main, HEAD)`:

```bash
# Docs/media: diff + strict bilingual parallel build (no Python/physics runtime required)
python3 scripts/autoresearch.py check .
# Tools/scorers: single-process offline regressions (auto-maps TOOL_TESTS & AST imports)
python3 scripts/autoresearch.py check . --test test_autoresearch.py --test test_autodev_properties.py
# Direct fast offline suite (repeatable --pattern in one Python process)
python3 scripts/run_tests.py --offline --pattern test_autoresearch.py --pattern test_autodev_properties.py
# Native apple change or full qualification
DEXLAB_MUJOCO_PROFILE=historical-3.11.0 python3 scripts/autoresearch.py check . --test test_sdf_acceptance.py --backend mujoco
DEXLAB_MUJOCO_PROFILE=qualification-3.17.0 python3 scripts/autoresearch.py check . --full
```

- `check` runs `scripts/build_docs.py` automatically when docs/site/evidence inputs change (or with `--docs`/`--full`), skips it on pure non-doc code edits unless `--docs` is set, and caches verified `(base, tree_sha, plan)` results in `<git-common-dir>/dexlab-check-cache.json` (`--no-cache` bypasses).
- `scripts/build_docs.py` executes ledger checks in-process, syncs generated concept/course Markdown in-place without clobbering unchanged mtimes, and runs zh/en Sphinx (`-W --keep-going -n -j auto`) in parallel with persistent doctrees.
- Candidate native runs preflight `DEXLAB_QUALIFICATION_WHEELS` before unit tests or episodes and reuse frozen `DEXLAB_RUNTIME_PREFLIGHT` receipts so upstream releases cannot invalidate an active batch (`#202`, `#253`).

## Submission, merge, and invariants

- **Interactive chat work** integrates directly into `main` after scoped checks pass (no PR).
- **Issue-driven autoresearch** uses `scripts/autoresearch.py submit ISSUE --summary-file FILE [--existing-pr PR] [--check-remote HOST:/DIR --remote-state /PATH]`:
  1. Verifies out-of-repo author admission, exact repo remote, up-to-date `origin/main` ancestry (`git merge-base --is-ancestor origin/main HEAD`, preventing unvalidated 3-way merges onto moved `main`), and tree hash before and after validation.
  2. Commits/pushes only the validated tree, creates or updates the single linked same-repo PR, squash-merges with `--match-head-commit`, verifies `merged_tree == validated_tree`, and deletes the remote work branch.
- **Property tests**: `tests/test_autodev_properties.py` enforces randomized invariants for every historical workflow/evidence bug (`#12`, `#27`, `#43`, `#183`, `#184`, `#202`, `#241`, `#243`, `#244`, `#245`, `#246`, `#253`, `#394`) and all security/idempotency counterexamples.
- **Milestones**: package releases use immutable `vX.Y.Z` tags; site/research milestones use `milestone-YYYY-MM-DD` without bumping package versions. Always verify live commit/tree and deployment readback before closing an Issue.
