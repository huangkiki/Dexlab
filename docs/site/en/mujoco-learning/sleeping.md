# Native Island Sleeping (Sleeping Islands): Official Documentation Bilingual Reader

**When a scene is filled with resting objects, must the physics engine run collision detection and constraint solving on them at every step?** This page collects the official MuJoCo documentation links and a paragraph-by-paragraph English–Chinese bilingual reader for native **Sleeping Islands** and its prerequisite **Constraint Islands**.

The documentation baseline is pinned to **[MuJoCo 4.0.1](https://github.com/google-deepmind/mujoco/releases/tag/4.0.1)** (checked on 2026-12-10; as verified against 4.1.0, the `programming/simulation.rst` sleeping implementation text is unchanged between 4.0.1 and 4.1.0). These are upstream documentation excerpts and bilingual annotations, not DexLab or MATRiX runtime benchmarks.

## Official documentation and source index

| Topic | Read the Docs (pinned 4.0.1 anchors) | GitHub source / RST / models (4.0.1) |
| --- | --- | --- |
| Computation overview · Sleeping islands | [computation/index.html#sleeping](https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping) | [doc/computation/index.rst (L2173–L2220)](https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/computation/index.rst#L2173-L2220) |
| Prerequisite · Constraint islands | [computation/index.html#soisland](https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland) | [doc/computation/index.rst (L1551–L1577)](https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/computation/index.rst#L1551-L1577) · [src/engine/engine_island.c](https://github.com/google-deepmind/mujoco/blob/4.0.1/src/engine/engine_island.c) |
| Implementation · Simulation / Sleeping | [programming/simulation.html#sisleep](https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep) | [doc/programming/simulation.rst (L1376–L1558)](https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/programming/simulation.rst#L1376-L1558) |
| Subsection anchors · Policy / Sleeping / Waking / Notes | [#sisleeppolicy](https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleeppolicy) · [#sisleepsleeping](https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleepsleeping) · [#sisleepwaking](https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleepwaking) · [#sisleepnotes](https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleepnotes) | — |
| XML Reference · sleep and island options | [`option/flag/sleep`](https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-flag-sleep) · [`option/sleep_tolerance`](https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance) · [`option/flag/island`](https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-flag-island) · [`body/sleep`](https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep) | [doc/XMLreference.rst](https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/XMLreference.rst) |
| Official examples and videos | [Sleeping islands video (YouTube)](https://www.youtube.com/watch?v=vct493lGQ8Q) · [Island visualization video (YouTube)](https://youtu.be/Vc1tq0fFvQA) | [dominos.xml](https://github.com/google-deepmind/mujoco/blob/4.0.1/model/sleep/dominos.xml) · [100_humanoids.xml](https://github.com/google-deepmind/mujoco/blob/4.0.1/model/sleep/100_humanoids.xml) · [init_island_fail.xml](https://github.com/google-deepmind/mujoco/blob/4.0.1/test/engine/testdata/sleep/init_island_fail.xml) |
| Official release history · Changelog | [4.0.1 Changelog](https://mujoco.readthedocs.io/en/4.0.1/changelog.html) ([3.3.6](https://mujoco.readthedocs.io/en/4.0.1/changelog.html#version-3-3-6-september-15-2025) · [3.4.0](https://mujoco.readthedocs.io/en/4.0.1/changelog.html#version-3-4-0-december-5-2025) · [4.0.0](https://mujoco.readthedocs.io/en/4.0.1/changelog.html#version-4-0-0-november-6-2026) · [4.0.1](https://mujoco.readthedocs.io/en/4.0.1/changelog.html#version-4-0-1-november-11-2026)) | [doc/changelog.rst](https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/changelog.rst) |

## Release history: introduced in 3.4.0, not new to 4.0

Native sleeping islands debuted in **MuJoCo 3.4.0 (2025-12-05)** as a preliminary release for early testing rather than first appearing in 4.0.0 / 4.0.1. Its foundation, constraint island discovery, graduated to default earlier in **3.3.6 (2025-09-15)**. Milestones compiled from the official [changelog.rst](https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/changelog.rst):

| Release and date | Key island / sleeping milestones |
| --- | --- |
| **3.3.3** (2025-06-10) | Refactored island implementation so island data is memory-contiguous (`ecb769fc`). |
| **3.3.6** (2025-09-15) | Constraint island discovery and construction documented and **enabled by default**; `mjENBL_ISLAND` replaced by disable bit `mjDSBL_ISLAND` (`ec94bb49`). |
| **3.4.0** (2025-12-05) | **Introduced Sleeping islands** as a preliminary release for early testing (`8734cab3`). |
| **3.8.1** (2026-05-11) | Added island support for the PGS solver (`647af382`). |
| **3.9.0** (2026-05-27) | Flexes allowed to sleep, except completely passive (constraint-free) flexes (`f712eed4`). |
| **3.10.0** (2026-06-22) | Moved island sparse matrix construction from single-threaded `mj_island` into multi-threaded `mj_fwdConstraint` (`96bf8aea`). |
| **3.11.0** (2026-07-27) | Replaced quadratic-scratch DFS flood-fill island discovery with linear-memory Union-Find (`a1f38c8e`); changed default `sleep_tolerance` from `1e-4` to `1e-3` (`ff629889`). |
| **3.12.0** (2026-08-20) | Contacts with mocap bodies wake sleeping objects. |
| **3.14.0** (2026-09-22) | Explicitly disallowed finite-differenced derivatives (`mjd_transitionFD` / `mjd_inverseFD`) when sleeping is enabled. |
| **3.16.0** (2026-10-14) | Updated `mj_setConst` to compute constants for sleeping bodies and resolve automatic sleep policies anew. |
| **3.17.0** (2026-10-22) | Trees marked `sleep="init"` that cannot sleep now issue a warning and start awake instead of throwing an error (`aa0f88e77`); `mujoco.batch` requires persistent mode for models using sleep. |
| **4.0.0** (2026-11-06) | Fixed sleep filtering bugs in history sensors (`aaf2abaa7`, `1b46a496e`); `mj_setConst` wakes all sleeping trees (`13fb7844e`). |
| **4.0.1** (2026-11-11) | Patch release (sparse Cholesky, cylinder multicontact, plugin loading, Windows web viewer); retains the sleeping mechanism above with `<flag sleep="disable"/>` still the default. |

## Prerequisite: Constraint islands

```{raw} html
<p class="bilingual-source">Source: <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland">Computation · Constraint islands (4.0.1)</a> · <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/computation/index.rst#L1551-L1577">doc/computation/index.rst</a> · <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/src/engine/engine_island.c">engine_island.c</a></p>

<figure class="bilingual-figure">
  <img src="../_static/images/mujoco-island.svg" alt="Monolithic constraint Jacobian of size nefc by nv reordered into three independent block-diagonal constraint islands spanning nidof degrees of freedom">
  <figcaption>Source: <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/images/computation/island.svg">MuJoCo 4.0.1 official documentation <code>doc/images/computation/island.svg</code></a> (DeepMind Technologies Limited, Apache-2.0). Left: monolithic constraint Jacobian (<code>nefc × nv</code>). Right: block-diagonalized Jacobian with 3 independently solvable islands spanning <code>nidof</code> constrained DOFs.</figcaption>
</figure>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Consider the abstract graph defined by degrees of freedom (<a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemdof">DOFs</a>) and constraints. A vertex is all the DOFs in a single kinematic <a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">tree</a>; an edge is a constraint (a contact, equality or tendon limit) between two bodies belonging to different trees. A <em>constraint island</em> is a disjoint sub-graph which can be solved for independently, because constraint forces cannot propagate between islands. Constraint island discovery and construction ("islanding") involves finding these disjoint subgraphs and reordering both the DOFs and constraints to make them memory-contiguous. This amounts to a block-diagonalization of the constraint Jacobian <em>J</em>, as illustrated in the figure. On the left is the monolithic Jacobian of size <code>nefc × nv</code>, where we use the <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#framework">corresponding</a> size names from MuJoCo's data structures <code>mjData.nefc</code> and <code>mjModel.nv</code>. On the right is the block-diagonalized Jacobian with 3 islands that can be solved independently. Note that islanding also identifies unconstrained DOFs, so <code>mjData.nidof</code>, the total number of DOFs in all islands, might be smaller than <code>mjModel.nv</code>. While islanding is not free (see implementation in <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/src/engine/engine_island.c"><code>engine_island.c</code></a>), it is worth the effort:</p>
  <p class="bilingual-zh" lang="zh-CN">考虑由自由度（<a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemdof">DOF</a>）与约束构成的抽象图：一个顶点代表同一棵运动学<a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">树</a>内的全部自由度；一条边代表连接两棵不同运动学树中刚体的约束（接触、等式约束或肌腱限位）。<strong>约束岛屿（constraint island）</strong>是一个彼此不连通的子图，可以独立求解，因为约束力无法在不同岛屿之间传递。约束岛屿的发现与构造（“岛屿化 / islanding”）会找出这些互不相交的子图，并对自由度和约束重新排序以使其在内存中连续排布。如图所示，这相当于对约束雅可比矩阵 <em>J</em> 做块对角化：左侧是大小为 <code>nefc × nv</code> 的整体雅可比矩阵（对应 MuJoCo 数据结构 <code>mjData.nefc</code> 与 <code>mjModel.nv</code>）；右侧是块对角化后的雅可比矩阵，包含 3 个可独立求解的岛屿。注意岛屿化同时会识别出无约束自由度，因此全部岛屿中的自由度总数 <code>mjData.nidof</code> 可能小于 <code>mjModel.nv</code>。尽管岛屿化本身并非零开销（详见 <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/src/engine/engine_island.c"><code>engine_island.c</code></a>），但这一投入十分值得：</p>
</div>

<ul class="bilingual-list">
  <li>
    <p class="bilingual-en" lang="en">Different islands require different numbers of iterations to converge, and a monolithic solve would run for the number required by the slowest island.</p>
    <p class="bilingual-zh" lang="zh-CN">不同岛屿收敛所需的迭代次数各不相同；整体求解会被收敛最慢的那个岛屿拖慢，迫使所有自由度陪跑到最慢岛屿所需的迭代次数。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">Unconstrained DOFs are completely untouched by the solver, which otherwise needs to discover that they are unaffected.</p>
    <p class="bilingual-zh" lang="zh-CN">求解器完全无需触碰无约束自由度；否则它还得在计算中自行发现这些自由度不受约束影响。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">Solving separate islands can be multi-threaded.</p>
    <p class="bilingual-zh" lang="zh-CN">相互独立的岛屿可以多线程并行求解。</p>
  </li>
</ul>
```

## Computation overview: Sleeping islands

```{raw} html
<p class="bilingual-source">Source: <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">Computation · Sleeping islands (4.0.1)</a> · <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/computation/index.rst#L2173-L2220">doc/computation/index.rst</a> · <a href="https://www.youtube.com/watch?v=vct493lGQ8Q">Official demo video</a></p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Sleeping is a performance optimization whereby movable elements of the simulation that are detected to be stationary are temporarily removed from the pipeline ("put to sleep"). This optimization is most useful when the model contains a large number of passive objects. The smallest unit which can be asleep or awake is a <a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">kinematic tree</a>, however trees are always put to sleep together with other trees to which they are connected by constraints, hence the term "sleeping <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland">islands</a>".</p>
  <p class="bilingual-zh" lang="zh-CN">休眠（Sleeping）是一项性能优化机制：当仿真中的可动元素被判定为处于静止状态时，将其暂时移出计算流水线（“置入休眠”）。当模型包含大量被动对象时，这项优化收益最大。能够独立处于休眠或清醒状态的最小单位是一棵<a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">运动学树</a>；但凡是被约束连接在一起的多棵树，总是作为一个整体共同进入休眠，因此称为“休眠<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland">岛屿</a>（sleeping islands）”。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">The video on the right demonstrates several aspects of sleeping. First we show the <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/model/sleep/dominos.xml">dominos</a> model, which simulates a traditional "chain reaction" of falling domino bricks. All bricks except one are in a stable equilibrium and quickly go to sleep, but the first brick, which is unstable, remains awake and starts falling. Every time a contact is made between awake and sleeping bricks, the latter are woken automatically. After stabilizing on the ground, piles of bricks are put to sleep again and their associated contacts disappear. This sequence is repeated with island visualization enabled, which recolors geoms according to the first DOF of their island, using darker colors if asleep. At the end of the subclip, sleeping is toggled off and on, demonstrating the speed gain afforded by sleeping (lower right). The second subclip shows a variant of the <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/model/sleep/100_humanoids.xml">100 humanoids</a> model, where all humanoids are <em>initialized asleep</em>. Trees initialized as sleeping can be in any configuration, including floating in mid-air, deep penetration, etc. One humanoid is manually woken by direct user perturbation and then dragged around to wake any other humanoid that it touches.</p>
  <p class="bilingual-zh" lang="zh-CN"><a href="https://www.youtube.com/watch?v=vct493lGQ8Q">官方演示视频</a>展示了休眠机制的多个侧面。第一段是 <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/model/sleep/dominos.xml"><code>dominos.xml</code></a> 模型，仿真经典的多米诺骨牌倒塌“连锁反应”：除第一块处于非稳定姿态外，其余骨牌均处于稳定平衡并很快进入休眠；第一块保持清醒并开始倾倒。每当清醒骨牌与休眠骨牌发生接触时，后者会自动被唤醒。骨牌倒地并稳定堆积后，整堆骨牌又会重新进入休眠，相关接触也随之消失。视频随后开启岛屿可视化重放同一过程：几何体会按所属岛屿的首个自由度重新着色，休眠时颜色更暗；片段末尾反复开关休眠，直观展示休眠带来的速度提升。第二段是 <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/model/sleep/100_humanoids.xml"><code>100_humanoids.xml</code></a> 的变体，所有人形机器人均设为<strong>初始化即休眠（initialized asleep）</strong>：初始化休眠的运动学树可以处于任意构型（包括悬停半空、深度穿透等）；用户通过直接扰动手动唤醒其中一个机器人并拖动它，它会一路唤醒所有被碰到的其他机器人。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">While the smooth dynamics benefit from sleeping, the largest speedup is due to the reduced number of contacts. Sleeping islands behave like static bodies for the purpose of collision detection: all contacts within an island and between the island and static bodies are skipped. In the case of static piles of objects, the number of skipped contacts can be high, leading to substantial speed gains. Contacts between sleeping islands and awake trees are allowed, and indeed are the main automatic trigger for waking, though manual waking is also supported. Because waking happens in the <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#pistages">position stage</a> of the pipeline it is effectively instantaneous, and the woken island will behave exactly as if it was awake all along.</p>
  <p class="bilingual-zh" lang="zh-CN">虽然光滑动力学（smooth dynamics）也会因休眠受益，但最主要的加速来自接触数量的锐减。在碰撞检测中，休眠岛屿的行为等同于静态刚体：岛屿内部以及岛屿与静态刚体之间的所有接触都会被跳过。面对静止堆叠的物体堆，被跳过的接触数量可能非常可观，从而带来显著的加速。休眠岛屿与清醒运动学树之间仍然允许发生接触，而这正是自动唤醒的主要触发机制（同时也支持手动唤醒）。由于唤醒发生在计算流水线的<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#pistages">位置阶段（position stage）</a>，唤醒在效果上是即时的，被唤醒的岛屿随后的物理行为与它一直处于清醒状态完全一致。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Sleeping is off by default and enabled using the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-flag-sleep">sleep</a> flag. A detailed description of the sleeping mechanism is provided in the <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep">Simulation chapter</a> but here we provide a brief overview.</p>
  <p class="bilingual-zh" lang="zh-CN">休眠默认处于关闭状态，通过 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-flag-sleep"><code>sleep</code></a> 标志开启。关于休眠机制的完整实现细节见 <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep">Simulation 章节</a>，此处先给出简要概览。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Sleeping can occur in one of two ways:</p>
  <p class="bilingual-zh" lang="zh-CN">进入休眠有两种途径：</p>
</div>

<ul class="bilingual-list">
  <li>
    <p class="bilingual-en" lang="en"><strong>Automatic:</strong> A tree whose maximum velocity in absolute value is less than the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance">tolerance</a> for <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIglobals.html#glnumericengine"><code>mjMINAWAKE</code></a> time steps is marked as "ready to sleep". If all trees in an island are ready to sleep, they are put to sleep during state advancement.</p>
    <p class="bilingual-zh" lang="zh-CN"><strong>自动休眠（Automatic）：</strong>若一棵树的最大速度绝对值连续 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIglobals.html#glnumericengine"><code>mjMINAWAKE</code></a> 个时间步均低于休眠<a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance">容差（<code>sleep_tolerance</code>）</a>，该树会被标记为“准备休眠（ready to sleep）”。当同一岛屿中的所有树都进入准备休眠状态时，它们会在状态推进阶段统一置入休眠。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en"><strong>Initialized asleep:</strong> By setting the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> attribute of a tree root to <code>"init"</code>, it is marked as "initialized-asleep" and put to sleep during <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjdata"><code>mjData</code></a> initialization.</p>
    <p class="bilingual-zh" lang="zh-CN"><strong>初始化即休眠（Initialized asleep）：</strong>将运动学树根刚体的 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> 属性设为 <code>"init"</code>，该树就会被标记为“初始化休眠”，并在 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjdata"><code>mjData</code></a> 初始化阶段直接置入休眠。</p>
  </li>
</ul>
```

## Implementation details: Policy, sleeping, and waking

```{raw} html
<p class="bilingual-source">Source: <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep">Programming · Simulation · Sleeping islands (4.0.1)</a> · <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/programming/simulation.rst#L1376-L1462">doc/programming/simulation.rst</a></p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Sleeping islands are described in broad strokes in the <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">Computation chapter</a>. Here we focus on implementation details.</p>
  <p class="bilingual-zh" lang="zh-CN">岛屿休眠的总体概念已在 <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">Computation 章节</a>介绍，此处重点说明实现细节。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">The high level sleep state of <a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">trees</a> is described by <code>mjData.tree_asleep</code> (though see caveat below). A negative value means a tree is awake, non-negative means asleep. Maximally awake trees are given the value <code>-(1 + <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIglobals.html#glnumericengine">mjMINAWAKE</a>)</code>, and for every timestep where their velocity falls below the sleep <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance">tolerance</a>, this integer is incremented, up to <code>-1</code>, which means "ready to sleep". If all trees in an island are ready to sleep, they are put to sleep during state advancement and their associated values in <code>tree_asleep</code> are set to a (non-negative) index cycle: the "sleeping island". If any tree in the island is woken, all are woken.</p>
  <p class="bilingual-zh" lang="zh-CN">各棵运动学<a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">树</a>的高层休眠状态由 <code>mjData.tree_asleep</code> 表示（另见下文关于紧凑状态的注意事项）。负值表示该树处于清醒状态，非负值表示处于休眠状态。完全清醒的树其值为 <code>-(1 + <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIglobals.html#glnumericengine">mjMINAWAKE</a>)</code>；此后每经历一个速度低于休眠<a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance">容差</a>的时间步，该整数就加 1，直至达到 <code>-1</code>（代表“准备休眠”）。如果同一岛屿中的所有树都处于准备休眠状态，它们会在状态推进阶段统一休眠，并在 <code>tree_asleep</code> 中写入一组（非负的）循环索引环——即“休眠岛屿”。只要岛屿中任意一棵树被唤醒，整座岛屿的所有树都会一并唤醒。</p>
</div>
```

### Sleep policy

```{raw} html
<p class="bilingual-source">Anchor: <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleeppolicy">programming/simulation.html#sisleeppolicy</a></p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">The ability of a kinematic tree to sleep is governed by a policy determined at model compile time. The compiler automatically determines the <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjtsleeppolicy">policy</a> to be either <code>"allowed"</code> or <code>"never"</code>, though these can be overridden using the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> attribute (see documentation therein). There is also a special <code>"init"</code> sleep policy, see next section.</p>
  <p class="bilingual-zh" lang="zh-CN">一棵运动学树能否休眠由模型编译阶段确定的策略决定。编译器会自动将<a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjtsleeppolicy">策略（<code>mjtSleepPolicy</code>）</a>判定为 <code>"allowed"</code> 或 <code>"never"</code>，用户也可以通过 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> 属性进行覆写（详见对应 XML 文档）。此外还有一种特殊的 <code>"init"</code> 休眠策略，见下一节。</p>
</div>
```

### Sleeping

```{raw} html
<p class="bilingual-source">Anchor: <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleepsleeping">programming/simulation.html#sisleepsleeping</a></p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Sleeping can happen in one of two ways:</p>
  <p class="bilingual-zh" lang="zh-CN">进入休眠有两种途径：</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><strong>Automatic:</strong> The velocity threshold described above is w.r.t. the infinity norm (largest absolute value) of all velocities associated with an island. Before taking this norm, velocities are scaled elementwise by <code>mjModel.dof_length</code> because rotational and translational velocities have different units. The length of a translational DOF is 1; the length of a rotational DOF corresponds to the mean length of its associated geometry. Thus <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance"><code>sleep_tolerance</code></a> has units of <code>[length/time]</code>.</p>
  <p class="bilingual-zh" lang="zh-CN"><strong>自动休眠：</strong>前文提到的速度阈值针对岛屿所关联全部速度的无穷范数（最大绝对值）。在取范数之前，由于角速度与线速度量纲不同，各自由度速度会先按元素乘以 <code>mjModel.dof_length</code> 进行尺度归一：平动自由度的长度为 1，转动自由度的长度对应其关联几何体的平均特征长度。因此，<a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance"><code>sleep_tolerance</code></a> 的量纲统一为 <code>[长度/时间]</code>。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">When an island is put to sleep, its associated velocities are set to 0. Therefore, on any timestep where islands are put to sleep, all velocity-dependent quantities must be recomputed before the sleep state is propagated using a call to <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-forwardskip"><code>mj_forwardSkip</code></a>.</p>
  <p class="bilingual-zh" lang="zh-CN">当一个岛屿进入休眠时，其关联速度会被清零。因此，在任意发生岛屿入睡的时间步里，必须在传播休眠状态之前调用 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-forwardskip"><code>mj_forwardSkip</code></a> 重新计算所有速度相关派生量。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">If any tree in the island has the <code>"never"</code> sleep policy, the entire island cannot sleep.</p>
  <p class="bilingual-zh" lang="zh-CN">只要岛屿中有任意一棵树的策略为 <code>"never"</code>，整座岛屿就都不能进入休眠。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><strong>Initialized asleep:</strong> By setting the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> attribute of a tree root to <code>"init"</code>, it is marked as "initialized asleep" and put to sleep during <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjdata"><code>mjData</code></a> initialization. This is useful for large models where waiting for many trees to fall asleep can be expensive.</p>
  <p class="bilingual-zh" lang="zh-CN"><strong>初始化即休眠：</strong>把树根刚体的 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> 属性设为 <code>"init"</code>，该树就会被标记为“初始化即休眠”，在 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjdata"><code>mjData</code></a> 初始化时直接进入休眠。这对于大型模型尤为实用，因为等待大量树逐步静止再自然入睡可能非常耗时。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Since trees which share contacts or are otherwise in the same island must sleep together, if some trees in an island are initialized as sleeping, all of them must be marked as such. <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/test/engine/testdata/sleep/init_island_fail.xml">This model</a> contains an example XML which does not meet this condition. When trees cannot be slept, during compilation or later in <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-resetdata"><code>mj_resetData</code></a> (e.g., because a control callback applies force to them), a warning is issued and those trees start awake. Finally, note that the initialized-asleep feature is only available for the default configuration (and not keyframes, see discussion below).</p>
  <p class="bilingual-zh" lang="zh-CN">由于共享接触或处于同一约束岛屿的树必须同时休眠，若某岛屿中有部分树被设为初始化休眠，则该岛屿内的所有树都必须同样标记。<a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/test/engine/testdata/sleep/init_island_fail.xml"><code>init_island_fail.xml</code></a> 给出了不满足该条件的反例。无论是在编译期，还是在后续调用 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-resetdata"><code>mj_resetData</code></a> 时（例如控制回调对它们施加了力），只要某些树无法被置入休眠，引擎就会发出警告并让这些树以清醒状态启动。最后需要注意：初始化休眠特性仅适用于默认构型，不支持关键帧（keyframe，详见下文讨论）。</p>
</div>
```

### Waking

```{raw} html
<p class="bilingual-source">Anchor: <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleepwaking">programming/simulation.html#sisleepwaking</a></p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Waking happens at the beginning of the timestep, either during <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-kinematics"><code>mj_kinematics</code></a> or soon thereafter during the <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#pistages">position stage</a> of the simulation pipeline. A sleeping island is woken up according to the following criteria:</p>
  <p class="bilingual-zh" lang="zh-CN">唤醒发生在时间步之初，要么在 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-kinematics"><code>mj_kinematics</code></a> 中完成，要么紧随其后在仿真流水线的<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#pistages">位置阶段（position stage）</a>触发。满足以下任一判据时，休眠岛屿就会被唤醒：</p>
</div>

<ul class="bilingual-list">
  <li>
    <p class="bilingual-en" lang="en">Its associated configuration <code>qpos</code> is changed by the user, for example when repositioning the configuration interactively when the simulation is paused.</p>
    <p class="bilingual-zh" lang="zh-CN">其关联的广义位置 <code>qpos</code> 被用户修改（例如在仿真暂停时交互式拖动调整构型）。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">Its associated velocity <code>qvel</code> or applied forces <code>qfrc_applied</code> or <code>xfrc_applied</code> are set by the user to a non-zero value, for example when perturbing the model interactively during simulation. Note that the check is performed by bytewise comparison to 0, so setting an associated element to the floating point value <code>-0.0</code> will wake the island but have no other side-effects.</p>
    <p class="bilingual-zh" lang="zh-CN">其关联速度 <code>qvel</code> 或外加力 <code>qfrc_applied</code>、<code>xfrc_applied</code> 被用户设为非零值（例如在仿真中交互式施加扰动）。注意该检查采用<strong>与 0 的逐字节比对</strong>，因此把对应元素设为浮点负零 <code>-0.0</code> 即可无副作用地唤醒整座岛屿。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">It comes into contact with an awake tree. Waking due to contact leads to collision detection being run <em>twice</em>, but only on the timestep when it occurs. This is required in order to detect contacts inside the island and between the island and the world, which were skipped in the first run when it was deemed asleep.</p>
    <p class="bilingual-zh" lang="zh-CN">它与一棵清醒的树发生接触。由接触触发的唤醒会使碰撞检测在<strong>发生唤醒的那一个时间步</strong>运行<em>两次</em>——因为第一轮检测时该岛屿仍被视为休眠，跳过了岛屿内部以及岛屿与静态世界之间的接触，唤醒后必须再检测一次以补全这些接触。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">It comes into contact with a <a href="https://mujoco.readthedocs.io/en/4.0.1/modeling.html#cmocap">mocap body</a>, or is connected to one by an active equality constraint. Mocap bodies count as awake, since the user can move them at any time.</p>
    <p class="bilingual-zh" lang="zh-CN">它与 <a href="https://mujoco.readthedocs.io/en/4.0.1/modeling.html#cmocap">mocap 刚体</a>发生接触，或通过激活的等式约束与之相连。因为用户随时可能移动 mocap 刚体，mocap 刚体一律视作清醒。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">It is connected to an awake tree by an active equality constraint or limited tendon.</p>
    <p class="bilingual-zh" lang="zh-CN">它通过激活的等式约束或带限位的肌腱（limited tendon）与清醒树相连。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">It is connected by an equality constraint to a sleeping tree in a different island. For this to occur, the equality must have been disabled when both trees were put to sleep.</p>
    <p class="bilingual-zh" lang="zh-CN">它通过等式约束与另一座休眠岛屿中的树相连（这种情形只会在两棵树入睡时该等式约束处于禁用状态、之后又被重新启用时出现）。</p>
  </li>
</ul>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">The automatic wake criteria listed above are designed so that sleeping islands behave as if they were awake, but this is not always the case. For example, if free bodies on the floor are put to sleep and then gravity is reversed, they will remain sleeping in place until woken for another reason. The most extreme example of non-physicality are islands which are initialized asleep. These can be placed in mid-air or in deep collisions, but will not move until woken.</p>
  <p class="bilingual-zh" lang="zh-CN">上述自动唤醒判据旨在让休眠岛屿的表现尽量等同于一直清醒，但并非在所有场景下都严格成立。例如，如果地面上的自由刚体已经休眠，随后用户反转重力方向，它们仍会留在原地继续休眠，直到由其他原因唤醒。最极端的非物理例子是“初始化即休眠”的岛屿：它们即便被放在半空或处于深度穿插状态，在被唤醒前也不会发生任何运动。</p>
</div>
```

## Engineering caveats and boundaries (Simulation: Notes)

```{raw} html
<p class="bilingual-source">Source: <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleepnotes">Programming · Simulation · Notes (4.0.1)</a> · <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/programming/simulation.rst#L1463-L1558">doc/programming/simulation.rst</a></p>
```

### Sleeping actuators

```{raw} html
<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">As explained in the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> documentation, trees with actuators are by default not allowed to sleep, but this can be overridden by the user. The reason sleeping is not allowed by default is that once an actuator is marked as asleep, the computation required to wake it is no longer performed. Even if it were performed (i.e. if actuation forces were always computed for all actuators, regardless of their sleep state), this computation happens in acceleration/force stage, by which time it is already too late to wake a tree, since waking must happen in the position stage. Therefore, if a tree with actuators is allowed to sleep, waking must be done manually by touching the associated velocities or forces, as described above.</p>
  <p class="bilingual-zh" lang="zh-CN">如 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>body/sleep</code></a> 文档所述，带执行器的运动学树默认不允许休眠，但用户可手动覆写。默认禁止的原因在于：执行器一旦被标记为休眠，触发唤醒所需的计算就不再执行；即便强行对所有执行器计算驱动力，驱动力也产生于加速度/力阶段，而唤醒必须在位置阶段完成，届时早已来不及唤醒该树。因此，若用户显式允许带执行器的树休眠，就必须如前文所述，通过修改其关联速度或外力（如写入 <code>-0.0</code>）来手动唤醒。</p>
</div>
```

### Sleeping sensors

```{raw} html
<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">For most sensors, we can skip the computation of their values when their associated objects are asleep, reporting the value that was computed when those objects were last awake. Some sensors are always awake, but disabling sleep will not affect their computed values:</p>
  <p class="bilingual-zh" lang="zh-CN">对于大多数传感器，当其关联对象休眠时可以直接跳过计算，沿用对象最后一次清醒时算得的读数。以下几类传感器始终保持清醒，且是否开启休眠不会影响它们的计算结果：</p>
</div>

<ul class="bilingual-list">
  <li>
    <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-rangefinder"><code>rangefinder</code></a> sensors are always awake; the sleep state of the site they are attached to is not relevant to the reported value.</p>
    <p class="bilingual-zh" lang="zh-CN"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-rangefinder"><code>rangefinder</code></a> 测距传感器始终清醒；它所附着 site 的休眠状态不影响读数。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-clock"><code>clock</code></a> sensors are always awake (no associated object).</p>
    <p class="bilingual-zh" lang="zh-CN"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-clock"><code>clock</code></a> 时钟传感器始终清醒（无关联对象）。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-user"><code>user</code></a> and <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-plugin"><code>plugin</code></a> sensors are always awake.</p>
    <p class="bilingual-zh" lang="zh-CN"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-user"><code>user</code></a> 自定义传感器与 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-plugin"><code>plugin</code></a> 插件传感器始终清醒。</p>
  </li>
</ul>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Some sensors are always awake, yet disabling sleep may affect their computed value. These are sensors that explicitly depend on the presence of contacts, yet the contacts that were present when they were last awake are not sufficient to determine their current value:</p>
  <p class="bilingual-zh" lang="zh-CN">另有一类传感器同样始终清醒，但关闭或开启休眠可能改变其计算结果——它们显式依赖接触是否存在，而对象最后清醒时的接触并不足以决定当前的读数：</p>
</div>

<ul class="bilingual-list">
  <li>
    <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-contact"><code>contact</code></a> sensors that have no object specifier (match all contacts).</p>
    <p class="bilingual-zh" lang="zh-CN">未指定对象的 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-contact"><code>contact</code></a> 传感器（匹配全部接触）。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-contact"><code>contact</code></a> sensors whose only object specifier is static.</p>
    <p class="bilingual-zh" lang="zh-CN">仅指定了静态对象的 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-contact"><code>contact</code></a> 传感器。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-contact"><code>contact</code></a> sensors that use the <code>site</code> attribute.</p>
    <p class="bilingual-zh" lang="zh-CN">使用 <code>site</code> 属性的 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-contact"><code>contact</code></a> 传感器。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-force"><code>force</code></a> or <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-torque"><code>torque</code></a> sensors attached to a static body (e.g., a weight sensor on the floor).</p>
    <p class="bilingual-zh" lang="zh-CN">附着在静态刚体上的 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-force"><code>force</code></a> 或 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#sensor-torque"><code>torque</code></a> 传感器（例如地面上的称重传感器）。</p>
  </li>
</ul>
```

### Provisional choices

```{raw} html
<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Some implementation choices are provisional and subject to change.</p>
  <p class="bilingual-zh" lang="zh-CN">部分实现决策目前仍属于临时选择，未来可能会调整。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">A concrete example is the decision to hard-code the value of <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIglobals.html#glnumericengine"><code>mjMINAWAKE</code></a> instead of exposing it to the user as a runtime option. This was done for two reasons. First, in our experiments, we've found that changing this value is equivalent to changing the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance"><code>sleep_tolerance</code></a>, which is the more useful knob. Second, one could argue for a time-to-sleep semantic that is in units of time rather than an integer number of timesteps. Until there is clear evidence that one or both of these reasons are invalid, we've opted for a simple numeric constant.</p>
  <p class="bilingual-zh" lang="zh-CN">一个具体例子是将 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIglobals.html#glnumericengine"><code>mjMINAWAKE</code></a> 硬编码为常量，而不是作为运行时选项暴露给用户。这出于两方面原因：首先，在官方实验中，调节该步数的效果与调节更实用的旋钮 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance"><code>sleep_tolerance</code></a> 基本等价；其次，休眠等待语义按“物理时间”还是“整数步数”来定义尚有讨论空间。在出现明确证据推翻上述一点或两点之前，官方选择先保持为一个简单的数值常量。</p>
</div>
```

### Static bodies

```{raw} html
<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Besides the main optimization of allowing kinematic trees to sleep, the sleep feature also includes another, related optimization: the skipping of computation related to static bodies. This can be valuable if, for example, the world body or its static children contain a large number of geoms, whose poses will be computed only once.</p>
  <p class="bilingual-zh" lang="zh-CN">除了允许运动学树休眠这一核心优化外，休眠特性还包含另一项相关优化：跳过与静态刚体相关的重复计算。例如当 world 刚体或其静态子刚体挂有大量几何体时，它们的位姿只需计算一次，这一优化就会很有价值。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">This leads to a subtle (if unlikely) "gotcha". Although it is allowed to enable sleeping during simulation, sleeping must be enabled either at initialization time or after at least one <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-step"><code>mj_step</code></a>. To wit:</p>
  <p class="bilingual-zh" lang="zh-CN">这引出了一个隐蔽的“陷阱（gotcha）”：虽然允许在仿真中途动态开启休眠，但<strong>必须在初始化阶段就开启，或者至少执行过一次 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-step"><code>mj_step</code></a> 之后再开启</strong>。具体示例：</p>
</div>
```

```c
// this is OK:
mjData* d = mj_makeData(m);            // sleeping is enabled at init time
mj_step(m, d);
...

// this is also OK:
mjData* d = mj_makeData(m);            // sleeping is disabled at init time
mj_step(m, d);
...
m->opt.enableflags |= mjENABLE_SLEEP;  // enable sleeping after at least one step
mj_step(m, d);

// this is an error:
mjData* d = mj_makeData(m);            // sleeping is disabled at init time
m->opt.enableflags |= mjENABLE_SLEEP;  // enable sleeping
mj_step(m, d);                         // undefined behavior, static elements not computed
```

### Violated assumptions

```{raw} html
<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Sleeping breaks several assumptions that are baked into the core of MuJoCo (and continue to hold if sleeping is disabled).</p>
  <p class="bilingual-zh" lang="zh-CN">启用休眠会打破几条深深嵌入 MuJoCo 内核的假设（当休眠关闭时，这些假设依然成立）：</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><em>Pipeline stages:</em> It is usually guaranteed that no velocity-related quantities will be read before the end of the position stage and that no force-related quantities will be read before the end of velocity stage. This assumption, which lies at the heart of the <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-step1"><code>mj_step1</code></a>/<a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-step2"><code>mj_step2</code></a> split, is violated by the reading of <code>qvel</code>, <code>qfrc_applied</code> and <code>xfrc_applied</code> in <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-kinematics"><code>mj_kinematics</code></a>.</p>
  <p class="bilingual-zh" lang="zh-CN"><strong>流水线阶段隔离（Pipeline stages）：</strong>通常 MuJoCo 保证在位置阶段结束前不会读取任何速度相关量，在速度阶段结束前不会读取任何力相关量——这也是 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-step1"><code>mj_step1</code></a> / <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-step2"><code>mj_step2</code></a> 拆分的核心前提。启用休眠后，<a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-kinematics"><code>mj_kinematics</code></a> 会提前读取 <code>qvel</code>、<code>qfrc_applied</code> 与 <code>xfrc_applied</code>，从而打破这一假设。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><em>Compact state:</em> While the sleep state is notionally given by <code>mjData.tree_asleep</code>, this is a mirage. Once an island is asleep, the entire subset of position and velocity-dependent quantities in <code>mjData</code> associated with it becomes a pre-computed latent state that is "waiting for the island to wake up". For this reason, the only way to fully save and restore the state of a simulation with sleeping elements is to <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-copydata">copy</a> the entire <code>mjData</code> structure. This is also the reason why sleep initialization is only available for the default configuration and not for keyframes. Note that saving and loading the state using the <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#gestate">standard tools</a> remains a valid operation, merely that sleeping islands will be implicitly woken up.</p>
  <p class="bilingual-zh" lang="zh-CN"><strong>紧凑状态（Compact state）：</strong>表面上看休眠状态似乎只存在 <code>mjData.tree_asleep</code> 中，但这其实是一种错觉。一旦某个岛屿入睡，<code>mjData</code> 中与它相关的整套位置与速度派生量就变成了一份预计算好的“潜藏状态（latent state）”，静待岛屿被唤醒时直接复用。因此，想要完整保存并恢复含休眠元素的仿真状态，唯一方式是使用 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-copydata"><code>mj_copyData</code></a> 复制整个 <code>mjData</code> 结构体；这也是初始化休眠仅支持默认构型而不支持关键帧的原因。使用<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#gestate">标准状态工具</a>（如 <code>mj_getState</code> / <code>mj_setState</code>）读写状态仍然合法，只是加载时会隐式唤醒休眠岛屿。</p>
</div>
```

### RK4 integrator and finite-differenced derivatives

```{raw} html
<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><strong>RK4 integrator:</strong> The RK4 integrator is not currently supported, due to the subtleties of waking inside the sub-steps.</p>
  <p class="bilingual-zh" lang="zh-CN"><strong>RK4 积分器：</strong>由于子步内部触发唤醒存在复杂边界，目前暂不支持 RK4 积分器。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><strong>Finite-differenced derivatives:</strong> <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mjd-transitionfd"><code>mjd_transitionFD</code></a> and <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mjd-inversefd"><code>mjd_inverseFD</code></a> are not supported, since their repeated evaluations change the sleep state.</p>
  <p class="bilingual-zh" lang="zh-CN"><strong>有限差分导数：</strong>暂不支持 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mjd-transitionfd"><code>mjd_transitionFD</code></a> 与 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mjd-inversefd"><code>mjd_inverseFD</code></a>，因为它们的反复求值会改变休眠状态。</p>
</div>
```

## XML Reference options

```{raw} html
<p class="bilingual-source">Source: <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html">XML Reference (4.0.1)</a> · <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/doc/XMLreference.rst">doc/XMLreference.rst</a></p>
```

### `option/flag/sleep`

```{raw} html
<p class="bilingual-source">Anchor: <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-flag-sleep">XMLreference.html#option-flag-sleep</a> (type <code>[disable, enable]</code>, default <code>"disable"</code>)</p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">This flag enables <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">sleeping</a>. Disabling this flag when some trees are sleeping will wake them.</p>
  <p class="bilingual-zh" lang="zh-CN">该标志用于开启<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">休眠</a>功能。当场景中存在休眠树时关闭该标志，会立即将它们唤醒。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><strong>Attention — flag value at initialization time:</strong> Unlike any other <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-flag">flag</a>, the <code>sleep</code> flag has an effect during <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjdata"><code>mjData</code></a> <strong>initialization</strong> (<a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-makedata"><code>mj_makeData</code></a> or <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-resetdata"><code>mj_resetData</code></a>). First, it must be set at initialization time in order for the <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep"><code>sleep="init"</code></a> policy to take effect. Second, it must be set in order for static quantities to be computed. See <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep">implementation notes</a> for more details.</p>
  <p class="bilingual-zh" lang="zh-CN"><strong>注意（初始化时的标志值）：</strong>与其他所有 <code>option/flag</code> 不同，<code>sleep</code> 标志在 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjdata"><code>mjData</code></a> <strong>初始化</strong>阶段（<a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-makedata"><code>mj_makeData</code></a> 或 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-resetdata"><code>mj_resetData</code></a>）就会生效：第一，必须在初始化时开启，<code>sleep="init"</code> 策略才会起作用；第二，必须在初始化时开启，静态元素的衍生量才会被预计算。详见<a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep">实现说明</a>。</p>
</div>
```

### `option/sleep_tolerance`

```{raw} html
<p class="bilingual-source">Anchor: <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-sleep-tolerance">XMLreference.html#option-sleep-tolerance</a> (type <code>real</code>, default <code>"1e-3"</code>)</p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">Velocity tolerance below which <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">sleeping</a> is allowed.</p>
  <p class="bilingual-zh" lang="zh-CN">允许进入<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">休眠</a>的速度容差阈值（经 <code>dof_length</code> 归一后的量纲为 <code>[长度/时间]</code>，自 3.11.0 起默认值为 <code>1e-3</code>）。</p>
</div>
```

### `option/flag/island`

```{raw} html
<p class="bilingual-source">Anchor: <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#option-flag-island">XMLreference.html#option-flag-island</a> (type <code>[disable, enable]</code>, default <code>"enable"</code>)</p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">This flag enables discovery and construction of constraint islands: disjoint sets of constraints and degrees-of-freedom that do not interact and can be solved independently. Islanding is not yet supported by the PGS solver. See <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland">Constraint islands</a> for more details. The <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjtvisflag"><code>mjVIS_ISLAND</code></a> enables <a href="https://youtu.be/Vc1tq0fFvQA">island visualization</a>.</p>
  <p class="bilingual-zh" lang="zh-CN">该标志启用约束岛屿的发现与构造：即互不耦合、可独立求解的约束与自由度不相交集合。详见 <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland">Constraint islands</a>。通过 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APItypes.html#mjtvisflag"><code>mjVIS_ISLAND</code></a> 可开启<a href="https://youtu.be/Vc1tq0fFvQA">岛屿可视化</a>。（Note: the 4.0.1 XML reference prose still carries the older sentence stating PGS does not support islands; per the official <a href="https://mujoco.readthedocs.io/en/4.0.1/changelog.html">changelog</a>, PGS island support was added in 3.8.1.）</p>
</div>
```

### `body/sleep`

```{raw} html
<p class="bilingual-source">Anchor: <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#body-sleep">XMLreference.html#body-sleep</a> (type <code>[auto, never, allowed, init]</code>, default <code>"auto"</code>)</p>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en"><a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">Sleep</a> policy for the tree under this body. This attribute is only supported by moving bodies which are the root of a kinematic <a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">tree</a>. For the default <code>auto</code>, the compiler will set the sleep policy as follows:</p>
  <p class="bilingual-zh" lang="zh-CN">控制该刚体所属运动学树的<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#sleeping">休眠</a>策略。此属性仅适用于作为运动学<a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemtree">树</a>根节点的可动刚体。在默认的 <code>auto</code> 模式下，编译器按以下规则自动设定策略：</p>
</div>

<ul class="bilingual-list">
  <li>
    <p class="bilingual-en" lang="en">A tree which is affected by actuators is not allowed to sleep (overridable).</p>
    <p class="bilingual-zh" lang="zh-CN">受执行器作用的树不允许休眠（可覆写）。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">Trees which are connected by tendons which have non-zero stiffness and damping are not allowed to sleep (overridable).</p>
    <p class="bilingual-zh" lang="zh-CN">通过具有非零刚度和阻尼的肌腱相连的树不允许休眠（可覆写）。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">Trees which are connected by tendons which connect more than two trees are not allowed to sleep (not overridable).</p>
    <p class="bilingual-zh" lang="zh-CN">由跨越超过两棵树的肌腱所连接的树不允许休眠（不可覆写）。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">Constraint-free <a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemflex">flexes</a> are not allowed to sleep (not overridable).</p>
    <p class="bilingual-zh" lang="zh-CN">无约束的 <a href="https://mujoco.readthedocs.io/en/4.0.1/overview.html#elemflex">flex</a>（软体）不允许休眠（不可覆写）。</p>
  </li>
  <li>
    <p class="bilingual-en" lang="en">All other trees are allowed to sleep (overridable).</p>
    <p class="bilingual-zh" lang="zh-CN">其余所有树均允许休眠（可覆写）。</p>
  </li>
</ul>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">The policies <code>never</code> and <code>allowed</code> constitute user overrides of the automatic compiler policy.</p>
  <p class="bilingual-zh" lang="zh-CN"><code>never</code> 与 <code>allowed</code> 用于用户手动覆写编译器的自动策略。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">The <code>init</code> sleep policy can only be specified by the user and means "initialize this tree as asleep". This policy is implemented in <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-resetdata"><code>mj_resetData</code></a> and <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-makedata"><code>mj_makeData</code></a> and only applies to the default configuration. If a <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#keyframe"><code>keyframe</code></a> changes the configuration of (or assigns nonzero velocity to) a sleeping tree, it will be woken up. This policy is useful for very large models where waiting for the automatic sleeping mechanism to kick in can be expensive. Trees initialized as sleeping can be placed in unstable configurations like deep penetration or in mid-air, but will only move when woken up. Also note that this policy can fail. For example if a tree marked as <code>sleep="init"</code> is in contact with a tree not marked as such (i.e., they are in the same <a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland">island</a>) then it is impossible to put the tree to sleep; for such <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/test/engine/testdata/sleep/init_island_fail.xml">models</a> a warning is issued and the trees which could not be slept start awake.</p>
  <p class="bilingual-zh" lang="zh-CN"><code>init</code> 策略只能由用户显式指定，意为“将该树初始化为休眠状态”。该策略在 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-resetdata"><code>mj_resetData</code></a> 与 <a href="https://mujoco.readthedocs.io/en/4.0.1/APIreference/APIfunctions.html#mj-makedata"><code>mj_makeData</code></a> 中执行，且仅作用于默认构型。如果 <a href="https://mujoco.readthedocs.io/en/4.0.1/XMLreference.html#keyframe"><code>keyframe</code></a> 改变了休眠树的构型（或赋予非零速度），该树会被唤醒。对于超大型模型，等待自动休眠生效开销较大，<code>init</code> 策略非常有用；设为初始化休眠的树可以置于深度穿插或悬停半空等非稳定构型，且在被唤醒前不会运动。另须注意该策略可能失败：例如一棵标记为 <code>sleep="init"</code> 的树与另一棵未标记的树发生接触（即位于同一<a href="https://mujoco.readthedocs.io/en/4.0.1/computation/index.html#soisland">岛屿</a>），则无法令其休眠；对于这类<a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/test/engine/testdata/sleep/init_island_fail.xml">模型</a>，引擎会发出警告，并让无法休眠的树以清醒状态启动。</p>
</div>

<div class="bilingual-pair">
  <p class="bilingual-en" lang="en">See <a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep">implementation notes</a> for more details.</p>
  <p class="bilingual-zh" lang="zh-CN">更多细节见<a href="https://mujoco.readthedocs.io/en/4.0.1/programming/simulation.html#sisleep">实现说明</a>。</p>
</div>
```

## Self-check: two common engineering pitfalls

<details><summary>1. Sleep is disabled in the model. You call <code>mj_makeData(m)</code>, immediately set <code>m-&gt;opt.enableflags |= mjENABLE_SLEEP</code>, and then call <code>mj_step(m, d)</code>. What goes wrong?</summary><p>Undefined behavior. Enabling sleep also skips recomputation for static bodies; when sleep was disabled during <code>mj_makeData</code>, static element poses were not yet computed. Enable sleeping before <code>mj_makeData</code> or execute at least one <code>mj_step</code> before turning the flag on.</p></details>

<details><summary>2. Why does saving with <code>mj_getState</code> and restoring with <code>mj_setState</code> fail to keep sleeping islands asleep?</summary><p>Because once an island sleeps, its position- and velocity-dependent quantities in <code>mjData</code> act as a pre-computed latent state—<code>tree_asleep</code> alone is not self-sufficient. Standard state tools remain valid but implicitly wake sleeping islands on load. Preserving sleeping states requires copying the entire <code>mjData</code> via <code>mj_copyData</code>, which is also why <code>mujoco.batch</code> requires <code>persistent=True</code> for models with sleep enabled.</p></details>

<p class="note">Attribution and license: English documentation excerpts and <code>island.svg</code> are copyright DeepMind Technologies Limited, pinned to MuJoCo <code>4.0.1</code> and reproduced with attribution under the upstream <a href="https://github.com/google-deepmind/mujoco/blob/4.0.1/LICENSE">Apache-2.0 license</a>.</p>

Read more: [Understand MuJoCo 4](mujoco4.md) · [Performance: latency before throughput](performance.md) · [Solvers and integration (3.15 source baseline)](../learn/mujoco/docs/solvers-and-integration.md) · [State and time (3.15 source baseline)](../learn/mujoco/docs/state-and-time.md) · [CPU batching (3.15 source baseline)](../learn/mujoco/docs/cpu-batching.md)
