"use strict";
// Pitch deck. Same security rules as app.js: textContent only, no inline script or style.

const slides = Array.from(document.querySelectorAll(".slide"));
let current = 0;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function show(index) {
  current = Math.max(0, Math.min(slides.length - 1, index));
  slides.forEach((slide, n) => { slide.hidden = n !== current; });
  document.getElementById("counter").textContent = `${current + 1} / ${slides.length}`;
  history.replaceState(null, "", `#${current + 1}`);
}

document.getElementById("prev").addEventListener("click", () => show(current - 1));
document.getElementById("next").addEventListener("click", () => show(current + 1));
document.addEventListener("keydown", (event) => {
  if (["ArrowRight", "PageDown", " ", "Enter"].includes(event.key)) { event.preventDefault(); show(current + 1); }
  else if (["ArrowLeft", "PageUp", "Backspace"].includes(event.key)) { event.preventDefault(); show(current - 1); }
  else if (event.key === "Home") show(0);
  else if (event.key === "End") show(slides.length - 1);
});

function fromHash() {
  const wanted = parseInt(location.hash.slice(1), 10);
  return Number.isFinite(wanted) ? wanted - 1 : 0;
}
window.addEventListener("hashchange", () => { if (fromHash() !== current) show(fromHash()); });
show(fromHash());

// ---------- live data: nothing on these slides is typed in by hand ----------

const pct = (value) => (typeof value === "number" ? `${(value * 100).toFixed(1)}%` : "n/a");

function interval(arm) {
  const ci = arm.acc6_ci;
  return Array.isArray(ci) && ci.length === 2 && ci.every((v) => typeof v === "number")
    ? ` (${(ci[0] * 100).toFixed(0)}–${(ci[1] * 100).toFixed(0)})` : "";
}

function renderProof(data) {
  const box = document.getElementById("proof");
  while (box.firstChild) box.removeChild(box.firstChild);
  const arms = Array.isArray(data.arms) ? data.arms : [];
  if (!arms.length) {
    box.append(el("p", "muted", "The benchmark run has not finished yet. No numbers are claimed until it has."));
    return;
  }
  const table = el("table");
  const head = el("tr");
  ["Arm", "Model", "6-digit accuracy (95% interval)", "Answered without a human", "Right when it answers", "Cost per 1,000", "Median latency"]
    .forEach((label) => head.append(el("th", null, label)));
  table.append(head);
  const names = {
    bm25_top1_no_model: "Search only, no model",
    open_zero_shot: "Nemotron, no search",
    open_retrieval: "Nemotron + search, one call",
    closed_zero_shot: "Closed model, no search",
    closed_retrieval: "Closed model + search",
    nemotron_agent: "TariffProof agent (the product)",
  };
  arms.forEach((arm) => {
    const row = el("tr");
    row.append(
      el("td", null, names[arm.name] || arm.label || arm.name),
      el("td", "mono", String(arm.model || "none").replace(/nvidia\//g, "").replace(" (BM25 retrieval only)", "")),
      el("td", "key", pct(arm.acc6) + interval(arm)),
      el("td", null, pct(arm.coverage)),
      el("td", null, pct(arm.selective_acc6)),
      el("td", null, typeof arm.cost_per_1k_usd === "number" ? `$${arm.cost_per_1k_usd.toFixed(2)}` : "n/a"),
      el("td", null, typeof arm.p50_ms === "number" ? `${arm.p50_ms} ms` : "n/a"),
    );
    table.append(row);
  });
  box.append(table);
  const parts = [];
  if (typeof data.n === "number" && data.n > 0) parts.push(`n = ${data.n} held-out customs rulings the system never indexed.`);
  parts.push("Index built from the training split with near-duplicates of test items removed. No closed model was run by us.");
  if (parts.length) document.getElementById("proof-note").textContent = parts.join(" ");
}

fetch("/api/eval").then((r) => r.json()).then(renderProof).catch(() => renderProof({ arms: [] }));

fetch("/api/health").then((r) => r.json()).then((health) => {
  const badge = document.getElementById("mode");
  badge.textContent = health.mode === "live" ? "Demo runs LIVE on Nemotron" : "Demo runs on MOCK DATA";
  badge.classList.toggle("live", health.mode === "live");
  badge.hidden = false;
}).catch(() => { /* badge stays hidden */ });
