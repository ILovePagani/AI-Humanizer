/* BYOK frontend. Text and key stay in the browser except for the direct
   call to the provider the visitor chose. At most 2 calls per text:
   one rewrite, plus one repair if measure/audit/faithfulness fail.
   Prompt mirrors skills/humanizer/prompts/rewrite-v1.md (locked rules). */
"use strict";
const $ = id => document.getElementById(id);
const els = {
  input: $("input"), output: $("output"), genre: $("genre"), provider: $("provider"),
  model: $("model"), apikey: $("apikey"), run: $("run"), forget: $("forget"),
  status: $("status"), error: $("form-error"), wordcount: $("wordcount"),
  results: $("results"), warnings: $("warnings"), scores: $("scores"),
  copy: $("copy"), download: $("download"),
};
const LS_KEY = "humanizer.apiKey", LS_PROVIDER = "humanizer.provider", LS_MODEL = "humanizer.model";
const MAX_WORDS = 3000;
const DEFAULTS = {
  openrouter: "openai/gpt-4o-mini",
  openai: "gpt-4o-mini",
  anthropic: "claude-3-5-haiku-latest",
};
const SYSTEM = `You rewrite text so it reads like a person wrote it. Output only the rewritten text. No intro, no explanation, no list of changes.
Hard rules: Never invent facts, anecdotes, quotes, statistics, names, or sources. Preserve every number, name, date, and quoted span exactly. Keep meaning, thesis, and uncertainty. No typos.
How: Under 150 words or already human sounding means light edit only. Otherwise rebuild around concrete facts, cut announcement and summary sentences, vary lengths because content earns it, keep normal word order. Plain short words. No "not only X but Y", no connector openers (Additionally, Moreover, Furthermore), no importance words standing in for facts, no trailing -ing commentary, no chatbot leftovers, no em dashes, no bold in paragraphs, straight quotes. Academic mode: keep legitimate connectors, key terms, quotes and citations, and may close with a short specific recap.`;

function wordCount(t) { return (t.match(/[A-Za-z0-9][A-Za-z0-9'\u2019-]*/g) || []).length; }

let configReady = false;
let configPromise = null;
function refresh() {
  const n = wordCount(els.input.value);
  els.wordcount.textContent = n + " words" + (n > MAX_WORDS ? " (over the 3,000 word limit: split by section)" : "");
  els.run.disabled = !(configReady && els.apikey.value.trim() && els.model.value.trim() && els.input.value.trim() && n > 0 && n <= MAX_WORDS);
}
function persist() {
  localStorage.setItem(LS_KEY, els.apikey.value);
  localStorage.setItem(LS_PROVIDER, els.provider.value);
  localStorage.setItem(LS_MODEL, els.model.value);
}

async function callProvider(system, user, maxTokens) {
  const provider = els.provider.value, model = els.model.value.trim(), key = els.apikey.value.trim();
  let url, headers = { "Content-Type": "application/json" }, payload;
  if (provider === "anthropic") {
    url = "https://api.anthropic.com/v1/messages";
    headers["x-api-key"] = key;
    headers["anthropic-version"] = "2023-06-01";
    headers["anthropic-dangerous-direct-browser-access"] = "true";
    payload = { model, max_tokens: maxTokens, temperature: 0.5, system, messages: [{ role: "user", content: user }] };
  } else {
    url = provider === "openrouter" ? "https://openrouter.ai/api/v1/chat/completions" : "https://api.openai.com/v1/chat/completions";
    headers["Authorization"] = "Bearer " + key;
    payload = { model, max_tokens: maxTokens, temperature: 0.5, messages: [{ role: "system", content: system }, { role: "user", content: user }] };
  }
  let resp;
  try { resp = await fetch(url, { method: "POST", headers, body: JSON.stringify(payload) }); }
  catch (e) { throw new Error("network error reaching " + provider + " (is the key valid and are you online?)"); }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const msg = (data.error && data.error.message) || ("HTTP " + resp.status);
    throw new Error(provider + " error: " + String(msg).slice(0, 300));
  }
  let text = "";
  if (provider === "anthropic") {
    text = (data.content || []).filter(b => b.type === "text").map(b => b.text).join("").trim();
    if (!text) throw new Error(provider + " returned empty text. Try another model.");
  } else {
    const choice = (data.choices || [])[0] || {};
    const msg = choice.message || {};
    let content = msg.content;
    if (Array.isArray(content)) content = content.map(p => (p && typeof p === "object") ? (p.text || "") : String(p)).join("");
    text = String(content || "").trim();
    if (!text) {
      const bits = [];
      if (choice.finish_reason) bits.push("finish_reason=" + choice.finish_reason);
      if (msg.reasoning) bits.push("model returned reasoning but no final text (reasoning model spent the token budget)");
      if (msg.refusal) bits.push("refusal: " + msg.refusal);
      throw new Error(provider + " returned empty text" + (bits.length ? " (" + bits.join("; ") + ")" : "") + ". Try another model, ideally a non-reasoning chat model.");
    }
  }
  return text;
}

function scoreCandidate(source, candidate, genre) {
  const ev = HumanizerScoring.evaluate(candidate, genre);
  const hits = HumanizerScoring.audit(candidate, genre);
  const faith = HumanizerScoring.checkFaithfulness(source, candidate);
  const rate = ev.of ? ev.passed / ev.of : 0;
  return { tuple: [faith.ok ? 1 : 0, rate, -hits.length], ev, hits, faith };
}

function renderScores(scored, calls) {
  const rows = scored.ev.rows.map(r =>
    `<tr><td>${r.pass ? '<span class="pass">ok</span>' : '<span class="fail">FIX</span>'}</td><td>${escapeHtml(r.check)}</td><td>${typeof r.value === "number" ? r.value.toFixed(2) : r.value}</td><td>${escapeHtml(r.target)}</td></tr>`
  ).join("");
  const flags = scored.hits.length
    ? "<p>" + scored.hits.map(h => `line ${h[0]}: [${escapeHtml(h[1])}] ${escapeHtml(h[2])}`).join("<br>") + "</p>"
    : "<p>No audit flags.</p>";
  els.scores.innerHTML =
    `<p>Measure: ${scored.ev.passed} of ${scored.ev.of} checks passed` +
    (scored.ev.verdict === null ? " (too short to judge)" : scored.ev.verdict ? " PASS" : " FAIL") +
    ` · API calls used: ${calls} · Audit flags: ${scored.hits.length}</p>` +
    `<table><thead><tr><th></th><th>Check</th><th>Value</th><th>Target</th></tr></thead><tbody>${rows}</tbody></table>` + flags;
}
function escapeHtml(s) { return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

async function run() {
  els.error.textContent = "";
  if (!configReady) {
    try { await configPromise; } catch (e) { /* handled below */ }
  }
  if (!configReady) {
    els.error.textContent = "Scoring config is missing (config-data.js failed to load). Serve the page from the web folder, then hard-refresh (Ctrl+F5). No API call was made.";
    refresh();
    return;
  }
  els.status.textContent = "Rewriting with " + els.provider.value + " (" + els.model.value.trim() + ")...";
  els.run.disabled = true;
  const source = els.input.value, genre = els.genre.value;
  const n = wordCount(source);
  const maxTokens = Math.min(8192, Math.max(1024, n * 3));
  const focus = genre === "academic" ? "academic" : "general";
  let calls = 0;
  try {
    let candidate = await callProvider(SYSTEM, `Rewrite the following ${focus} text. Output only the rewritten text.\n\n---\n${source}\n---`, maxTokens);
    calls++;
    let scored = scoreCandidate(source, candidate, genre);
    if (scored.ev.verdict !== true || scored.hits.length || !scored.faith.ok) {
      const failures = [];
      if (scored.ev.verdict === false) failures.push("human-profile measure checks failing");
      if (scored.hits.length) failures.push("audit flags: " + [...new Set(scored.hits.map(h => h[1]))].join(", "));
      if (!scored.faith.ok) failures.push("faithfulness broken: " + scored.faith.warnings.join("; "));
      els.status.textContent = "Checks failed (" + failures.join("; ") + "). One repair call...";
      try {
        const repaired = await callProvider(SYSTEM,
          "Your rewrite failed these checks: " + failures.join("; ") + "\n\nRewrite again from the ORIGINAL text below, fixing the listed checks while preserving every number, name, and quoted span. Output only the rewritten text.\n\n---\n" + source + "\n---",
          maxTokens);
        calls++;
        const r = scoreCandidate(source, repaired, genre);
        const better = r.tuple[0] !== scored.tuple[0] ? r.tuple[0] > scored.tuple[0]
          : r.tuple[1] !== scored.tuple[1] ? r.tuple[1] > scored.tuple[1] : r.tuple[2] > scored.tuple[2];
        if (better) { candidate = repaired; scored = r; }
      } catch (e) { /* keep first candidate within the 2-call cap */ }
    }
    els.output.value = candidate;
    els.warnings.innerHTML = scored.faith.ok ? "" :
      "<p>Faithfulness warning: " + escapeHtml(scored.faith.warnings.join("; ")) + ". Check numbers, names, and quotes before using this.</p>";
    renderScores(scored, calls);
    els.results.hidden = false;
    els.status.textContent = "Done. " + calls + " API call" + (calls === 1 ? "" : "s") + " charged to your key.";
  } catch (e) {
    els.error.textContent = e.message || String(e);
    els.status.textContent = "";
  } finally { refresh(); }
}

function init() {
  // Config is embedded by scripts/build_web_config.py (web/js/config-data.js),
  // loaded as a classic script before this one. No fetch: works from http and file pages.
  if (window.HUMANIZER_CONFIG && window.HumanizerScoring) {
    HumanizerScoring.setConfig(window.HUMANIZER_CONFIG.thresholds, window.HUMANIZER_CONFIG.vocab);
    configReady = true;
    configPromise = Promise.resolve();
  } else {
    configPromise = Promise.reject(new Error("embedded config missing"));
    els.error.textContent = "Could not load scoring config (config-data.js missing). Check that the page is served from the web folder, then hard-refresh (Ctrl+F5).";
  }
  els.provider.value = localStorage.getItem(LS_PROVIDER) || "openrouter";
  els.model.value = localStorage.getItem(LS_MODEL) || DEFAULTS[els.provider.value];
  els.apikey.value = localStorage.getItem(LS_KEY) || "";
  els.provider.addEventListener("change", () => { els.model.value = DEFAULTS[els.provider.value]; persist(); refresh(); });
  els.model.addEventListener("input", () => { persist(); refresh(); });
  els.apikey.addEventListener("input", () => { persist(); refresh(); });
  els.input.addEventListener("input", refresh);
  els.forget.addEventListener("click", () => {
    localStorage.removeItem(LS_KEY); els.apikey.value = ""; refresh();
    els.status.textContent = "Key forgotten in this browser.";
  });
  els.run.addEventListener("click", run);
  els.copy.addEventListener("click", async () => { await navigator.clipboard.writeText(els.output.value); els.status.textContent = "Copied."; });
  els.download.addEventListener("click", () => {
    const blob = new Blob([els.output.value], { type: "text/plain;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = "humanized.txt"; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  refresh();
}
init();
