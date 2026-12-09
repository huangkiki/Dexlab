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

> **证据范围：** 冻结对比中的全部七个引擎以及独立源码构建的 **libuipc 1.0.0** 现均具备同机位、零新增物理步的 **OVRTX 0.4.1.364340 · PathTracing**（`64 samples / 2 passes`、`960×600`、`20 FPS`）逐帧几何回放与哈希溯源（[#446](https://github.com/huangkiki/Dexlab/issues/446)）；SuperDex 在 `2.986 s` 求解发散中止，回放完整覆盖至中止前最后一帧（61 帧）。`libuipc 1.0.0` 源码重验作为独立批次与原有 `pyuipc==0.0.30` wheel 批次并列呈现，互不覆盖（[#451](https://github.com/huangkiki/Dexlab/issues/451)）。

## 同一张桌子，同一套动作

场景引用了 NVIDIA 为 Isaac Sim 发布的 USDCraft-10K 橡木餐桌。原 USD 的桌面碰撞网格在米制坐标下高 0.750 m。所有已执行引擎都使用从该网格实测边界得到的桌面盒。衣服是 217 个顶点、364 个三角面的单层 T 恤，名义质量约 29.5 g。公共场景可在 OpenUSD 中直接打开。[场景和资产来源](https://github.com/huangkiki/Dexlab/tree/main/demos/garment-fold)

每步 1 ms，回合长 4.5 s。0.5 s 起，两处下摆点跟着同一条弧线移动，两处胸口点由相同的限力控制稳定。每点用同一条位置／速度反馈力，限幅 0.65 N。3.0 s 时四处辅助力全部归零。对照分别关闭整段辅助和保留辅助至结束。这批测的是**有辅助的折布与松手**，夹爪接触和滑脱需要独立的机器人回合。各引擎用本身的布料模型和名义材料参数。

官方版本核查（`2026-12-09T09:54Z`）：SOFA（`26.06.00`）、Bullet（`3.25`）与 PyPI `pyuipc`（`0.0.30`）最新稳定发行与冻结批次一致；Warp（`1.20.0`）、SuperDex（`1.1.0`）和 RaiSim 2（`2.21.0`）上游已有更新发行，本页保留原冻结记录版本（`1.19.0`、`1.0.1`、`2.19.0`）不静默重标。针对上游源码已完成的 **libuipc v1.0.0**（commit `788cbecd`），已使用 CMake 3.29.6 / CUDA 12.8.93 / GCC 14.4.0（`sm_89`）独立构建并完成三工况重验与 OVRTX 回放（[#451](https://github.com/huangkiki/Dexlab/issues/451)），同时完整保留原有 `pyuipc==0.0.30` 历史批次。

## 结果

| 引擎 | 同一正向工况 | 无动作对照 | 不松手对照 |
| --- | --- | --- | --- |
| MuJoCo 4.0.1 | **1/1**。末段两层对应点的最大平面 RMS 误差 **5.34 mm** | 保持摊开，判拒 | 只有松手检查失败，3.0 s 后辅助力最高 13.49 mN |
| Newton Physics 1.8.0 / Warp 1.19.0 · VBD | **0/1**。先超过桌面穿透门槛，最终对齐误差 **295.34 mm** | 保持摊开，判拒 | 松手前重现原穿透和自交，3.0 s 后仍有辅助力 |
| SuperDex 1.0.1 FP64 | **无效 1 例**。自交后在 2.987 s 的步末前中止 | 保持摊开，判拒 | 松手前在同一步中止，无法评价松手后的响应 |
| SOFA 26.06.00 | **0/1**。翻折前已穿入桌面 | 同样失去桌面支撑，判拒 | 保留辅助力，仍发生穿透与自交 |
| libuipc 1.0.0（源码 `788cbecd`）· IPC | **0/1**。无穿透无自交，停稳后对齐误差 **52.17 mm** | 保持摊开，判拒 | 辅助力最高 36.49 mN，对齐误差 **52.72 mm**，最高高度 53.26 mm 未停稳 |
| libuipc 0.0.30（PyPI wheel 历史批次）· IPC | **0/1**。停稳后对齐误差 **53.12 mm** | 保持摊开，判拒 | 辅助力最高 70.87 mN，对齐误差 **46.13 mm** |
| Bullet C++ 3.25 FP64 | **0/1**。撤力后自行摊开 | 保持摊开，判拒 | 有辅助时对齐误差 **42.18 mm**，仍未停稳 |
| RaiSim 2.19.0 · XPBD | **0/1**。末段对齐误差 **3.64 mm**，自交越限 | 保持摊开，判拒 | 松手前已出现同一处自交，辅助力保留 |

计分先检查两处下摆是否抬高 40 mm、再越过折线进入胸口目标区，然后检查辅助力归零。最后 0.25 s 内，配对点的平面 RMS 误差需不超过 45 mm，至少 80% 的配对翻折区质量在折线另一边，布面需停稳。全程桌面穿透上限为 2 mm，自交每 10 ms 独立检查一次。

## 逐引擎：同机位 OVRTX 回放与最早失效层

每张卡片嵌入同一机位、同一橡木桌与展示网格生成的 **OVRTX 0.4.1.364340 · PathTracing** 回放（零新增物理步，顶点与相机读回最大误差均为 `0.00e+00`）。圆领、接缝与褶皱是绑定到 217 个原始顶点的展示层；全部评分均严格按原始顶点计算。

```{raw} html
<section class="solver-ledger" aria-label="各引擎的同机位 OVRTX 回放与失效证据">
  <article class="solver-card" id="solver-mujoco">
    <header><h3>MuJoCo 4.0.1</h3><span class="verdict pass">通过</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/poster.webp" width="960" height="600" aria-label="MuJoCo 4.0.1 的 4.5 秒 T 恤折半 OVRTX 回放：下摆抬起、翻过折线并在松手后停稳。">
      <source src="_static/garment-fold/ovrtx/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/replay.mp4">打开 MuJoCo 4.0.1 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">4.5 s（91 帧）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/provenance.json">逐帧溯源</a></p>
    <p><strong>看到什么：</strong>下摆抬起、越线并在 3.0 s 撤力后停稳；最后 0.25 s 的配对平面 RMS 误差是 5.34 mm。</p>
    <p><strong>对照：</strong>不松手组形状也能对齐，但辅助力残留 13.49 mN，因此只靠“折完了”不能通过。</p>
    <p><strong>边界：</strong>已通过全部七项独立验收，作为同机位正向基线。</p>
  </article>
  <article class="solver-card" id="solver-newton">
    <header><h3>Newton Physics 1.8.0</h3><span class="verdict fail">失败</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/newton/poster.webp" width="960" height="600" aria-label="Newton Physics 1.8.0 的 4.5 秒 T 恤折半 OVRTX 回放：翻折后下层布穿桌并皱缩塌陷。">
      <source src="_static/garment-fold/ovrtx/newton/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/newton/replay.mp4">打开 Newton Physics 1.8.0 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">4.5 s（91 帧）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/newton/provenance.json">逐帧溯源</a></p>
    <p><strong>看到什么：</strong>0.866 s 抬起、2.053 s 越线，但 2.292 s 一个胸口侧节点已穿入桌面 2.31 mm，竖直速度 −3.80 m/s；2.470 s 首次采样到布面自交。</p>
    <p><strong>后果：</strong>松手后最后 0.25 s 只有约 6.6% 的配对翻折区质量留在目标侧，最终对齐误差 295.34 mm。</p>
    <p><strong>边界：</strong>第一失效层是下层布与桌面的支撑。下一步要对齐首次超限前后的接触对、法向冲量和节点速度，区分候选漏检、约束未压住穿透与上层载荷。</p>
  </article>
  <article class="solver-card" id="solver-superdex">
    <header><h3>SuperDex 1.0.1</h3><span class="verdict invalid">无效</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/superdex/poster.webp" width="960" height="600" aria-label="SuperDex 1.0.1 的 T 恤折半 OVRTX 回放：完整记录至 2.986 秒壳体求解器发散中止前最后一帧。">
      <source src="_static/garment-fold/ovrtx/superdex/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/superdex/replay.mp4">打开 SuperDex 1.0.1 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">0–2.986 s（61 帧，中止前完整轨迹）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/superdex/provenance.json">逐帧溯源</a></p>
    <p><strong>看到什么：</strong>0.990 s 抬起、2.042 s 越线，下摆两处辅助力已到 0.65 N 上限；2.240 s 首次采样到自交，2.789 s 桌面侵入达到 2.61 mm。</p>
    <p><strong>中止：</strong>最后一个有效状态在 2.986 s，布面节点最高速度 9.32 m/s；下一步壳体求解器报告发散，实际松手没有发生。</p>
    <p><strong>边界：</strong>正向与不松手组在共同记录的状态和辅助力上完全相同。下一步要读首个交叉三角面对应的原生接触点与迭代残差，并检查限力反馈是否放大速度。</p>
  </article>
  <article class="solver-card" id="solver-sofa">
    <header><h3>SOFA 26.06.00</h3><span class="verdict fail">失败</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/sofa/poster.webp" width="960" height="600" aria-label="SOFA 26.06.00 的 4.5 秒 T 恤折半 OVRTX 回放：翻折前即穿入桌面并在撤力后整片下落。">
      <source src="_static/garment-fold/ovrtx/sofa/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/sofa/replay.mp4">打开 SOFA 26.06.00 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">4.5 s（91 帧）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/sofa/provenance.json">逐帧溯源</a></p>
    <p><strong>看到什么：</strong>0.389 s，靠下摆一侧的节点以约 10.3 mm/s 向下运动，位于桌面以下 2.01 mm；无动作组也在同一时刻超限。</p>
    <p><strong>后果：</strong>正向组此后仍抬起下摆，但下层布先失去桌面支撑；1.310 s 首次采样到自交，撤力后整片布继续下落。</p>
    <p><strong>边界：</strong>第一失效层是桌面支撑。下一步要读该节点的接触候选、法向约束与修正量，区分漏检和约束求解残差。</p>
  </article>
  <article class="solver-card" id="solver-libuipc-v1">
    <header><h3>libuipc 1.0.0（源码 788cbecd）· IPC</h3><span class="verdict fail">失败</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/libuipc-1.0.0/poster.webp" width="960" height="600" aria-label="libuipc 1.0.0 源码构建版本的 4.5 秒 T 恤折半 OVRTX 回放：无穿桌无自交，撤力停稳后一角略有折返，对齐误差 52.17 mm。">
      <source src="_static/garment-fold/ovrtx/libuipc-1.0.0/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/libuipc-1.0.0/replay.mp4">打开 libuipc 1.0.0 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">4.5 s（91 帧）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/libuipc-1.0.0/provenance.json">逐帧溯源</a> · <a href="_static/garment-fold/libuipc-v1.0.0.json">1.0.0 账本</a></p>
    <p><strong>看到什么：</strong>0.869 s 抬起、2.051 s 越线，全程 0.0 m 桌面穿透、0 采样自交；3.000 s 撤力时两层平面对齐差 50.76 mm，停稳后差 52.17 mm（仍超 45 mm 门槛）。</p>
    <p><strong>与 0.0.30 对比：</strong>末段误差较 0.0.30（53.12 mm）改善约 0.95 mm，但原生求解器仍把初始接触刚度从 10 MPa 上调至 223.98 GPa；不松手组仍在撤力前的 2.230 s 与正向组出现超过 1 mm 的分岔。</p>
    <p><strong>边界：</strong>基于官方 <code>main</code>（<code>788cbecd</code>）以 CMake 3.29.6 / CUDA 12.8.93 / GCC 14.4.0 编译，与原有 <code>pyuipc==0.0.30</code> wheel 批次独立并存（<a href="https://github.com/huangkiki/Dexlab/issues/451">#451</a>）。</p>
  </article>
  <article class="solver-card" id="solver-libuipc">
    <header><h3>libuipc 0.0.30（历史 wheel 批次）· IPC</h3><span class="verdict fail">失败</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/libuipc-0.0.30/poster.webp" width="960" height="600" aria-label="libuipc 0.0.30 冻结 wheel 批次的 4.5 秒 T 恤折半 OVRTX 回放：无穿桌无自交，停稳后对齐误差 53.12 mm。">
      <source src="_static/garment-fold/ovrtx/libuipc-0.0.30/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/libuipc-0.0.30/replay.mp4">打开 libuipc 0.0.30 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">4.5 s（91 帧）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/libuipc-0.0.30/provenance.json">逐帧溯源</a></p>
    <p><strong>看到什么：</strong>0.869 s 抬起、2.053 s 越线，无桌面穿透或采样自交；3.000 s 撤力时两层平面对齐仍差 49.84 mm，停稳后差 53.12 mm。</p>
    <p><strong>首个未通过项：</strong>放置对齐超过 45 mm 门槛。原生求解器还报告初始接触刚度从请求的 10 MPa 上调到约 224 GPa。</p>
    <p><strong>边界：</strong>不松手组在动作分岔前的 2.220 s 就与正向组相差超过 1 mm，两组末态差异不能单独归因于松手。保留为 <code>pyuipc==0.0.30</code> 历史对照批次。</p>
  </article>
  <article class="solver-card" id="solver-bullet">
    <header><h3>Bullet 3.25</h3><span class="verdict fail">失败</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/bullet/poster.webp" width="960" height="600" aria-label="Bullet 3.25 的 4.5 秒 T 恤折半 OVRTX 回放：撤力前已翻到位，撤力后整片回弹摊平。">
      <source src="_static/garment-fold/ovrtx/bullet/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/bullet/replay.mp4">打开 Bullet 3.25 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">4.5 s（91 帧）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/bullet/provenance.json">逐帧溯源</a></p>
    <p><strong>看到什么：</strong>3.000 s 撤力前已翻到位，配对误差 42.40 mm；撤力后上半片向原侧打开，3.519 s 翻到目标侧的配对质量降到 79.3%，最终回到 0% 普通摊开状态。</p>
    <p><strong>对照：</strong>不松手组使用相同的释放前轨迹，最终仍保持在目标侧，但也仍在运动。</p>
    <p><strong>边界：</strong>第一失效是折后保持。下一步要读折痕两侧速度、弯曲约束功与桌面切向冲量，区分弹性回弹和摩擦滑移。</p>
  </article>
  <article class="solver-card" id="solver-raisim">
    <header><h3>RaiSim 2.19.0 · XPBD</h3><span class="verdict fail">失败</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/raisim/poster.webp" width="960" height="600" aria-label="RaiSim 2.19.0 的 4.5 秒 T 恤折半 OVRTX 回放：末态叠齐至 3.64 mm，但中途折痕处发生布面自交。">
      <source src="_static/garment-fold/ovrtx/raisim/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/raisim/replay.mp4">打开 RaiSim 2.19.0 OVRTX 回放</a></p>
    </video>
    <p class="replay-meta">4.5 s（91 帧）· OVRTX 0.4.1.364340 · PathTracing · 零新增物理步 · <a href="_static/garment-fold/ovrtx/raisim/provenance.json">逐帧溯源</a></p>
    <p><strong>看到什么：</strong>2.052 s 已把下摆翻到目标区；2.450 s 下摆仍在桌面以上 95.9 mm，折痕附近已有 6 对互相穿过的三角形。</p>
    <p><strong>几何证据：</strong>六对的最近顶点间距都超过粒子球接触距离 3 mm，其中一对为 3.69 mm，说明顶点球可以彼此错开而三角形中部仍然穿过。4.500 s 时 383 对重叠或相交中有 350 对共面。</p>
    <p><strong>结论边界：</strong>末段对齐达到 3.64 mm，但几何验收失败。采样间看不到接触时刻与冲量；下一步需对齐原生接触对和完整子步。</p>
  </article>
</section>
```

无动作组用于确认静置不会被当成折完。[三引擎原始记录](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/pilot.json) · [四个新增引擎的逐例数据](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/expanded.json) · [libuipc 1.0.0 源码重验账本](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/libuipc-v1.0.0.json)

## 已登记的其他引擎

| 引擎 | 当前进度 |
| --- | --- |
| Genesis 1.5.0 | **共同网格路径不支持**：原生 PBD 会按 `particle_size` 重网格，并把总质量均分给新粒子，不能保留 217 顶点评分域。[结论 #447](https://github.com/huangkiki/Dexlab/issues/447) |
| PhysX · Isaac Sim 6.1+ | **PhysX cloth 路径不支持**：官方源码把旧 cloth/deformable API 改为报错桩，原因是 PhysX 已移除这些功能。[结论 #448](https://github.com/huangkiki/Dexlab/issues/448) |
| Chaos · UE 5.8.4 | **当前主机阻塞**：没有 Unreal Editor／`UnrealEditor-Cmd`，也没有可运行的 5.8.4 工程构建。[结论 #449](https://github.com/huangkiki/Dexlab/issues/449) |
| Drake 1.59.0 | **共同网格路径不支持**：当前 `DeformableModel` 注册体网格 FEM，不提供本协议所需的单层开放三角面壳。[结论 #450](https://github.com/huangkiki/Dexlab/issues/450) |

```{raw} html
<p><a href="_static/garment-fold/qualification-status.json">五引擎资格结论与恢复条件</a></p>
```

[实验目录](experiments.md)
