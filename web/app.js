"use strict";
// Security rules for this file (owner: Person 3):
//   - Never use innerHTML / insertAdjacentHTML / document.write. Server data goes in via textContent only.
//   - No inline scripts, inline styles or element.style: the CSP blocks them. No third-party scripts.
//   - Every exported CSV cell goes through csvSafe().

const MAX_ROWS = 200;
const MAX_FILE_BYTES = 1024 * 1024;
const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

function showError(node, message) { node.textContent = message; node.hidden = !message; }

async function api(path, body) {
  const options = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {};
  const response = await fetch(path, options);
  let data = null;
  try { data = await response.json(); } catch (_) { /* non-JSON error body */ }
  if (!response.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : "Request failed";
    throw new Error(`${detail} (${response.status})`);
  }
  return data;
}

function formatCode(code) {
  if (!code) return "------";
  return code.length === 6 ? `${code.slice(0, 4)}.${code.slice(4)}` : code;
}

// ---------- tabs ----------

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => {
      const active = t === tab;
      t.classList.toggle("active", active);
      t.setAttribute("aria-selected", String(active));
      $(`panel-${t.dataset.tab}`).hidden = !active;
    });
    if (tab.dataset.tab === "bench") loadBenchmark();
  });
});

// Header and hero links open the matching tab, then the browser scrolls to #tool.
document.querySelectorAll("[data-open-tab]").forEach((link) => {
  link.addEventListener("click", () => {
    const tab = document.querySelector(`.tab[data-tab="${link.dataset.openTab}"]`);
    if (tab) tab.click();
  });
});

// ---------- single product ----------

function renderResult(container, result, description) {
  clear(container);
  const card = el("div", "card");

  const head = el("div", "result-head");
  head.append(el("span", result.abstain ? "code review" : "code", formatCode(result.code6)));
  head.append(el("span", result.abstain ? "status review" : "status ok",
    result.abstain ? "Needs review by a broker" : "Suggested code, backed by precedent"));
  if (result.code10) head.append(el("span", "meta", `US HTS ${result.code10}`));
  card.append(head);

  const meter = el("progress");
  meter.max = 1;
  meter.value = result.confidence;
  card.append(meter);
  card.append(el("div", "meta",
    `Confidence ${Math.round(result.confidence * 100)}% · ${result.model} · ${result.latency_ms} ms · $${result.cost_usd.toFixed(5)}`));

  if (result.reasoning) card.append(el("p", null, result.reasoning));

  if (result.question) {
    const box = el("form", "question");
    box.append(el("label", null, result.question));
    const input = el("input");
    input.type = "text";
    input.maxLength = 300;
    input.required = true;
    const send = el("button", "primary", "Answer");
    send.type = "submit";
    const row = el("div", "row");
    row.append(send);
    box.append(input, row);
    box.addEventListener("submit", (event) => {
      event.preventDefault();
      classifyOne(description, { [result.question]: input.value });
    });
    card.append(box);
  }

  if (result.citations.length) {
    card.append(el("h3", null, "Precedent rulings"));
    const list = el("ul", "citations");
    result.citations.forEach((c) => {
      const item = el("li");
      item.append(el("div", "id", c.ruling_id), el("div", null, c.title), el("div", "meta", c.snippet));
      list.append(item);
    });
    card.append(list);
  }

  card.append(el("p", "meta", result.disclaimer));
  container.append(card);
}

async function classifyOne(description, answers) {
  const button = $("single-submit");
  showError($("single-error"), "");
  button.disabled = true;
  try {
    const result = await api("/api/classify", answers ? { description, answers } : { description });
    renderResult($("single-result"), result, description);
  } catch (error) {
    showError($("single-error"), error.message);
  } finally {
    button.disabled = false;
  }
}

$("single-form").addEventListener("submit", (event) => {
  event.preventDefault();
  classifyOne($("description").value.trim());
});

document.querySelectorAll(".example").forEach((button) => {
  button.addEventListener("click", () => {
    $("description").value = button.textContent;
    classifyOne(button.textContent);
  });
});

// ---------- catalogue ----------

let lastBatch = null;

function parseCsv(text) {
  const rows = [];
  let row = [], field = "", quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i += 1; }
      else if (ch === '"') quoted = false;
      else field += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === "," || ch === ";") { row.push(field); field = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i += 1;
      row.push(field); field = "";
      if (row.some((cell) => cell.trim() !== "")) rows.push(row);
      row = [];
    } else field += ch;
  }
  row.push(field);
  if (row.some((cell) => cell.trim() !== "")) rows.push(row);
  return rows;
}

function rowsToItems(rows) {
  if (!rows.length) throw new Error("The file is empty.");
  const header = rows[0].map((cell) => cell.trim().toLowerCase());
  let descCol = header.indexOf("description");
  const skuCol = header.indexOf("sku");
  let body = rows.slice(1);
  if (descCol === -1) { descCol = 0; body = rows; }
  const items = body
    .map((cells) => ({
      sku: skuCol >= 0 && cells[skuCol] ? cells[skuCol].trim().slice(0, 64) : null,
      description: (cells[descCol] || "").trim().slice(0, 1000),
    }))
    .filter((item) => item.description.length >= 3);
  if (!items.length) throw new Error("No usable rows found. Expected a 'description' column.");
  if (items.length > MAX_ROWS) throw new Error(`Too many rows (${items.length}). The limit is ${MAX_ROWS}.`);
  return items;
}

function renderBatch(data) {
  const summary = $("batch-summary");
  clear(summary);
  const grid = el("div", "summary");
  [[data.results.length, "items checked"],
   [data.parcel.distinct_subheadings, "distinct subheadings"],
   [data.parcel.needs_review, "need human review"],
   [`EUR ${data.parcel.duty_eur.toFixed(2)}`, "estimated EU duty"]].forEach(([value, label]) => {
    const stat = el("div", "stat");
    stat.append(el("b", null, value), el("span", null, label));
    grid.append(stat);
  });
  summary.append(grid, el("p", "meta", data.parcel.rule_note));

  const wrap = $("batch-result");
  clear(wrap);
  const table = el("table");
  const head = el("tr");
  ["SKU", "Description", "HS code", "Confidence", "Status", "Evidence"].forEach((h) => head.append(el("th", null, h)));
  table.append(head);
  data.results.forEach((row) => {
    const tr = el("tr");
    tr.append(
      el("td", "mono", row.sku || ""),
      el("td", null, row.description),
      el("td", "mono", formatCode(row.result.code6)),
      el("td", null, `${Math.round(row.result.confidence * 100)}%`),
      el("td", null, row.result.abstain ? "Review" : "Suggested"),
      el("td", "mono", row.result.citations.map((c) => c.ruling_id).join(", ")),
    );
    table.append(tr);
  });
  wrap.append(table);
  $("csv-export").hidden = false;
}

async function runBatch(text) {
  showError($("batch-error"), "");
  try {
    const items = rowsToItems(parseCsv(text));
    lastBatch = await api("/api/batch", { items });
    renderBatch(lastBatch);
  } catch (error) {
    showError($("batch-error"), error.message);
  }
}

$("csv-file").addEventListener("change", (event) => {
  const file = event.target.files[0];
  if (!file) return;
  if (file.size > MAX_FILE_BYTES) { showError($("batch-error"), "File is larger than 1 MB."); return; }
  const reader = new FileReader();
  reader.onload = () => runBatch(String(reader.result));
  reader.onerror = () => showError($("batch-error"), "Could not read the file.");
  reader.readAsText(file);
});

$("csv-sample").addEventListener("click", async () => {
  try {
    const response = await fetch("sample.csv");
    runBatch(await response.text());
  } catch (_) {
    showError($("batch-error"), "Could not load the sample catalogue.");
  }
});

// Spreadsheet formula injection: a cell starting with = + - @ would execute in Excel.
function csvSafe(value) {
  let text = value === null || value === undefined ? "" : String(value);
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

$("csv-export").addEventListener("click", () => {
  if (!lastBatch) return;
  const lines = [["sku", "description", "hs_code6", "confidence", "status", "rulings"].map(csvSafe).join(",")];
  lastBatch.results.forEach((row) => {
    lines.push([
      row.sku, row.description, row.result.code6, row.result.confidence,
      row.result.abstain ? "review" : "cleared",
      row.result.citations.map((c) => c.ruling_id).join(" "),
    ].map(csvSafe).join(","));
  });
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv" }));
  const link = el("a");
  link.href = url;
  link.download = "tariffproof-results.csv";
  link.click();
  URL.revokeObjectURL(url);
});

// ---------- benchmark ----------

async function loadBenchmark() {
  const box = $("bench-result");
  clear(box);
  try {
    const data = await api("/api/eval");
    if (!Array.isArray(data.arms) || !data.arms.length) {
      const card = el("div", "card muted");
      card.append(el("h3", null, "Benchmark pending"),
        el("p", null, data.note || "Results appear here as soon as the evaluation run has finished."));
      box.append(card);
      return;
    }
    if (data.status !== "done") {
      box.append(el("p", "error", "Partial results: not every arm has been measured yet."));
    }
    const pct = (v) => (typeof v === "number" ? `${(v * 100).toFixed(1)}%` : "n/a");
    const table = el("table");
    const head = el("tr");
    ["Setup", "Model", "6-digit accuracy", "10-digit accuracy", "Answered without a human", "Cost per 1,000", "Median latency"]
      .forEach((h) => head.append(el("th", null, h)));
    table.append(head);
    const names = {
      bm25_top1_no_model: "Search only, no model",
      open_zero_shot: "Nemotron, no search",
      open_retrieval: "Nemotron + search, one call",
      closed_zero_shot: "Closed model, no search",
      closed_retrieval: "Closed model + search",
      nemotron_agent: "TariffProof agent (this product)",
    };
    data.arms.forEach((arm) => {
      const tr = el("tr");
      tr.append(
        el("td", null, names[arm.name] || arm.name), el("td", "mono", arm.model), el("td", null, pct(arm.acc6)),
        el("td", null, pct(arm.acc10)), el("td", null, pct(arm.coverage)),
        el("td", null, typeof arm.cost_per_1k_usd === "number" ? `$${arm.cost_per_1k_usd.toFixed(2)}` : "n/a"),
        el("td", null, typeof arm.p50_ms === "number" ? `${arm.p50_ms} ms` : "n/a"),
      );
      table.append(tr);
    });
    const wrap = el("div", "table-wrap");
    wrap.append(table);
    box.append(wrap, el("p", "meta", `n = ${data.n} held-out rulings. ${data.note || ""}`));
  } catch (error) {
    box.append(el("p", "error", error.message));
  }
}

// ---------- pricing ----------
// Paying happens on Stripe's hosted page, never on this site. A plan gets a pay button only if
// the server returns a Stripe Payment Link for it; the prefix is checked again here.

function renderPlans(links) {
  document.querySelectorAll(".plan[data-plan]").forEach((card) => {
    const slot = card.querySelector(".pay-slot");
    const url = links[card.dataset.plan];
    clear(slot);
    if (typeof url === "string" && url.startsWith("https://buy.stripe.com/")) {
      const link = el("a", "cta small", "Pay with Stripe");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      slot.classList.remove("muted");
      slot.append(link);
    } else {
      slot.textContent = "Online checkout is not switched on yet for this plan.";
    }
  });
}

api("/api/plans").then((data) => {
  const links = {};
  (data.plans || []).forEach((plan) => { links[plan.id] = plan.checkout_url; });
  renderPlans(links);
}).catch(() => renderPlans({}));

// ---------- startup ----------

api("/api/health").then((health) => {
  const badge = $("mode-badge");
  badge.textContent = health.mode === "live" ? "LIVE" : "MOCK DATA";
  badge.classList.toggle("live", health.mode === "live");
  badge.hidden = false;
}).catch(() => { /* badge stays hidden */ });
