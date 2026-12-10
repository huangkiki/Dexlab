# Poke RoboAPI 适配与 sim2real 对照

DexLab 的 Poke RoboAPI 适配层把策略调用与具体仿真任务解耦。任务侧负责采集真实可部署的观测并把动作映射回控制器；适配层只负责模型发现、会话、动作协议和回执，不私藏 key，也不替代真实机器人安全逻辑。

## 已实现

- `RoboApiClient`：`GET /models`、`GET /models/{id}/schema`、`POST /sessions`、`POST /chat/completions`、`POST /sessions/{id}/close`。
- `PokeSession`：维护 `session_id`、`next_turn`、上一轮 assistant 消息和 tool 回执，下一轮请求不会丢失执行历史。
- 输入校验：8 维状态、归一化 xyzw 四元数、夹爪 `[0,1]`、PNG/JPEG 图像。
- 输出校验：非空动作块，每行 8 维，有限数值，四元数归一化，夹爪范围容差。
- `poke_cli.py`：`models` / `schema` / `infer` 三个只读或单次推理命令。
- `src/dexlab/roboapi_closed_loop.py` 与 `demos/roboapi-poke/closed_loop_demo.py`：首个无头 **RoboAPI → 6-DOF 法兰与 Robotiq 2F-85 平行夹爪控制器 → MuJoCo（`roboapi-block-grasp-hold-v1`）→ 独立四层评分器** 闭环运行器。对齐 Poke 单臂 UR+2F-85 坐标系（`quat=[0,1,0,0]`、`+Z_EE` 朝下、沿 `X_EE` 开合、重力补偿、等距鱼眼或透视腕部 RGB），启动前校验版本化任务绑定（`dexlab-roboapi-binding-v2`）与实时/mock schema，强制执行工作空间与单步位移/转角上限，以 30 Hz（精确 `dt = 1/600 s`、20 物理子步）推进真实 MuJoCo 物理并读回接触力，保留全部失败与无效尝试，输出不含 API key 的可复现证据包（`manifest.json`、`trace.npz`、`attempts.json`、`score.json`）。
- `src/dexlab/roboapi_dual_loop.py`：面向 YAM 双臂（`robot="yam"`、20 维 `rot6d` 状态、3 路 4:3 RGB `[head, left_wrist, right_wrist]`）的无头闭环运行器，覆盖双臂抬箱、布料折半、双手交接与双物协同，配套独立四层评分器。
- `scripts/run_roboapi_campaign.py` 与 `scripts/analyze_roboapi_campaign.py`：多进程隔离可断点续跑消融引擎（独立 EGL 子进程、可选 MuJoCo 3.17.0 并行对比、磁盘保护与配额清零收尾）及离线统一复算/统计/出图脚本。首轮 `local / unverified` **10,867 次实时调用实验**（`1,043` 个主批次可评回合）结果见 [Poke RoboAPI 闭环评测实验报告](https://huangkiki.github.io/Dexlab/zh-cn/latest/roboapi-campaign.html) 与 [summary.json](evidence/roboapi-campaign/summary.json)。
- `tests/test_roboapi_closed_loop.py`：基于本地 mock server 的确定性离线测试，覆盖真实 MuJoCo 物理步进、多轮会话延续、`completed != task_success`（`noop` 判为任务失败）、非法四元数/夹爪、工作空间与跳变拦截、HTTP 500 API 故障、实时/mock schema 不匹配、YAM 双臂环境、斜立桌棱清障与干扰块防重叠生成及密钥零落盘检查。

API key 仅从 `POKE_ROBOAPI_KEY` 读取，不写入日志、配置文件或仓库。

## 观测与动作契约

| 字段 | 真实/仿真约定 |
| --- | --- |
| `instruction` | 与任务画面一致的自然语言指令，长度受模型 schema 的 `max_chars` 限制 |
| `state` | `[x, y, z, qx, qy, qz, qw, gripper]`；位置为模型任务坐标，单位米；四元数为 `xyzw`；夹爪 `0` 闭合、`1` 张开 |
| `image` | 腕部 RGB PNG/JPEG；保留原始宽高比和鱼眼畸变，不裁切、镜像、旋转或去畸变 |
| `output` | `(T, 8)` 绝对目标，以 30 Hz 派发；T 由响应决定 |
| 控制点 | 法兰安装面中心，不是夹爪尖端、抓取中心或相机中心 |

## 真实本体与仿真本体对照

| 维度 | 真实本体 | 仿真本体 | 必须保持一致 |
| --- | --- | --- | --- |
| 机械臂/夹爪 | 例如 UR5e + Robotiq 2F-85 | 对应 URDF/USD、关节范围、法兰定义 | 关节身份、控制频率、夹爪开合方向和法兰中心 |
| 相机 | 例如 Insta360 Ace Pro 2 + 极广角镜头 | 相同相机位置、朝向、视场和畸变 | 夹爪在画面中的位置/占比、鱼眼畸变、亮度 |
| 状态坐标系 | 由 Home + A/B/C 三点标定建立 | 同一任务坐标和姿态轴 | 位置、`xyzw` 顺序、控制点、工作空间边界 |
| 动作接口 | 30 Hz 绝对目标，逐步执行回执 | 同频率、同绝对目标语义 | 实际派发步数、越界裁剪、真实状态回读 |
| 物理对象 | 真实质量、惯性、材料和摩擦 | 冻结模型与接触参数 | 不是只对数值，还要记录单位和来源 |
| 渲染 | OVRTX 可选高质量 RGB | 同场景、材质、灯光和机位 | 渲染不得改变物理状态或评分 |

## 推荐硬件配置与安全注意事项

以下硬件配置建议来自实际部署经验，并非严格的兼容性硬限制。相机视场角、夹爪几何与闭合速度以及机械臂控制模式都会明显影响策略表现和执行安全；更换硬件本体时仍须作为新 cohort 独立记录，不能沿用旧成绩。

### 传感器与相机

- **推荐：** 广角运动相机加装增广镜头，例如 **Insta360 Ace Pro 2** 或 **DJI Action 6**。大视场腕部画面在靠近和抓取阶段仍能同时看清指尖、目标物体与周围桌面环境，并与策略预期的鱼眼输入分布一致。
- **不推荐用于该方案：** 窄视场相机，例如 **Intel RealSense D435 / D405**。近距离操作时容易裁掉关键周边上下文，可能显著拉低模型表现。

### 夹爪

- **推荐：** **Robotiq 2F-85**；此外 **YAM gripper** 经测试也有良好表现。
- **不推荐：** 原装 **Franka Panda gripper**，因为指长偏短且闭合速度较慢，在接触丰富或对闭合响应敏感的任务中容错空间不足。

### 机械臂与运动控制示例参考

- **推荐：** 支持柔顺控制的机械臂——**UR7e**、**UR5e**、**Franka FR3** 与 **Franka Panda**。当策略下发目标略微越过刚性表面时，柔顺控制能吸收小幅接触偏差，避免产生过大接触冲击。
- 官方 RoboAPI 运动控制与配置参考（2026-12-09 核验）：
  - **UR7e / UR5e（配 Robotiq 2F-85）：** [硬件配置指南（UR + Robotiq 2F-85）](https://developers.pokebot.com/zh/docs/roboapi/latest/hardware)
  - **Franka FR3 与 Franka Panda：** [Franka 配置指南（FR3 5.9+ 用 `franky-control 2.x`，FR3 5.6.0 用 `libfranka 0.13.3`，Panda 4.2.1–4.x 用 `libfranka 0.9.2`）](https://developers.pokebot.com/zh/docs/roboapi/latest/franka)
  - **YAM 双臂参考配置：** [双臂连接与标定](https://developers.pokebot.com/zh/docs/roboapi/latest/connect-robot) 与 [双臂硬件参考](https://developers.pokebot.com/zh/docs/roboapi/latest/dual-hardware)
  - **硬件适配接口与坐标标定：** [硬件适配接口](https://developers.pokebot.com/zh/docs/roboapi/latest/hardware-adapters) 与 [坐标标定（Home + A/B/C）](https://developers.pokebot.com/zh/docs/roboapi/latest/calibration)

### 工作空间边界与纯位置控制安全事项

- **碰撞与卡死风险：** 仅支持位置控制的机械臂在意外接触时无法柔顺退让，策略目标稍有超调就可能与夹具、桌面或工件发生碰撞或卡死。
- **实验前必须落实的安全约束：**
  1. 在运行任何策略前，先以法兰安装面中心（UR 上 TCP 平移偏置设为零）完成 Home 与 A/B/C 坐标标定。
  2. 在机械臂控制器或本地安全包装层中明确设置并强制执行工作空间硬边界（XYZ 空间盒、桌面最小 Z 高度下限、姿态限位以及单步位移/速度上限）。
  3. 保持回到 Home 的路径畅通、物理急停按钮触手可及，并在正式运行前先验证空闲/停止切换逻辑。
  4. DexLab 的 RoboAPI 适配层只负责协议与执行回执，绝不替代真实控制器安全联锁或真机标定资格。

## 传感器配置

适配层只传递 RGB 图像和 8 维状态，因此仿真必须提供与真实部署同语义的腕部 RGB 观测。以下是准入清单：

- 相机外参：控制点与相机原点和光轴关系固定；
- 内参与畸变：保留鱼眼，不把广角相机替换成普通透视相机；
- 分辨率：按 schema 缩放，默认 1280×720 → 640×360，等比、不裁切；
- 帧同步：图像与 `state` 来自同一时刻；
- 亮度与视野：夹爪、目标和桌面轮廓清晰，无大面积过曝或暗部丢失。

## OVRTX 渲染层

OVRTX 用于高质量 RGB/合成数据回放，不负责物理。物理步进仍由原生 MuJoCo、SuperDex、Newton 或 TLMPM 执行。使用 OVRTX 时必须：

1. 保存原始物理状态和相机时间戳；
2. 用同场景、材质和灯光恢复画面；
3. 只渲染保存状态，不插值顶点、不推进物理；
4. 记录帧到状态索引的映射、输入/输出哈希和渲染成本；
5. 明确它是视觉证据，不是新的传感器保真度或吞吐量结论。

## 代表性任务的 solver、参数与阈值

下表说明当前证据中的实现身份。尚未接入 RoboAPI 的任务仍需要逐任务观测/动作映射；表格不是“已跑通”的模型成绩。

| 任务 | solver 与版本 | 关键参数/实现 | 冻结阈值 | 渲染与 RoboAPI 状态 |
| --- | --- | --- | --- | --- |
| 方块抓取保持 pilot（`roboapi-block-grasp-hold-v1`） | MuJoCo 3.11.0 CPU（`implicitfast`、椭圆摩擦锥、`condim=4`） | 40 mm 64 g 方块、重力补偿 6-DOF 法兰 PD（`+Z_EE` 朝下、`163 mm` 垫片偏置）+ 85 mm 平行夹爪、30 Hz（`dt=1/600 s`）、工作空间与步长上限 | 离桌 ≥ 80 mm、双指持续保持 ≥ 1.0 s、漂移 ≤ 15 mm、穿透 ≤ 2.5 mm、零隐藏支撑 | MuJoCo EGL 等距鱼眼/透视腕部 RGB；**已实现 local/unverified 闭环 pilot**（mock 与在线 HTTP 已验证；正式远程榜待建设） |
| Wuji 双指夹球 | MuJoCo 3.17.0 CPU，SDF，implicit-sampled-PD | 20 g 球，v4 合成抗扭接触，步长/控制周期来自 protocol | 两秒保持位移 ≤ 2 mm，主动释放，负例 | MuJoCo 记录回放；RoboAPI 执行映射待接入 |
| 苹果抓梗 | MuJoCo 3.11.0 / SuperDex 1.0.0 FP64，SDF–SDF | OpenArm 双臂 + Wuji，已知位姿、IK、脚本关节目标 | 14 s 抓持、间隙、两指连续支撑、穿透、动量平衡 | MuJoCo 记录/OVRTX 回放；RoboAPI 映射待接入 |
| 海绵擦拭 | RSS 固定 `23417de`；Newton 1.6 / MuJoCo/MJWarp 3.12 / SuperDex 1.0 FP32 | latch 柔顺辅助、60 Hz、16 刚体子步、2 SuperDex 步 | 清洁率 ≥ 90%、峰值力/压力、归位误差，无辅助对照保留失败 | tiled + OVRTX 回放；RoboAPI 映射待接入 |
| 切割/推动 | CPU TLMPM，BladeMaster 参考 | 合成材料、黏性、半步长、无推对照 | 各切割报告冻结的分离/连通/接触力阈值 | OVRTX 表面回放；RoboAPI 映射待接入 |
| 布料 | MuJoCo / SuperDex / Newton / Genesis，任务相关 | 下垂、拉伸、覆盖、预折叠下落、夹布分开验收 | 各报告独立协议，保留穿透和失败 | 部分 OVRTX 回放；RoboAPI 映射待接入 |
| 接触基准 | MuJoCo / SuperDex 等 | 斜面、法向、冲量、阻尼、质量尺寸迁移 | 解析/工程参照和固定分母 | 静态图表；RoboAPI 映射待接入 |

每个数字的适用版本、场景和验收条件以对应报告为准。更换模型、仿真器、控制器或任务协议时，必须创建新 cohort，不能复用旧分数。

## 边界

- 适配层已验证的是 HTTP 协议和会话状态，不是真实机器人安全性。
- `completed` 只表示动作块已派发并完成执行周期，不表示物体已经抓住或任务已经成功。
- 仿真通过不证明真机成功；OVRTX 回放不证明传感器保真度。
- 正式榜只接受 DexLab 官方执行并通过反刷榜检查的结果。
