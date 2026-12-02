/* DexLab additions to the pinned Kevin Zakka dashboard. All upstream fit logic is unchanged. */
"use strict";
const sourceLinks = document.createElement("p");
sourceLinks.className = "wrap";
document.querySelector(".topbar").after(sourceLinks);
function refreshSources() {
  if (typeof D === "undefined" || !D?.commits?.[A] || !D.commits[B]) return;
  const a = D.commits[A].short;
  const b = D.commits[B].short;
  const lang = new URLSearchParams(location.search).get("lang") === "zh" ? "zh-cn" : "en";
  const makeLink = (text, url) => Object.assign(document.createElement("a"), {textContent: text, href: url});
  const state = new URLSearchParams(location.hash.slice(1));
  state.set("source", "history");
  state.set("a", a);
  state.set("b", b);
  sourceLinks.replaceChildren(
    makeLink("DexLab", "../../" + lang + "/latest/step-timing.html#" + state),
    "  ·  ", makeLink("A · " + a + " JSON", "raw/" + a + ".json#" + state),
    "  ·  ", makeLink("B · " + b + " JSON", "raw/" + b + ".json#" + state),
    "  ·  ", makeLink("Kevin Zakka · mjbench.org", "https://mjbench.org/" + location.hash)
  );
}
new MutationObserver(refreshSources).observe(document.querySelector("#summary"), {childList:true, subtree:true});
refreshSources();
