# 自动研究与版本发布

[English](autoresearch.md) | [简体中文](autoresearch.zh-CN.md)

**当前顺序见[当前工作](current-work.zh-CN.md)；机器派发状态使用下述持久文件。定时开发保持 PAUSED。** 2026-10-10 历史快照不可变保存在 Git 历史 [`5006435`](https://github.com/huangkiki/Dexlab/blob/5006435/docs/autoresearch-2026-10-10.zh-CN.md) 中。

<a id="research-loop"></a>
## 从研究问题到结论

每轮交付用已有 Issue、实验目录和报告回答一个能改变下一步决策的问题：

1. **明确问题**：现有结论、竞争解释、可判别观测与范围外内容；已有记录足够时直接复算。
2. **审计评分语义**：冻结开始／完成／失败窗口与正负对照，再解释策略或物理收益。
3. **最小可区分对照**：固定动作／策略与其余物理配置，执行协议要求的全部适用项；不可比或预算耗尽即止。
4. **按测量修复**：只改证据指向的最早失败层并复核受影响行为。
5. **发布结论**：写清结论、条件、分母、失败、边界与复算入口。

<a id="research-intake"></a>
## 从 Discussion 自动进入 Triage

外部工作蒸馏遵循 [distill-contract.zh-CN.md](distill-contract.zh-CN.md)，包含唯一 `dexlab-intake:v1` JSON 块（`watch`／`reject` 不建单）。

```bash
python3 scripts/autoresearch.py intake check --discussion 388
python3 scripts/autoresearch.py intake sync --discussion 388 [--dry-run]
python3 scripts/autoresearch.py intake promote --umbrella ISSUE --slice SLUG --priority P2 [--dry-run]
```

- `intake sync` 使用 O(1) GraphQL 搜索仅匹配维护者创建的 Issue（防外部 marker 伪造与 1,000 条上限），幂等更新时保留维护者在 Project 4 上已调整的看板状态。
- `intake promote` 核验开放且由维护者创建的伞形项，在 `Todo` 创建或复用关联子 Issue 且绝不授予 `auto:approved`；即便维护者后续已加 `auto:approved`，重跑 `promote` 仍保持严格幂等。

## 队列选择、准入与暂停

```bash
python3 scripts/autoresearch.py dispatch status|pause|resume
python3 scripts/autoresearch.py next --dry-run
python3 scripts/autoresearch.py start ISSUE [--interactive]
```

- **仓外 Fail-Closed 作者门禁**：读取任何候选或依赖正文前，用 `python -I` 调用仓库 checkout 之外已安装的 `check_issue_author.py`，校验仓库、编号、登录名与数字 `author_id`。
- **Fail-Closed 持久暂停**：仅 `<git-common-dir>/dexlab-dispatch-state.json`（`{"schema_version": 1, "paused": false}` 且非软链）可启用派发；缺失、损坏或软链均视为暂停。`start ISSUE --interactive` 仅对单次指定启动绕过暂停，不改写持久状态。
- **同仓 PR 隔离与 O(1) 祖先核验**：跨仓 Fork PR 不计入活动占用和提交流程；依赖集成通过单次 `git rev-list` 集合（及浅克隆回退）加主线 `docs/issue-deliveries.json` 核验。

<a id="本机优先执行与恢复"></a>
## 本机优先执行与恢复

受控本地实验在 `scripts/bounded_run.py`（`systemd-run` cgroup v2：`MemoryMax/High`、`MemorySwapMax=0`、`CPUQuota`、`TasksMax`、`RuntimeMaxSec`、I/O 限速、8 GiB 桌面预留及可选 GPU 采样预算）中运行，并由 `scripts/research_guard.py` 串行化窗口（独立会话 + `flock` + `boot_id` + 后代 PID 树巡检以捕获 `setsid`/`setpgid` 逃逸进程 + 残留 `dexlab-bounded-*` 服务检查）。批内冻结 `--resource-plan`，保留全部尝试目录与失败回执。

<a id="明确选择测试运行时"></a>
## 明确选择测试运行时

`check` 将完整候选文件树（通过独立临时索引计算 `git write-tree`，含未跟踪与删除文件）与 `merge-base(origin/main, HEAD)` 对比：

```bash
# 文字／图片：差异与并行严格双语构建（无需物理环境或单测）
python3 scripts/autoresearch.py check .
# 工具／评分：单进程离线回归（自动映射 TOOL_TESTS 与 AST 导入测试）
python3 scripts/autoresearch.py check . --test test_autoresearch.py --test test_autodev_properties.py
# 快速单进程多套离线单测
python3 scripts/run_tests.py --offline --pattern test_autoresearch.py --pattern test_autodev_properties.py
# 原生 apple 改动或完整资格验证
DEXLAB_MUJOCO_PROFILE=historical-3.11.0 python3 scripts/autoresearch.py check . --test test_sdf_acceptance.py --backend mujoco
DEXLAB_MUJOCO_PROFILE=qualification-3.17.0 python3 scripts/autoresearch.py check . --full
```

- `check` 在改动涉及文档／站点／证据清单（或指定 `--docs`／`--full`）时自动运行 `scripts/build_docs.py`，纯非文档代码迭代默认跳过文档重编；验证通过的 `(base, tree_sha, plan)` 缓存于 `<git-common-dir>/dexlab-check-cache.json`（可用 `--no-cache` 跳过）。
- `scripts/build_docs.py` 进程内执行四项账本检查，原地同步生成页且不改未变化文件的 mtime，并以 `-j auto` 与持久化 doctree 并行构建中英文 Sphinx（`-W --keep-going -n`）。
- 候选原生校验在单测与回合前预检 `DEXLAB_QUALIFICATION_WHEELS` 并复用冻结的 `DEXLAB_RUNTIME_PREFLIGHT` 回执，避免上游发新版中途破坏已冻结批次（`#202`、`#253`）。

## 提交、合并与不变量

- **普通交互开发**：按范围检查通过后直接提交并推送 `main`，不创建 PR。
- **Issue 驱动的 Autoresearch**：使用 `scripts/autoresearch.py submit ISSUE --summary-file FILE [--existing-pr PR] [--check-remote HOST:/DIR --remote-state /PATH]`：
  1. 校验仓外作者门禁、同仓 remote、`origin/main` 祖先关系（`git merge-base --is-ancestor origin/main HEAD`，杜绝向已前进的 `main` 做未验证三路合并）以及验证前后候选树哈希一致；
  2. 提交推送、创建或更新唯一同仓 PR、按 `--match-head-commit` 执行 squash 自动合并、读回验证 `merged_tree == validated_tree` 并删除远端工作分支。
- **属性测试**：`tests/test_autodev_properties.py` 针对全部历史工作流与证据缺陷（`#12`、`#27`、`#43`、`#183`、`#184`、`#202`、`#241`、`#243`、`#244`、`#245`、`#246`、`#253`、`#394`）及全部安全／幂等反例执行随机化不变量验证。
- **里程碑发布**：代码发版用不可变 `vX.Y.Z` 标签；站点／研究里程碑用 `milestone-YYYY-MM-DD`，不改包版本。关闭 Issue 前须核验线上 commit／树与部署读回。
