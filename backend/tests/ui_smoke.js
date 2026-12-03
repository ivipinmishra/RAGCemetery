// UI smoke test: runs frontend/app.js in Node against a live server using a tiny DOM stub.
// Catches runtime errors in every view and exercises the full resurrection flow.
// Usage: BASE=http://127.0.0.1:8000 node tests/ui_smoke.js   (server must be running)
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const BASE = process.env.BASE || "http://127.0.0.1:8000";
class Node_ {}
class Txt extends Node_ { constructor(t) { super(); this.text = String(t); } }
class El extends Node_ {
  constructor(tag) { super(); this.tag = tag; this.children = []; this.attrs = {}; this.listeners = {}; this.className = ""; this.style = {}; this.hidden = false; this.value = ""; this.html = ""; this.disabled = false; }
  append(...k) { for (const c of k) this.children.push(typeof c === "string" ? new Txt(c) : c); }
  replaceChildren(...k) { this.children = []; this.append(...k); }
  setAttribute(k, v) { this.attrs[k] = v; if (k === "checked") this.checked = true; }
  addEventListener(e, f) { (this.listeners[e] ||= []).push(f); }
  set textContent(v) { this.children = [new Txt(v)]; }
  focus() {}
  get classList() { return { toggle() {} }; }
}
global.Node = Node_;
const reg = {};
global.document = {
  createElement: (t) => new El(t), createTextNode: (t) => new Txt(t),
  querySelector: (s) => (reg[s] ||= new El("reg" + s)), addEventListener() {},
  body: { classList: { toggle() {} } },
};
global.localStorage = { getItem: () => null, setItem() {} };
global.confirm = () => true;
const realFetch = fetch;
global.fetch = (u, o) => realFetch(u.startsWith("/") ? BASE + u : u, o);

const walk = (n, f) => { f(n); (n.children || []).forEach((c) => walk(c, f)); };
const text = (n) => { let s = ""; walk(n, (x) => { if (x instanceof Txt) s += x.text + " "; if (x.html) s += x.html.replace(/<[^>]+>/g, " ") + " "; }); return s; };
const findBtn = (n, label) => { let r; walk(n, (x) => { if (x.tag === "button" && !r && text(x).includes(label)) r = x; }); return r; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
const check = (ok, msg) => { console.log((ok ? "PASS " : "FAIL ") + msg); if (!ok) failed++; };

(async () => {
  const src = fs.readFileSync(path.join(__dirname, "../../frontend/app.js"), "utf8")
    .replace(/\ngo\("overview"\);\s*$/, "\n") + "\n;globalThis.__app={VIEW,state};";
  vm.runInThisContext(src);
  const { VIEW } = globalThis.__app;
  await fetch("/api/demo/reset", { method: "POST", body: "{}" });

  for (const v of Object.keys(VIEW)) {
    try {
      const n = await VIEW[v]();
      check(n instanceof Node_ && text(n).length > 20, `view '${v}' renders (${text(n).length} chars)`);
    } catch (e) { check(false, `view '${v}' threw: ${e.stack}`); }
  }

  // Resurrection flow
  const root = await VIEW.resurrect();
  const run = findBtn(root, "Resurrect My Knowledge Base");
  await run.listeners.click[0]();
  const stage = root.children[1];
  check(text(stage).includes("Baseline") && text(stage).includes("Proposed local fixes"), "baseline + plan shown after demo run");
  const prev = findBtn(stage, "Preview");
  await prev.listeners.click[0]();
  check(text(stage).includes("Dry run"), "dry-run preview shown");
  const exec = findBtn(stage, "Approve & execute");
  await exec.listeners.click[0]();
  await sleep(700);
  const t = text(stage);
  check(t.includes("Before vs after"), "before/after comparison shown");
  check(/Recall@K\s+[\d.]+\s+[\d.]+\s+\+[\d.]+/.test(t), "Recall@K shows measured positive delta");
  console.log(t.match(/Health score[^A-Z]*/)?.[0]);

  const ev = await (await fetch("/api/audit/events")).json();
  check(ev.events.some((e) => e.type === "remediation.completed"), "audit trail recorded remediation");
  await fetch("/api/demo/reset", { method: "POST", body: "{}" });
  console.log(failed ? `\n${failed} FAILED` : "\nUI smoke test passed");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
