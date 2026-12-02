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
      button(t("DexLab · local","DexLab · 本机"),!historyMode,()=>set({source:"local",scene:"boxpile"})),
      button(t("MuJoCo · upstream history","MuJoCo · 作者历史"),historyMode,()=>set({source:"history",scene:"flex_gripper"})));
  }
  function localHistory(selected) {
    const container = el("div", null, "sb-release-series");
    const added = new Set();
    for (const selectedRecord of selected) {
      if (!selectedRecord || !Number.isFinite(selectedRecord.us)) continue;
      const family = ["engine","backend","native_backend","machine","protocol","series_id","steps","timestep_s"];
      const group = index.records.filter(r=>r.scene===selectedRecord.scene && r.status===selectedRecord.status
        && Number.isFinite(r.us) && family.every(k=>r[k]===selectedRecord[k]));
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
    const available = index.records.filter(r=>r.scene===scene && r.backend===device);
    const choose = (key, preferred, fallback) => available.find(r=>r.path===state.get(key))
      || available.find(r=>r.engine===preferred) || fallback;
    const a = choose("la", "mujoco", available[0]);
    const b = available.length > 1 ? choose("lb", "bullet", available.find(r=>r!==a)) : null;
    remember({source:"local",scene,device,la:a?.path || null,lb:b?.path || null});
    const title = r => names[r.engine]+" "+r.version + (r.native_backend ? " · "+r.native_backend : "");
    const options = available.map(r=>[r.path,title(r)]);
    const controls = el("div",null,"sb-controls");
    controls.append(field(t("Device","设备"),[["cpu","CPU"],["gpu","GPU"]],device,v=>set({device:v,la:null,lb:null})),
      field(t("Scene","场景"),index.scenes.map(s=>[s.name,sceneName(s.name)]),scene,
        v=>set({scene:v,la:null,lb:null})),
      field("A",options,a?.path,v=>set({la:v})),field("B",available.length>1 ? options : [],b?.path,v=>set({lb:v})));
    refs.controls.replaceChildren(controls);
    const summary = [];
    if (a) {
      const both = (label, f) => [label,f(a),b ? f(b) : "—"];
      const val = (r,key) => number(r[key]);
      const measured = r => ["measured","approximate"].includes(r.status) && Number.isFinite(r.us);
      summary.push(metrics([
        both(t("Record","记录"),r=>title(r)),
        both(t("Outcome","状态"),r=>statuses[r.status]),
        both(t("Median µs / step","每步中位耗时 · µs"),r=>val(r,"us")),
        both(t("Wall seconds / simulated second","模拟 1 秒所需真实秒数"),r=>measured(r) && r.timestep_s ? number(r.us*1e-6/r.timestep_s,5) : "—"),
        both(t("Range · µs / step","样本范围 · µs/步"),r=>measured(r) ? number(r.low)+" – "+number(r.high) : "—"),
        both(t("Samples / median absolute deviation (µs)","样本数 / 中位绝对偏差（µs）"),r=>measured(r) ? r.sample_count+" / "+(r.sample_count>1?number(r.mad):"—") : "—"),
        both(t("Steps / step size (ms)","步数 / 步长（ms）"),r=>number(r.steps)+" / "+number(r.timestep_s ? 1000*r.timestep_s:null)),
        both(t("Mean native contacts / step","每步平均原生接触数"),r=>val(r,"ncon")),
        both(t("Native rows / iterations","原生约束行 / 迭代数"),r=>val(r,"nefc")+" / "+val(r,"iters")),
        both(t("Raw evidence","原始证据"),r=>link(t("Open JSON","打开 JSON"),new URL(r.path,base)+location.hash)),
      ]));
      const versionPair = b && a.version!==b.version && ["engine","machine","backend","native_backend","protocol","series_id","timestep_s","steps"].every(k=>a[k]===b[k]);
      if (versionPair && a.status==="measured" && b.status==="measured")
        summary.unshift(el("p",t("Version speedup","版本加速比")+" · "+number(a.us/b.us)+"×","sb-kpi"));
      const evidence = el("div",null,"sb-notes");
      for (const r of new Set([a,b].filter(Boolean))) {
        const reason = (zh ? r.reason_zh : r.reason_en) || r.reason_en;
        if (reason) evidence.append(el("p",title(r)+" · "+reason));
      }
      summary.push(evidence);
    } else summary.push(caption(empty));
    refs.detail.replaceChildren(...summary);
    const provenance=el("p",null,"sb-links");
    const repo="https://github.com/huangkiki/Dexlab/tree/"+index.revision+"/benchmarks/step-timing";
    provenance.append(link(t("Collection code and resource receipts","采集代码与资源回执"),repo),
      link(t("Frozen protocol","冻结协议"),new URL("protocol.json",base)));
    refs.extra.replaceChildren(localHistory([a,b]),provenance);
    const workloads = index.scenes.filter(s=>s.kind==="workload");
    const cells = Object.keys(index.protocol.engines).map(engine=>{
      const row=[names[engine]];
      for (const s of workloads) {
        const group=index.records.filter(r=>r.engine===engine && r.scene===s.name && r.backend===device);
        const r=group.find(r=>r.status==="measured") || group[0];
        if (!r) { row.push("—"); continue; }
        const peer=index.records.find(candidate=>candidate.engine===a?.engine && candidate.version===a?.version
          && candidate.backend===device && candidate.scene===s.name);
        const cell=link(r.status==="measured" ? number(r.us,1) : statuses[r.status],
          url({source:"local",scene:s.name,device,lb:r.path,la:peer?.path || null}));
        cell.className="sb-cell sb-"+r.status;
        cell.title=names[engine]+" · "+sceneName(s.name)+" · "+statuses[r.status];
        row.push(cell);
      }
      return row;
    });
    refs.matrix.replaceChildren(el("h3",t("Coverage by scene","按任务查看覆盖")),
      caption(t("Select a cell to inspect its evidence. Measured values are µs per step. A dash means no record for this device.",
        "点格子查看该引擎的证据。实测数字的单位是 µs/步，横线表示该设备暂无记录。")),
      table([t("Engine","引擎"),...workloads.map(s=>sceneName(s.name))],cells),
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
    remember({source:"history",scene,a:ca,b:cb});
    const hash="#"+new URLSearchParams({a:ca,b:cb,scene,mean:index.scenes.find(s=>s.name===scene).group});
    const choices=el("div",null,"sb-controls");
    choices.append(field(t("Scene","场景"),index.scenes.map(s=>[s.name,sceneName(s.name)]),scene,v=>set({scene:v})),
      field("A",builds,ca,v=>set({a:v})),field("B",builds,cb,v=>set({b:v})));
    refs.controls.replaceChildren(choices);
    const fit=i=>row.us[i]==null ? null : row.fit.find(seg=>seg.from<=i && i<=seg.to)?.us;
    const fa=fit(a), fb=fit(b);
    const lines=[
      [t("Build","构建"),ca,cb],
      [t("Fitted µs / step","拟合平台 · µs/步"),number(fa),number(fb)],
      [t("Drift-corrected µs / step","单构建漂移校正 · µs/步"),number(row.us[a]),number(row.us[b])],
      [t("Mean contacts / step","每步平均接触数"),number(row.ncon[a],5),number(row.ncon[b],5)],
      [t("Constraint rows / step","每步约束行"),number(row.nefc[a]),number(row.nefc[b])],
      [t("Iterations / step","每步迭代数"),number(row.iters[a]),number(row.iters[b])],
      [t("Original samples","原始测量"),link(ca+" JSON",new URL("history/raw/"+ca+".json",base)+location.hash),
        link(cb+" JSON",new URL("history/raw/"+cb+".json",base)+location.hash)]];
    refs.detail.replaceChildren(el("p",(fa&&fb ? number(fa/fb,2)+"×" : "—")+" · "+t("fitted speedup","拟合加速比"),"sb-kpi"),
      plot(row,commits,a,b),caption(t("µs per physics step · corrected build measurements (green) and fitted levels (ochre).",
      "纵轴为每物理步的微秒数。绿色是各构建的漂移校正测量，赭色是拟合平台。")),metrics(lines));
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
    addEventListener("hashchange",()=>render().catch(e=>refs.detail.replaceChildren(caption(e.message))));
    await render();
  } catch(e) { refs.detail.replaceChildren(caption(t("Could not load the evidence","未能读取证据")+" · "+e.message)); }
})();
