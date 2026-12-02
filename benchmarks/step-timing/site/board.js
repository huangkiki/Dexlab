/* Shared bilingual evidence viewer. URL state is the source of truth for all panels. */
"use strict";
(async function () {
  const root = document.getElementById("step-board");
  if (!root) return;
  const zh = document.documentElement.lang.startsWith("zh");
  const t = (en, cn) => zh ? cn : en;
  const base = new URL("../../step-timing/", location.href);
  const number = (n, digits=3) => Number.isFinite(n)
    ? new Intl.NumberFormat(zh ? "zh-CN" : "en", {maximumFractionDigits:digits}).format(n) : "—";
  // Match the precision of the frozen viewer for its fitted ratios.
  function fittedRatio(r) {
    return r.toFixed(r >= 10 ? 1 : Math.abs(r - 1) < 0.0995 ? 3 : 2) + "×";
  }
  const names = {mujoco:"MuJoCo",physx:"PhysX",bullet:"Bullet",drake:"Drake",genesis:"Genesis",
    newton:"Newton Physics",superdex:"SuperDex",chaos:"Chaos",sofa:"SOFA",raisim:"RaiSim"};
  const labels = {humanoid:"单人形",humanoid100:"人形与 100 个物体",boxpile:"箱堆",stonehenge:"石阵",
    sharpa_baoding:"Sharpa 盘球",ms_human_walk:"肌肉人行走",aloha_pot:"ALOHA 揭锅盖",
    flex_bunny_shell:"软兔壳",flex_gripper:"软夹爪",flex_bag:"抽绳袋",go1_terrain:"Go1 地形行走",g1_pushrod:"G1 动作跟踪",
    humanoid_elliptic:"人形 · 椭圆摩擦锥",humanoid_pgs:"人形 · PGS",humanoid_cg:"人形 · CG",
    humanoid_rk4:"人形 · RK4",humanoid_implicitfast:"人形 · implicitfast",humanoid100_threads:"人形与 100 个物体 · 两线程"};
  const sceneName = key => zh ? labels[key] || key : ({
    humanoid100:"humanoid and 100 objects", humanoid100_threads:"humanoid and 100 objects · two threads"
  }[key] || key.replaceAll("_", " "));
  const statuses = {measured:t("Measured","实测"), blocked:t("Blocked","受阻"), approximate:t("Approximation","近似"),
    diverged:t("Diverged","行为偏差")};
  const el = (tag, text, cls) => {
    const item = document.createElement(tag);
    if (text != null) item.textContent = text;
    if (cls) item.className = cls;
    return item;
  };
  const link = (text, href) => Object.assign(el("a", text), {href});
  const state = () => new URLSearchParams(location.hash.slice(1));
  function url(changes) {
    const params = state();
    for (const [k,v] of Object.entries(changes)) {
      if (v === null) params.delete(k); else params.set(k,v);
    }
    return "#" + params.toString();
  }
  function set(changes) { location.hash = url(changes); }
  function remember(changes) {
    const next=url(changes);
    if (location.hash!==next) window.history.replaceState(null,"",next);
  }
  function field(label, options, value, change) {
    const wrapper = el("label", null, "sb-field");
    const select = el("select");
    for (const [id, name] of options) select.add(new Option(name,id));
    select.value = value;
    select.disabled = !options.length;
    select.onchange = () => change(select.value);
    wrapper.append(el("span", label), select);
    return wrapper;
  }
  function button(label, selected, action) {
    const b = el("button",label);
    b.type = "button";
    b.setAttribute("aria-pressed",String(selected));
    b.onclick = action;
    return b;
  }
  function table(headers, rows) {
    const tab = el("table");
    const head = tab.createTHead().insertRow();
    headers.forEach(h => head.append(el("th", h)));
    const body = tab.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      row.forEach(value => {
        const cell = tr.insertCell();
        cell.append(value instanceof Node ? value : String(value ?? "—"));
      });
    }
    const wrap = el("div",null,"sb-scroll");
    wrap.append(tab);
    return wrap;
  }
  async function json(path) {
    const response = await fetch(new URL(path,base));
    if (!response.ok) throw Error(response.status + " " + path);
    return response.json();
  }
  let index, historyPromise, renderToken=0;
  const refs = Object.fromEntries(Array.from(root.querySelectorAll("[data-slot]"), n => [n.dataset.slot,n]));
  const caption = text => el("p", text, "sb-caption");
  const metrics = rows => table([t("Measure","指标"),"A","B"],rows);
  const empty = t("No record for this device","该设备暂无记录");
  function sourceControls(historyMode) {
    refs.sources.replaceChildren(
      button(t("DexLab measurements","DexLab 实测"),!historyMode,()=>set({source:"local",scene:"boxpile"})),
      button(t("MuJoCo · upstream history","MuJoCo · 作者历史"),historyMode,()=>set({source:"history",scene:"flex_gripper"})));
  }
  function alohaReplay(a,b) {
    const rows=[a,b].filter(r=>r?.height_trace?.length);
    if (!rows.length) return null;
    const panel=el("details");
    panel.open=state().get("view")==="replay";
    panel.addEventListener("toggle",()=>{
      if (panel.isConnected) remember({view:panel.open?"replay":null});
    });
    panel.append(el("summary",t("Untimed replay · lid and carrot height","未计时回放 · 锅盖和胡萝卜的高度")));
    const length=Math.max(...rows.flatMap(r=>r.height_trace.map(f=>f[0])));
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 800 205");
    svg.setAttribute("role","img");
    svg.setAttribute("aria-label",t("Height in metres at saved steps","各采样步的高度（米）"));
    const zMax=Math.max(.3,...rows.flatMap(r=>r.height_trace.flatMap(f=>f.slice(1))));
    const x=step=>60+670*step/length;
    const y=height=>158-height/zMax*119;
    const mark=(name,attrs,str)=>{
      const node=document.createElementNS(svg.namespaceURI,name);
      for(const [key,val] of Object.entries(attrs)) node.setAttribute(key,val);
      if(str) node.textContent=str;
      svg.append(node);
    };
    for(const z of [0,.1,.2,.3]) {
      mark("line",{x1:60,x2:730,y1:y(z),y2:y(z),class:"sb-grid"});
      mark("text",{x:51,y:y(z)+4,"text-anchor":"end"},z.toFixed(1));
    }
    [[a,"#287656"],[b,"#ac7025"]].forEach(([r,color])=>{
      if(!r?.height_trace) return;
      for(const col of [1,2]){
        const points=r.height_trace.map(f=>[x(f[0]),y(f[col])].join(",")).join(" ");
        mark("polyline",{points,fill:"none",stroke:color,"stroke-width":2.5,"stroke-dasharray":col===2?"6 3":"none"});
      }
    });
    mark("text",{x:60,y:183},"0");
    mark("text",{x:730,y:183,"text-anchor":"end"},String(length)+" "+t("steps","步"));
    panel.append(svg,caption(t("Green A, ochre B. Solid lines track the lid, dashed lines the carrot. Heights are in metres at the stated simulation steps.",
      "绿色为 A，赭色为 B。实线是锅盖，虚线是胡萝卜。纵轴是物体原点离地的高度（米），横轴是仿真步。")));
    for(const r of rows) {
      const href = r.replay_path || r.path;
      panel.append(link(names[r.engine]+" · "+t("saved frames","回放采样"),new URL(href,base)+location.hash), " ");
    }
    return panel;
  }
  function trajectoryPlot(title, rows, lines) {
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 640 145");
    svg.setAttribute("role","img");
    svg.setAttribute("aria-label",title);
    const draw=(tag,attrs,str)=>{
      const n=document.createElementNS(svg.namespaceURI,tag);
      for (const [key,value] of Object.entries(attrs)) n.setAttribute(key,value);
      if (str!==undefined) n.textContent=str;
      svg.append(n);
    };
    const values=rows.flatMap(r=>r.slice(1)), min=Math.min(0,...values), max=Math.max(1,...values);
    const start=rows[0][0], end=rows.at(-1)[0];
    const x=step=>62+540*(step-start)/Math.max(end-start,1);
    const y=value=>116-98*(value-min)/(max-min);
    for (const value of [min,(min+max)/2,max]) {
      draw("line",{x1:62,x2:602,y1:y(value),y2:y(value),class:"sb-grid"});
      draw("text",{x:55,y:y(value)+3,"text-anchor":"end"},number(value,1));
    }
    for(const [col,color,dash] of lines) {
      draw("polyline",{points:rows.map(r=>x(r[0])+","+y(r[col])).join(" "),fill:"none",
        stroke:color,"stroke-width":2.7,"stroke-dasharray":dash});
    }
    draw("text",{x:62,y:138},start);
    draw("text",{x:602,y:138,"text-anchor":"end"},end+" "+t("steps","步"));
    return svg;
  }
  function motionReplay(record) {
    const metric={
      box_z_m:t("Box origin height","箱体原点高度"),
      lid_z_m:t("Lid origin height","锅盖原点高度"),
      mouth_radius_m:t("Bag mouth radius","袋口半径"),
      shell_height_m:t("Shell height","兔壳高度")
    }[record.motion_metric];
    const figure=el("figure",null,"sb-motion");
    const title=names[record.engine]+" · "+metric+" (mm)";
    const svg=trajectoryPlot(title,record.motion_checkpoints_mm,[[2,"#ae793c","none"],[1,"#427b63","6 3"]]);
    figure.append(el("figcaption",title),svg,caption(t("Dashed green shows the MuJoCo replay. Solid ochre shows the native replay. Both use the same original commands.",
      "绿虚线为 MuJoCo，赭色实线为所选引擎。两条回放都使用原始控制指令。")),
      link(t("Trajectory samples","查看轨迹采样"),new URL(record.path,base)+location.hash));
    return figure;
  }
  function latencyBars(a,b) {
    const rows = [a,b].map((r,i)=>({r,label:i ? "B" : "A"}))
      .filter(({r})=>Number.isFinite(r?.us));
    if (!rows.length) return null;
    const chart=el("figure",null,"sb-latency");
    chart.append(el("figcaption",t("Median wall time per physics step","每个物理步的耗时中位数")));
    const max=Math.max(...rows.map(({r})=>r.us));
    for (const {r,label} of rows) {
      const row=el("div",null,"sb-latency-row");
      const bar=el("span",null,"sb-latency-track");
      const fill=el("span",null,"sb-fill-"+label.toLowerCase());
      fill.style.width=(100*r.us/max)+"%";
      bar.append(fill);
      row.append(el("span",label+" · "+names[r.engine]+" · "+statuses[r.status]),bar,el("strong",number(r.us)+" µs"));
      chart.append(row);
    }
    return chart;
  }
  function localHistory(selected) {
    const container = el("div", null, "sb-release-series");
    const added = new Set();
    for (const selectedRecord of selected) {
      if (!selectedRecord || !Number.isFinite(selectedRecord.us)) continue;
      const family = ["engine","backend","native_backend","machine","protocol","series_id","steps","timestep_s"];
      const group = selectedRecord.series_id ? index.records.filter(r=>r.scene===selectedRecord.scene && r.status===selectedRecord.status
        && Number.isFinite(r.us) && family.every(k=>r[k]===selectedRecord[k])) : [selectedRecord];
      const key = group.map(r=>r.path).sort().join("|");
      if (added.has(key)) continue;
      added.add(key);
      group.sort((a,b)=>String(a.version).localeCompare(String(b.version),"en",{numeric:true}));
      const high=Math.max(...group.map(r=>r.high));
      const section=el("section");
      section.append(el("h4",names[selectedRecord.engine]+" · "+selectedRecord.backend.toUpperCase()+" · "+statuses[selectedRecord.status]));
      for (const point of group) {
        const line=el("div",null,"sb-dot-row");
        const track=el("div",null,"sb-track");
        const range=el("span",null,"sb-range"), dot=el("span",null,"sb-dot");
        range.style.left=(100*point.low/high)+"%";
        range.style.width=(100*(point.high-point.low)/high)+"%";
        dot.style.left=(100*point.us/high)+"%";
        track.append(range,dot);
        line.append(link(point.version+"",url({lb:point.path})),track,el("span",number(point.us)+" µs"));
        section.append(line);
      }
      container.append(section);
    }
    if (container.childElementCount) {
      container.prepend(el("h3",t("Stable release measurements","稳定版计时")));
      container.append(caption(t("One dot per release, with the span of its repeat samples. Each series has its own scale.",
        "每个点代表一个稳定版的中位数，横线是该版重复样本的范围。各序列独立缩放。")));
    }
    return container;
  }
  function local(state, scene) {
    const device = state.get("device")==="gpu" ? "gpu" : "cpu";
    const statusOrder=["measured","approximate","diverged","blocked"];
    const latestFirst=(a,b)=>String(b.version).localeCompare(String(a.version),"en",{numeric:true})
      || statusOrder.indexOf(a.status)-statusOrder.indexOf(b.status)
      || Number(Boolean(b.sample_count))-Number(Boolean(a.sample_count));
    const machines=[...new Set(index.records.map(r=>r.machine))].sort();
    const linked=index.records.find(r=>r.path===state.get("la") || r.path===state.get("lb"));
    const machine=machines.includes(state.get("machine")) ? state.get("machine") : linked?.machine || index.protocol.machine;
    const hostRecords=index.records.filter(r=>r.machine===machine);
    const available = hostRecords.filter(r=>r.scene===scene && r.backend===device).sort(latestFirst);
    const choose = (key, preferred, fallback) => available.find(r=>r.path===state.get(key))
      || available.find(r=>r.engine===preferred) || fallback;
    const a = choose("la", "mujoco", available[0]);
    const alternatives=available.filter(r=>r!==a);
    const b=alternatives.length ? available.find(r=>r.path===state.get("lb")) ||
      alternatives.find(r=>r.engine==="bullet" && r.sample_count) ||
      alternatives.find(r=>r.sample_count) || alternatives[0] : null;
    remember({source:"local",scene,device,machine,view:scene==="aloha_pot" ? state.get("view") : null,la:a?.path || null,lb:b?.path || null});
    const title = r => names[r.engine]+" "+r.version + (r.native_backend ? " · "+r.native_backend : "");
    const options = available.map(r=>[r.path,title(r)]);
    const controls = el("div",null,"sb-controls");
    controls.append(field(t("Device","设备"),[["cpu","CPU"],["gpu","GPU"]],device,v=>set({device:v,la:null,lb:null})),
      field(t("Scene","场景"),index.scenes.map(s=>[s.name,sceneName(s.name)]),scene,
        v=>set({scene:v,la:null,lb:null})),
      field("A",options,a?.path,v=>set({la:v})),field("B",available.length>1 ? options : [],b?.path,v=>set({lb:v})));
    if (machines.length>1) {
      controls.append(field(t("Test machine","测试主机"),machines.map(id=>[id,id===index.protocol.machine ? t("Host 01 · i9-14900K","主机 01 · i9-14900K") : id.endsWith("host02") ? t("Host 02 · i9-14900K","主机 02 · i9-14900K") : id]),
        machine,v=>set({machine:v,la:null,lb:null})));
    }
    const overview = el("button",t("View 10 × 12 coverage","查看 10 × 12 覆盖表"),"sb-jump");
    overview.type="button";
    overview.onclick=()=>{refs.matrix.tabIndex=-1;refs.matrix.focus();refs.matrix.scrollIntoView({block:"start"});};
    refs.controls.replaceChildren(controls,overview);
    const summary = [];
    if (a) {
      const both = (label, f) => [label,f(a),b ? f(b) : "—"];
      const val = (r,key) => number(r[key]);
      const hasSamples = r => Number.isFinite(r.us);
      const bars = latencyBars(a,b);
      if(bars) summary.push(bars);
      summary.push(metrics([
        both(t("Record","记录"),r=>title(r)),
        both(t("Outcome","状态"),r=>statuses[r.status]),
        both(t("Machine","测量机器"),r=>r.machine),
        both(t("Median µs / step","每步中位耗时 · µs"),r=>val(r,"us")),
        both(t("Wall seconds / simulated second","模拟 1 秒所需真实秒数"),r=>hasSamples(r) && r.timestep_s ? number(r.us*1e-6/r.timestep_s,5) : "—"),
        both(t("Range · µs / step","样本范围 · µs/步"),r=>hasSamples(r) ? number(r.low)+" – "+number(r.high) : "—"),
        both(t("Samples / median absolute deviation (µs)","样本数 / 中位绝对偏差（µs）"),r=>hasSamples(r) ? r.sample_count+" / "+(r.sample_count>1?number(r.mad):"—") : "—"),
        both(t("Steps / step size (ms)","步数 / 步长（ms）"),r=>number(r.steps)+" / "+number(r.timestep_s ? 1000*r.timestep_s:null)),
        both(t("Mean native contacts / step","每步平均原生接触数"),r=>val(r,"ncon")),
        both(t("Native rows / iterations","原生约束行 / 迭代数"),r=>val(r,"nefc")+" / "+val(r,"iters")),
        both(t("Raw evidence","原始证据"),r=>link(t("Open JSON","打开 JSON"),new URL(r.path,base)+location.hash)),
      ]));
      const versionPair = b && a.series_id && a.version!==b.version && ["engine","machine","backend","native_backend","protocol","series_id","timestep_s","steps"].every(k=>a[k]===b[k]);
      if (versionPair && a.status==="measured" && b.status==="measured")
        summary.unshift(el("p",t("Version speedup","版本加速比")+" · "+number(a.us/b.us)+"×","sb-kpi"));
      if (b && a.path!==b.path && hasSamples(a) && hasSamples(b) &&
          ["machine","backend","protocol","timestep_s","steps"].every(k=>a[k]===b[k])) {
        const delta=b.us-a.us;
        const sign=delta>0 ? "+" : "";
        summary.push(caption(t("Observed difference (B − A)", "两条记录的实测差值（B − A）")+" · "+sign+number(delta)+" µs/"+t("step","步")));
      }
      if ([a,b].some(r=>r && ["ncon","nefc","iters"].some(k=>r[k]==null))) {
        summary.push(caption(t("A dash marks a native statistic the saved run did not report. Blocked runs have no step samples.",
          "横线表示该次运行没有记录这项原生统计。受阻项没有物理步样本。")));
      }
      if (a.stage_us || b?.stage_us) {
        const stages=el("details");
        const stageNames={pos_collision:t("Collision detection","碰撞检测"),pos_make:t("Constraint construction","构建约束"),
          pos_project:t("Constraint projection","投影约束"),constraint:t("Constraint solver","约束求解"),advance:t("Integration","积分推进")};
        stages.append(el("summary",t("Native stage timers · µs per step","引擎各阶段耗时 · µs/步")),
          metrics(Object.entries(stageNames).map(([key,name])=>both(name,r=>number(r.stage_us?.[key])))),
          caption(t("Median of each native timer over repeats. The selected stages cover part of the physics step.",
          "各项取原生计时器在重复运行中的中位数。表中的阶段覆盖每个物理步的一部分。")));
        summary.push(stages);
      }
      const evidence = el("div",null,"sb-notes");
      for (const r of new Set([a,b].filter(Boolean))) {
        const reason = (zh ? r.reason_zh : r.reason_en) || r.reason_en;
        if (reason) evidence.append(el("p",title(r)+" · "+reason));
      }
      summary.push(evidence);
      const shell = [a,b].find(r=>r?.path==="records/newton/flex_bunny_shell-gpu.json" && r.version==="1.8.0");
      if (shell) {
        const figure=el("figure",null,"sb-shell");
        const img=Object.assign(el("img"),{
          src:new URL("newton-shell-height.png",base).href,
          alt:t("After landing, Newton's shell collapses before the plate reaches it. At step 100 it is 21.1 mm high, against 74.2 mm in MuJoCo.",
            "落地后，Newton 的兔壳在压板到达前已经塌下。第 100 步壳高 21.1 毫米，MuJoCo 为 74.2 毫米。")});
        figure.append(img,el("figcaption",t("Height of the 2,503-vertex shell over all 600 steps. Shading marks MuJoCo plate contact. Both traces come from untimed replays.",
          "图中逐步绘出 2,503 个顶点的最大高度减最小高度。底色标出 MuJoCo 压板与兔壳接触的步。两条曲线均来自独立的 600 步未计时回放。")),
          link(t("Both raw trajectories","两条原始轨迹"),new URL(shell.path,base)+location.hash));
        summary.unshift(figure);
      }
      for (const r of new Set([a,b].filter(r=>r?.motion_checkpoints_mm?.length))) {
        summary.push(motionReplay(r));
      }
      for (const r of new Set([a,b].filter(r=>r?.ball_turns))) {
        const figure=el("figure",null,"sb-motion sb-turns");
        const title=t("Ball revolutions over 20 seconds","两颗球在 20 秒里转了多少圈");
        figure.append(el("figcaption",title));
        if (r.ball_turn_checkpoints) {
          figure.append(trajectoryPlot(title,r.ball_turn_checkpoints,[[3,"#ae793c","none"],[2,"#5a779e","2 2"],[1,"#427b63","6 3"]]));
        }
        const turns=r.ball_turns;
        figure.append(caption(t("Blue dotted · default Genesis","蓝点线 · 默认 Genesis")+" "+number(turns.default,3)+
          t(" turns. Ochre · original rotor inertia"," 圈。赭实线 · 恢复原版转子惯量")+" "+number(turns.matched,3)+
          t(" turns. Green dashed · MuJoCo"," 圈。绿虚线 · MuJoCo")+" "+number(turns.mujoco,3)+t(" turns."," 圈。")));
        figure.append(link(t("Target motor and ball tracking samples","查看转靶电机与两球读数"),new URL(r.path,base)+location.hash));
        summary.push(figure);
      }
      if (scene==="aloha_pot") {
        const replay=alohaReplay(a,b);
        if (replay) {
          if (state.get("view")==="replay") summary.unshift(replay);
          else summary.push(replay);
        }
      }
    } else summary.push(caption(empty));
    refs.detail.replaceChildren(...summary);
    const examples=el("p",null,"sb-links");
    for (const [s,e] of [["boxpile","bullet"],["stonehenge","physx"],["aloha_pot","genesis"],["aloha_pot","drake"],["sharpa_baoding","genesis"],["go1_terrain","genesis"]]) {
      const pair=["mujoco",e].map(engine=>hostRecords.find(r=>r.engine===engine && r.scene===s
        && r.version===index.protocol.engines[engine] && r.backend==="cpu" && Number.isFinite(r.us)));
      if (pair.every(Boolean)) {
        examples.append(link(sceneName(s)+" · "+names[e],
          url({source:"local",device:"cpu",scene:s,view:s==="aloha_pot" ? "replay" : null,la:pair[0].path,lb:pair[1].path})));
      }
    }
    const provenance=el("p",null,"sb-links");
    const repo="https://github.com/huangkiki/Dexlab/tree/"+index.revision+"/benchmarks/step-timing";
    provenance.append(link(t("Collection code and resource receipts","采集代码与资源回执"),repo),
      link(t("Frozen protocol","冻结协议"),new URL("protocol.json",base)));
    refs.extra.replaceChildren(localHistory([a,b]),examples,provenance);
    const workloads = index.scenes.filter(s=>s.kind==="workload");
    const cells = Object.keys(index.protocol.engines).map(engine=>{
      const row=[names[engine]];
      for (const s of workloads) {
        const group=hostRecords.filter(r=>r.engine===engine && r.scene===s.name && r.backend===device);
        const selected = [b,a].find(p=>p && p.engine===engine && p.scene===s.name);
        const r=selected || group.sort(latestFirst)[0];
        if (!r) { row.push("—"); continue; }
        const peer=hostRecords.find(candidate=>candidate.engine===a?.engine && candidate.version===a?.version
          && candidate.backend===device && candidate.scene===s.name);
        const cell=link(r.status==="measured" ? number(r.us,1) : statuses[r.status],
          url({source:"local",scene:s.name,device,lb:r.path,la:peer?.path || null}));
        cell.className="sb-cell sb-"+r.status;
        cell.title=names[engine]+" · "+sceneName(s.name)+" · "+statuses[r.status];
        cell.dataset.stepSelection="";
        row.push(cell);
      }
      return row;
    });
    const hostCounts={measured:0, approximate:0, diverged:0, blocked:0};
    for (const engine of Object.keys(index.protocol.engines)) {
      for (const workload of workloads) {
        const rows=hostRecords.filter(r=>r.engine===engine && r.scene===workload.name);
        const best=Object.keys(hostCounts).find(key=>rows.some(row=>row.status===key));
        if (best) hostCounts[best]++;
      }
    }
    const hostReviewed=Object.values(hostCounts).reduce((sum,n)=>sum+n,0);
    const summaryCounts=counts=>Object.entries(counts).map(([key,n])=>statuses[key]+" "+n).join(" / ");
    const totals=summaryCounts(index.outcomes || {});
    refs.matrix.replaceChildren(el("h3",t("Coverage by scene","按任务查看覆盖")),
      caption(t("On the selected machine","所选主机已有记录")+" "+hostReviewed+" / "+index.expected+" · "+summaryCounts(hostCounts)),
      caption(t("Across all machines and devices, each engine–scene pair counts once","汇总所有主机和设备后，每个引擎与任务组合只计一次")+" · "+totals),
      caption(t("Select a cell to inspect its evidence. Measured values are µs per step. A dash means no record on this machine and device.",
        "点格子查看该引擎的证据。实测数字的单位是 µs/步，横线表示该主机和设备组合暂无记录。")),
      table([t("Engine","引擎"),...workloads.map(s=>sceneName(s.name))],cells),
      caption(t("Measured runs passed the recorded workload checks. Approximate ports changed part of the model or contact sequence. Diverged replays crossed a motion check. Blocked ports stopped before a usable run.",
        "实测表示通过了该任务已记录的核对。近似表示模型或接触过程有已知差异。行为偏差表示回放越过了运动检查的界限。受阻项记录了得到可用运行结果前遇到的问题。")),
      caption(t("Documented engine–scene pairs, across devices","跨设备已记录的引擎与任务组合")+" · "+index.reviewed+" / "+index.expected));
  }
  function plot(series, commits, ia, ib) {
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 800 190");
    svg.setAttribute("role","img");
    svg.setAttribute("aria-label",t("Step time on a logarithmic scale","每步耗时，对数纵轴"));
    const ns=(tag,attrs,text)=>{
      const n=document.createElementNS(svg.namespaceURI,tag);
      for(const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
      if(text) n.textContent=text;
      svg.append(n);
      return n;
    };
    const vals=series.us.filter(x=>x>0);
    let lo=Math.log(Math.min(...vals)), hi=Math.log(Math.max(...vals));
    if(hi===lo) hi+=0.1;
    const x=i=>68+690*i/(commits.length-1);
    const y=v=>150-128*(Math.log(v)-lo)/(hi-lo);
    for(const f of [0,0.5,1]) {
      const v=Math.exp(lo+(hi-lo)*f);
      ns("line",{x1:66,x2:770,y1:y(v),y2:y(v),class:"sb-grid"});
      ns("text",{x:58,y:y(v)+4,"text-anchor":"end"},number(v,0));
    }
    let path="", previous=false;
    series.us.forEach((v,i)=>{
      if(v>0) path+=(previous?" L":" M")+x(i).toFixed(2)+" "+y(v).toFixed(2);
      previous=v>0;
    });
    ns("path",{d:path,class:"sb-line"});
    for(const seg of series.fit)
      ns("line",{x1:x(seg.from),x2:x(seg.to),y1:y(seg.us),y2:y(seg.us),class:"sb-fit"});
    for(const [i,label] of [[ia,"A"],[ib,"B"]]) {
      ns("line",{x1:x(i),x2:x(i),y1:14,y2:154,class:"sb-guide"});
      ns("text",{x:x(i),y:12,"text-anchor":"middle"},label);
    }
    ns("text",{x:68,y:181},commits[0].date.slice(0,10));
    ns("text",{x:758,y:181,"text-anchor":"end"},commits.at(-1).date.slice(0,10));
    svg.tabIndex=0;
    svg.setAttribute("aria-describedby","sb-history-help");
    const pick=(key,index)=>set({[key]:commits[Math.max(0,Math.min(commits.length-1,index))].short});
    svg.addEventListener("click",event=>{
      const pt=svg.createSVGPoint();
      pt.x=event.clientX;pt.y=event.clientY;
      const local=pt.matrixTransform(svg.getScreenCTM().inverse());
      pick(event.shiftKey?"a":"b",Math.round((local.x-68)*(commits.length-1)/690));
    });
    svg.addEventListener("keydown",event=>{
      if (event.key!=="ArrowLeft" && event.key!=="ArrowRight") return;
      event.preventDefault();
      pick(event.shiftKey?"a":"b",(event.shiftKey?ia:ib)+(event.key==="ArrowLeft"?-1:1));
    });
    return svg;
  }
  async function historyView(params, scene, token) {
    historyPromise ||= json("history/data.json");
    const d=await historyPromise;
    if(token!==renderToken) return;
    const commits=d.commits;
    const idx=(param,id)=>{
      const i=commits.findIndex(c=>c.short===params.get(param)||c.sha===params.get(param));
      return i<0 ? commits.findIndex(c=>c.short===id) : i;
    };
    const a=idx("a","8347901f3"), b=idx("b","8892bf44b");
    const builds=commits.map(c=>[c.short,c.date.slice(0,10)+" · "+c.short]);
    const row=d.series[scene];
    const ca=commits[a].short, cb=commits[b].short;
    remember({source:"history",scene,view:null,a:ca,b:cb});
    const hash="#"+new URLSearchParams({a:ca,b:cb,scene,mean:index.scenes.find(s=>s.name===scene).group});
    const choices=el("div",null,"sb-controls");
    choices.append(field(t("Scene","场景"),index.scenes.map(s=>[s.name,sceneName(s.name)]),scene,v=>set({scene:v})),
      field("A",builds,ca,v=>set({a:v})),field("B",builds,cb,v=>set({b:v})));
    refs.controls.replaceChildren(choices);
    const fit=i=>row.us[i]==null ? null : row.fit.find(seg=>seg.from<=i && i<=seg.to)?.us;
    const fa=fit(a), fb=fit(b);
    const [rawA,rawB]=await Promise.all([ca,cb].map(sha=>json("history/raw/"+sha+".json")));
    if(token!==renderToken) return;
    const lines=[
      [t("Build","构建"),ca,cb],
      [t("Raw build µs / step","单构建原始耗时 · µs/步"),number(rawA.scenes[scene]?.us_per_step),number(rawB.scenes[scene]?.us_per_step)],
      [t("Fitted µs / step","拟合平台 · µs/步"),number(fa),number(fb)],
      [t("Drift-corrected µs / step","单构建漂移校正 · µs/步"),number(row.us[a]),number(row.us[b])],
      [t("Mean contacts / step","每步平均接触数"),number(row.ncon[a],5),number(row.ncon[b],5)],
      [t("Constraint rows / step","每步约束行"),number(row.nefc[a]),number(row.nefc[b])],
      [t("Iterations / step","每步迭代数"),number(row.iters[a]),number(row.iters[b])],
      [t("Original samples","原始测量"),link(ca+" JSON",new URL("history/raw/"+ca+".json",base)+location.hash),
        link(cb+" JSON",new URL("history/raw/"+cb+".json",base)+location.hash)]];
    const help=caption(t("Click a build to move B, or hold Shift to move A. Arrow keys move one build at a time.",
      "点曲线可移动 B，按住 Shift 可移动 A。键盘左右键每次移动一个构建。"));
    help.id="sb-history-help";
    const hadChartFocus=document.activeElement===refs.detail.querySelector("svg");
    refs.detail.replaceChildren(el("p",(fa&&fb ? fittedRatio(fa/fb) : "—")+" · "+t("fitted speedup","拟合加速比"),"sb-kpi"),
      plot(row,commits,a,b),caption(t("µs per physics step · corrected build measurements (green) and fitted levels (ochre).",
      "纵轴为每物理步的微秒数。绿色是各构建的漂移校正测量，赭色是拟合平台。")),help,metrics(lines));
    if (hadChartFocus) refs.detail.querySelector("svg").focus({preventScroll:true});
    const october=link(t("October gripper","十月夹爪"),url({a:"ea5e711c1",b:"871e3725b",scene:"flex_gripper"}));
    const november=link(t("November gripper","十一月夹爪"),url({a:"8347901f3",b:"8892bf44b",scene:"flex_gripper"}));
    const nav=el("p",null,"sb-links");
    nav.append(october,november,link(t("Full frozen dashboard","冻结快照完整看板"),new URL("history/index.html?lang="+(zh?"zh":"en"),base)+hash),
      link(t("Kevin Zakka’s live dashboard","Kevin Zakka 原版看板"),"https://mjbench.org/"+hash));
    refs.extra.replaceChildren(nav);
    refs.matrix.replaceChildren();
  }
  async function render() {
    const token=++renderToken;
    const params=state(), hist=params.get("source")==="history";
    const scene=index.scenes.find(s=>s.name===params.get("scene"))?.name || (hist?"flex_gripper":"boxpile");
    sourceControls(hist);
    if (hist) await historyView(params,scene,token); else local(params,scene);
  }
  try {
    index=await json("index.json");
    document.addEventListener("click",event=>{
      if (event.target.closest('a[data-step-selection], .sb-links a[href^="#source=local"]') &&
          !event.ctrlKey && !event.metaKey && !event.shiftKey) root.scrollIntoView({block:"start"});
    });
    addEventListener("hashchange",()=>render().catch(e=>refs.detail.replaceChildren(caption(e.message))));
    await render();
  } catch(e) { refs.detail.replaceChildren(caption(t("Could not load the evidence","未能读取证据")+" · "+e.message)); }
})();
