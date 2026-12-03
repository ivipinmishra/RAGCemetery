/* RAG Cemetery prototype UI. Vanilla JS, no build step.
   Security: untrusted document text is only ever inserted via textContent (see h()). */
"use strict";

const STATUS = {
  alive: "Alive", ghost: "Ghost", zombie: "Zombie", dead: "Dead",
  twins: "Twins", cursed: "Cursed", lost_soul: "Lost Soul",
};
const VIEWS = [
  ["overview", "Overview"], ["cemetery", "The Cemetery"], ["ghost", "Ghost Hunter"],
  ["twins", "Doppelganger Detector"], ["curse", "Curse Detector"], ["autopsy", "Retrieval Autopsy"],
  ["index", "Haunted Index"], ["resurrect", "Resurrection Engine"], ["recorder", "Flight Recorder"],
  ["settings", "Settings"],
];
const state = { view: "overview", mode: localStorage.getItem("mode") || "cemetery", q: "", status: "", severity: "", prev: {} };

/* ---------- helpers ---------- */
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(Infinity)) {
    if (c == null || c === false) continue;
    e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return e;
}
const $ = (s) => document.querySelector(s);
const fmt = (v, d = 3) => (v == null ? "n/a" : Number(v).toFixed(d));
const pct = (v) => (v == null ? "n/a" : (v * 100).toFixed(1) + "%");

async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || `Request failed (${r.status})`);
  return j;
}
let toastT;
function toast(msg, err) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "show" + (err ? " err" : "");
  clearTimeout(toastT);
  toastT = setTimeout(() => (t.className = ""), 3500);
}
const loading = (t = "Loading…") => h("p", { class: "muted" }, h("span", { class: "spin" }), t);
const badge = (s) => h("span", { class: `badge s-${s}` }, STATUS[s] || s);
const sev = (s) => h("span", { class: `sev-${s}` }, s);

function bar(value, na) {
  return h("div", { class: "bar" + (na ? " na" : ""), role: "img", "aria-label": na ? "not evaluated" : `${value}%` },
    h("i", { style: `width:${na ? 100 : Math.max(0, Math.min(100, value))}%` }));
}
function stat(label, n, cls) {
  return h("div", { class: "card stat" }, h("div", { class: "n " + (cls || "") }, n), h("div", { class: "l" }, label));
}
function empty(msg) { return h("div", { class: "empty" }, msg); }

/* ---------- shell ---------- */
function renderNav() {
  const nav = $("#nav");
  nav.replaceChildren(...VIEWS.map(([id, label]) =>
    h("button", { "aria-current": id === state.view ? "page" : null, onclick: () => go(id) }, label)));
}
async function go(view) {
  state.view = view;
  renderNav();
  closePanel();
  const main = $("#main");
  main.replaceChildren(loading());
  try {
    const node = await VIEW[view]();
    main.replaceChildren(node);
  } catch (e) {
    main.replaceChildren(h("div", { class: "card" }, h("h2", {}, "Something went wrong"), h("p", {}, e.message),
      h("button", { class: "btn", onclick: () => go(view) }, "Retry")));
  }
  document.body.classList.toggle("enterprise", state.mode === "enterprise");
}

/* ---------- document panel ---------- */
function closePanel() { const p = $("#panel"); p.hidden = true; p.replaceChildren(); }
async function openDoc(id) {
  const p = $("#panel");
  p.hidden = false;
  p.replaceChildren(loading());
  try {
    const d = await api("/api/documents/" + encodeURIComponent(id));
    p.replaceChildren(
      h("div", { class: "row" }, h("h2", {}, d.title), h("button", { class: "btn right", onclick: closePanel, "aria-label": "Close details" }, "Close")),
      h("p", {}, badge(d.status), " ", h("span", { class: "muted" }, `health ${d.health ?? "n/a"} · ${d.state}`)),
      h("p", { class: "small muted" }, `id ${d.id} · ${d.category} · modified ${d.last_modified} · owner ${d.owner || "—"} · dept ${d.department || "—"} · source HTTP ${d.source_status}`),
      h("h3", {}, "Issues"),
      d.issues.length ? d.issues.map((i) => h("div", { class: "card" }, sev(i.severity), " ", h("strong", {}, i.title),
        h("div", { class: "small muted" }, i.evidence), h("div", { class: "small" }, "→ " + i.recommendation))) : empty("No issues detected."),
      h("h3", {}, "Available remediation"),
      d.available_actions.length ? d.available_actions.map((a) => h("div", { class: "small" }, "• ", a.summary, a.executable ? "" : h("span", { class: "tag" }, "needs human"))) : h("p", { class: "muted small" }, "None."),
      d.available_actions.some((a) => a.executable) ? h("button", { class: "btn", onclick: () => go("resurrect") }, "Open Resurrection Engine") : null,
      h("h3", {}, "Chunks"),
      h("div", { class: "small" }, d.chunks.map((c) => h("div", {}, `${c.id} · ${c.chars} chars · `, c.embedded ? "embedded" : h("span", { class: "sev-high" }, "NO EMBEDDING")))),
      h("h3", {}, "Content (untrusted, shown as text)"),
      h("pre", {}, d.content || "(empty)"),
    );
    p.focus();
  } catch (e) { p.replaceChildren(h("p", {}, e.message), h("button", { class: "btn", onclick: closePanel }, "Close")); }
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closePanel(); });

/* ---------- tombstones ---------- */
function tomb(d, risen) {
  return h("button", { class: `tomb s-${d.status}` + (risen ? " risen" : ""), onclick: () => (d.is_chunk ? toast(d.title) : openDoc(d.id)),
    "aria-label": `${d.title}, ${STATUS[d.status] || d.status}, health ${d.health}` },
    h("span", { class: "t" }, d.title), h("span", { class: "h" }, d.state !== "active" ? d.state : `${d.health ?? "?"}`));
}

/* ---------- charts (SVG strings built from numbers only) ---------- */
function ring(score, bandLabel) {
  const c = 2 * Math.PI * 52, off = score == null ? c : c * (1 - score / 100);
  const col = score == null ? "#555" : score >= 90 ? "#34d399" : score >= 75 ? "#b57bff" : score >= 50 ? "#fbbf24" : "#fb4b6b";
  const w = h("div", { style: "text-align:center" });
  w.innerHTML = `<svg viewBox="0 0 120 120" width="170" height="170" role="img" aria-label="Health score ${score ?? "unavailable"}">
    <circle cx="60" cy="60" r="52" fill="none" stroke="#241a42" stroke-width="10"/>
    <circle cx="60" cy="60" r="52" fill="none" stroke="${col}" stroke-width="10" stroke-linecap="round"
      stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}" transform="rotate(-90 60 60)" style="transition:stroke-dashoffset .8s"/>
    <text x="60" y="62" text-anchor="middle" fill="#ece8f8" font-size="26" font-weight="700">${score ?? "—"}</text>
    <text x="60" y="80" text-anchor="middle" fill="${col}" font-size="11">${score == null ? "" : "/ 100"}</text></svg>`;
  w.append(h("div", { class: "badge", style: `color:${col}` }, bandLabel || "No data"));
  return w;
}
function trend(hist) {
  const pts = hist.filter((x) => x.score != null);
  if (pts.length < 2) return h("p", { class: "muted small" }, "Trend appears after two or more recorded points (baseline, evaluation, remediation).");
  const W = 320, H = 90, xs = (i) => 10 + (i * (W - 20)) / (pts.length - 1), ys = (v) => H - 10 - (v / 100) * (H - 20);
  const d = pts.map((p, i) => `${xs(i).toFixed(1)},${ys(p.score).toFixed(1)}`).join(" ");
  const w = h("div");
  w.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Health score trend"><polyline points="${d}" fill="none" stroke="#b57bff" stroke-width="2"/>
    ${pts.map((p, i) => `<circle cx="${xs(i).toFixed(1)}" cy="${ys(p.score).toFixed(1)}" r="3.5" fill="#34d399"/>`).join("")}</svg>`;
  w.append(h("div", { class: "small muted" }, pts.map((p) => `${p.label}: ${p.score}`).join("  →  ")));
  return w;
}

/* ---------- views ---------- */
const VIEW = {};

VIEW.overview = async () => {
  const d = await api("/api/dashboard");
  const s = d.score, t = d.totals, r = d.retrieval;
  return h("div", {},
    h("div", { class: "grid g2" },
      h("div", { class: "card" }, h("h2", {}, "Knowledge health"), h("div", { class: "row" }, ring(s.overall, s.band),
        h("div", {}, h("div", {}, h("strong", {}, `Coverage ${(s.coverage * 100).toFixed(0)}%`), " of weighted dimensions evaluated"),
          s.coverage < 1 ? h("p", { class: "small sev-medium" }, "Retrieval quality has not been evaluated yet; the score is partial (weights renormalised).") : null,
          s.evaluation_stale ? h("p", { class: "small sev-medium" }, "Knowledge changed since the last evaluation. Re-run it.") : null,
          h("p", { class: "small muted" }, s.disclaimer))),
        h("button", { class: "btn primary", onclick: () => go("resurrect") }, "Resurrect My Knowledge Base")),
      h("div", { class: "card" }, h("h2", {}, "Dimensions"), s.dimensions.map((x) =>
        h("div", { style: "margin-bottom:10px" }, h("div", { class: "row small" }, x.label,
          h("span", { class: "tag" }, `weight ${(x.weight * 100).toFixed(0)}%` + (x.available ? ` → ${(x.effective_weight * 100).toFixed(1)}%` : "")),
          h("span", { class: "right" }, x.available ? `${x.score}%` : "not evaluated")), bar(x.score, !x.available))),
        h("p", { class: "small muted" }, s.method))),
    h("div", { class: "grid g4" },
      stat("Documents", t.documents), stat("Alive", d.status_counts.alive, "s-alive"), stat("Ghosts", d.status_counts.ghost, "s-ghost"),
      stat("Zombies", d.status_counts.zombie, "s-zombie"), stat("Dead", t.dead, "s-dead"), stat("Cursed", d.status_counts.cursed, "s-cursed"),
      stat("Duplicate (redundant)", t.duplicates, "s-twins"), stat("Lost souls", d.status_counts.lost_soul + t.orphan_chunks, "s-lost_soul"),
      stat("Open critical/high", t.open_critical_issues, "sev-high"), stat("Potential contradictions", t.contradictions, "s-cursed"),
      stat("Archived", t.archived), stat("Quarantined", t.quarantined)),
    h("div", { class: "grid g2" },
      h("div", { class: "card" }, h("h2", {}, "Retrieval quality"), r ? h("table", {}, h("tbody", {},
        [["Recall@" + d.retrieval_k, r["recall@k"]], ["Precision@" + d.retrieval_k, r["precision@k"]], ["MRR", r.mrr], ["nDCG@" + d.retrieval_k, r["ndcg@k"]]]
          .map(([k, v]) => h("tr", {}, h("td", {}, k), h("td", { class: "num" }, fmt(v)))),
        h("tr", {}, h("td", {}, "Avg latency (ms)"), h("td", { class: "num" }, fmt(r.avg_latency_ms))))) : empty("Not evaluated yet. Run the benchmark in Retrieval Autopsy.")),
      h("div", { class: "card" }, h("h2", {}, "Health trend"), trend(d.history))));
};

VIEW.cemetery = async () => {
  const qs = new URLSearchParams();
  if (state.q) qs.set("q", state.q);
  if (state.status) qs.set("status", state.status);
  if (state.severity) qs.set("severity", state.severity);
  const d = await api("/api/documents?" + qs);
  const sel = (key, opts, label) => h("select", { "aria-label": label, onchange: (e) => { state[key] = e.target.value; go("cemetery"); } },
    h("option", { value: "" }, label), opts.map(([v, l]) => h("option", { value: v, selected: state[key] === v }, l)));
  return h("div", {},
    h("div", { class: "row card" },
      h("strong", {}, `${d.total} tombstones`),
      sel("status", Object.entries(STATUS), "All statuses"),
      sel("severity", ["critical", "high", "medium", "low"].map((x) => [x, x]), "Any severity"),
      h("button", { class: "btn", onclick: () => { state.q = state.status = state.severity = ""; $("#gsearch").value = ""; go("cemetery"); } }, "Clear filters"),
      h("div", { class: "right row" }, h("span", { class: "small muted" }, "View"),
        h("button", { class: "btn", "aria-pressed": state.mode === "cemetery", onclick: () => setMode("cemetery") }, "Cemetery"),
        h("button", { class: "btn", "aria-pressed": state.mode === "enterprise", onclick: () => setMode("enterprise") }, "Enterprise"))),
    d.documents.length ? h("div", { class: "yard" }, d.documents.map((x) => tomb(x, state.prev[x.id] && state.prev[x.id] !== x.status && x.status === "alive")))
      : empty("No documents match these filters."),
    h("p", { class: "small muted" }, "Legend: ", Object.entries(STATUS).map(([k, v]) => [badge(k), " "])));
};
function setMode(m) { state.mode = m; localStorage.setItem("mode", m); go("cemetery"); }

VIEW.ghost = async () => {
  const d = await api("/api/issues" + (state.severity ? "?severity=" + state.severity : ""));
  const fname = h("input", { placeholder: "filename.md", "aria-label": "Filename" });
  const body = h("textarea", { placeholder: "Paste document text (md, txt, html, json). Max 10 MB.", "aria-label": "Document content" });
  const owner = h("input", { placeholder: "owner (optional)", "aria-label": "Owner" });
  const dept = h("input", { placeholder: "department (optional)", "aria-label": "Department" });
  const upload = async () => {
    try {
      const r = await api("/api/documents/upload", { filename: fname.value, content: body.value, owner: owner.value, department: dept.value });
      toast(`Ingested '${r.id}' with ${r.chunks.length} chunk(s)`); go("ghost");
    } catch (e) { toast(e.message, true); }
  };
  return h("div", {},
    h("div", { class: "card" }, h("h2", {}, "Ingest a document"), h("div", { class: "grid" }, fname, body, h("div", { class: "row" }, owner, dept,
      h("button", { class: "btn", onclick: upload }, "Upload & scan"),
      h("button", { class: "btn", onclick: async () => { await api("/api/scans", {}); toast("Scan complete"); go("ghost"); } }, "Re-scan"))),
      h("p", { class: "small muted" }, "Allowed: .md .txt .html .json up to 10 MB. PDF, S3 and URL import are not in the prototype (URL import needs the SSRF guard in app/security.py, which is implemented and tested).")),
    h("div", { class: "card" }, h("h2", {}, `Issues (${d.issues.length})`),
      d.issues.length ? h("table", {}, h("thead", {}, h("tr", {}, ["Severity", "Category", "Document", "Evidence", "Recommendation"].map((x) => h("th", {}, x)))),
        h("tbody", {}, d.issues.map((i) => h("tr", {}, h("td", {}, sev(i.severity)), h("td", {}, i.category),
          h("td", {}, i.doc_id ? h("a", { href: "#", onclick: (e) => { e.preventDefault(); openDoc(i.doc_id); } }, i.doc_id) : "—"),
          h("td", { class: "small" }, i.evidence), h("td", { class: "small" }, i.recommendation))))) : empty("No issues. The graveyard is quiet.")));
};

VIEW.twins = async () => {
  const d = await api("/api/duplicates");
  const cmp = h("div", { class: "cmp" });
  const show = async (a, b) => {
    const [x, y] = await Promise.all([api("/api/documents/" + a), api("/api/documents/" + b)]);
    cmp.replaceChildren(...[x, y].map((z) => h("div", {}, h("strong", {}, z.id), h("div", { class: "small muted" }, `modified ${z.last_modified} · owner ${z.owner || "—"}`), h("pre", {}, z.content))));
  };
  return h("div", {},
    h("p", { class: "muted" }, `Exact: SHA-256 of normalised text. Semantic: TF-IDF cosine ≥ ${d.threshold} and identical numeric facts. ${d.note}`),
    d.clusters.length ? d.clusters.map((c) => h("div", { class: "card" },
      h("h2", {}, `${c.kind} cluster · ${c.members.length} documents`),
      c.members.map((m) => h("div", {}, h("a", { href: "#", onclick: (e) => { e.preventDefault(); openDoc(m); } }, m), m === c.canonical ? h("span", { class: "tag" }, "suggested canonical") : "")),
      h("table", {}, h("tbody", {}, c.pairs.map((p) => h("tr", {}, h("td", {}, p.a), h("td", {}, p.b), h("td", {}, p.kind), h("td", { class: "num" }, fmt(p.similarity)),
        h("td", {}, h("button", { class: "btn", onclick: () => show(p.a, p.b) }, "Compare")))))))) : empty("No duplicate clusters."),
    cmp);
};

VIEW.curse = async () => {
  const d = await api("/api/contradictions");
  return h("div", {}, h("p", { class: "muted" }, d.note),
    d.contradictions.length ? d.contradictions.map((c) => h("div", { class: "card" },
      h("div", { class: "row" }, h("span", { class: "badge s-cursed" }, c.label), h("span", { class: "tag" }, c.kind.replace("_", " ")), h("span", { class: "right" }, `confidence ${c.confidence}`)),
      h("div", { class: "cmp" },
        h("div", {}, h("a", { href: "#", onclick: (e) => { e.preventDefault(); openDoc(c.doc_a); } }, c.doc_a), h("div", { class: "small muted" }, c.modified_a), h("pre", {}, c.statement_a)),
        h("div", {}, h("a", { href: "#", onclick: (e) => { e.preventDefault(); openDoc(c.doc_b); } }, c.doc_b), h("div", { class: "small muted" }, c.modified_b), h("pre", {}, c.statement_b))),
      h("div", { class: "small" }, h("strong", {}, "Impact: "), c.impact), h("div", { class: "small" }, h("strong", {}, "Action: "), c.recommendation)))
      : empty("No potential contradictions among active documents."));
};

VIEW.autopsy = async () => {
  const out = h("div");
  const q = h("input", { placeholder: "Ask a question…", "aria-label": "Question", style: "flex:1;min-width:240px" });
  const search = async () => {
    try {
      out.replaceChildren(loading("Searching…"));
      const r = await api("/api/retrieval/search", { query: q.value, top_k: 8 });
      out.replaceChildren(h("p", { class: "small muted" }, `Latency ${r.latency_ms} ms · ${r.answer_note}`),
        r.results.map((x) => h("div", { class: "card" }, h("div", { class: "row" }, h("strong", {}, `#${x.rank}`),
          x.source_exists ? h("a", { href: "#", onclick: (e) => { e.preventDefault(); openDoc(x.doc_id); } }, x.doc_title) : h("span", { class: "badge s-lost_soul" }, `orphan of ${x.doc_id}`),
          h("span", { class: "right small" }, `score ${x.score}`)), bar(Math.min(100, x.score * 100)), h("pre", {}, x.text))));
    } catch (e) { out.replaceChildren(empty(e.message)); }
  };
  const bench = async () => {
    out.replaceChildren(loading("Running benchmark…"));
    const ev = await api("/api/evaluation/run", {});
    out.replaceChildren(h("div", { class: "grid g4" }, Object.entries(ev.metrics).map(([k, v]) =>
      h("div", { class: "card stat" }, h("div", { class: "n" }, fmt(v)), h("div", { class: "l" }, k), h("div", { class: "small muted" }, ev.metric_types[k])))),
      h("p", { class: "small muted" }, `${ev.questions} questions, K=${ev.k}. Context relevance and groundedness need an LLM judge and are not computed.`),
      h("table", {}, h("thead", {}, h("tr", {}, ["Question", "Expected", "Retrieved (top K)", "RR"].map((x) => h("th", {}, x)))),
        h("tbody", {}, ev.per_question.map((p) => h("tr", {}, h("td", {}, p.question), h("td", { class: "small" }, p.relevant.join(", ")),
          h("td", { class: "small" }, p.retrieved.map((r) => h("span", { class: p.relevant.includes(r) ? "up" : "muted" }, r + " "))), h("td", { class: "num" }, fmt(p.rr, 2)))))));
  };
  q.addEventListener("keydown", (e) => { if (e.key === "Enter") search(); });
  return h("div", {}, h("div", { class: "row card" }, q, h("button", { class: "btn", onclick: search }, "Search"), h("button", { class: "btn go", onclick: () => bench().catch((e) => toast(e.message, true)) }, "Run benchmark")), out);
};

VIEW.index = async () => {
  const d = await api("/api/index/health");
  const row = (l, v, cls) => stat(l, v, cls);
  return h("div", {}, h("div", { class: "grid g4" }, row("Chunks", d.total_chunks), row("Missing embeddings", d.missing_embeddings.length, "sev-high"),
    row("Orphan chunks", d.orphan_chunks.length, "s-lost_soul"), row("Deleted sources", d.deleted_source_docs.length), row("Duplicate vectors", d.duplicate_vectors.length, "s-twins"),
    row("Size outliers", d.size_outliers.length), row("Integrity", d.integrity_score == null ? "n/a" : d.integrity_score + "%", "s-alive")),
    h("div", { class: "card" }, h("h2", {}, "Chunk length"), h("p", {}, `min ${d.chunk_length.min} · mean ${d.chunk_length.mean} · max ${d.chunk_length.max} characters`)),
    h("div", { class: "card" }, h("h2", {}, "Missing embeddings"), d.missing_embeddings.length ? d.missing_embeddings.map((c) => h("div", { class: "small" }, c)) : empty("None.")),
    h("div", { class: "card" }, h("h2", {}, "Orphaned chunks"), d.orphan_chunks.length ? d.orphan_chunks.map((o) => h("div", {}, h("strong", { class: "small" }, `${o.chunk_id} → missing '${o.missing_doc_id}'`), h("pre", {}, o.text))) : empty("None.")),
    h("div", { class: "card" }, h("h2", {}, "Duplicate vectors"), d.duplicate_vectors.length ? d.duplicate_vectors.map((g) => h("div", { class: "small" }, g.join(" = "))) : empty("None.")));
};

/* Resurrection Engine: baseline -> plan -> preview -> approve -> measured before/after */
VIEW.resurrect = async () => {
  const root = h("div");
  const stage = h("div");
  root.append(h("div", { class: "card" }, h("h2", {}, "Resurrection Engine"),
    h("p", { class: "muted" }, "Loads the synthetic knowledge base with seeded problems, measures a baseline benchmark, proposes local fixes, and re-measures only after you approve. Nothing external is ever modified."),
    h("button", { class: "btn primary", id: "runDemo", onclick: runDemo }, "Resurrect My Knowledge Base")), stage);

  let baseline, plan, beforeDocs;
  async function runDemo() {
    $("#runDemo").disabled = true;
    stage.replaceChildren(loading("Seeding, scanning and running the baseline benchmark…"));
    try {
      const r = await api("/api/demo/run", {});
      baseline = r.baseline; plan = r.plan;
      beforeDocs = (await api("/api/documents")).documents;
      state.prev = Object.fromEntries(beforeDocs.map((x) => [x.id, x.status]));
      renderPlan();
    } catch (e) { stage.replaceChildren(empty(e.message)); }
    $("#runDemo").disabled = false;
  }
  const checks = {};
  function renderPlan() {
    const exec = plan.filter((p) => p.executable), manual = plan.filter((p) => !p.executable);
    const out = h("div");
    exec.forEach((p) => (checks[p.id] = h("input", { type: "checkbox", checked: true, id: "c-" + p.id, "aria-label": p.summary })));
    stage.replaceChildren(
      h("div", { class: "card" }, h("h2", {}, "1 · Baseline (measured)"), snapTable(baseline), h("div", { class: "yard" }, beforeDocs.map((x) => tomb(x)))),
      h("div", { class: "card" }, h("h2", {}, "2 · Proposed local fixes"), h("p", { class: "small muted" }, "Uncheck anything you do not approve. Destructive items only archive or quarantine inside the local store."),
        exec.map((p) => h("label", { class: "row small", for: "c-" + p.id }, checks[p.id], h("span", {}, p.summary), p.destructive ? h("span", { class: "tag" }, "archives locally") : null)),
        h("h3", { style: "margin-top:14px" }, "Needs a human (will not be executed)"),
        manual.length ? manual.map((p) => h("div", { class: "small muted" }, "• " + p.summary)) : h("p", { class: "small muted" }, "None."),
        h("div", { class: "row", style: "margin-top:12px" },
          h("button", { class: "btn", onclick: preview }, "Preview (dry run)"),
          h("button", { class: "btn go", onclick: execute }, "Approve & execute"))),
      out);
    stage._out = out;
  }
  const selected = () => Object.entries(checks).filter(([, c]) => c.checked).map(([id]) => id);
  async function preview() {
    try {
      const r = await api("/api/remediation/preview", { items: selected() });
      stage._out.replaceChildren(h("div", { class: "card" }, h("h2", {}, "Dry run"), h("p", { class: "small muted" }, r.note),
        r.items.map((i) => h("div", { class: "small" }, `${i.action} → ${i.target}`))));
    } catch (e) { toast(e.message, true); }
  }
  async function execute() {
    const ids = selected();
    if (!ids.length) return toast("Select at least one item", true);
    if (!confirm(`Apply ${ids.length} local change(s)? External sources are never modified.`)) return;
    stage._out.replaceChildren(loading("Executing, re-scanning and re-running the same benchmark…"));
    try {
      const r = await api("/api/remediation/execute", { items: ids, approved: true });
      const after = (await api("/api/documents")).documents;
      const grid = h("div", { class: "yard" }, beforeDocs.map((x) => tomb(x)));
      stage._out.replaceChildren(
        h("div", { class: "card" }, h("h2", {}, "3 · Before vs after (same benchmark, measured)"), compare(r.before, r.after, r.deltas), h("h3", {}, "Tombstones"), grid),
        h("div", { class: "card" }, h("h2", {}, "Applied changes"), r.executed.map((c) => h("div", { class: "small" }, c.result)),
          h("h3", {}, "Still needs a human"), r.still_needs_human.length ? r.still_needs_human.map((p) => h("div", { class: "small muted" }, "• " + p.summary)) : h("p", { class: "small muted" }, "Nothing."),
          h("p", { class: "small muted" }, "Audit events recorded in the Flight Recorder.")));
      // animate: swap classes after paint so CSS transitions + 'risen' animation play
      const prevStatus = state.prev;
      setTimeout(() => grid.replaceChildren(...after.map((x) => tomb(x, prevStatus[x.id] && prevStatus[x.id] !== "alive" && x.status === "alive"))), 500);
      state.prev = Object.fromEntries(after.map((x) => [x.id, x.status]));
      toast("Resurrection complete. Results are from real re-evaluation.");
    } catch (e) { stage._out.replaceChildren(empty(e.message)); toast(e.message, true); }
  }
  return root;
};

function snapTable(s) {
  const m = s.metrics;
  return h("table", {}, h("tbody", {},
    h("tr", {}, h("td", {}, "Health score"), h("td", { class: "num" }, `${s.score} (${s.band}) · coverage ${(s.coverage * 100).toFixed(0)}%`)),
    m ? [["Recall@K", m["recall@k"]], ["Precision@K", m["precision@k"]], ["MRR", m.mrr], ["nDCG@K", m["ndcg@k"]]].map(([k, v]) => h("tr", {}, h("td", {}, k), h("td", { class: "num" }, fmt(v)))) : null,
    h("tr", {}, h("td", {}, "Issues / critical+high"), h("td", { class: "num" }, `${s.issues} / ${s.critical_or_high}`)),
    h("tr", {}, h("td", {}, "Potential contradictions"), h("td", { class: "num" }, s.contradictions)),
    h("tr", {}, h("td", {}, "Missing embeddings / orphan chunks"), h("td", { class: "num" }, `${s.missing_embeddings} / ${s.orphan_chunks}`))));
}
function compare(b, a, dl) {
  const rows = [["Health score", b.score, a.score, dl.score, 1]];
  [["Recall@K", "recall@k"], ["Precision@K", "precision@k"], ["MRR", "mrr"], ["nDCG@K", "ndcg@k"]].forEach(([l, k]) => rows.push([l, b.metrics[k], a.metrics[k], dl[k], 3]));
  [["Issues", "issues"], ["Critical+high issues", "critical_or_high"], ["Potential contradictions", "contradictions"], ["Missing embeddings", "missing_embeddings"], ["Orphan chunks", "orphan_chunks"]]
    .forEach(([l, k]) => rows.push([l, b[k], a[k], a[k] - b[k], 0, true]));
  return h("table", {}, h("thead", {}, h("tr", {}, ["Metric", "Before", "After", "Change"].map((x, i) => h("th", { class: i ? "num" : "" }, x)))),
    h("tbody", {}, rows.map(([l, x, y, d, dp, lowerBetter]) => {
      const good = d == null || d === 0 ? "" : (lowerBetter ? d < 0 : d > 0) ? "up" : "down";
      return h("tr", {}, h("td", {}, l), h("td", { class: "num" }, fmt(x, dp)), h("td", { class: "num" }, fmt(y, dp)),
        h("td", { class: "num " + good }, d == null ? "n/a" : (d > 0 ? "+" : "") + fmt(d, dp)));
    })));
}

VIEW.recorder = async () => {
  const [ev, dash] = await Promise.all([api("/api/audit/events"), api("/api/dashboard")]);
  return h("div", {}, h("div", { class: "card" }, h("h2", {}, "Health score history"), trend(dash.history)),
    h("div", { class: "card" }, h("h2", {}, `Audit trail (${ev.events.length})`),
      ev.events.length ? h("div", { class: "tl" }, ev.events.map((e) => h("div", {}, h("strong", {}, e.type), h("span", { class: "tag" }, e.ts),
        h("div", { class: "small muted" }, JSON.stringify(e.payload))))) : empty("No events yet.")));
};

VIEW.settings = async () => {
  const d = await api("/api/settings");
  const f = {};
  const field = (k, label) => (f[k] = h("input", { type: "number", step: "any", value: d.settings[k], "aria-label": label }));
  return h("div", {}, h("div", { class: "card" }, h("h2", {}, "Thresholds"),
    h("div", { class: "row" }, "Stale after (days)", field("stale_days", "Stale days"), "Duplicate cosine threshold", field("dup_threshold", "Duplicate threshold"), "K", field("k", "K")),
    h("p", { class: "row" }, h("button", { class: "btn", onclick: async () => {
      try { await api("/api/settings", Object.fromEntries(Object.entries(f).map(([k, i]) => [k, Number(i.value)]))); toast("Saved. Re-run the benchmark to refresh retrieval metrics."); } catch (e) { toast(e.message, true); }
    } }, "Save"))),
    h("div", { class: "card" }, h("h2", {}, "Score weights"), h("table", {}, h("tbody", {}, Object.entries(d.weights).map(([k, v]) => h("tr", {}, h("td", {}, k), h("td", { class: "num" }, (v * 100).toFixed(0) + "%"))))),
      h("p", { class: "small muted" }, "Weights are fixed in the prototype (scoring.py). The score is an application-defined diagnostic indicator.")),
    h("div", { class: "card" }, h("h2", {}, "Demo data"), h("button", { class: "btn", onclick: async () => { await api("/api/demo/reset", {}); state.prev = {}; toast("Synthetic knowledge base reset"); go("settings"); } }, "Reset demo dataset")));
};

/* ---------- boot ---------- */
let st;
$("#gsearch").addEventListener("input", (e) => {
  clearTimeout(st);
  st = setTimeout(() => { state.q = e.target.value.trim(); go("cemetery"); }, 250);
});
document.body.classList.toggle("enterprise", state.mode === "enterprise");
go("overview");
