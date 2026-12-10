# Poke RoboAPI adapter / Poke RoboAPI 适配层

[English](#english) · [简体中文](#简体中文)

## English

This demo provides a dependency-free adapter for [Poke RoboAPI](https://developers.pokebot.com/zh/docs/roboapi/latest). DexLab task runners can query models, create a session, submit one wrist RGB image and an 8-value flange state, and parse the returned action chunk without installing the OpenAI SDK.

The API key is read only from `POKE_ROBOAPI_KEY`; it is never written to output, config files, or repository records.

```bash
export POKE_ROBOAPI_KEY='...'

PYTHONPATH=src python demos/roboapi-poke/poke_cli.py models
PYTHONPATH=src python demos/roboapi-poke/poke_cli.py schema --model poke-aurora-preview
PYTHONPATH=src python demos/roboapi-poke/poke_cli.py infer \
  --model poke-aurora-preview \
  --instruction 'Pick up the red block' \
  --image input.png \
  --state state.json
```

`state.json` is a JSON array of eight finite values: `[x, y, z, qx, qy, qz, qw, gripper]`. `infer` performs one policy call, prints the parsed actions, and reports `executed_steps: 0, status: interrupted` before closing the session. It does not control a robot.

Implemented:

- `src/dexlab/roboapi_poke.py`: standard-library HTTP client, input/output validation, action parsing, and `PokeSession` turn/feedback state.
- `src/dexlab/roboapi_closed_loop.py`: versioned grasp-and-hold task binding (`roboapi-block-grasp-hold-v1`), headless MuJoCo 6-DOF flange + 85 mm parallel-gripper runner with 30 Hz stepping and contact/state readback, failure attribution, credential-safe manifest writer, and independent 4-layer scorer.
- `demos/roboapi-poke/poke_cli.py`: read-only CLI for model/schema/one-shot inference.
- `demos/roboapi-poke/closed_loop_demo.py`: runnable headless closed-loop pilot supporting `--mock grasp_hold|noop|bad_quat|bad_gripper|out_of_workspace|excessive_jump` or a live RoboAPI endpoint via `POKE_ROBOAPI_KEY`.
- `tests/test_roboapi_poke.py` and `tests/test_roboapi_closed_loop.py`: deterministic local mock-server contract and real-MuJoCo closed-loop tests with no network or real API key.

```bash
# Headless local/unverified closed-loop pilot (passing grasp-and-hold & completed-but-failed noop)
MUJOCO_GL=egl PYTHONPATH=src python demos/roboapi-poke/closed_loop_demo.py --mock grasp_hold --output-dir /tmp/roboapi-grasp-pass
MUJOCO_GL=egl PYTHONPATH=src python demos/roboapi-poke/closed_loop_demo.py --mock noop --output-dir /tmp/roboapi-grasp-noop
```

Still pending: observation/action mappings for the remaining DexLab tasks (Wuji, apple-stem, wiping, cutting, cloth), official remote leaderboard execution, and real-robot sim-to-real validation. The detailed sim2real, recommended hardware configurations and safety precautions, sensor, OVRTX, solver, and threshold matrix are in [the adapter documentation](../../docs/roboapi-poke.md).

## 简体中文

这个 demo 提供不依赖 `openai` SDK 的 [Poke RoboAPI](https://developers.pokebot.com/zh/docs/roboapi/latest) 适配层。DexLab 任务可以查询模型、创建会话、发送一张腕部 RGB 图像和 8 维法兰状态，并解析返回的动作块。

API key 只从 `POKE_ROBOAPI_KEY` 读取，不会写入输出、配置或仓库记录。

```bash
export POKE_ROBOAPI_KEY='...'

PYTHONPATH=src python demos/roboapi-poke/poke_cli.py models
PYTHONPATH=src python demos/roboapi-poke/poke_cli.py schema --model poke-aurora-preview
PYTHONPATH=src python demos/roboapi-poke/poke_cli.py infer \
  --model poke-aurora-preview \
  --instruction '把红色方块拿起来' \
  --image input.png \
  --state state.json
```

`state.json` 是 8 个有限数值的 JSON 数组：`[x, y, z, qx, qy, qz, qw, gripper]`。`infer` 只调用一次策略，打印解析后的动作，并以 `executed_steps: 0, status: interrupted` 关闭会话；它不会控制机器人。

已实现：

- `src/dexlab/roboapi_poke.py`：纯标准库 HTTP 客户端、输入输出校验、动作解析，以及 `PokeSession` 的轮次/回执状态。
- `src/dexlab/roboapi_closed_loop.py`：版本化抓取保持任务绑定（`roboapi-block-grasp-hold-v1`）、无头 MuJoCo 6-DOF 法兰 + 85 mm 平行夹爪 30 Hz 闭环运行器与接触/状态回读、分层失败归因、不含密钥的证据清单输出与独立四层评分器。
- `demos/roboapi-poke/poke_cli.py`：模型查询、schema 查询和单次推理 CLI。
- `demos/roboapi-poke/closed_loop_demo.py`：可无头运行的闭环示例，支持 `--mock grasp_hold|noop|bad_quat|bad_gripper|out_of_workspace|excessive_jump`，也可通过 `POKE_ROBOAPI_KEY` 连接远程端点。
- `tests/test_roboapi_poke.py` 与 `tests/test_roboapi_closed_loop.py`：使用本地 mock server 的协议测试与真实 MuJoCo 闭环测试，不联网、不需要真实 key。

```bash
# 无头 local/unverified 闭环 pilot（抓取保持正例与 completed 但任务失败的 noop 对照）
MUJOCO_GL=egl PYTHONPATH=src python demos/roboapi-poke/closed_loop_demo.py --mock grasp_hold --output-dir /tmp/roboapi-grasp-pass
MUJOCO_GL=egl PYTHONPATH=src python demos/roboapi-poke/closed_loop_demo.py --mock noop --output-dir /tmp/roboapi-grasp-noop
```

仍待完成：其余 DexLab 任务（Wuji、苹果抓梗、擦拭、切割、布料）的观测/动作映射、正式远程排行榜执行，以及真机 sim-to-real 验证。详细的 sim2real、推荐硬件配置与安全注意事项、传感器、OVRTX、solver 和阈值矩阵见[适配层文档](../../docs/roboapi-poke.zh-CN.md)。
