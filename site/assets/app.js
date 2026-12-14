import { load } from "./data.js";
import { esc, fmtDate, fmtSGT, moon } from "./ui.js";

const routes = {
  overview: () => import("./views/overview.js"),
  asset: () => import("./views/asset.js"),
  macro: () => import("./views/macro.js"),
  sentiment: () => import("./views/sentiment.js"),
  method: () => import("./views/method.js"),
  scanner: () => import("./views/scanner.js"),
  cot: () => import("./views/cot.js"),
  economy: () => import("./views/economy.js"),
  evidence: () => import("./views/evidence.js"),
  calendar: () => import("./views/calendar.js"),
};
const TITLES = { overview: "Overview", asset: "Asset", macro: "Macro", sentiment: "Sentiment", method: "Method", scanner: "Scanner", cot: "COT positioning", economy: "Economy", evidence: "Evidence", calendar: "Calendar" };
const main = document.getElementById("main");

function parse() {
  const p = location.hash.replace(/^#\/?/, "").split("?")[0].split("/").filter(Boolean);
  const v = p[0] || "overview";
  return routes[v] ? { view: v, arg: p[1] ? decodeURIComponent(p[1]) : null, sub: p[2] || null } : { view: "overview", arg: null, sub: null };
}

let token = 0;
async function render() {
  const t = ++token, { view, arg, sub } = parse();
  document.querySelectorAll("[data-nav]").forEach((a) => { const on = a.dataset.nav === (view === "asset" ? "overview" : view); on ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"); });
  try {
    const mod = await routes[view]();
    const shell = { scores: await load("scores"), meta: await load("meta"), sub };
    if (t !== token) return;
    main.innerHTML = "";
    const title = await mod.render(main, arg, shell);
    document.title = `${title || TITLES[view]} · Perigee`;
    const h1 = main.querySelector("h1"); if (h1) { h1.tabIndex = -1; if (window.__navigated) h1.focus({ preventScroll: true }); }
    window.__navigated = true;
    if (!window.__restore) window.scrollTo(0, 0);
  } catch (e) {
    console.error(e);
    const file = location.protocol === "file:";
    main.innerHTML = `<div class="err" role="alert"><h2>Couldn’t load the data</h2><p>${esc(e.message)}</p>${file ? "<p>This page was opened as a local file. Serve the <code>site/</code> folder over HTTP instead, e.g. <code>python -m http.server -d site 8000</code>, then open <code>http://localhost:8000</code>.</p>" : "<p>Run <code>python -m sitegen.export</code> to (re)build <code>site/data/</code>.</p>"}</div>`;
  }
}

async function boot() {
  document.getElementById("brandMoon").innerHTML = moon(0, 30, "brand");
  addEventListener("hashchange", render);
  try {
    const [sc, meta] = await Promise.all([load("scores"), load("meta")]);
    document.getElementById("fresh").innerHTML = `Scores as of <b>${fmtDate(sc.as_of)}</b><br>Site built <b>${fmtSGT(meta.built_at)}</b>`;
    document.getElementById("footMeta").textContent = `Perigee · scoring method v${meta.method_version} · build ${meta.git || "local"} · times shown in Singapore time (SGT) unless a date is shown alone.`;
  } catch { document.getElementById("fresh").textContent = "Data unavailable"; }
  render();
}
boot();
