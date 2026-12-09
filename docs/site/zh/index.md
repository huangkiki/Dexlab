# DexLab

```{raw} html
<div class="home story-home" id="top">
<div class="home-opening">
<div class="home-intro">
  <header class="story-hero" aria-labelledby="home-heading">
    <h1 id="home-heading">DexLab<span>.</span></h1>
    <p class="hero-thesis">用仿真练技能，<br><strong>用实验验仿真。</strong></p>
    <p class="hero-guide">
      <a class="hero-guide-primary" href="_static/research/dexterous-simulation.html">研究导读：当我们在讨论灵巧操作仿真时，我们在讨论什么？ →</a>
      <a class="hero-guide-secondary" href="#experiments">看实验结果 ↓</a>
    </p>
  </header>

  <figure class="home-overview" data-home-reveal id="architecture" aria-label="DexLab 架构图">
    <a id="architecture-heading" href="_static/images/dexlab-architecture.png" target="_blank" rel="noopener" aria-label="打开 DexLab 架构图原图">
      <picture>
        <source srcset="_static/images/dexlab-architecture.webp" type="image/webp">
        <img src="_static/images/dexlab-architecture.png" width="1804" height="872" loading="eager" decoding="async" alt="DexLab 架构图：从任务、被测系统、动作执行和物理后端，到原始记录与独立评分，再把实验结果反馈回系统改动。">
      </picture>
    </a>
    <figcaption>DexLab 实验流程。<a href="coverage.html">各任务和引擎的测试状态 →</a></figcaption>
  </figure>

<!-- stable-engines:start -->
  <aside class="home-engine-retest" aria-labelledby="home-engine-heading">
    <div class="home-engine-head">
      <h2 id="home-engine-heading">已测 11 个引擎</h2>
      <time class="home-engine-updated" datetime="2026-12-09">更新于 2026-12-09</time>
    </div>
    <table class="home-engine-matrix">
      <thead><tr><th scope="col">引擎</th><th scope="col">斜面</th><th scope="col">折衣</th><th scope="col">接触</th><th scope="col">软体</th></tr></thead>
      <tbody>
        <tr><th scope="row">MuJoCo <small>4.0.1</small></th><td class="is-score">3/9</td><td class="is-pass">1/1</td><td class="is-tested" title="已测" aria-label="已测">●</td><td class="is-tested" title="已测" aria-label="已测">●</td></tr>
        <tr><th scope="row">SuperDex <small>1.0.1</small></th><td class="is-score">8/9</td><td class="is-bound">中止</td><td class="is-tested" title="已测" aria-label="已测">●</td><td class="is-tested" title="已测" aria-label="已测">●</td></tr>
        <tr><th scope="row">PhysX <small>5.9.1</small></th><td class="is-score">7/9†</td><td class="is-none">—</td><td class="is-tested" title="已测" aria-label="已测">●</td><td class="is-tested" title="已测" aria-label="已测">●</td></tr>
        <tr><th scope="row">Genesis <small>1.5.0</small></th><td class="is-score">6/9</td><td class="is-none">—</td><td class="is-tested" title="已测" aria-label="已测">●</td><td class="is-tested" title="已测" aria-label="已测">●</td></tr>
        <tr><th scope="row">Newton Physics <small>1.8.0</small></th><td class="is-score">1/9†</td><td class="is-bound">0/1</td><td class="is-tested" title="已测" aria-label="已测">●</td><td class="is-tested" title="已测" aria-label="已测">●</td></tr>
        <tr><th scope="row">Drake <small>1.59.0</small></th><td class="is-score">6/9</td><td class="is-none">—</td><td class="is-tested" title="已测" aria-label="已测">●</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">RaiSim <small>2.19.0</small></th><td class="is-score">6/9</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">Chaos <small>UE 5.8.4</small></th><td class="is-score">5/9</td><td class="is-none">—</td><td class="is-tested" title="已测" aria-label="已测">●</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">Bullet <small>3.2.7</small></th><td class="is-score">3/9</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">SOFA <small>26.06.00</small></th><td class="is-score">0/9</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">libuipc <small>1.0.0</small></th><td class="is-none">—</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-tested" title="已测" aria-label="已测">●</td></tr>
      </tbody>
    </table>
    <p><span>各列独立，不排总榜 · ● 已测 · † 含无效记录 · 斜面 <time datetime="2026-11-30">2026-11-30</time> · 折衣 <time datetime="2026-12-09">2026-12-09</time></span> <span><a href="coverage.html">完整矩阵</a> · <a href="incline-latest.html">斜面逐例</a></span></p>
  </aside>
<!-- stable-engines:end -->
</div>

  <div class="experiment-intro" data-home-reveal>
    <p class="opening"><strong>策略没跑通，<br>未必是策略本身的问题。</strong></p>
    <p>很多时候，坑出在求解数值、隐藏约束，或者评测脚本的时序里。</p>
  </div>

  <section id="genesis" aria-label="Genesis 斜面实验">
    <p class="case-copy" data-home-reveal><strong><span>求解器停了，</span><span>力和运动还没对上。</span></strong> 15° 斜面上，方块从静止出发。Genesis 的 <strong>CG</strong> 在单步改进量落到阈值以下时退出迭代，但第 106 步的动量变化与重力、接触力总冲量仍差了 <strong class="measure">3.32 × 10⁻⁷ N·s</strong>——超出了 <strong class="measure">1.00 × 10⁻⁷ N·s</strong> 上限的 <strong>3.32 倍</strong>。</p>
    <figure data-home-reveal>
      <picture>
        <source media="(max-width:600px) and (prefers-reduced-motion: reduce)" width="560" height="844" srcset="_static/homepage-evidence/genesis-incline-mobile.jpg">
        <source media="(prefers-reduced-motion: reduce)" srcset="_static/homepage-evidence/genesis-incline.jpg">
        <source media="(max-width:600px)" width="560" height="844" srcset="_static/homepage-evidence/genesis-incline-mobile.gif">
        <img width="1080" height="420" loading="lazy" src="_static/homepage-evidence/genesis-incline.gif" alt="OVRTX 斜面回放与实测残差同步。第 106 步的残差为 3.32 × 10⁻⁷ N·s，验收线为 1.00 × 10⁻⁷ N·s。">
      </picture>
      <figcaption>15° 斜面，1 ms 步长。OVRTX 回放与残差曲线同步，停在第 106 步后循环。<a class="figure-links" href="_static/homepage-evidence/genesis-incline.gif">GIF 原图</a> · <a href="_static/homepage-evidence/genesis-incline.mp4">视频</a></figcaption>
    </figure>
    <p class="sources"><a href="https://github.com/huangkiki/Dexlab/blob/7363a9c5b1af2fb1045b132b545f098e03ae5194/docs/genesis-incline-results.zh-CN.md">斜面实验记录</a></p>
  </section>

  <section id="sponge" aria-label="双臂海绵擦拭">
    <p class="case-copy" data-home-reveal><strong><span>擦拭能跑通，</span><span>靠的是场景里加的抓持约束。</span></strong> 夹爪合拢后，原场景给一小块海绵绑了柔顺约束，拉着它跟夹爪走。控制器和求解器完全不变（刚体用 <strong>MJWarp Newton</strong>，海绵用 <strong>SuperDex Newton</strong>，内层按源码配 <strong>CG</strong>）：留着这条约束，<strong>3/3 通过</strong>；一撤掉，海绵擦到一半滑脱，控制器因压靠失败提前退出，<strong>0/3 通过</strong>。</p>
    <figure data-home-reveal>
      <picture><source media="(prefers-reduced-motion: reduce)" srcset="_static/homepage-evidence/sponge-wiping.jpg"><img width="1042" height="294" loading="lazy" src="_static/homepage-evidence/sponge-wiping.gif" alt="双臂海绵擦拭并排回放。左侧保留辅助约束，右侧撤去后海绵在擦拭过程中滑脱"></picture>
      <figcaption>
        <span class="caption-pair"><span>有辅助 · 清洁率 95.5%</span><span>撤去辅助 · 清洁率 39.9%</span></span>
        两组首次运行记录，仿真 14–41.25 秒，OVRTX 回放 2 倍速。<a class="figure-links" href="_static/homepage-evidence/sponge-wiping.mp4">视频</a>
      </figcaption>
    </figure>
    <p class="sources"><a href="rss-wiping.html">海绵擦拭对照</a></p>
  </section>

  <section id="libero" aria-label="LIBERO 独立评测">
    <p class="case-copy" data-home-reveal><strong><span>第一条动作还没发，</span><span>观测已经过时了。</span></strong> LIBERO 官方独立评测脚本在 reset 时存下初始观测，接着空跑 5 步让场景静置。这 5 步里机械臂末端 Y 坐标挪了 <strong class="measure">4.481 mm</strong>，脚本却把新观测直接丢了——<strong>策略看着静置前的画面算动作，仿真却在静置后的状态上执行</strong>。</p>
    <figure data-home-reveal>
      <picture><source media="(prefers-reduced-motion: reduce)" srcset="_static/homepage-evidence/libero-first-observation.jpg"><img width="1122" height="432" loading="lazy" src="_static/homepage-evidence/libero-first-observation.gif" alt="LIBERO 五步静置的原生复现，末端 Y 坐标变化 4.481 mm，评测输入仍停在第 0 步"></picture>
      <figcaption>
        <span class="caption-pair"><span>旧观测对应的状态</span><span>仿真当前状态</span></span>
        OVRTX 同机位回放。5 步静置后，末端 Y 坐标变化 4.481 mm；画面止于第一条策略动作发出之前。<a class="figure-links" href="_static/homepage-evidence/libero-first-observation.mp4">视频</a>
      </figcaption>
    </figure>
    <p class="sources"><a href="libero-workflow-report.html">LIBERO 流程审计</a> · <a href="https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L260-L273">独立评测源码</a></p>
  </section>

  <p id="conclusion" class="opening" data-home-reveal><strong>智能体在仿真里学动作，<br>跑出来的记录，反过来暴露仿真里的毛病。</strong></p>
</div>

<section class="concept-entry" aria-label="概念词与专题文章">
  <div id="concept-field-slot"></div>
</section>

<section class="home-evidence" id="experiments" aria-labelledby="evidence-heading">
  <section id="research-findings"></section>
  <span id="research-content"></span>
  <span id="evidence-feature"></span>
  <span id="blog-preview"></span>
  <header class="home-section-head">
    <h2 id="evidence-heading">五项已验收实验</h2>
    <span>均已完成对照与独立复算，其余在研记录见<a href="experiments.html">实验目录</a></span>
  </header>

  <nav class="evidence-tabs" role="tablist" aria-label="筛选实验">
    <button type="button" role="tab" aria-selected="true" data-evidence-filter="all">全部 <span>5</span></button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="cut">01 切割与侧推</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="wuji">02 抗扭接触</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="apple">03 苹果梗抓取</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="cloth">04 布料形变</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="incline">05 十引擎斜面</button>
  </nav>

  <div class="evidence-sequence" aria-label="已验收实验列表">
      <article class="evidence-panel" id="panel-cut" data-evidence="cut" data-evidence-reveal role="region" aria-labelledby="evidence-cut-title">
        <header class="evidence-panel-head">
          <span>01</span>
          <strong>切割与侧推</strong>
          <small>11.096 / 10.209 mm · 18 项全过</small>
        </header>
        <div class="evidence-media evidence-media-split">
          <img src="_static/cutting/tofu-cut-push/surface-rtx.gif" alt="豆腐两刀三块后直接侧推的最新记录" width="100%" loading="lazy">
          <img src="_static/cutting/banana-cut-push/surface-rtx.gif" alt="香蕉三刀四块后直接侧推的最新记录" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-cut-title">切完之后，最后一块得真的推得动。</h3>
          <p class="evidence-verdict">最后一刀顺势侧推：豆腐三块、香蕉四块都能独立挪开；把侧推去掉，对照就判失败。</p>
          <dl class="evidence-ledger">
            <div><dt>怎么对照</dt><dd>豆腐 0.125 ms（η=5 Pa·s）；香蕉 0.25 ms（η=0）</dd></div>
            <div><dt>测了什么</dt><dd>末块相对位移、刀面冲量、切缝两边是否彻底断开</dd></div>
            <div><dt>实测结果</dt><dd><strong>18 项检查全通过 · 11.096 / 10.209 mm</strong></dd></div>
            <div><dt>边界</dt><dd>合成软体参数 + 固定切推轨迹，未标定真实食材</dd></div>
          </dl>
          <a href="cut-push-report.html">完整报告与原始数据 →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-wuji" data-evidence="wuji" data-evidence-reveal role="region" aria-labelledby="evidence-wuji-title">
        <header class="evidence-panel-head">
          <span>02</span>
          <strong>接触与抗扭力矩</strong>
          <small>2.734 → 1.025 mm · 角速度降 1170×</small>
        </header>
        <div class="evidence-media">
          <img src="_static/wuji-contact/comparison.gif" alt="Wuji 点接触与抗扭接触的同时间原速比较" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-wuji-title">一直贴着，球照样会绕指尖打转。</h3>
          <p class="evidence-verdict">点接触扛不住绕法线的扭矩；只补上抗扭接触后，球的位移和自转速度都压回了阈值内。</p>
          <dl class="evidence-ledger">
            <div><dt>怎么对照</dt><dd>同一只手和动作，只把点接触换成合成抗扭接触</dd></div>
            <div><dt>测了什么</dt><dd>2 秒保持位移、峰值角速度，以及主动松手对照</dd></div>
            <div><dt>实测结果</dt><dd><strong>位移 2.734 → 1.025 mm；角速度 29.336 → 0.025 rad/s</strong></dd></div>
            <div><dt>边界</dt><dd>双指夹球合成工况，未标定真实指垫材料</dd></div>
          </dl>
          <a href="wuji-contact-report.html">完整对比与复算记录 →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-apple" data-evidence="apple" data-evidence-reveal role="region" aria-labelledby="evidence-apple-title">
        <header class="evidence-panel-head">
          <span>03</span>
          <strong>苹果梗抓取</strong>
          <small>MuJoCo 1/10 · SuperDex 10/10</small>
        </header>
        <div class="evidence-media">
          <img src="_static/studio/apple.gif" alt="OpenArm 与 Wuji 苹果梗抓取记录" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-apple-title">同样的抓梗动作，换套配置结果就能差九成。</h3>
          <p class="evidence-verdict">23 项独立检查卡住离桌、双指真支撑、穿模上限和释放，结果得连同步长和接触模型一起看。</p>
          <dl class="evidence-ledger">
            <div><dt>怎么对照</dt><dd>10 个冻结场景跑同一条脚本，不针对留出场景调参</dd></div>
            <div><dt>测了什么</dt><dd>离桌、双指支撑、保持时长、穿模深度与动量守恒</dd></div>
            <div><dt>实测结果</dt><dd><strong>MuJoCo 1/10 · SuperDex 10/10</strong></dd></div>
            <div><dt>边界</dt><dd>仅针对这两套冻结配置，不代表引擎通用排名</dd></div>
          </dl>
          <a href="experiments.html#apple-replays">近景回放与 10 场景明细 →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-cloth" data-evidence="cloth" data-evidence-reveal role="region" aria-labelledby="evidence-cloth-title">
        <header class="evidence-panel-head">
          <span>04</span>
          <strong>布料形变与接触</strong>
          <small>7 套配置 · 105 条记录</small>
        </header>
        <div class="evidence-media evidence-media-split">
          <img src="_static/cloth-studio/sag.gif" alt="七种配置固定边布料下垂同步顶点回放" width="100%" loading="lazy">
          <img src="_static/cloth-studio/drape.gif" alt="七种配置布片覆盖球体同步顶点回放" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-cloth-title">好不好看、穿没穿模、稳没稳住、跑多快，得拆开算。</h3>
          <p class="evidence-verdict">下垂和球面覆盖共 105 条冻结记录；回放直接播保存下来的顶点（渲染 0 物理步），穿模原样露出。</p>
          <dl class="evidence-ledger">
            <div><dt>怎么对照</dt><dd>7 套引擎配置共用同一网格、初态和 15 例任务</dd></div>
            <div><dt>测了什么</dt><dd>形状、振荡、表面穿越、最大穿模、残余晃动与耗时</dd></div>
            <div><dt>实测结果</dt><dd><strong>52/105 通过 · 失败与穿模全部保留</strong></dd></div>
            <div><dt>边界</dt><dd>各引擎预算与材料未跨标定，不折算成真实布料精度</dd></div>
          </dl>
          <a href="cloth-comparison-report.html">105 条记录与顶点回放 →</a> · <a href="garment-fold.html">T 恤折半七引擎 OVRTX 回放 →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-incline" data-evidence="incline" data-evidence-reveal role="region" aria-labelledby="evidence-incline-title">
        <header class="evidence-panel-head">
          <span>05</span>
          <strong>十引擎斜面接触</strong>
          <small>10 引擎 · 90 个工况 + 10 个对照</small>
        </header>
        <div class="evidence-media">
          <img src="_static/studio/incline.gif" alt="十引擎斜面同步比较记录" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-incline-title">一块 64 克的小方块，十个引擎没有一个全过。</h3>
          <p class="evidence-verdict">静止、滑动、名义零摩擦各跑三档步长，按固定配置逐例判定；通过、失败和无效记录分开记。</p>
          <dl class="evidence-ledger">
            <div><dt>怎么对照</dt><dd>40 mm、64 g 方块，3 种摩擦工况 × 3 档步长，10 套固定配置</dd></div>
            <div><dt>测了什么</dt><dd>位移、速度、支撑力、几何重叠与读回有效性</dd></div>
            <div><dt>实测结果</dt><dd><strong>最高 8/9 · 没有引擎通过全部 9 例</strong></dd></div>
            <div><dt>边界</dt><dd>各引擎接触律与预算不同，不拼成通用榜单</dd></div>
          </dl>
          <a href="visual-comparisons.html#incline">同步回放、曲线与十引擎结果 →</a>
        </div>
      </article>
  </div>
</section>

<section class="home-answers" aria-labelledby="answer-heading">
  <section id="research-diagnosis"></section>
  <header class="home-section-head">
    <h2 id="answer-heading">三条基本结论</h2>
  </header>
  <div class="home-answer-grid">
    <article id="experiment-findings">
      <span>01 / 实验结果</span>
      <h3>实验用来画失效边界，不用来排引擎榜单。</h3>
      <p>接触模型、几何离散、耦合方式和辅助约束都能改写结果。一味调小步长或加迭代，解决不了所有问题。</p>
      <a href="step-timing.html">物理步耗时看板 →</a>
      <a href="experiments.html">全部实验目录 →</a>
    </article>
    <article id="solver-map">
      <span>02 / 求解配置</span>
      <h3>引擎、接触模型、耦合和数值参数要分开记。</h3>
      <p>同样叫 Newton 或 CG，在不同引擎里可能根本不在同一层。把版本、接触表示、迭代预算和运行时读回都钉死，配置之间才能比。</p>
      <a href="solver-taxonomy.html">求解器分类表 →</a>
    </article>
    <article id="root-causes">
      <span>03 / 仿真落差</span>
      <h3>Sim-to-Real 的问题，往往在进引擎之前就开始了。</h3>
      <p>任务设定、参数有没有真的传进去、力矩上限、接触求解、评分脚本和真机标定，每一环都可能出错。证据不够的，就老实标成未确定。</p>
      <a href="failure-root-cause-atlas.html">Sim-to-Real Gap 故障图谱 →</a>
    </article>
  </div>
</section>

<section class="home-next" aria-labelledby="next-heading">
  <section id="research-selection"></section>
  <span id="blog-guide"></span>
  <span id="blog-policy"></span>
  <span id="blog-learn"></span>
  <header class="home-section-head">
    <h2 id="next-heading">继续看</h2>
  </header>
  <div class="home-next-grid">
    <a href="experiments.html"><strong>全部实验</strong><span>协议、实测结果与保留下来的失败记录</span></a>
    <a href="_static/research/dexterous-simulation.html"><strong>研究导读</strong><span>灵巧操作仿真的六层问题</span></a>
    <a href="learning.html"><strong>仿真学习</strong><span>MuJoCo 入门与八个物理引擎课程</span></a>
  </div>
</section>

<section class="home-validity" id="physical-validity" aria-labelledby="validity-heading">
  <header class="home-section-head">
    <h2 id="validity-heading">还没上真机，<br>怎么验仿真？</h2>
    <span>能证明的上限：同一冻结模型内可复现、不自相矛盾。</span>
  </header>

  <div class="validity-boundary">
    <strong>真机实验：0</strong>
    <div>
      <p>任务跑通不等于物理算对。这里按步骤逐层核对：先确认写进配置的参数真的传进了引擎；再核对单位、质量、惯量和关节限位是否合乎常识；接着用守恒律和步长扰动抓出数值自相矛盾；再检查接触和物体响应没越界；最后让评分脚本挡掉不动、蹭边、偷偷挂约束或靠 reset 凑出来的假成功。</p>
      <p>这些全过，也只代表冻结模型内部算得自洽、能复现，不等于能直接迁到真机。没有真实传感器、机器人和材料数据，就不报真实材料误差、硬件时延或 reality gap；外部有效性还得靠真机实验补上。<a href="https://github.com/huangkiki/Dexlab/discussions/388">完整验法、失效案例和边界见 Discussion #388 →</a></p>
    </div>
    <a href="https://github.com/huangkiki/Dexlab/blob/main/docs/hardware/README.zh-CN.md">真机采集协议 →</a>
  </div>

  <p><a class="lab-button" href="https://github.com/huangkiki/Dexlab/discussions">去 GitHub Discussions 讨论 <span aria-hidden="true">→</span></a></p>

  <ol class="validity-chain" data-reveal-group>
    <li data-reveal-item>
      <span>01 / 钉死输入</span>
      <h3>先确认算的是同一个东西。</h3>
      <p>记清版本、源码和资产哈希、单位、缩放、质量惯量、初态和控制频率；缺的字段就留空，不拿默认值糊过去。</p>
    </li>
    <li data-reveal-item>
      <span>02 / 正反对照</span>
      <h3>正例能过，反例得拦得住。</h3>
      <p>同一初态和动作，只撤掉或换掉被测的那一项；反例要是也过了，说明这套检查本身有问题。</p>
    </li>
    <li data-reveal-item>
      <span>03 / 读原始数值</span>
      <h3>画面用来看现象，放行靠数据。</h3>
      <p>独立核对穿模、接触力、受力对象、动量与角动量残差、驱动饱和和任务阶段；看着像不代表算得对。</p>
    </li>
    <li data-reveal-item>
      <span>04 / 改参重测</span>
      <h3>每次只动一个变量，全套重跑。</h3>
      <p>门槛和变量开跑前就定好；改完参数后，同任务正反例、基础响应、守恒检查和老回归全部重跑，不沿用旧通过，不删失败记录。</p>
    </li>
  </ol>

  <div class="validity-records" data-reveal-group>
    <details class="validity-record" data-reveal-item open>
      <summary>
        <span class="validity-record-num">01 / 切割与侧推</span>
        <strong>位移得对得上刀面推力，不能硬塞速度。</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>验了什么</dt>
          <dd>最后一刀切完后核对三块／四块是否彻底分开，检查末块位移、刀面冲量、分离过程和原始状态；力和运动全从保存状态读出，没有额外注入材料速度。正例过 18 项检查，撤掉侧推就会判失败。</dd>
        </div>
        <div>
          <dt>改参怎么复测</dt>
          <dd>固定步长，只把黏度从 η=0 改到 5 Pa·s，重跑完整 6 s 验收和无侧推对照，顺带测剪切、体积、客观性、刚体运动、动量和离散耗散。18 组零黏性步进逐位一致，7 份纯弹性记录不动；半步长单列为敏感性检查，不当作收敛。</dd>
        </div>
        <div>
          <dt>边界</dt>
          <dd>材料参数是合成值，没拿真实豆腐和香蕉做过标定；初始重力沉降未做预平衡，局部抖动变小也不代表刀面力或阻尼贴近实物。</dd>
        </div>
      </dl>
      <a href="cut-push-report.html">切割协议与记录 →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">02 / 接触力矩</span>
        <strong>只换接触模型，保持、松手和反例一起查。</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>验了什么</dt>
          <dd>同一只手、控制器和轨迹，只把球的点接触换成抗扭接触。独立检查双指持续贴合、2 mm 位移上限、主动松手、单指卸载，以及张指／禁接触／零摩擦三个反例，同时核算线动量和角动量残差。</dd>
        </div>
        <div>
          <dt>改参怎么复测</dt>
          <dd>抗扭参数开跑前就锁死，不按结果扫参；v4 只换接触模型并重跑六项开发对照。早期 v1–v3 的失败和 15 项未跑记录原样留着，不用 v4 覆盖。</dd>
        </div>
        <div>
          <dt>边界</dt>
          <dd>球、指垫和抗扭斑都是合成参数；v4 仍会缓慢漂移，撑住 2 s 不代表能一直稳住，也不是真实硅胶指垫。</dd>
        </div>
      </dl>
      <a href="wuji-contact.html">抗扭接触对照 →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">03 / 苹果梗抓取</span>
        <strong>十个固定场景，只能靠两根指腹真正托住。</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>验了什么</dt>
          <dd>MuJoCo 和 SuperDex 跑同一组 10 个冻结场景（质量和姿态全锁死）和同一条脚本；23 项检查卡住自由刚体无挂件、无外力驱动、离桌、双 SDF 指腹持续支撑、无桌面蹭托、穿模上限、保持、释放和动量平衡。</dd>
        </div>
        <div>
          <dt>改参怎么复测</dt>
          <dd>换步长必须重跑全部 23 项检查，不能只看回放：MuJoCo 测 0.125／0.25／0.5 ms，SuperDex 测 0.5／1／2 ms。MuJoCo 在 0.25 ms 下因穿模超限被判失败，留着作为门禁确实能拦人的反例。场景集开跑前冻结，不用测试集回调参数。</dd>
        </div>
        <div>
          <dt>边界</dt>
          <dd>MuJoCo 1/10、SuperDex 10/10 只说明这两套冻结配置的表现；没建果梗弯曲和断裂，也没做真机摩擦标定。</dd>
        </div>
      </dl>
      <a href="experiments.html#apple-replays">苹果抓取记录 →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">04 / 布料</span>
        <strong>形状、穿模、残余晃动和耗时分开记账。</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>验了什么</dt>
          <dd>七套配置跑同一套下垂和球面覆盖任务，共 105 条冻结记录；分别核对协议、形状、振荡、表面穿越、穿模深度、残余运动和计算耗时。回放直接读保存的顶点，渲染不做物理步，也不把穿模顶点强行拉出来。</dd>
        </div>
        <div>
          <dt>改参怎么复测</dt>
          <dd>材料或求解器一动就算新 profile，15 条案例全套重跑，旧通过作废；初态、静止网格或时间轴对不上，比较脚本直接拒拼。各引擎算力预算不同，通过数不拼成物理精度榜。</dd>
        </div>
        <div>
          <dt>边界</dt>
          <dd>材料参数没有跨引擎标定，52/105 只是通过该冻结协议的比例，不是真实织物准确率。</dd>
        </div>
      </dl>
      <a href="cloth-comparison.html">布料对照记录 →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">05 / 十引擎斜面</span>
        <strong>解析公式、三档步长和无效记录摆在一起看。</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>验了什么</dt>
          <dd>同一个 40 mm、64 g 方块，测静止、滑动和名义零摩擦，每项跑 0.5／1／2 ms 三档步长，核对位移、速度、支撑力和数值一致性。静摩擦不等式和滑动加速度 <i>a</i>=<i>g</i>(sin θ−μ cos θ) 是解析参照，不是实物测量。</dd>
        </div>
        <div>
          <dt>改参怎么复测</dt>
          <dd>步长本身就是九例交叉的一部分；接触模型、精度和执行路径随配置一起锁死。九个正式工况里，通过、失败和无效记录都留在分母里，禁碰撞对照单列，不拿某次调参后的最好成绩替掉旧记录。</dd>
        </div>
        <div>
          <dt>边界</dt>
          <dd>不同引擎的接触律、预算和适用范围各不相同，十个引擎没有一个全过九例，结果只够逐配置参考。</dd>
        </div>
      </dl>
      <a href="visual-comparisons.html#incline">十引擎斜面矩阵 →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">06 / 参数标定与迁移</span>
        <strong>原载荷调准了，换个重量得重新验一遍。</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>验了什么</dt>
          <dd>同一套 MuJoCo 四点面接触夹具，对着 20 kN/m 的合成刚度目标测加载段：初始约 80 kN/m，校准后落到约 20 kN/m。记录里保留离面段，免得把空隙运动错算成接触力响应。</dd>
        </div>
        <div>
          <dt>改参怎么复测</dt>
          <dd>把同一组参数直接搬到 0.1／0.4 kg 载荷上，刚度漂成 10.01／40.04 kN/m，直接判失败；加上事前写明的质量补偿后回到 20.04／19.93 kN/m，才重新通过。每次改参都查加载、卸载、离面和邻近质量，不只复测原载荷。</dd>
        </div>
        <div>
          <dt>边界</dt>
          <dd>20 kN/m 是人为设定的工程目标，不是真实材料刚度；结论只覆盖这个恒阻抗夹具，不外推到任意几何或实物接触。</dd>
        </div>
      </dl>
      <a href="visual-comparisons.html#normal">法向响应协议 →</a>
      </div>
    </details>
  </div>
</section>

</div>
```

```{toctree}
:maxdepth: 1
:hidden:

仿真学习 <learning>
项目与技术文档 <about>
安装与复现 <quickstart>
实验目录 <experiments>
结果与诊断 <results>
CHORD 有限训练与记录器一致性 <chord-native>
引擎与模型 <engines>
蒸馏 <distillation>
研究资料 <references>
Paper sharing <paper-sharing>
概念索引 <concepts/index>
参与项目 <contributing>
```
