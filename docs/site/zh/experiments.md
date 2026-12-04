# 按任务查实验

每项任务列出实际运行的引擎、版本和结果。复测按该任务原有的共同工况和判据计分，未复测的任务保留历史结果与版本。

[比较物理步耗时](step-timing.md)

[近期复测记录](historical-retests.md) · [求解器与版本矩阵](coverage.md) · [并排回放](visual-comparisons.md) · [失败判因](failure-root-cause-atlas.md)

```{toctree}
:maxdepth: 1
:hidden:
:caption: 本栏目录

物理步性能看板 <step-timing>
历史实验复测 <historical-retests>
Wuji 抓持与抗扭接触 <wuji-contact>
海绵擦拭与辅助保持对照 <rss-wiping>
RoboDojo 面包脱落诊断 <robodojo-bread-slip>
布料引擎对比 <cloth-comparison>
T 恤折半 <garment-fold>
切割与推动 <cutting-experiments>
LIBERO 原生流程 <libero-workflow>
AMP 记录器一致性失败 <amp-lift>
```

<!-- visual-research:start -->
(full-experiment-catalogue)=
[刚体接触与摩擦](#tasks-rigid-contact) · [夹持与灵巧操作](#tasks-grasping) · [布料与软体操作](#tasks-deformables) · [切割与刀面推动](#tasks-cutting) · [仿真运行路径](#tasks-execution)

(tasks-rigid-contact)=
## 刚体接触与摩擦

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>任务与实测版本</span><span>实验结果</span></div>
<article class="task-register-entry" id="experiment-highlight-incline">
<div><h3><a href="visual-comparisons.html#incline">斜面静止与滑动</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 · Genesis 1.5.0 · Newton Physics 1.8.0 · PhysX 5.9.1 · Drake 1.59.0 · Chaos UE 5.8.4 · Bullet 3.2.7 · SOFA 26.06.00 · RaiSim 2.19.0</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 10 个实测版本各跑 9 个计分工况，另加 1 个禁碰撞对照。</p>
<p><a href="incline-latest.html">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>斜面复测排名</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1</th><td>8 / 9</td><td>0</td></tr>
<tr><td>2</td><th scope="row">PhysX 5.9.1</th><td>7 / 9</td><td>1</td></tr>
<tr><td>3</td><th scope="row">Genesis 1.5.0</th><td>6 / 9</td><td>0</td></tr>
<tr><td>3</td><th scope="row">Drake 1.59.0</th><td>6 / 9</td><td>0</td></tr>
<tr><td>3</td><th scope="row">RaiSim 2.19.0</th><td>6 / 9</td><td>0</td></tr>
<tr><td>6</td><th scope="row">Chaos UE 5.8.4</th><td>5 / 9</td><td>0</td></tr>
<tr><td>7</td><th scope="row">MuJoCo 4.0.1</th><td>3 / 9</td><td>0</td></tr>
<tr><td>7</td><th scope="row">Bullet 3.2.7</th><td>3 / 9</td><td>0</td></tr>
<tr><td>9</td><th scope="row">Newton Physics 1.8.0</th><td>1 / 9</td><td>6</td></tr>
<tr><td>10</td><th scope="row">SOFA 26.06.00</th><td>0 / 9</td><td>0</td></tr>
</tbody></table>
<p>同一斜面、三类运动、三档步长。每通过一例得 1 分。同分并列，禁碰撞对照单独报告。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="historical-retests.html#chaos-floor-control">方块落地 · 地板碰撞开关</a></h3>
<p class="task-register-engines">Chaos · Unreal Editor 5.8.4 / 5.7.1</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 两版的正常与禁碰撞对照均通过。正常组 0.429 s 首次撞地，静止于中心高度 10 cm。禁碰撞组 0.450 s 穿过地板，零 Hit。</p>
<p><a href="historical-retests.html#chaos-floor-control">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Chaos 方块落地 · 2 组共同开关</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">Chaos UE 5.8.4</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Chaos UE 5.7.1</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>同一场景和步长。正常组必须触发碰撞并静止于支撑高度，禁碰撞组必须无 Hit 且持续下落。每组通过得 1 分。</p>
</div>
</article>
<article class="task-register-entry" id="experiment-highlight-normal">
<div><h3><a href="experience.html#normal-response">法向与瞬态响应</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 静态 7/12，瞬态联合 3/9。历史 PhysX 的静态 5 例和瞬态 3 例待复测。</p>
<p><a href="historical-retests.html">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>静态法向响应 · 5 个共同工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>3 / 5</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>2 / 5</td><td>0</td></tr>
</tbody></table>
<p>按静态判据计分，包括初始拟合与确认。MuJoCo 专有的两次质量换算、待复测的 PhysX 历史路径在证据页单列。</p>
</div>
<div class="task-register-ranking">
<table><caption>瞬态响应 · 3 档相同步长</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.001</th><td>3 / 3</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1 · d=0.9</th><td>0 / 3</td><td>0</td></tr>
<tr><td>2</td><th scope="row">SuperDex 1.0.1 FP64 · load damping</th><td>0 / 3</td><td>0</td></tr>
</tbody></table>
<p>同一 0.2 kg 方块、目标刚度和阻尼。静态与瞬态门槛都通过才得 1 分。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FRICTION_RESPONSE.md">平面滑动与摩擦</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 同一组 8 个滑动与对照工况，两个配置均通过 8/8。</p>
<p><a href="historical-retests.html#pinch-and-friction">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>平面摩擦 · 8 个共同工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>8 / 8</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>8 / 8</td><td>0</td></tr>
</tbody></table>
<p>按原平面运动判据，每通过一例得 1 分。同分并列。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="results.html">碰撞与接触起始</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 CPU FP64（双球三批）</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 双球碰撞新跑 63 例，轨迹哈希与原版一致。末态和重叠同时合格的工况，刚度实验为 2/27，相位实验为 14/36（各含复用对照）。</p>
<p><a href="historical-retests.html">复测记录与判据</a></p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experience.html#mass-size-transfer">质量／尺寸迁移</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 30 项中静态通过 1 项，静态与瞬态联合通过 0 项。</p>
<p><a href="historical-retests.html">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>质量／尺寸迁移 · 10 个共同种子</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.9</th><td>0 / 10</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.001</th><td>0 / 10</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64 · load damping</th><td>0 / 10</td><td>0</td></tr>
</tbody></table>
<p>沿用固定配置、不重新调参。静态与瞬态门槛都通过才得 1 分。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experience.html#transient-cost">响应误差与计算成本</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 重复响应联合通过 9/27。另跑 SuperDex 阻尼消融 6 例，联合通过 0/6。</p>
<p><a href="historical-retests.html">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>重复响应实验 · 3 档步长 × 3 次</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.001</th><td>9 / 9</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1 · d=0.9</th><td>0 / 9</td><td>0</td></tr>
<tr><td>2</td><th scope="row">SuperDex 1.0.1 FP64 · load damping</th><td>0 / 9</td><td>0</td></tr>
</tbody></table>
<p>按联合物理判据计分。耗时另行记录，重复运行不增加场景覆盖。</p>
</div>
</article>
</div>
```

(tasks-grasping)=
## 夹持与灵巧操作

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>任务与实测版本</span><span>实验结果</span></div>
<article class="task-register-entry">
<div><h3><a href="wuji-contact.html">Wuji 双指夹球</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 CPU FP64</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 抗扭接触通过保持与释放，最大位移 1.025 mm。点接触达到 2.734 mm，超过 2 mm 门槛。三个掉落负对照及两组单指卸载对照均符合预期。</p>
<p><a href="historical-retests.html#wuji-hold-release">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Wuji 保持与释放 · 1 个共同工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · condim=4</th><td>1 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1 · condim=3</th><td>0 / 1</td><td>0</td></tr>
</tbody></table>
<p>同一夹持动作，两秒保持位移不超过 2 mm 且通过释放检查得 1 分。condim=4 为抗扭接触，condim=3 为点接触。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experiments.html#apple-replays">苹果抓梗 · SDF 接触</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 两个引擎均通过 14 秒标准场景和各自三档步长。已配对的扰动按原判据计分，MuJoCo 9/10，SuperDex 10/10。PhysX 路径待复测。</p>
<p><a href="historical-retests.html#apple-stem-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>苹果抓梗 · 1 个标准场景</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>1 / 1</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>1 / 1</td><td>0</td></tr>
</tbody></table>
<p>同一标准苹果与抓持任务。通过 14 秒回合和 11–14 秒持续双侧梗部支撑等原判据得 1 分。各配置沿用原步长和控制设置。</p>
</div>
<div class="task-register-ranking">
<table><caption>苹果抓梗 · MuJoCo 三档步长</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>3 / 3</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 3.11.0</th><td>2 / 3</td><td>0</td></tr>
</tbody></table>
<p>同一标准任务、输入参数和判据。0.5、0.25、0.125 ms 每档通过得 1 分。两套运行环境的依赖版本随批次变化。</p>
</div>
<div class="task-register-ranking">
<table><caption>苹果抓梗 · 已配对的 10 组扰动</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>10 / 10</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>9 / 10</td><td>0</td></tr>
</tbody></table>
<p>10 组冻结扰动中已有 10 组完成双引擎复测。相同苹果质量、初始位置与转角，每个通过原判据的 14 秒抓梗任务得 1 分。两边沿用各自步长和控制设置。</p>
</div>
<div class="task-register-ranking">
<table><caption>苹果抓梗 · SuperDex 三档步长</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>3 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.0 FP64</th><td>3 / 3</td><td>0</td></tr>
</tbody></table>
<p>相同标准任务、输入参数和判据，2、1、0.5 ms 每档通过得 1 分。两个版本均使用 CPU FP64。</p>
</div>
</article>
<article class="task-register-entry" id="experiment-highlight-pinch">
<div><h3><a href="visual-comparisons.html#pinch">夹具夹持、抬升与释放</a></h3>
<p class="task-register-engines">Genesis 1.5.0 与 1.4.3 · MuJoCo 4.0.1（独立的引导加载协议）</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 两套 Genesis 夹持配置同为 7/13，张指对照均 3/3。独立的 MuJoCo 引导加载 18 例中，3 例通过、9 例物理失败、6 例记录无效。</p>
<p><a href="historical-retests.html#pinch-and-friction">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Genesis 方块夹持 · 13 个力限工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">Genesis 1.5.0 · UniSim 1.7.12</th><td>7 / 13</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Genesis 1.4.3 · native</th><td>7 / 13</td><td>0</td></tr>
</tbody></table>
<p>相同方块、动作、力限和初始位置。完整夹持及释放各工况得 1 分。3 个张指对照单独报告。</p>
</div>
</article>
<article class="task-register-entry" id="experiment-highlight-libero">
<div><h3><a href="libero-workflow.html">LIBERO 原生抓取：诊断与改进</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 与 2.3.7 · robosuite 1.4.0</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 十项各 50 条示范已复测，MuJoCo 4.0.1 通过 483/500。499 条共同示范上，4.0.1 通过 482/499，2.3.7 通过 494/499。</p>
<p><a href="historical-retests.html#libero-goal-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 奶油奶酪 · 49 条可核对的共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>49 / 49</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 49</td><td>0</td></tr>
</tbody></table>
<p>同一示范、初始状态、动作与控制间隔。终态满足原生目标得 1 分。新版的 50 条复测中，有 49 条可逐项核对旧记录。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 字母汤罐 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 50</td><td>0</td></tr>
</tbody></table>
<p>同一示范、初始状态、动作与控制间隔。终态满足入篮目标得 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 烧烤酱 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>同一示范、初始状态、动作和控制间隔。终态满足原生入篮目标得 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 沙拉酱 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>同一示范、初始状态、动作和控制间隔。终态满足原生入篮目标得 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 番茄蘸酱 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>48 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>45 / 50</td><td>0</td></tr>
</tbody></table>
<p>相同初态、动作、模型文件和控制时钟。终态满足入篮目标得 1 分。两版从同一模型文件载入的酱瓶重量读回略有不同。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 番茄烹调酱 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>相同初态、动作、模型和控制时钟。到回合结束时满足入篮目标得 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 黄油 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>50 / 50</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
</tbody></table>
<p>相同初态、动作、模型和控制时钟。到回合结束时满足入篮目标得 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 牛奶 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>相同初态、动作、模型和控制时钟。到回合结束时满足入篮目标得 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 巧克力布丁 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>50 / 50</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
</tbody></table>
<p>相同初态、动作、模型和控制时钟。到回合结束时满足入篮目标得 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO 橙汁 · 50 条共同示范</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>46 / 50</td><td>0</td></tr>
</tbody></table>
<p>相同初态、动作、模型和控制时钟。到回合结束时满足入篮目标得 1 分。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="robodojo-bread-slip.html">RoboDojo 夹面包</a></h3>
<p class="task-register-engines">PhysX · 外部轨迹离线分析，核心版本未独立核验</p></div>
<div class="task-register-result"><p><strong>历史证据</strong> · 外部 RoboDojo 两批分别为 19/100 和 65/100。记录追踪了浅抓滚出、邻块碰撞和插槽卡住后脱离。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="amp-lift.html">AMP 抬箱</a></h3>
<p class="task-register-engines">MjLab 1.6.1 · MuJoCo 3.11.0 · MuJoCo Warp 3.11.0</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 三次 0.20 s 探针均完成。同设置不开记录器复跑，0.02 s 的同一项足底力读数也越过一致性门槛。60 秒回合暂无成绩。</p>
<p><a href="historical-retests.html#amp-lift-modern-probe">复测记录与判据</a></p>
</div>
</article>
</div>
```

(tasks-deformables)=
## 布料与软体操作

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>任务与实测版本</span><span>实验结果</span></div>
<article class="task-register-entry">
<div><h3><a href="cloth-comparison.html">布条下垂与覆盖球体</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64 · Newton Physics 1.8.0 / Warp 1.19.0</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 7 个配置各跑 3 个开发工况，合计通过 13/21。拉伸 7/7，下垂 6/7，覆球 0/7。历史留出集和 PhysX 路径待复测。 另有原机器人抓布组合在 MuJoCo 4.0.1 加载时被拒，尚无可比回合。</p>
<p><a href="historical-retests.html#cloth-development-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>布料复测 · 3 个开发工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · XPBD</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · SemiImplicit</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · Featherstone</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · Style3D</th><td>2 / 3</td><td>0</td></tr>
<tr><td>7</td><th scope="row">Newton 1.8.0 · VBD</th><td>1 / 3</td><td>0</td></tr>
</tbody></table>
<p>同一拉伸、下垂和覆球工况，步长 0.5 ms。每通过一个工况得 1 分。材料沿用各引擎原配置。历史留出批次另行报告。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="garment-fold.html">T 恤折半</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · Newton Physics 1.8.0 / Warp 1.19.0 · SuperDex 1.0.1 FP64 · SOFA 26.06.00 · libuipc 0.0.30 · Bullet C++ 3.25 · RaiSim 2.19.0</p></div>
<div class="task-register-result"><p><strong>七引擎实测</strong> · 七种原生配置各跑三组。MuJoCo 通过正向折叠，SuperDex 提前中止。其余五个完整正向回合均未通过原判据。</p>
<p><a href="garment-fold.html">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>T 恤折半 · 同一完整工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>1 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">Newton Physics 1.8.0 · VBD</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">SOFA 26.06.00</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">libuipc 0.0.30 · IPC</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">Bullet C++ 3.25</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">RaiSim 2.19.0 · XPBD</th><td>0 / 1</td><td>0</td></tr>
</tbody></table>
<p>同时通过抬升、翻折、松手、对齐、停稳和几何检查得 1 分。SuperDex 提前中止，见实验详情。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experiments.html#cloth-grasp-replay">机器人夹布、抬升与释放</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1（原设置启动失败） · 3.14.0（历史实跑）</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 两套原场景均在第一步前被 4.0.1 拒绝，原因是离散积分器已移除布边阻尼支持。3.14.0 的一个 9 秒历史场景通过。</p>
<p><a href="historical-retests.html#cloth-grasp-runtime">复测记录与判据</a></p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="rss-wiping.html">海绵擦拭</a></h3>
<p class="task-register-engines">Newton Physics 1.8.0 / MuJoCo Warp 3.17.0 + SuperDex 1.0.1 FP32</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · Newton 1.8.0 完成三对。开启辅助固定 3/3，清洁率均为 95.5%。关闭后 0/3，海绵三次均滑脱。</p>
<p><a href="historical-retests.html#rss-wiping-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>海绵擦拭 · 3 次共同带锁定回合</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">Newton 1.8.0 + SuperDex 1.0.1 FP32</th><td>3 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.6.0 + SuperDex 1.0.1 FP32</th><td>3 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.6.0 + SuperDex 1.0.0 FP32</th><td>3 / 3</td><td>0</td></tr>
</tbody></table>
<p>同一场景、动作和判据。完成擦拭、清洁至少 90% 并归还海绵等条件得 1 分。新版的编译质量与惯量变化仅见于两处固定基座。无锁定对照见详情。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="pd-soft-materials.html">投影动力学柔性材料：五组同网格对照</a></h3>
<p class="task-register-engines">DexLab CPU FP64 · Python 3.12 / NumPy / SciPy</p></div>
<div class="task-register-result"><p><strong>新增实验</strong> · 刚度缩放、50% 大应变与 ν=0.49、1×–1000× 软硬复合、干摩擦接触、DiffPD 反演五组 2D 平面应变对照完成，含失败负例与解析参考。不是真机材料标定，也不含 3D 或 GPU 引擎。</p>
<p><a href="pd-soft-materials.html#pd-experiments">实验协议、五组结果与证据边界</a></p>
</div>
</article>
</div>
```

(tasks-cutting)=
## 切割与刀面推动

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>任务与实测版本</span><span>实验结果</span></div>
<article class="task-register-entry">
<div><h3><a href="cut-push.html">最后一刀直接侧推：豆腐与香蕉</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · ee45965 / 052d193</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 四组弹性、两组黏性侧推全部通过，两版分别同得 4/4 和 2/2。四组无侧推对照均按预期拒绝，一组 1 秒黏性探针也完成。</p>
<p><a href="historical-retests.html#cut-push-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>切割后侧推 · 4 个共同弹性工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>4 / 4</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 052d193</th><td>4 / 4</td><td>0</td></tr>
</tbody></table>
<p>两种材料各两档步长。达到原有连通、1 mm 独立侧移和 0.001 N·s 正向冲量门槛才计 1 分。</p>
</div>
<div class="task-register-ranking">
<table><caption>黏性豆腐侧推 · 2 档共同步长</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 052d193</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>相同 5 Pa·s 黏性、5 mm 网格、6 秒动作和验收。切成三块，并达到相对侧移和正向冲量门槛，每档得 1 分。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="banana-force.html">香蕉单刀测力：20 次采样与 64× 粒子</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · 16236ef / 3be006e</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 25 组全跑完。两版 20 次采样和 4 组敏感性均通过。64 倍粒子组在 0.5 s 时仍离砧板 0.065 mm，两版均未通过。</p>
<p><a href="historical-retests.html#banana-force-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>香蕉单刀测力 · 25 个共同工况</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 16236ef</th><td>24 / 25</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 3be006e</th><td>24 / 25</td><td>0</td></tr>
</tbody></table>
<p>原来的 20 次采样、4 个单因素变化和 1 个 64 倍粒子工况，每个通过得 1 分。64 倍组均未观察到砧板支撑。新版的续算分段也超过原资源门槛。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="cutting.html">历史：豆腐状软块对半切</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM @ 140970f</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 复测 5 例。3 个完整切割工况各形成 2 块、各占 50% 质量。浅切和未切对照均保持连通。</p>
<p><a href="historical-retests.html">复测记录与判据</a></p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="cutting-comparison.html">历史：豆腐连续两刀与三列对比</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · ee45965 / 0c5edcd</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 两档细网格全切都完成 2→3 块。新版和历史源码均 2/2。半步长组的探测相对位移为 2.939 mm，峰值代理重叠为 0.044 mm。未切和第二刀浅切按预期各保留一块和两块。同批的香蕉细网格回归也通过。</p>
<p><a href="historical-retests.html#tofu-sequential-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>豆腐连续两刀 · 2 档共同步长</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 0c5edcd</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>同一 5 mm 网格、5 s 动作和原始验收，0.25、0.125 ms 每档通过得 1 分。速度探测、重叠与切割连通性均纳入判据。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="tofu-scoring.html">豆腐交叉浅切</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · ee45965 / 5599c59</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 四组已复测。两档浅切均通过，两道切口各约 6 mm，底部始终连通。未切对照按预期被拒绝，连续两刀回归切成三块。</p>
<p><a href="historical-retests.html#tofu-crossed-scoring-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>豆腐交叉浅切 · 两档共同步长</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 5599c59</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>5 mm 网格和 4.2 s 动作。切口够深且底部仍连通，每档得 1 分。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="banana-cutting.html">香蕉连续三刀切片</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM @ b85979b</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 三种完整配置均逐刀形成 2、3、4 块。未切只剩 1 块，第三刀浅切保留 3 块。两组负对照都按原判据拒绝。</p>
<p><a href="historical-retests.html#banana-three-cut-retest">复测记录与判据</a></p>
</div>
</article>
</div>
```

(tasks-execution)=
## 仿真运行路径

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>任务与实测版本</span><span>实验结果</span></div>
<article class="task-register-entry">
<div><h3><a href="experience.html#framework-path">原生与框架接入路径</a></h3>
<p class="task-register-engines">MuJoCo / MuJoCo Warp 3.11.0 · Warp 1.16.0 · Isaac Sim 6.1 (source tag)</p></div>
<div class="task-register-result"><p><strong>历史证据</strong> · 对齐四项 GPU 字段后原生支撑仍未通过动量核对，轨迹仍与 Isaac Sim 不同。</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="https://github.com/huangkiki/Dexlab/blob/main/demos/raisim-bumi-mimic/README.zh-CN.md">Bumi 动作模仿</a></h3>
<p class="task-register-engines">RaiSim 2.19.0 · RaiSim 2.16.0（CPU FP64）</p></div>
<div class="task-register-result"><p><strong>近期复测</strong> · 同一份固定 MuJoCo 策略在 2.19.0 完成 5/6 段，在 2.16.0 完成 4/6 段。</p>
<p><a href="historical-retests.html#bumi-fixed-actor-retest">复测记录与判据</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Bumi 固定策略 · 6 段共同参考动作</caption>
<thead><tr><th scope="col">名次</th><th scope="col">配置与实测版本</th><th scope="col">通过 / 总数</th><th scope="col">无效</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">RaiSim 2.19.0</th><td>5 / 6</td><td>0</td></tr>
<tr><td>2</td><th scope="row">RaiSim 2.16.0</th><td>4 / 6</td><td>0</td></tr>
</tbody></table>
<p>从每段动作起点重置，按原规则走完整段得 1 分。</p>
</div>
</article>
</div>
```

[切割任务全集](cutting-experiments.md) · [完整任务盘点](https://github.com/huangkiki/Dexlab/blob/main/docs/inventory/README.zh-CN.md)

<!-- visual-research:end -->

(experiment-reproduction)=
## 复现入口与历史资料

## 苹果抓梗的控制与动力学

右手拇指和食指夹梗，左臂停放。苹果与梗组成 0.2 kg 自由刚体。动作来自已知位姿、逆运动学与固定关节目标；实际位姿由物理引擎积分，物体无附着或位置驱动。连续保持窗口为 11–14 s，接近阶段允许果身接触。

展示相机跟随记录中的苹果，仅用于回放。没有视觉控制、梗断裂或真机准确性的验证结论。

[抓取实现与参数](https://github.com/huangkiki/Dexlab/blob/main/docs/sdf-backends.zh-CN.md) · [全部任务盘点](https://github.com/huangkiki/Dexlab/blob/main/docs/inventory/README.zh-CN.md)

(apple-replays)=
## 连续近景记录

以下是原固定版本的开发场景回放，不代表留出场景成功率。夹布动图保留了已检出的桌体相交失败。

::::{grid} 1 1 2 2
:gutter: 3
:::{grid-item-card} MuJoCo
![MuJoCo](../../../demos/apple-stem-grasp/media/mujoco-sdf.gif)
:::
:::{grid-item-card} SuperDex FP64
![SuperDex FP64](../../../demos/apple-stem-grasp/media/superdex-sdf.gif)
:::
:::{grid-item-card} PhysX
![PhysX](../../../demos/physx-contact/media/physx-sdf.gif)
:::
:::{grid-item-card} 夹布：几何失败
![夹布：几何失败](../../../demos/cloth-folding/media/grasp.gif)
:::
::::

## 真机采集准备

双 UR7e 与两个相同 CTAG2F90D 的[采集协议、空模板和日志校验器](https://github.com/huangkiki/Dexlab/blob/main/docs/hardware/README.zh-CN.md)已提供。命令、实测反馈和独立参考分开记录；未知数据保持未知。此功能只读文件，不控制机器人；格式通过不代表真机标定。

## 摩擦响应开发实验

[16 次平面实验报告](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FRICTION_RESPONSE.zh-CN.md)保留 MuJoCo 3.14.0 / SuperDex FP64 全部成对结果、实际初态、速度区间阻力比与成本。全部运行通过现有平面检查，但低速阻力不同；这不是等效材料标定或引擎精度排名。

(cloth-grasp-replay)=
## 修复后的夹布开发场景

![连续夹持、抬升与释放近景](../../../docs/evidence/cloth-studio/grasp.gif)

一个 9 秒候选通过固定 v3 标准，自接触穿透仍接近阈值。[指标、失败对照、录像溯源与完整命令](https://github.com/huangkiki/Dexlab/blob/main/demos/cloth-folding/SETTLING.zh-CN.md)。该结果不替换上方历史失败，也不证明鲁棒性。

## Drake 斜面首轮准入

官方 1.57.0 / SAP / kLagged / hydroelastic：静止与零摩擦通过全部六例，滑动三例失败，无地面负例被正确拒绝。初始共面故障保留，1 µm 间隙另立协议；不增加新协议可靠覆盖。 [报告 / Report](https://github.com/huangkiki/Dexlab/blob/main/docs/drake-incline-results.zh-CN.md).
