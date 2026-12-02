"use strict";
// Security rules for this file (owner: Person 3):
//   - Never use innerHTML / insertAdjacentHTML / document.write. Server data goes in via textContent only.
//   - No inline scripts, inline styles or element.style: the CSP blocks them. No third-party scripts.
//   - Every exported CSV cell goes through csvSafe().

const MAX_ROWS = 50;  // what one live request finishes in time; the API itself caps at 200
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
  const headers = body ? { "Content-Type": "application/json" } : {};
  const token = window.TPAuth ? await window.TPAuth.token() : null;
  if (token) headers.Authorization = `Bearer ${token}`;
  const options = body ? { method: "POST", headers, body: JSON.stringify(body) } : { headers };
  const response = await fetch(path, options);
  let data = null;
  try { data = await response.json(); } catch (_) { /* non-JSON error body */ }
  if (!response.ok) {
    let detail = data && typeof data.detail === "string" ? data.detail : "Request failed";
    // Validation errors carry a field and a reason: show those instead of "Invalid request".
    const first = data && Array.isArray(data.errors) ? data.errors[0] : null;
    if (first && typeof first.message === "string") {
      const field = typeof first.field === "string" && first.field ? `${first.field}: ` : "";
      detail = `${field}${first.message.replace(/^String should have/, "needs")}`;
    }
    if (response.status === 401 && window.TPAuth) window.TPAuth.requireLogin(detail);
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
    result.question ? "Needs your answer"
      : (result.abstain ? "Needs review by a broker" : "Suggested code, backed by precedent")));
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
      // Keep earlier answers: a second question must not make the agent forget the first one.
      classifyOne(description, { ...(lastAnswers || {}), [result.question]: input.value });
    });
    card.append(box);
  }

  if (result.citations.length) {
    card.append(el("h3", null, "Precedent rulings"));
    const list = el("ul", "citations");
    result.citations.forEach((c) => {
      const item = el("li");
      const ruling = splitRuling(c.snippet);
      const idLine = el("div", "id", c.ruling_id);
      if (ruling.code) idLine.append(el("span", "ruled", `ruled HTS ${ruling.code}`));
      item.append(idLine, el("div", null, c.title), el("div", "meta", ruling.text));
      list.append(item);
    });
    card.append(list);
  }

  if (result.abstain && !result.question && description) {
    card.append(brokerBar([{ sku: null, description, result, answers: lastAnswers }],
      "Needs a human decision. Hand this to your customs broker with the evidence attached."));
  }

  card.append(el("p", "meta", result.disclaimer));
  container.append(card);
}

// Corpus snippets read "HTS US Code -> 6210.50.3000\nReasoning -> ...". Show the code as a
// label and the reasoning as readable text that ends on a sentence, not mid-word.
function splitRuling(snippet) {
  const raw = String(snippet || "");
  const match = raw.match(/^\s*HTS US Code\s*->\s*([^\n]*?)\s*(?:\n|Reasoning\s*->|$)/i);
  // About one ruling in five names several codes ("8477.10.9015; 8480.71.8045"): show them all.
  const found = (match ? match[1] : "").match(/\b\d{4}\.\d{2}(?:\.\d{4}|\.\d{2}(?:\.\d{2})?)?\b/g) || [];
  const codes = [...new Set(found)];
  const code = codes.length > 3 ? `${codes.slice(0, 3).join(", ")} …` : codes.join(", ");
  let text = raw.replace(/^[\s\S]*?Reasoning\s*->\s*/i, "").replace(/\s+/g, " ").trim();
  if (text.length > 360) {
    const cut = text.slice(0, 360);
    const stop = cut.lastIndexOf(". ");
    text = stop > 160 ? cut.slice(0, stop + 1) : `${cut.slice(0, cut.lastIndexOf(" "))} …`;
  }
  return { code, text };
}

let lastAnswers = null;
// The newest request owns the result area. A slower, older answer that arrives later is
// dropped, so it cannot overwrite the card (or the question form) of a newer request.
let singleSeq = 0;

async function classifyOne(description, answers) {
  if (!description) return;
  singleSeq += 1;
  const seq = singleSeq;
  lastAnswers = answers || null;
  const button = $("single-submit");
  showError($("single-error"), "");
  button.disabled = true;
  clear($("single-result"));
  $("single-result").append(el("p", "meta working",
    "Searching precedent customs rulings and reading the closest ones. This usually takes 5 to 15 seconds."));
  try {
    const result = await api("/api/classify", answers ? { description, answers } : { description });
    if (seq !== singleSeq) return;
    renderResult($("single-result"), result, description);
  } catch (error) {
    if (seq !== singleSeq) return;
    clear($("single-result"));
    showError($("single-error"), error.message);
  } finally {
    if (seq === singleSeq) button.disabled = false;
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

// ---------- broker handoff ----------
// A plain-text evidence pack for items a human must decide. It is copied or downloaded by the
// seller; TariffProof never sends anything to a broker by itself.

function brokerPack(items) {
  const lines = [
    "TariffProof - broker handoff pack",
    `Prepared: ${new Date().toISOString().slice(0, 16).replace("T", " ")} UTC`,
    `Items needing a decision: ${items.length}`,
    "",
    "Decision support prepared by an AI agent from precedent customs rulings. Not a binding",
    "tariff ruling and not legal advice. Please confirm or correct each classification.",
  ];
  items.forEach((item, index) => {
    const r = item.result;
    lines.push("", `--- Item ${index + 1} ---`);
    if (item.sku) lines.push(`SKU: ${item.sku}`);
    lines.push(`Product description: ${item.description}`);
    lines.push(`Status: needs review (model confidence ${Math.round(r.confidence * 100)}%)`);
    lines.push(`Best candidate code: ${r.code6 ? formatCode(r.code6) : "none"}`);
    if (r.question) lines.push(`Open question: ${r.question}`);
    if (item.answers) Object.entries(item.answers).forEach(([q, a]) => lines.push(`Seller answered "${q}": ${a}`));
    if (r.reasoning) lines.push(`Agent notes: ${r.reasoning}`);
    if (r.citations.length) {
      lines.push("Precedent rulings considered:");
      r.citations.forEach((c) => lines.push(`  - ${c.ruling_id}: ${c.title}${c.url ? ` (${c.url})` : ""}`, `    ${c.snippet}`));
    } else {
      lines.push("Precedent rulings cited: none.");
    }
  });
  lines.push("", "Generated by TariffProof. Product descriptions only, no personal data.");
  return lines.join("\r\n");
}

function brokerBar(items, note) {
  const bar = el("div", "broker");
  bar.append(el("span", "meta", note));
  const copy = el("button", "secondary", "Copy broker pack");
  copy.type = "button";
  const download = el("button", "secondary", "Download (.txt)");
  download.type = "button";
  const status = el("span", "meta");
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(brokerPack(items));
      status.textContent = "Copied.";
    } catch (_) {
      status.textContent = "Copy is blocked here. Use Download instead.";
    }
  });
  download.addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([brokerPack(items)], { type: "text/plain" }));
    const link = el("a");
    link.href = url;
    link.download = "tariffproof-broker-pack.txt";
    link.click();
    URL.revokeObjectURL(url);
  });
  bar.append(copy, download, status);
  return bar;
}

// ---------- photo ----------
// The photo is shrunk in the browser to a JPEG under the server's limit, so phones can send
// 10 MB pictures without hitting the request size cap. Nothing is uploaded until it is small.

const MAX_PHOTO_INPUT = 15 * 1024 * 1024;
const MAX_PHOTO_DATA_URL = 460_000;

async function shrinkPhoto(file) {
  const bitmap = await createImageBitmap(file);
  for (const [side, quality] of [[1024, 0.82], [768, 0.75], [512, 0.7]]) {
    const scale = Math.min(1, side / Math.max(bitmap.width, bitmap.height));
    const canvas = el("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", quality);
    if (dataUrl.length <= MAX_PHOTO_DATA_URL) { bitmap.close(); return dataUrl; }
  }
  bitmap.close();
  throw new Error("This photo is too large even after shrinking. Try a smaller one.");
}

$("photo-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  showError($("single-error"), "");
  const preview = $("photo-preview");
  const input = event.target;
  let seq = null;
  try {
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) throw new Error("Use a JPEG, PNG or WebP photo.");
    if (file.size > MAX_PHOTO_INPUT) throw new Error("Photo is larger than 15 MB.");
    input.disabled = true;
    const image = await shrinkPhoto(file);
    preview.src = image;
    preview.hidden = false;
    singleSeq += 1;                    // the photo now owns the result area
    seq = singleSeq;
    $("single-submit").disabled = false;
    clear($("single-result"));
    $("single-result").append(el("p", "meta", "Reading the photo..."));
    const data = await api("/api/classify-photo", { image });
    if (seq !== singleSeq) return;     // a newer request took over while the photo was read
    lastAnswers = null;
    if (data.description) $("description").value = data.description;
    renderResult($("single-result"), data.result, data.description || "");
    if (data.description) {
      const seen = el("p", "seen");
      seen.append(el("b", null, "Seen in the photo: "), document.createTextNode(data.description));
      $("single-result").prepend(seen);
    }
  } catch (error) {
    if (seq !== null && seq !== singleSeq) return;
    clear($("single-result"));
    showError($("single-error"), error.message);
  } finally {
    input.disabled = false;
    input.value = "";
  }
});

// ---------- catalogue ----------

let lastBatch = null;

function parseCsv(text) {
  // Delimiter from the header line: comma (Shopify, most tools) unless semicolons dominate
  // (European Excel). Never both, so HTML entities like &amp; cannot split a Shopify row.
  const first = text.split(/\r?\n/, 1)[0];
  const delim = first.split(";").length > first.split(",").length ? ";" : ",";
  const rows = [];
  let row = [], field = "", quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i += 1; }
      else if (ch === '"') quoted = false;
      else field += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === delim) { row.push(field); field = ""; }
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

// Shopify product export: one row per variant, product fields only on the first row of a handle.
function htmlToText(html) {
  const entities = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&nbsp;": " " };
  return html.replace(/<[^>]*>/g, " ").replace(/&(amp|lt|gt|quot|#39|nbsp);/g, (m) => entities[m])
    .replace(/\s+/g, " ").trim();
}

function shopifyToItems(rows, header) {
  // Shopify renamed some export columns ("URL handle", "Description", "SKU"); accept old and new.
  const col = (...names) => {
    for (const name of names) { const i = header.indexOf(name); if (i >= 0) return i; }
    return -1;
  };
  const handle = col("handle", "url handle"), title = col("title"), body = col("body (html)", "description");
  const type = col("type"), category = col("product category"), sku = col("variant sku", "sku");
  const products = new Map();
  rows.slice(1).forEach((cells) => {
    const key = (cells[handle] || "").trim();
    if (!key) return;
    const product = products.get(key) || { handle: key, parts: [], sku: "" };
    if (!product.parts.length && (cells[title] || "").trim()) {
      const categoryLeaf = category >= 0 ? (cells[category] || "").split(">").pop().trim() : "";
      product.parts = [cells[title], type >= 0 ? cells[type] : "", categoryLeaf,
        body >= 0 ? htmlToText(cells[body] || "") : ""].map((part) => (part || "").trim()).filter(Boolean);
    }
    if (!product.sku && sku >= 0 && (cells[sku] || "").trim()) product.sku = cells[sku].trim();
    products.set(key, product);
  });
  const items = [...products.values()].map((p) => ({
    sku: (p.sku || p.handle).slice(0, 64),
    description: [...new Set(p.parts)].join(". ").slice(0, 1000),
  }));
  return { items, rowsRead: rows.length - 1 };
}

let lastSource = "";

function rowsToItems(rows) {
  if (!rows.length) throw new Error("The file is empty.");
  const header = rows[0].map((cell) => cell.trim().toLowerCase());
  lastSource = "";
  if ((header.includes("handle") || header.includes("url handle")) && header.includes("title")) {
    const { items: products, rowsRead } = shopifyToItems(rows, header);
    const usable = products.filter((item) => item.description.length >= 3);
    if (!usable.length) throw new Error("Shopify export found, but no product titles in it.");
    if (usable.length > MAX_ROWS) throw new Error(`Too many products (${usable.length}). The limit is ${MAX_ROWS}.`);
    lastSource = `Shopify export detected: ${usable.length} products from ${rowsRead} rows (variants merged).`;
    return usable;
  }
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
  // model "none" marks a row the server could not finish in time. That is not a broker case.
  const failed = data.results.filter((row) => row.result.model === "none");
  const flagged = data.results.filter((row) => row.result.abstain && row.result.model !== "none");
  const grid = el("div", "summary");
  [[data.results.length, "items checked"],
   [data.parcel.distinct_subheadings, "distinct subheadings"],
   [flagged.length, "need human review"],
   [`EUR ${data.parcel.duty_eur.toFixed(2)}`, "estimated EU duty"]].forEach(([value, label]) => {
    const stat = el("div", "stat");
    stat.append(el("b", null, value), el("span", null, label));
    grid.append(stat);
  });
  summary.append(grid, el("p", "meta", data.parcel.rule_note));
  if (failed.length) {
    summary.append(el("p", "error",
      `${failed.length === 1 ? "1 item was" : `${failed.length} items were`} not finished in time. Run the same file again: finished items are remembered.`));
  }
  if (flagged.length) {
    summary.append(brokerBar(flagged,
      `${flagged.length === 1 ? "1 item needs" : `${flagged.length} items need`} a human decision. Send the evidence to your broker in one pack.`));
  }

  const wrap = $("batch-result");
  clear(wrap);
  const table = el("table");
  const head = el("tr");
  ["SKU", "Description", "HS code", "Confidence", "Status", "Evidence"].forEach((h) => head.append(el("th", null, h)));
  table.append(head);
  data.results.forEach((row) => {
    const tr = el("tr", row.result.abstain ? "needs-review" : null);
    tr.append(
      el("td", "mono", row.sku || ""),
      el("td", null, row.description),
      el("td", "mono", formatCode(row.result.code6)),
      el("td", null, `${Math.round(row.result.confidence * 100)}%`),
      el("td", null, row.result.model === "none" ? "Not finished" : (row.result.abstain ? "Review" : "Suggested")),
      el("td", "mono", row.result.citations.map((c) => c.ruling_id).join(", ")),
    );
    table.append(tr);
  });
  wrap.append(table);
  $("csv-export").hidden = false;
}

let batchRunning = false;

async function runBatch(text) {
  if (batchRunning) return;
  showError($("batch-error"), "");
  const controls = ["csv-file", "csv-sample", "shopify-sample"].map($).filter(Boolean);
  try {
    const items = rowsToItems(parseCsv(text));
    $("batch-source").textContent = lastSource;
    $("batch-source").hidden = !lastSource;
    batchRunning = true;
    controls.forEach((control) => { control.disabled = true; });
    $("csv-export").hidden = true;
    clear($("batch-result"));
    clear($("batch-summary"));
    $("batch-summary").append(el("p", "meta working",
      `Checking ${items.length} ${items.length === 1 ? "item" : "items"} against precedent rulings. A catalogue of 20 takes about 30 seconds.`));
    lastBatch = await api("/api/batch", { items });
    renderBatch(lastBatch);
  } catch (error) {
    clear($("batch-summary"));
    showError($("batch-error"), error.message);
  } finally {
    batchRunning = false;
    controls.forEach((control) => { control.disabled = false; });
    $("csv-file").value = "";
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

$("shopify-sample").addEventListener("click", async () => {
  try {
    const response = await fetch("sample_shopify.csv");
    runBatch(await response.text());
  } catch (_) {
    showError($("batch-error"), "Could not load the Shopify sample.");
  }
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
      row.result.model === "none" ? "not_finished" : (row.result.abstain ? "review" : "suggested"),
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
      slot.textContent = "Proposed pricing. Checkout opens at launch.";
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
