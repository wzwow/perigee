// Hand-rolled SVG line chart with crosshair tooltip, range buttons, keyboard support. No dependencies.
import { esc, fmtDate, num } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";
const T = (d) => Date.parse(d + "T00:00:00Z");

function niceTicks(lo, hi, n = 5) {
  if (!(hi > lo)) { hi = lo + 1; }
  const span = hi - lo, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const m = step0 / mag, step = (m < 1.5 ? 1 : m < 3 ? 2 : m < 7 ? 5 : 10) * mag;
  const a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step, out = [];
  for (let v = a; v <= b + step / 2; v += step) out.push(+v.toFixed(10));
  return out;
}

/**
 * opts: { title, sub, series:[{name,color,d:[...],v:[...],dash?,width?,step?}], fmt:(v)=>str, yFmt, bands:[{y,label,color}],
 *         zero:boolean, yMin,yMax, height, ranges:[{k:'1Y',days:365}|{k:'All'}], defaultRange:'3Y', unit, source:{html}, ariaLabel, area:boolean }
 */
export function lineChart(host, opts) {
  const o = Object.assign({ height: 280, fmt: (v) => num(v, 2), zero: false, ranges: [{ k: "1Y", days: 365 }, { k: "3Y", days: 1095 }, { k: "5Y", days: 1825 }, { k: "All" }], defaultRange: "3Y" }, opts);
  let range = o.defaultRange, hidden = new Set(o.hiddenInit || []), hoverIdx = null;
  host.classList.add("chart");
  const lastDate = o.series.map((s) => s.d[s.d.length - 1]).sort().pop();

  host.innerHTML = `<div class="chart-h"><div><h3>${esc(o.title || "")}</h3>${o.sub ? `<p class="sub">${esc(o.sub)}</p>` : ""}</div>
    <div class="seg" role="group" aria-label="Chart range"></div></div><div class="plot" tabindex="0" role="img"></div><div class="legend"></div>
    <p class="sr summary"></p>${o.source ? `<div class="src-line">${o.source}</div>` : ""}`;
  const plot = host.querySelector(".plot"), seg = host.querySelector(".seg"), legend = host.querySelector(".legend"), summary = host.querySelector(".summary");
  const tip = document.createElement("div"); tip.className = "tip"; tip.hidden = true; host.appendChild(tip);

  seg.innerHTML = o.ranges.map((r) => `<button type="button" aria-pressed="${r.k === range}" data-k="${r.k}">${r.k}</button>`).join("");
  seg.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; range = b.dataset.k; seg.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x.dataset.k === range)); draw(); });
  if (o.series.length > 1 || o.toggle) {
    legend.innerHTML = o.series.map((s, i) => `<label><input type="checkbox" ${o.toggle ? "" : "hidden"} ${hidden.has(i) ? "" : "checked"} data-i="${i}"><i style="background:${s.color}"></i>${esc(s.name)}</label>`).join("");
    legend.addEventListener("change", (e) => { const i = +e.target.dataset.i; e.target.checked ? hidden.delete(i) : hidden.add(i); draw(); });
  }

  function view() {
    const r = o.ranges.find((x) => x.k === range);
    const from = r && r.days ? T(lastDate) - r.days * 864e5 : -Infinity;
    return from;
  }

  function draw() {
    const W = Math.max(300, plot.clientWidth || host.clientWidth || 600), H = o.height;
    const m = { l: 46, r: 14, t: 10, b: 24 };
    const from = view();
    const vis = o.series.map((s, i) => ({ s, i, pts: s.d.map((d, k) => ({ t: T(d), v: s.v[k], d })).filter((p) => p.t >= from) })).filter((x) => !hidden.has(x.i));
    const allv = vis.flatMap((x) => x.pts.map((p) => p.v)).filter((v) => v != null);
    if (!allv.length) { plot.innerHTML = `<p class="muted">No data in this range.</p>`; return; }
    let lo = o.yMin ?? Math.min(...allv), hi = o.yMax ?? Math.max(...allv);
    (o.bands || []).forEach((b) => { if (o.yMin == null) lo = Math.min(lo, b.y); if (o.yMax == null) hi = Math.max(hi, b.y); });
    if (o.zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    const pad = (hi - lo) * 0.06 || 1; if (o.yMin == null) lo -= pad; if (o.yMax == null) hi += pad;
    const ticks = niceTicks(lo, hi, 5); lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length - 1]);
    const tMin = Math.min(...vis.flatMap((x) => x.pts.map((p) => p.t))), tMax = Math.max(...vis.flatMap((x) => x.pts.map((p) => p.t)));
    const X = (t) => m.l + ((t - tMin) / (tMax - tMin || 1)) * (W - m.l - m.r);
    const Y = (v) => m.t + (1 - (v - lo) / (hi - lo)) * (H - m.t - m.b);
    let g = "";
    ticks.forEach((tk) => { g += `<line class="${tk === 0 && o.zero ? "zero-l" : "grid-l"}" x1="${m.l}" x2="${W - m.r}" y1="${Y(tk).toFixed(1)}" y2="${Y(tk).toFixed(1)}"/><text class="ax" x="${m.l - 8}" y="${(Y(tk) + 4).toFixed(1)}" text-anchor="end">${esc((o.yFmt || ((v) => num(v, Math.abs(tk) < 10 && tk % 1 ? 1 : 0)))(tk))}</text>`; });
    // x ticks: year or month boundaries
    const span = (tMax - tMin) / 864e5, xt = [];
    const dMin = new Date(tMin), dMax = new Date(tMax);
    if (span > 900) { for (let y = dMin.getUTCFullYear() + 1; y <= dMax.getUTCFullYear(); y++) xt.push([Date.UTC(y, 0, 1), String(y)]); }
    else { const step = span > 400 ? 3 : span > 150 ? 2 : 1; let d = new Date(Date.UTC(dMin.getUTCFullYear(), dMin.getUTCMonth() + 1, 1)); let n = 0; while (d <= dMax) { if (n++ % step === 0) xt.push([+d, d.toLocaleString("en-GB", { month: "short", timeZone: "UTC" }) + (d.getUTCMonth() === 0 ? " " + d.getUTCFullYear() : "")]); d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1)); } }
    xt.forEach(([t, l]) => { if (t > tMin && t < tMax) g += `<text class="ax" x="${X(t).toFixed(1)}" y="${H - 6}" text-anchor="middle">${l}</text>`; });
    (o.bands || []).forEach((b) => { g += `<line class="band-l" x1="${m.l}" x2="${W - m.r}" y1="${Y(b.y)}" y2="${Y(b.y)}" stroke="${b.color || "#ffffff55"}"/><text class="ax" x="${W - m.r - 2}" y="${Y(b.y) - 4}" text-anchor="end" style="fill:${b.color || "#9aa1b8"}">${esc(b.label || "")}</text>`; });
    vis.forEach(({ s, pts }) => {
      let dd = "", pen = false, first = null, last = null;
      pts.forEach((p) => { if (p.v == null) { pen = false; return; } const x = X(p.t).toFixed(1), y = Y(p.v).toFixed(1); if (s.step && pen) dd += `H${x}`; dd += (pen ? "L" : "M") + x + " " + y; pen = true; if (!first) first = x; last = x; });
      if (o.area && vis.length === 1 && first) g += `<path d="${dd}L${last} ${Y(Math.max(lo, Math.min(0, hi)))}L${first} ${Y(Math.max(lo, Math.min(0, hi)))}Z" fill="${s.color}" opacity=".10"/>`;
      g += `<path d="${dd}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2}" stroke-linejoin="round" stroke-linecap="round" ${s.dash ? `stroke-dasharray="${s.dash}"` : ""}/>`;
    });
    plot.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">${g}<g class="hover"></g></svg>`;
    plot.setAttribute("aria-label", o.ariaLabel || o.title || "chart");
    const sm = vis.map(({ s, pts }) => { const l = [...pts].reverse().find((p) => p.v != null); return l ? `${s.name}: ${o.fmt(l.v)} on ${fmtDate(l.d)}` : ""; }).filter(Boolean).join("; ");
    summary.textContent = `${o.title}. Latest — ${sm}. Range ${fmtDate(new Date(tMin).toISOString())} to ${fmtDate(new Date(tMax).toISOString())}.`;

    const svg = plot.querySelector("svg"), hov = svg.querySelector(".hover");
    const allT = [...new Set(vis.flatMap((x) => x.pts.map((p) => p.t)))].sort((a, b) => a - b);
    function show(idx) {
      idx = Math.max(0, Math.min(allT.length - 1, idx)); hoverIdx = idx; const t = allT[idx], x = X(t);
      hov.innerHTML = `<line class="hover-l" x1="${x}" x2="${x}" y1="${m.t}" y2="${H - m.b}"/>` + vis.map(({ s, pts }) => { const p = pts.find((q) => q.t === t); return p && p.v != null ? `<circle cx="${x}" cy="${Y(p.v)}" r="4" fill="${s.color}" stroke="#0b0e16" stroke-width="2"/>` : ""; }).join("");
      tip.innerHTML = `<div class="dt">${fmtDate(new Date(t).toISOString())}</div>` + vis.map(({ s, pts }) => { const p = pts.find((q) => q.t === t); return p ? `<div class="r"><span><i style="background:${s.color}"></i>${esc(s.name)}</span><b>${p.v == null ? "—" : esc(o.fmt(p.v))}</b></div>` : ""; }).join("");
      tip.hidden = false;
      const pr = plot.getBoundingClientRect(), hr = host.getBoundingClientRect(), px = (x / W) * pr.width + (pr.left - hr.left);
      const tw = tip.offsetWidth; tip.style.left = Math.max(4, Math.min(hr.width - tw - 4, px + 12 + tw > hr.width ? px - tw - 12 : px + 12)) + "px"; tip.style.top = pr.top - hr.top + 8 + "px";
    }
    const clear = () => { hov.innerHTML = ""; tip.hidden = true; hoverIdx = null; };
    const fromEvent = (e) => { const r = svg.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W; let best = 0, bd = 1e18; allT.forEach((t, i) => { const d = Math.abs(X(t) - px); if (d < bd) { bd = d; best = i; } }); return best; };
    svg.addEventListener("pointermove", (e) => show(fromEvent(e)));
    svg.addEventListener("pointerleave", clear);
    plot.onkeydown = (e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); show((hoverIdx ?? allT.length) + (e.key === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 10 : 1)); } else if (e.key === "Escape") clear(); };
    plot.onblur = clear;
  }
  draw();
  let rt; new ResizeObserver(() => { clearTimeout(rt); rt = setTimeout(draw, 80); }).observe(host);
  return { redraw: draw };
}

/** tiny inline sparkline (returns an SVG string); values array may include nulls */
export function sparkline(vals, { w = 220, h = 56, color = "#e9c46a", zero = true } = {}) {
  const v = vals.filter((x) => x != null); if (v.length < 2) return "";
  let lo = Math.min(...v, zero ? 0 : Infinity), hi = Math.max(...v, zero ? 0 : -Infinity); if (hi === lo) hi = lo + 1;
  const X = (i) => (i / (vals.length - 1)) * w, Y = (x) => 3 + (1 - (x - lo) / (hi - lo)) * (h - 6);
  let d = "", pen = false; vals.forEach((x, i) => { if (x == null) { pen = false; return; } d += (pen ? "L" : "M") + X(i).toFixed(1) + " " + Y(x).toFixed(1); pen = true; });
  const z = zero ? `<line x1="0" x2="${w}" y1="${Y(0)}" y2="${Y(0)}" stroke="#ffffff30" stroke-dasharray="2 3"/>` : "";
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">${z}<path d="${d}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>`;
}
