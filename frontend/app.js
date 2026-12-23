/* GraphRAG Konservasi - frontend (vanilla JS + Vis.js + Chart.js) */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const EX = "http://example.org/konservasi#";

const state = { reasoning: true, lastQuestion: null, explorerEntity: null, charts: {}, entities: [], dashLoaded: false };

// Palet kategori dari tinta dokumen; biru cap (#2346b8) dicadangkan untuk hasil inferensi.
// Simpul dibedakan oleh BENTUK dalam tinta & abu-abu; biru cap hanya untuk inferensi,
// warna IUCN hanya pada simpul status IUCN.
const GROUP_STYLE = {
  taxon: { color: "#16181c", shape: "dot", label: "Satwa" },
  higher_taxon: { color: "#6b7178", shape: "dot", label: "Takson tinggi" },
  area: { color: "#2f343a", shape: "box", label: "Kawasan" },
  threat: { color: "#4a5058", shape: "triangle", label: "Ancaman" },
  law: { color: "#5a6067", shape: "box", label: "Regulasi" },
  iucn: { color: "#b3261e", shape: "diamond", label: "Status IUCN" },
  cites: { color: "#7a8088", shape: "diamond", label: "CITES" },
  province: { color: "#5f656c", shape: "ellipse", label: "Provinsi" },
  realm: { color: "#5f656c", shape: "ellipse", label: "Ekosistem" },
  class: { color: "#2346b8", shape: "star", label: "Kelas hasil inferensi" },
  evidence: { color: "#9aa0a6", shape: "square", label: "Estimasi populasi" },
  literal: { color: "#c4c8cd", shape: "box", label: "Literal" },
  other: { color: "#9aa0a6", shape: "dot", label: "Lainnya" },
};
const IUCN_COLORS = { CR: "#b3261e", EN: "#b85a0a", VU: "#8a6d00", NT: "#5c7d4a", LC: "#1d6b3f" };
const iucnOf = (id) => (String(id).match(/IUCN_(CR|EN|VU|NT|LC)$/) || [])[1];
const code = (u) => (String(u).startsWith(EX) ? `<span class="code">${esc(local(u))}</span>` : "");
// Penjelasan singkat tiap aturan, dipakai tooltip kolom "Asal" dan cap aturan lain.
const RULE_INFO = {
  R1: "R1 Pewarisan RDFS: tipe induk (rdfs:subClassOf) dan properti induk (rdfs:subPropertyOf) diturunkan otomatis",
  R2: "R2 Relasi transitif OWL: A→B dan B→C menghasilkan A→C (mis. induk taksonomi, perubahan regulasi)",
  R3: "R3 Relasi kebalikan OWL (owl:inverseOf): occursIn dibalik menjadi hostsTaxon, dan sejenisnya",
  R4: "R4 Takson terancam: status IUCN CR/EN/VU ⇒ ThreatenedTaxon",
  R5: "R5 Ancaman pada takson kritis: takson CR + threatenedBy ⇒ criticallyThreatenedBy",
  R6: "R6 Kawasan prioritas: kawasan lindung yang dihuni takson CR ⇒ PriorityProtectedArea",
  R7: "R7 Prioritas mendesak: takson terancam + eksploitasi langsung + efek populasi kecil",
  R8: "R8 Rentan perdagangan: CITES Apendiks I + ancaman perdagangan satwa ilegal",
  R9: "R9 Konflik populasi: dua estimasi takson dan tahun sama dengan rentang tidak bertemu",
};
const ruleTip = (rule) => {
  const ids = String(rule).match(/R\d/g) || [];
  const parts = ids.map((id) => RULE_INFO[id]).filter(Boolean);
  return parts.length ? `Fakta implisit hasil reasoning. ${parts.join(" · ")}` : `Disimpulkan oleh aturan ${rule}`;
};
const stamp = (rule, cls = "") => `<span class="stamp ${cls}" data-tip="${esc(/butuh/.test(rule) ? `Muncul bila Reasoning aktif. ${ruleTip(rule.replace("butuh ", ""))}` : ruleTip(rule))}">${esc(rule)}</span>`;
const EXPLICIT_TIP = "Fakta eksplisit: tersimpan langsung di triplestore (A-Box hasil Tahap 1–3), tanpa reasoning";
const iucnTag = (c) => `<span class="iucn ${esc(c)}">${esc(c)}</span>`;

// ------------------------------------------------------------------ util
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const local = (u) => String(u).split("#").pop().split("/").pop();
/** Resolusi token warna (light-dark()) menjadi rgb() yang dipahami Vis.js & Chart.js. */
const cssVar = (n) => {
  const probe = cssVar.el ??= document.body.appendChild(Object.assign(document.createElement("span"), { hidden: true }));
  probe.style.color = `var(${n})`;
  return getComputedStyle(probe).color;
};

async function api(path, opts = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
  return res.json();
}

/** Markdown minimal (aman: escape dulu, baru format). */
function md(text) {
  const inline = (s) => esc(s)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*]+)\*/g, "$1<em>$2</em>")
    .replace(/(^|[\s(])_([^_]+)_/g, "$1<em>$2</em>");
  const out = []; let list = null;
  for (const raw of String(text).split("\n")) {
    const line = raw.trimEnd();
    const ul = line.match(/^\s*-\s+(.*)/), ol = line.match(/^\s*\d+\.\s+(.*)/);
    if (ul || ol) {
      const tag = ul ? "ul" : "ol";
      if (list !== tag) { if (list) out.push(`</${list}>`); out.push(`<${tag}>`); list = tag; }
      out.push(`<li>${inline((ul || ol)[1])}</li>`); continue;
    }
    if (list) { out.push(`</${list}>`); list = null; }
    if (line === "---") out.push("<hr>");
    else if (line) out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push(`</${list}>`);
  return out.join("");
}

// Legenda hanya memuat kategori yang benar-benar ada di graf yang sedang tampil.
function legend(el, graph) {
  const groups = new Set(graph.nodes.map((n) => n.group));
  const items = Object.entries(GROUP_STYLE).filter(([k]) => groups.has(k) && !["literal", "other"].includes(k))
    .map(([, g]) => `<span><i style="background:${g.color}"></i>${g.label}</span>`).join("");
  const inf = graph.edges.some((e) => e.inferred) ? `<span><i class="dash"></i>hasil reasoning [R#]</span>` : "";
  el.innerHTML = items + inf;
}

// Panel bukti: satu tampilan pada satu waktu.
function showView(view) {
  $$("#evidence [data-view]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === view)));
  $$("#evidence [data-pane]").forEach((p) => (p.hidden = p.dataset.pane !== view));
  if (view === "graph" && state.askNet) { state.askNet.redraw(); state.askNet.fit(); }
}

// ------------------------------------------------------------------ tabs
function setupTabs() {
  const tabs = $$('[role="tab"]');
  const select = (tab, focus = true) => {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", on);
      t.tabIndex = on ? 0 : -1;
      $(`[aria-labelledby="${t.id}"]`).hidden = !on;
    }
    if (focus) tab.focus();
    tab.scrollIntoView({ block: "nearest", inline: "nearest" });
    onTabShown(tab.id);
  };
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => select(t));
    t.addEventListener("keydown", (e) => {
      const k = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (k) select(tabs[(i + k + tabs.length) % tabs.length]);
      if (e.key === "Home") select(tabs[0]);
      if (e.key === "End") select(tabs.at(-1));
    });
  });
}

function onTabShown(id) {
  if (id === "tab-graph" && !state.explorer) loadExplorer();
  if (id === "tab-graph" && state.explorer) state.explorer.fit();
  if (id === "tab-dash") loadDashboard();
}

// ------------------------------------------------------------------ vis.js
function toVis(data) {
  const nodes = data.nodes.map((n) => {
    const g = GROUP_STYLE[n.group] || GROUP_STYLE.other;
    const fill = n.group === "iucn" ? IUCN_COLORS[iucnOf(n.id)] || g.color : g.color;
    const inside = ["box", "ellipse"].includes(g.shape);
    return {
      id: n.id, label: n.label, title: n.title, shape: g.shape,
      color: { background: fill, border: n.focus ? cssVar("--stamp") : fill,
        highlight: { background: fill, border: cssVar("--stamp") }, hover: { background: fill, border: cssVar("--stamp") } },
      borderWidth: n.focus ? 4 : 1, size: n.focus ? 28 : n.group === "taxon" ? 19 : 14,
      font: { face: "Atkinson Hyperlegible Next", color: inside ? "#ffffff" : cssVar("--ink"), size: n.focus ? 18 : 15 },
      shapeProperties: { borderRadius: 0 },
    };
  });
  const edges = data.edges.map((e) => ({
    id: e.id, from: e.from, to: e.to, arrows: "to",
    label: e.inferred ? `${e.label} [${e.rule}]` : e.label,
    dashes: e.inferred ? [8, 6] : false, width: e.inferred ? 2.5 : 1,
    color: { color: e.inferred ? cssVar("--stamp") : cssVar("--ink-2"), opacity: e.inferred ? 1 : 0.7 },
    font: { face: "Atkinson Hyperlegible Mono", size: 14, color: e.inferred ? cssVar("--stamp") : cssVar("--ink-2"), strokeWidth: 4, strokeColor: cssVar("--sheet") },
    smooth: { type: "continuous" },
  }));
  return { nodes: new vis.DataSet(nodes), edges: new vis.DataSet(edges) };
}

function drawNetwork(container, data, onClick) {
  const net = new vis.Network(container, toVis(data), {
    // Tata letak dihitung sekali di belakang layar, lalu physics dimatikan:
    // graf tampil diam, tidak berputar, dan node yang diseret tidak menarik node lain.
    physics: { solver: "forceAtlas2Based", forceAtlas2Based: { gravitationalConstant: -110, springLength: 190, avoidOverlap: 0.6 }, stabilization: { enabled: true, iterations: 600, fit: true } },
    interaction: { hover: true, tooltipDelay: 120, navigationButtons: false },
    edges: { arrows: { to: { scaleFactor: 0.5 } } },
  });
  net.once("stabilizationIterationsDone", () => { net.setOptions({ physics: false }); net.fit({ animation: false }); });
  if (onClick) net.on("click", (p) => p.nodes.length && onClick(p.nodes[0]));
  return net;
}

// ------------------------------------------------------------------ tanya
async function ask(question) {
  state.lastQuestion = question;
  $("#question").value = question;
  const btn = $("#ask-form button"); btn.disabled = true;
  $("#answer-card").classList.add("loading");
  try {
    const r = await api("/api/ask", { method: "POST", body: JSON.stringify({ question, reasoning: state.reasoning }) });
    renderAnswer(r);
  } catch (e) {
    $("#answer-card").hidden = false;
    $("#answer").innerHTML = `<p>Gagal: ${esc(e.message)}</p>`;
  } finally { btn.disabled = false; $("#answer-card").classList.remove("loading"); }
}

const STATUS_LABEL = { answered: "terjawab dari graf", out_of_scope: "di luar cakupan KG", no_facts: "fakta tidak tersedia", needs_reasoning: "butuh reasoning" };

function renderAnswer(r) {
  const card = $("#answer-card");
  card.hidden = false; card.className = `sheet answer status-${r.status}`;
  const inf = r.facts.filter((f) => f.inferred).length;
  const rules = [...new Set(r.facts.filter((f) => f.inferred).map((f) => f.rule))];
  $("#answer-meta").innerHTML = [
    `<span class="status-label">${esc(STATUS_LABEL[r.status] || r.status)}</span>`,
    r.facts.length ? `<span class="tag"><b>${r.facts.length - inf}</b> fakta eksplisit</span>` : "",
    inf ? `<span class="tag inf"><b>${inf}</b> kesimpulan aturan ${rules.map((x) => stamp(x, "sm")).join("")}</span>` : "",
  ].join("");
  const voided = r.status === "needs_reasoning";
  $("#answer").innerHTML = md(r.answer)
    .replace(/<ul>/g, "<ol>").replace(/<\/ul>/g, "</ol>")
    .replace(voided ? /\b(R\d)\b/g : /\((R\d)\)/g, (_, x) => (voided ? stamp(`butuh ${x}`, "sm void wide") : stamp(x)));

  $("#recs").hidden = !r.recommendations.length;
  $("#rec-list").innerHTML = r.recommendations.map((x) => `<li>${esc(x.aksi)} <em>— dasar: ${esc(x.dasar)}</em></li>`).join("");

  const ents = r.entities.map((e) => `<li><b>${esc(e.text)}</b> → <code>ex:${esc(e.id)}</code> (${esc(e.category_label || "")}) · ${esc(e.method)} · skor ${e.score}${e.matched_term && e.method !== "lexical" ? ` ≈ “${esc(e.matched_term)}”` : ""}</li>`).join("");
  const intents = r.intent.top.map((t) => `${esc(t.intent)} (${t.score})`).join(", ");
  $("#pipeline").innerHTML = `<p>${r.status === "answered" ? `Intent: <b>${esc(r.intent.title)}</b> · ` : ""}${r.mode === "reasoning" ? "Dengan Reasoning" : "Tanpa Reasoning"} · ${r.latency_ms} ms${r.llm?.used ? ` · ${r.llm.error ? "LLM tidak tersedia, memakai template" : r.llm.grounded ? "LLM lolos grounding" : "LLM ditolak grounding check, memakai template"}` : ""}</p>
    <p><b>1. Entity linking</b> (leksikal ex:search_terms + SBERT cosine):</p><ul>${ents || "<li>tidak ada entitas KG yang cocok</li>"}</ul>
    <p><b>2. Intent</b> (SBERT + kata kunci): ${intents}</p>
    <p><b>3. Retrieval</b>: SPARQLWrapper → <code>${esc(r.endpoint)}</code></p>
    ${r.suggestions.length ? `<p><b>Saran entitas terdekat:</b> ${r.suggestions.map((s) => esc(s.label)).join(", ")}</p>` : ""}`;

  const ev = $("#evidence");
  ev.hidden = !r.facts.length && !r.graph.nodes.length;
  $("#facts-n").textContent = r.facts.length ? `(${r.facts.length})` : "";
  $("#facts-count").textContent = `${r.facts.length} triple yang dipakai jawaban, ${inf} di antaranya hasil inferensi.`;
  const FIRST = 8;
  const rows = r.facts.map((f) => `<tr class="${f.inferred ? "inf" : ""}">
    <td>${esc(f.s_label)}${code(f.s)}</td><td>${esc(f.p_label)}</td><td>${esc(f.o_label)}${f.literal ? "" : code(f.o)}</td>
    <td>${f.inferred ? stamp(f.rule) : `<span class="muted has-tip" data-tip="${EXPLICIT_TIP}" tabindex="0">eksplisit</span>`}</td></tr>`);
  $("#facts-body").innerHTML = rows.slice(0, FIRST).join("");
  const all = $("#facts-all");
  all.hidden = rows.length <= FIRST;
  all.textContent = `Tampilkan ${rows.length - FIRST} triple lainnya`;
  all.onclick = () => { $("#facts-body").innerHTML = rows.join(""); all.hidden = true; };
  showView("facts");

  const g = $("#ask-graph");
  state.askNet?.destroy();
  state.askNet = r.graph.nodes.length ? drawNetwork(g, r.graph, (id) => id.startsWith(EX) && (showEnrich(id), showView("lod"))) : null;
  if (r.graph.nodes.length) legend($("#ask-legend"), r.graph);
  else { g.innerHTML = `<p class="empty">Tidak ada subgraf: sistem tidak menjawab di luar fakta graf.</p>`; $("#ask-legend").innerHTML = ""; }
  $("#ask-graph-stats").textContent = r.graph.stats?.nodes ? `${r.graph.stats.nodes} node · ${r.graph.stats.edges} edge · ${r.graph.stats.inferred_edges} implisit` : "";

  const primary = r.entities.find((e) => ["taxon", "area", "threat", "law"].includes(e.category));
  $("#seg-lod").hidden = !(primary && r.status === "answered");
  if (primary && r.status === "answered") showEnrich(primary.uri);
}

async function showEnrich(uri) {
  const box = $("#enrich");
  $("#seg-lod").hidden = false; box.innerHTML = `<p class="muted">Mengambil data Wikidata/DBpedia untuk ${esc(local(uri))}…</p>`;
  try {
    const d = await api(`/api/entity/${encodeURIComponent(local(uri))}/enrich`);
    const wd = d.wikidata, db = d.dbpedia, img = wd?.image || db?.thumbnail;
    if (!wd && !db) { box.innerHTML = `<p class="muted">Tidak ada data LOD (owl:sameAs kosong atau endpoint publik tidak terjangkau — SERVICE SILENT).</p>`; return; }
    box.innerHTML = `<div class="enrich">${img ? `<a href="${esc(img)}" target="_blank" rel="noopener"><img src="${esc(img)}" alt="Foto ${esc(d.label)} dari Wikimedia Commons" loading="lazy"></a>` : ""}
      <div><b>${esc(d.label)}</b>
      ${wd ? `<div>Wikidata <a href="${esc(wd.url)}" target="_blank" rel="noopener">${esc(wd.id)}</a>${wd.description ? ` — ${esc(wd.description)}` : ""}</div>` : ""}
      ${wd?.cites_id ? `<div>CITES Species+ ID: ${esc(wd.cites_id)}</div>` : ""}
      ${d.status_check ? `<div class="check ${d.status_check.consistent ? "ok" : "bad"}">IUCN lokal <b>${esc(d.status_check.local)}</b> · Wikidata <b>${esc(d.status_check.wikidata)}</b><br>${esc(d.status_check.note)}</div>` : ""}
      ${db?.abstract ? `<p class="muted">${esc(db.abstract)} <a href="${esc(db.url)}" target="_blank" rel="noopener">DBpedia</a></p>` : ""}
      </div></div>`;
  } catch (e) { box.innerHTML = `<p class="muted">Gagal: ${esc(e.message)}</p>`; }
}

// ------------------------------------------------------------------ explorer
async function loadExplorer(entity = state.explorerEntity) {
  state.explorerEntity = entity;
  const hops = $("#hops").value;
  const q = new URLSearchParams({ reasoning: state.reasoning, hops });
  if (entity) q.set("entity", local(entity));
  $("#explorer").classList.add("loading");
  try {
    const data = await api(`/api/graph?${q}`);
    state.explorer?.destroy();
    state.explorer = drawNetwork($("#explorer"), data, showNode);
    state.explorerData = data;
    legend($("#explorer-legend"), data);
    $("#graph-stats").textContent = `${entity ? state.entities.find((e) => e.uri === entity)?.label : "Overview"} · ${data.stats.nodes} node · ${data.stats.edges} edge · ${data.stats.inferred_edges} implisit (${data.mode})`;
  } catch (e) { $("#graph-stats").textContent = `Gagal: ${e.message}`; }
  finally { $("#explorer").classList.remove("loading"); }
}

function showNode(id) {
  const n = state.explorerData.nodes.find((x) => x.id === id);
  const out = state.explorerData.edges.filter((e) => e.from === id), inn = state.explorerData.edges.filter((e) => e.to === id);
  const lab = (u) => esc(state.explorerData.nodes.find((x) => x.id === u)?.label || local(u));
  const tail = (e) => (e.inferred ? ` <b>[${esc(e.rule)}]</b>` : "");
  const isEnt = state.entities.some((e) => e.uri === id);
  $("#node-info").innerHTML = `<header><h2>${esc(n?.label)}</h2></header><div class="body">
    <dl><dt>URI</dt><dd><code>ex:${esc(local(id))}</code></dd><dt>Kategori</dt><dd>${esc(GROUP_STYLE[n?.group]?.label || n?.group)}</dd>
    <dt>Relasi</dt><dd>${out.length} keluar · ${inn.length} masuk</dd></dl>
    <ul class="rec-list">${out.map((e) => `<li class="${e.inferred ? "inf" : ""}">${esc(e.label)} → ${lab(e.to)}${tail(e)}</li>`).join("")}${
      inn.map((e) => `<li class="${e.inferred ? "inf" : ""}">${lab(e.from)} ${esc(e.label)} ini${tail(e)}</li>`).join("")}</ul>
    ${isEnt ? `<p class="actions"><button class="btn" id="expand">Fokus ke node ini</button><button class="btn ghost" id="ask-node">Tanya tentang ini</button></p>` : ""}</div>`;
  $("#expand")?.addEventListener("click", () => { $("#entity-input").value = n.label; loadExplorer(id); });
  $("#ask-node")?.addEventListener("click", () => { $("#tab-ask").click(); ask(`Ceritakan tentang ${n.label}`); });
}

// ------------------------------------------------------------------ dashboard
function chart(id, cfg) {
  state.charts[id]?.destroy();
  Chart.defaults.color = cssVar("--ink-2");
  Chart.defaults.borderColor = cssVar("--rule-soft");
  Chart.defaults.font.family = "Atkinson Hyperlegible Next, system-ui, sans-serif";
  Chart.defaults.font.size = 14;
  Chart.defaults.plugins.legend.labels.boxWidth = 14;
  state.charts[id] = new Chart($(`#${id}`), { ...cfg, options: { responsive: true, maintainAspectRatio: true, ...cfg.options } });
}

async function loadDashboard() {
  const [cur, other, rules] = await Promise.all([
    api(`/api/dashboard?reasoning=${state.reasoning}`), api(`/api/dashboard?reasoning=${!state.reasoning}`), api("/api/rules/compare"),
  ]);
  const k = cur.kpi, o = other.kpi;
  // [kunci, label, aturan]: KPI beraturan tampil "batal" (bukan nol diam) saat Reasoning mati.
  const KPI = [
    ["triples", "Total triple", null], ["taxa", "Satwa dipantau", null], ["threatened", "Takson terancam", "R4"], ["urgent", "Prioritas mendesak", "R7"],
    ["trade", "Rentan perdagangan", "R8"], ["priority_areas", "Kawasan prioritas", "R6"], ["critical_threat_links", "Ancaman pada takson CR", "R5"], ["conflicts", "Konflik populasi", "R9"],
  ];
  const fmt = (n) => n.toLocaleString("id-ID");
  $("#kpis").innerHTML = KPI.map(([key, l, rule]) => {
    const diff = k[key] !== o[key];
    const voided = rule && diff && !state.reasoning;
    const cls = voided ? "voided" : rule && diff ? "gained" : "";
    const mark = rule ? stamp(voided ? `butuh ${rule}` : rule, voided ? "sm void wide" : "sm") : "";
    const note = voided ? `<div class="d">${state.reasoning ? "tanpa Reasoning" : "dengan Reasoning"}: ${fmt(o[key])}</div>` : "";
    return `<div class="kpi ${cls}"><div class="v">${fmt(k[key])}</div><div class="l">${l} ${mark}</div>${note}</div>`;
  }).join("");

  const stampC = cssVar("--stamp"), inkC = cssVar("--ink-2"), voidC = "#b3b8bf";
  const hbar = { indexAxis: "y", aspectRatio: 2.6, scales: { x: { ticks: { precision: 0 } } } };
  chart("c-iucn", { type: "doughnut", data: { labels: Object.keys(cur.iucn), datasets: [{ data: Object.values(cur.iucn), borderColor: cssVar("--sheet"), borderWidth: 3, backgroundColor: Object.keys(cur.iucn).map((c) => IUCN_COLORS[c]) }] }, options: { cutout: "58%", aspectRatio: 1.5, plugins: { legend: { position: "right" } } } });
  chart("c-groups", { type: "bar", data: { labels: Object.keys(cur.groups), datasets: [{ label: "Satwa", data: Object.values(cur.groups), backgroundColor: inkC }] }, options: { plugins: { legend: { display: false } }, scales: { y: { ticks: { precision: 0 } } } } });
  chart("c-realm", { type: "doughnut", data: { labels: Object.keys(cur.realms), datasets: [{ data: Object.values(cur.realms), borderColor: cssVar("--sheet"), borderWidth: 3, backgroundColor: [cssVar("--ink"), "#9aa0a6"] }] }, options: { cutout: "58%", aspectRatio: 1.5, plugins: { legend: { position: "right" } } } });
  chart("c-threats", { type: "bar", data: { labels: Object.keys(cur.threats), datasets: [
    { label: "Satwa terdampak (threatenedBy)", data: Object.values(cur.threats).map((x) => x.all), backgroundColor: inkC },
    { label: "Pada takson CR (criticallyThreatenedBy, R5)", data: Object.values(cur.threats).map((x) => x.critical), backgroundColor: stampC },
  ] }, options: hbar });
  chart("c-areas", { type: "bar", data: { labels: Object.keys(cur.areas).map((a) => a.replace("Taman Nasional", "TN").replace("Kawasan Konservasi Perairan", "KKP") + (cur.areas[a].priority ? " [R6]" : "")), datasets: [
    { label: "Satwa dihuni (hostsTaxon, R3)", data: Object.values(cur.areas).map((x) => x.hosts), backgroundColor: stampC },
    { label: "Takson CR", data: Object.values(cur.areas).map((x) => x.cr), backgroundColor: IUCN_COLORS.CR },
  ] }, options: { aspectRatio: 2.6, scales: { y: { ticks: { precision: 0 } } } } });
  const rr = rules.filter((r) => r.code !== "Q0");
  chart("c-rules", { type: "bar", data: { labels: rr.map((r) => `${r.code} ${r.rule}`), datasets: [
    { label: "Tanpa Reasoning", data: rr.map((r) => r.raw), backgroundColor: voidC },
    { label: "Dengan Reasoning", data: rr.map((r) => r.reasoned), backgroundColor: stampC },
  ] }, options: { aspectRatio: 2.8 } });
  $("#rules-table").innerHTML = `<thead><tr><th>Kode</th><th>Aturan</th><th>Uji</th><th class="num">Tanpa</th><th class="num">Dengan</th><th class="num">Δ hasil inferensi</th></tr></thead><tbody>${
    rules.map((r) => `<tr><td><code>${esc(r.code)}</code></td><td>${r.rule.startsWith("R") ? stamp(r.rule, "sm") : esc(r.rule)}</td><td>${esc(r.desc)}</td><td class="num">${fmt(r.raw)}</td><td class="num">${fmt(r.reasoned)}</td><td class="num delta">+${fmt(r.delta)}</td></tr>`).join("")}</tbody>`;
  const flag = (on, rule) => (on ? stamp(rule, "sm") : !state.reasoning ? `<span class="muted">butuh ${rule}</span>` : "");
  $("#watch-table").innerHTML = `<thead><tr><th>Satwa</th><th>IUCN</th><th class="num">Ancaman</th><th>Prioritas mendesak</th><th>Rentan perdagangan</th><th><span class="visually-hidden">Aksi</span></th></tr></thead><tbody>${
    cur.watchlist.map((w) => `<tr><td>${esc(w.satwa)}<span class="code">${esc(local(w.uri))}</span></td><td>${iucnTag(w.iucn)}</td><td class="num">${w.ancaman}</td><td>${flag(w.mendesak, "R7")}</td><td>${flag(w.perdagangan, "R8")}</td>
      <td><button class="chip" data-reco="${esc(w.satwa)}">Rekomendasi</button></td></tr>`).join("")}</tbody>`;
  $$("[data-reco]").forEach((b) => b.addEventListener("click", () => { $("#tab-ask").click(); ask(`Apa rekomendasi konservasi untuk ${b.dataset.reco}?`); }));
}

// ------------------------------------------------------------------ SPARQL
const PRESETS = {
  "Q4 – ThreatenedTaxon (R4)": `SELECT DISTINCT ?satwa ?namaIlmiah ?kodeIUCN WHERE {
  ?sp a ex:ThreatenedTaxon ; ex:commonNameId ?satwa ; ex:scientificName ?namaIlmiah ;
      ex:hasCurrentIUCNStatus/ex:iucnCode ?kodeIUCN .
} ORDER BY ?kodeIUCN ?satwa`,
  "Q3 – hostsTaxon (R3)": `SELECT DISTINCT ?kawasan ?satwa WHERE {
  ?pa ex:areaNameId ?kawasan ; ex:hostsTaxon ?sp . ?sp ex:commonNameId ?satwa .
} ORDER BY ?kawasan ?satwa`,
  "Q2 – Keturunan Carnivora (R2)": `SELECT DISTINCT ?taksonTurunan ?namaIlmiah WHERE {
  ?taksonTurunan ex:hasParentTaxon ex:Carnivora ; ex:scientificName ?namaIlmiah .
} ORDER BY ?namaIlmiah`,
  "Q5 – criticallyThreatenedBy (R5)": `SELECT DISTINCT ?satwa ?ancaman WHERE {
  ?sp ex:commonNameId ?satwa ; ex:criticallyThreatenedBy ?th . ?th rdfs:label ?ancaman .
  FILTER(LANG(?ancaman) = "id")
} ORDER BY ?satwa ?ancaman`,
  "Q6 – PriorityProtectedArea (R6)": `SELECT DISTINCT ?kawasan ?provinsi WHERE {
  ?pa a ex:PriorityProtectedArea ; ex:areaNameId ?kawasan ; ex:locatedInProvince/rdfs:label ?provinsi .
  FILTER(LANG(?provinsi) = "id")
} ORDER BY ?kawasan`,
  "Q7 – Urgent (R7)": `SELECT DISTINCT ?satwa ?namaIlmiah WHERE {
  ?sp a ex:UrgentConservationPriorityTaxon ; ex:commonNameId ?satwa ; ex:scientificName ?namaIlmiah .
}`,
  "Q8 – TradeSensitive (R8)": `SELECT DISTINCT ?satwa ?apendiks WHERE {
  ?sp a ex:TradeSensitiveTaxon ; ex:commonNameId ?satwa ; ex:listedInCITES/ex:citesAppendixCode ?apendiks .
}`,
  "Q9 – Konflik populasi (R9)": `SELECT DISTINCT ?satwa ?tahun ?min1 ?max1 ?min2 ?max2 WHERE {
  ?est1 ex:potentialConflictWith ?est2 ; ex:estimatesTaxon ?sp ; ex:estimateYear ?tahun ;
        ex:populationMin ?min1 ; ex:populationMax ?max1 .
  ?est2 ex:populationMin ?min2 ; ex:populationMax ?max2 .
  ?sp ex:commonNameId ?satwa . FILTER(?max1 < ?min2)
}`,
  "Q0 – Jumlah triple": `SELECT (COUNT(*) AS ?jumlahTriple) WHERE { ?s ?p ?o }`,
};

function renderRows(res) {
  const vars = [...new Set(res.rows.flatMap((r) => Object.keys(r)))];
  const cell = (v) => (v ? (v.type === "uri" ? (v.value.startsWith(EX) ? `ex:${esc(local(v.value))}` : esc(v.value)) : esc(v.value)) : "");
  return `<thead><tr>${vars.map((v) => `<th>?${esc(v)}</th>`).join("")}</tr></thead><tbody>${res.rows.map((r) => `<tr>${vars.map((v) => `<td>${cell(r[v])}</td>`).join("")}</tr>`).join("")}</tbody>`;
}

async function runSparql() {
  try {
    const res = await api("/api/sparql", { method: "POST", body: JSON.stringify({ query: $("#sparql").value, reasoning: state.reasoning }) });
    $("#sparql-info").textContent = `${res.count} baris · ${res.ms} ms · ${res.endpoint}`;
    $("#sparql-result").innerHTML = renderRows(res);
  } catch (e) { $("#sparql-info").textContent = `Error: ${e.message}`; $("#sparql-result").innerHTML = ""; }
}

async function compareSparql() {
  const q = $("#sparql").value;
  const [a, b] = await Promise.all([false, true].map((r) => api("/api/sparql", { method: "POST", body: JSON.stringify({ query: q, reasoning: r }) })));
  $("#sparql-info").innerHTML = `Tanpa reasoning: <b>${a.count}</b> baris · Dengan reasoning: <b>${b.count}</b> baris (<span class="delta">+${b.count - a.count}</span>)`;
  $("#sparql-result").innerHTML = renderRows(b);
}

// ------------------------------------------------------------------ toggle & init
function updateBanner() {
  $("#reasoning-state").textContent = state.reasoning ? "ON" : "OFF";
  document.body.classList.toggle("is-reasoning", state.reasoning);
  if (state.triples) $("#triples").textContent = (state.reasoning ? state.triples.reasoned : state.triples.raw).toLocaleString("id-ID");
  $("#mode-banner").innerHTML = state.reasoning
    ? "Mode <b>Dengan Reasoning</b>: fakta eksplisit + implisit (GenericRuleReasoner R1–R9)"
    : "Mode <b>Tanpa Reasoning</b>: hanya fakta eksplisit di triplestore";
}

async function onToggle() {
  state.reasoning = $("#reasoning").checked;
  updateBanner();
  const visible = $('[role="tab"][aria-selected="true"]').id;
  if (state.lastQuestion) ask(state.lastQuestion);
  if (state.explorer) loadExplorer();
  if (visible === "tab-dash") loadDashboard();
}

async function init() {
  setupTabs(); updateBanner();
  $$("#evidence [data-view]").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));
  $("#reasoning").addEventListener("change", onToggle);
  // Validasi sendiri (form memakai novalidate): tanpa popup bawaan browser.
  const qErr = $("#question-error");
  const setQErr = (msg) => {
    qErr.textContent = msg; qErr.hidden = !msg;
    $("#ask-form").toggleAttribute("data-invalid", !!msg);
    $("#question").setAttribute("aria-invalid", msg ? "true" : "false");
  };
  $("#question").addEventListener("input", () => qErr.hidden || setQErr(""));
  $("#ask-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = $("#question").value.trim();
    if (!q) { setQErr("Tulis pertanyaan dulu, misalnya tentang satwa, kawasan, atau ancaman."); $("#question").focus(); return; }
    if (q.length < 2) { setQErr("Pertanyaan terlalu pendek. Tulis minimal 2 karakter."); $("#question").focus(); return; }
    setQErr(""); ask(q);
  });
  const setGraphMsg = (msg, isErr) => { const el = $("#graph-stats"); el.textContent = msg; el.classList.toggle("is-error", !!isErr); };
  $("#graph-go").addEventListener("click", () => {
    const v = $("#entity-input").value.trim().toLowerCase();
    if (!v) { setGraphMsg("Ketik nama entitas, atau pilih Overview 14 satwa.", true); $("#entity-input").focus(); return; }
    const e = state.entities.find((x) => x.label.toLowerCase() === v || x.id.toLowerCase() === v) || state.entities.find((x) => x.label.toLowerCase().includes(v));
    if (e) { setGraphMsg("", false); loadExplorer(e.uri); } else setGraphMsg("Entitas tidak ditemukan di KG.", true);
  });
  state.entityBox = UI.enhanceCombobox($("#entity-input"), { onPick: () => $("#graph-go").click() });
  $("#entity-input").addEventListener("keydown", (e) => e.key === "Enter" && $("#graph-go").click());
  $("#graph-overview").addEventListener("click", () => { $("#entity-input").value = ""; loadExplorer(null); });
  $("#hops").addEventListener("change", () => state.explorer && loadExplorer());
  UI.enhanceSelect($("#hops"));
  UI.initTooltips();

  const sel = $("#preset");
  sel.innerHTML = Object.keys(PRESETS).map((k) => `<option>${esc(k)}</option>`).join("");
  sel.addEventListener("change", () => ($("#sparql").value = PRESETS[sel.value]));
  $("#sparql").value = PRESETS[sel.value];
  UI.enhanceSelect(sel);
  $("#sparql-run").addEventListener("click", runSparql);
  $("#sparql-both").addEventListener("click", compareSparql);

  const [health, examples, ents] = await Promise.all([api("/api/health"), api("/api/examples"), api("/api/entities")]);
  state.entities = ents;
  const b = $("#backend"), fuseki = health.kg.backend === "fuseki";
  b.innerHTML = `<span class="status-dot ${fuseki ? "ok" : "warn"}"></span><b>${fuseki ? "Fuseki terhubung" : "Mode lokal (rdflib)"}</b>`;
  b.dataset.tip = `${health.kg.endpoint_raw} · ${health.kg.endpoint_reasoned}`; b.tabIndex = 0;
  state.triples = health.triples; updateBanner();
  const chip = (q) => `<button type="button" class="chip">${esc(q)}</button>`;
  $("#examples").innerHTML = examples.slice(0, 4).map(chip).join("");
  $("#examples-more").innerHTML = examples.slice(4).map(chip).join("");
  $$(".examples .chip").forEach((c) => c.addEventListener("click", () => ask(c.textContent)));
  state.entityBox.setItems(ents.filter((e) => ["taxon", "area", "threat", "law", "higher_taxon"].includes(e.category))
    .map((e) => ({ label: esc(e.label), group: esc(e.category_label || "Lainnya"), hint: esc(e.id) })));
}

document.addEventListener("DOMContentLoaded", init);
