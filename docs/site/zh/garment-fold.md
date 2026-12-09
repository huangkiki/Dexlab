# T 恤折半 · 七引擎实测

把摊开的 T 恤下摆翻到胸口，松手后仍要对齐和停稳。七个引擎各跑正向、无动作和不松手三组。先看同一张时间轴：**MuJoCo 通过。RaiSim 最后叠得很齐，但中途出现自交。**

```{raw} html
<figure class="garment-comparison-figure">
  <a href="_static/garment-fold/engine-comparison.zh-CN.svg" aria-label="打开七引擎同条件时序图">
    <picture>
      <source media="(max-width: 700px)" srcset="_static/garment-fold/engine-comparison-mobile.zh-CN.svg">
      <img src="_static/garment-fold/engine-comparison.zh-CN.svg" width="940" height="748" loading="eager" alt="七行分别表示七个引擎。横轴为 0 到 4.5 秒；圆点为下摆抬起和下摆越线，三角为桌面穿透，菱形为布面自交，叉号为求解中止。右侧是末态验收与关键量。">
    </picture>
  </a>
  <figcaption>同一动作、同一评分下的逐引擎时间轴。图由 <a href="_static/garment-fold/pilot.json">pilot.json</a> 和 <a href="_static/garment-fold/expanded.json">expanded.json</a> 生成；标的是首次记录到的事件，不是插值猜测的失效时刻。</figcaption>
</figure>
```

> **证据边界：** MuJoCo 有完整 OVRTX 几何回放；其余六个引擎目前有哈希登记、逐例评分与事件记录，但完整 4.5 秒顶点轨迹还没有进入公开仓库。因此本页是**阶段比较**：事件和验收可以逐项核对，但不能声称六个引擎都已有同机位 OVRTX 视频。补齐轨迹和视频的恢复条件见 [#446](https://github.com/huangkiki/Dexlab/issues/446)；libuipc 源码 v1.0.0 的独立重验见 [#451](https://github.com/huangkiki/Dexlab/issues/451)，不用曲线或末帧冒充过程。

## 同一张桌子，同一套动作

场景引用了 NVIDIA 为 Isaac Sim 发布的 USDCraft-10K 橡木餐桌。原 USD 的桌面碰撞网格在米制坐标下高 0.750 m。七个引擎都使用从该网格实测边界得到的桌面盒。衣服是 217 个顶点、364 个三角面的单层 T 恤，名义质量约 29.5 g。公共场景可在 OpenUSD 中直接打开。[场景和资产来源](https://github.com/huangkiki/Dexlab/tree/main/demos/garment-fold)

每步 1 ms，回合长 4.5 s。0.5 s 起，两处下摆点跟着同一条弧线移动，两处胸口点由相同的限力控制稳定。每点用同一条位置／速度反馈力，限幅 0.65 N。3.0 s 时四处辅助力全部归零。对照分别关闭整段辅助和保留辅助至结束。这批测的是**有辅助的折布与松手**，夹爪接触和滑脱需要独立的机器人回合。各引擎用本身的布料模型和名义材料参数。

libuipc 版本检查（2026-12-09）：上游源码已在 2026-11-29 宣布 **v1.0.0 done**，`CMakeLists.txt` 也设为 `1.0.0`；但 GitHub 最新 Release 标签和 PyPI `pyuipc` 最新安装包仍为 **0.0.30**。本页保留明确的 `pyuipc==0.0.30` 冻结结果，不把源码版本冒充安装包版本；v1.0.0 的源码构建与完整重验见 [#451](https://github.com/huangkiki/Dexlab/issues/451)。

## 结果

| 引擎 | 同一正向工况 | 无动作对照 | 不松手对照 |
| --- | --- | --- | --- |
| MuJoCo 4.0.1 | **1/1**。末段两层对应点的最大平面 RMS 误差 **5.34 mm** | 保持摊开，判拒 | 只有松手检查失败，3.0 s 后辅助力最高 13.49 mN |
| Newton Physics 1.8.0 / Warp 1.19.0 · VBD | **0/1**。先超过桌面穿透门槛，最终对齐误差 **295.34 mm** | 保持摊开，判拒 | 松手前重现原穿透和自交，3.0 s 后仍有辅助力 |
| SuperDex 1.0.1 FP64 | **无效 1 例**。自交后在 2.987 s 的步末前中止 | 保持摊开，判拒 | 松手前在同一步中止，无法评价松手后的响应 |
| SOFA 26.06.00 | **0/1**。翻折前已穿入桌面 | 同样失去桌面支撑，判拒 | 保留辅助力，仍发生穿透与自交 |
| libuipc 0.0.30 · IPC | **0/1**。停稳后对齐误差 **53.12 mm** | 保持摊开，判拒 | 辅助力最高 70.87 mN，对齐误差 **46.13 mm** |
| Bullet C++ 3.25 FP64 | **0/1**。撤力后自行摊开 | 保持摊开，判拒 | 有辅助时对齐误差 **42.18 mm**，仍未停稳 |
| RaiSim 2.19.0 · XPBD | **0/1**。末段对齐误差 **3.64 mm**，自交越限 | 保持摊开，判拒 | 松手前已出现同一处自交，辅助力保留 |

计分先检查两处下摆是否抬高 40 mm、再越过折线进入胸口目标区，然后检查辅助力归零。最后 0.25 s 内，配对点的平面 RMS 误差需不超过 45 mm，至少 80% 的配对翻折区质量在折线另一边，布面需停稳。全程桌面穿透上限为 2 mm，自交每 10 ms 独立检查一次。

## 逐引擎：最早哪里出问题

<section class="solver-ledger" aria-label="七个引擎的失效证据">
  <article class="solver-card" id="solver-mujoco">
    <header><h3>MuJoCo 4.0.1</h3><span class="verdict pass">通过</span></header>
    <p><strong>看到什么：</strong>下摆抬起、越线并在 3.0 s 撤力后停稳；最后 0.25 s 的配对平面 RMS 误差是 5.34 mm。</p>
    <p><strong>对照：</strong>不松手组形状也能对齐，但辅助力残留 13.49 mN，因此只靠“折完了”不能通过。</p>
    <p><strong>证据：</strong>有完整的 4.5 s 几何回放和逐帧来源记录。</p>
  </article>
  <article class="solver-card" id="solver-newton">
    <header><h3>Newton Physics 1.8.0</h3><span class="verdict fail">失败</span></header>
    <p><strong>看到什么：</strong>0.866 s 抬起、2.053 s 越线，但 2.292 s 一个胸口侧节点已穿入桌面 2.31 mm，竖直速度 −3.80 m/s；2.470 s 首次采样到布面自交。</p>
    <p><strong>后果：</strong>松手后最后 0.25 s 只有约 6.6% 的配对翻折区质量留在目标侧，最终对齐误差 295.34 mm。</p>
    <p><strong>边界：</strong>第一失效层是下层布与桌面的支撑。下一步要对齐首次超限前后的接触对、法向冲量和节点速度，区分候选漏检、约束未压住穿透与上层载荷。</p>
  </article>
  <article class="solver-card" id="solver-superdex">
    <header><h3>SuperDex 1.0.1</h3><span class="verdict invalid">无效</span></header>
    <p><strong>看到什么：</strong>0.990 s 抬起、2.042 s 越线，下摆两处辅助力已到 0.65 N 上限；2.240 s 首次采样到自交，2.789 s 桌面侵入达到 2.61 mm。</p>
    <p><strong>中止：</strong>最后一个有效状态在 2.986 s，布面节点最高速度 9.32 m/s；下一步壳体求解器报告发散，实际松手没有发生。</p>
    <p><strong>边界：</strong>正向与不松手组在共同记录的状态和辅助力上完全相同。下一步要读首个交叉三角面对应的原生接触点与迭代残差，并检查限力反馈是否放大速度。</p>
  </article>
  <article class="solver-card" id="solver-sofa">
    <header><h3>SOFA 26.06.00</h3><span class="verdict fail">失败</span></header>
    <p><strong>看到什么：</strong>0.389 s，靠下摆一侧的节点以约 10.3 mm/s 向下运动，位于桌面以下 2.01 mm；无动作组也在同一时刻超限。</p>
    <p><strong>后果：</strong>正向组此后仍抬起下摆，但下层布先失去桌面支撑；1.310 s 首次采样到自交，撤力后整片布继续下落。</p>
    <p><strong>边界：</strong>第一失效层是桌面支撑。下一步要读该节点的接触候选、法向约束与修正量，区分漏检和约束求解残差。</p>
  </article>
  <article class="solver-card" id="solver-libuipc">
    <header><h3>libuipc 0.0.30 · IPC</h3><span class="verdict fail">失败</span></header>
    <p><strong>看到什么：</strong>0.869 s 抬起、2.053 s 越线，无桌面穿透或采样自交；3.000 s 撤力时两层平面对齐仍差 49.84 mm，停稳后差 53.12 mm。</p>
    <p><strong>首个未通过项：</strong>放置对齐超过 45 mm 门槛。原生求解器还报告初始接触刚度从请求的 10 MPa 上调到约 224 GPa。</p>
    <p><strong>边界：</strong>不松手组在动作分岔前的 2.220 s 就与正向组相差超过 1 mm，两组末态差异不能单独归因于松手。下一步先锁定同一释放前状态做重复，再比较接触间隙与回弹。</p>
  </article>
  <article class="solver-card" id="solver-bullet">
    <header><h3>Bullet 3.25</h3><span class="verdict fail">失败</span></header>
    <p><strong>看到什么：</strong>3.000 s 撤力前已翻到位，配对误差 42.40 mm；撤力后上半片向原侧打开，3.519 s 翻到目标侧的配对质量降到 79.3%，最终回到 0% 普通摊开状态。</p>
    <p><strong>对照：</strong>不松手组使用相同的释放前轨迹，最终仍保持在目标侧，但也仍在运动。</p>
    <p><strong>边界：</strong>第一失效是折后保持。下一步要读折痕两侧速度、弯曲约束功与桌面切向冲量，区分弹性回弹和摩擦滑移。</p>
  </article>
  <article class="solver-card" id="solver-raisim">
    <header><h3>RaiSim 2.19.0 · XPBD</h3><span class="verdict fail">失败</span></header>
    <p><strong>看到什么：</strong>2.052 s 已把下摆翻到目标区；2.450 s 下摆仍在桌面以上 95.9 mm，折痕附近已有 6 对互相穿过的三角形。</p>
    <p><strong>几何证据：</strong>六对的最近顶点间距都超过粒子球接触距离 3 mm，其中一对为 3.69 mm，说明顶点球可以彼此错开而三角形中部仍然穿过。4.500 s 时 383 对重叠或相交中有 350 对共面。</p>
    <p><strong>结论边界：</strong>末段对齐达到 3.64 mm，但几何验收失败。采样间看不到接触时刻与冲量；下一步需对齐原生接触对和完整子步。</p>
  </article>
</section>

无动作组用于确认静置不会被当成折完。 [三引擎原始记录](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/pilot.json) · [四个新增引擎的逐例数据](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/expanded.json)

## 唯一可回放的完整动作

下面的 MuJoCo 回放用于核对成功工况中的运动顺序和松手后状态。它不代表其余六个引擎已有同机位画面，也不替代上面的逐引擎验收。

```{raw} html
<figure>
  <video controls preload="metadata" poster="_static/garment-fold/ovrtx/poster.webp" width="960" height="600" aria-label="MuJoCo 记录的 T 恤下摆抬起、翻过折线，最后松手停稳。">
    <source src="_static/garment-fold/ovrtx/replay.mp4" type="video/mp4">
    <p><a href="_static/garment-fold/ovrtx/replay.mp4">打开 MuJoCo OVRTX 回放</a></p>
  </video>
  <figcaption>MuJoCo 4.0.1 的 4.5 秒原始动作。圆领、接缝和褶皱是跟随原始三角网格的展示层。各引擎的评分按 217 个原始顶点计算。<strong>OVRTX 0.4.1.364340 · PathTracing · 零新增物理步</strong> · <a href="_static/garment-fold/ovrtx/provenance.json">渲染与逐帧记录</a></figcaption>
</figure>
```

## 已登记的其他引擎

| 引擎 | 当前进度 |
| --- | --- |
| Genesis 1.5.0 | 默认 PBD 导入会重网格，并使用均匀节点质量。同网格、同节点质量的路径待接入。[原生加载器](https://github.com/Genesis-Embodied-AI/genesis/blob/v1.5.0/genesis/engine/entities/pbd_entity.py) · [实验 #447](https://github.com/huangkiki/Dexlab/issues/447) |
| PhysX · Isaac Sim 6.2 | 启动需要软件许可确认。USD 场景已经读回，原生衣物回合待跑。[实验 #448](https://github.com/huangkiki/Dexlab/issues/448) |
| Chaos · UE 5.8.4 | 有原生布料求解器。本任务的逐顶点施力和状态读回待接入。[Chaos Cloth](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/ChaosCloth?application_version=5.8) · [实验 #449](https://github.com/huangkiki/Dexlab/issues/449) |
| Drake 1.59.0 | 当前可变形 API 使用体网格。本协议是单层开放三角面。[DeformableModel](https://drake.mit.edu/doxygen_cxx/classdrake_1_1multibody_1_1_deformable_model.html) · [实验 #450](https://github.com/huangkiki/Dexlab/issues/450) |

[实验目录](experiments.md)
