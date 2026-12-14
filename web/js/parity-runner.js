/* Node-only parity harness: node web/js/parity-runner.js <genre> <file...>
   Emits JSON [{file, words, passed, of, verdict, audit_count, audit_categories}] */
"use strict";
const fs = require("fs");
const path = require("path");
const scoring = require("./scoring.js");
const root = path.join(__dirname, "..", "..");
const cfg = JSON.parse(fs.readFileSync(path.join(root, "web", "config", "thresholds.json"), "utf8"));
const vocab = JSON.parse(fs.readFileSync(path.join(root, "web", "config", "vocab.json"), "utf8"));
scoring.setConfig(cfg, vocab);
const genre = process.argv[2] || "essay";
const out = [];
for (const f of process.argv.slice(3)) {
  const text = fs.readFileSync(f, "utf8");
  const ev = scoring.evaluate(text, genre);
  const hits = scoring.audit(text, genre);
  const cats = {};
  for (const h of hits) cats[h[1]] = (cats[h[1]] || 0) + 1;
  out.push({ file: path.basename(f), words: ev.metrics.words, passed: ev.passed, of: ev.of, verdict: ev.verdict, audit_count: hits.length, audit_categories: cats });
}
console.log(JSON.stringify(out));
