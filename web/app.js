/* BYOK frontend. Text and key stay in the browser except for the direct
   call to the provider the visitor chose. Hard cap of 5 provider calls
   per text including retries and repairs; the UI shows the expected count
   before running and the exact count used afterwards.
   Prompt mirrors skills/humanizer/prompts/rewrite-v2.md (locked rules). */
"use strict";
const $ = id => document.getElementById(id);
const els = {
  input: $("input"), output: $("output"), genre: $("genre"), provider: $("provider"),
  model: $("model"), apikey: $("apikey"), run: $("run"), forget: $("forget"),
  status: $("status"), error: $("form-error"), wordcount: $("wordcount"),
  results: $("results"), warnings: $("warnings"), scores: $("scores"),
  copy: $("copy"), download: $("download"),
  strength: $("strength"), modeselect: $("modeselect"), flagged: $("flagged"),
  flaggedWrap: $("flaggedWrap"), expectedcalls: $("expectedcalls"), alternates: $("alternates"),
};
const LS_KEY = "humanizer.apiKey", LS_PROVIDER = "humanizer.provider", LS_MODEL = "humanizer.model";
const MAX_WORDS = 3000;
const DEFAULTS = {
  openrouter: "openrouter/free",
  openai: "gpt-4o-mini",
  anthropic: "claude-3-5-haiku-latest",
  google: "gemini-2.5-flash",
  groq: "llama-3.3-70b-versatile",
};
const SYSTEM = `You rewrite text so it reads like a person wrote it. Output only the rewritten text. No intro, no explanation, no list of changes.
Hard rules: Never invent facts, anecdotes, quotes, statistics, names, or sources. Preserve every number, name, date, and quoted span exactly. Keep the output close to the input length (roughly 85 to 115 percent of the input word count); cut only pure filler, announcements, and restatements, never substantive sentences or evidence. Keep meaning, thesis, and uncertainty. No typos.
How: Under 150 words or already human sounding means light edit only. Otherwise rebuild around concrete facts, cut announcement and summary sentences, vary lengths because content earns it, keep normal word order. Plain short words. No "not only X but Y", no connector openers (Additionally, Moreover, Furthermore), no importance words standing in for facts, no trailing -ing commentary, no chatbot leftovers, no em dashes, no bold in paragraphs, straight quotes. Academic mode: keep legitimate connectors, key terms, quotes and citations, and may close with a short specific recap.`;

function wordCount(t) { return (t.match(/[A-Za-z0-9][A-Za-z0-9'\u2019-]*/g) || []).length; }

const MAX_CALLS = 5;
const CHUNK_WORDS = 1000;
const STRUCTURE_SUFFIX = "\n\nExtra emphasis for this attempt: restructure sentence and paragraph patterns more freely (merge, split, and reorder clauses) while every fact, number, name, and quote survives.";
const RHYTHM_SUFFIX = "\n\nExtra emphasis for this attempt: vary sentence lengths widely and choose specific, less predictable natural wording throughout. Still natural, still faithful.";
const STRENGTH_SUFFIX = {
  light: "\n\nStrength Light: light edits only. Plain words, cut filler and stock transitions, keep the original structure, order, and most sentences. Do not restructure paragraphs.",
  standard: "\n\nStrength Standard: apply the full rewrite rules above. Rebuild around concrete facts, vary lengths, plain words, no formula elements.",
  deep: "\n\nStrength Deep: apply the full rewrite rules most aggressively. Restructure sentence order within paragraphs, rebuild clause patterns from scratch, and choose specific less predictable wording throughout, while every fact, number, name, quote, and claim stays identical.",
};
const CHUNK_SUFFIX = "\n\nChunk rules: rewrite only the chunk in front of you. Never refer to other chunks, never add transitions into or out of the chunk, and never open with Continuing.";
function systemFor(strength, chunked) {
  return SYSTEM + (STRENGTH_SUFFIX[strength] || "") + (chunked ? CHUNK_SUFFIX : "");
}
function splitChunks(text, maxWords) {
  maxWords = maxWords || CHUNK_WORDS;
  const paras = text.split(/\n\s*\n/).map(p => p.trim()).filter(p => p.length);
  if (!paras.length) return [text];
  const chunks = []; let cur = [], curWords = 0;
  for (const p of paras) {
    const w = wordCount(p);
    if (cur.length && curWords + w > maxWords) { chunks.push(cur.join("\n\n")); cur = [p]; curWords = w; }
    else { cur.push(p); curWords += w; }
  }
  if (cur.length) chunks.push(cur.join("\n\n"));
  return chunks;
}
function expectedCallText() {
  const n = wordCount(els.input.value);
  if (!n) return "";
  if (els.modeselect.value === "flagged") return "Expected calls: 1 (flagged sentences only). Hard cap: " + MAX_CALLS + ".";
  if (n > CHUNK_WORDS) return "Expected calls: " + splitChunks(els.input.value).length + " (one per section, sections are capped at " + CHUNK_WORDS + " words). Hard cap: " + MAX_CALLS + ".";
  if (n < 150 || els.strength.value === "light") return "Expected calls: 1 (light edit). Hard cap: " + MAX_CALLS + ".";
  if (els.strength.value === "deep") return "Expected calls: up to 4 (best of 3, plus one repair). Hard cap: " + MAX_CALLS + ".";
  return "Expected calls: 3 (best of 3 rewrites). Hard cap: " + MAX_CALLS + ".";
}

let configReady = false;
let configPromise = null;
function refresh() {
  const n = wordCount(els.input.value);
  els.wordcount.textContent = n + " words" + (n > MAX_WORDS ? " (over the 3,000 word limit: split by section)" : "");
  els.expectedcalls.textContent = expectedCallText();
  const flaggedOk = els.modeselect.value !== "flagged" || els.flagged.value.trim().length > 0;
  els.run.disabled = !(configReady && flaggedOk && els.apikey.value.trim() && els.model.value.trim() && els.input.value.trim() && n > 0 && n <= MAX_WORDS);
}
function persist() {
  localStorage.setItem(LS_KEY, els.apikey.value);
  localStorage.setItem(LS_PROVIDER, els.provider.value);
  localStorage.setItem(LS_MODEL, els.model.value);
}

async function callProviderOnce(system, user, maxTokens) {
  const provider = els.provider.value, model = els.model.value.trim(), key = els.apikey.value.trim();
  let url, headers = { "Content-Type": "application/json" }, payload;
  if (provider === "google") {
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + encodeURIComponent(model) + ":generateContent";
    headers["x-goog-api-key"] = key;
    payload = {
      systemInstruction: { parts: [{ text: system }] },
      contents: [{ parts: [{ text: user }] }],
      generationConfig: { temperature: 0.5, maxOutputTokens: maxTokens },
    };
  } else if (provider === "anthropic") {
    url = "https://api.anthropic.com/v1/messages";
    headers["x-api-key"] = key;
    headers["anthropic-version"] = "2023-06-01";
    headers["anthropic-dangerous-direct-browser-access"] = "true";
    payload = { model, max_tokens: maxTokens, temperature: 0.5, system, messages: [{ role: "user", content: user }] };
  } else {
    url = provider === "openrouter" ? "https://openrouter.ai/api/v1/chat/completions"
      : provider === "groq" ? "https://api.groq.com/openai/v1/chat/completions"
      : "https://api.openai.com/v1/chat/completions";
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
  let text = "", detail = "";
  if (provider === "google") {
    const cand = (data.candidates || [])[0] || {};
    const parts = ((cand.content || {}).parts || []);
    text = parts.map(p => p.text || "").join("").trim();
    if (!text && cand.finishReason) detail = "finish_reason=" + (cand.finishReason === "MAX_TOKENS" ? "length" : cand.finishReason);
  } else if (provider === "anthropic") {
    text = (data.content || []).filter(b => b.type === "text").map(b => b.text).join("").trim();
    if (!text && data.stop_reason) detail = "finish_reason=" + data.stop_reason;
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
      detail = bits.join("; ");
    }
  }
  return { text, detail };
}

async function callProvider(system, user, maxTokens, onAttempt) {
  // One retry with doubled budget when a reasoning model returns no final
  // text. onAttempt fires per real provider call so the UI count stays honest.
  const provider = els.provider.value;
  const cap = provider === "anthropic" ? 8192 : 16384;
  let budget = Math.min(maxTokens, cap);
  for (let attempt = 0; attempt < 2; attempt++) {
    if (onAttempt) onAttempt();
    const { text, detail } = await callProviderOnce(system, user, budget);
    if (text) return text;
    const retryable = detail.includes("finish_reason=length") || detail.includes("reasoning");
    if (!retryable || budget >= cap || attempt === 1) {
      throw new Error(provider + " returned empty text" + (detail ? " (" + detail + ")" : "") + ". Try another model, ideally a non-reasoning chat model.");
    }
    budget = Math.min(cap, budget * 2);
  }
}

function scoreCandidate(source, candidate, genre, flagged) {
  const ev = HumanizerScoring.evaluate(candidate, genre);
  const hits = HumanizerScoring.audit(candidate, genre);
  const faith = HumanizerScoring.checkFaithfulness(source, candidate);
  let pres = null;
  if (flagged) {
    pres = HumanizerScoring.checkUnflaggedPreserved(source, candidate, flagged);
    if (!pres.ok) {
      faith.ok = false;
      faith.warnings.push(pres.altered_unflagged.length + " unflagged sentence(s) were altered");
    }
  }
  const rate = ev.of ? ev.passed / ev.of : 0;
  return { tuple: [faith.ok ? 1 : 0, rate, -hits.length], ev, hits, faith, pres };
}
function tupleBetter(a, b) {
  for (let i = 0; i < 3; i++) { if (a[i] !== b[i]) return a[i] > b[i]; }
  return false;
}
function failuresFor(scored) {
  const failures = [];
  if (scored.ev.verdict === false) {
    failures.push("human-profile measure checks failing");
    for (const r of scored.ev.rows) if (!r.pass) failures.push(`measure check failed: ${r.check} is ${typeof r.value === "number" ? r.value.toFixed(2) : r.value} (target ${r.target})`);
  }
  if (scored.hits.length) failures.push("audit flags: " + [...new Set(scored.hits.map(h => h[1]))].join(", "));
  if (!scored.faith.ok) failures.push("faithfulness broken: " + scored.faith.warnings.join("; "));
  return failures;
}
function renderAlternates(records) {
  if (!records || records.length < 2) { els.alternates.innerHTML = ""; return; }
  els.alternates.innerHTML = "<h3>All candidates considered</h3>" + records.map((r, i) =>
    `<details><summary>Candidate ${i + 1}: faithfulness ${r.scored.faith.ok ? "ok" : "failed"}, measure ${r.scored.ev.passed}/${r.scored.ev.of}, audit flags ${r.scored.hits.length}</summary><textarea rows="6" readonly>${escapeHtml(r.text)}</textarea></details>`
  ).join("");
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
  const maxTokens = Math.min(8192, Math.max(4096, n * 3));
  const focus = genre === "academic" ? "academic" : "general";
  let calls = 0;
  const countCall = () => { calls++; };
  const strength = els.strength.value;
  const flaggedMode = els.modeselect.value === "flagged";
  const warnings = [];
  try {
    let candidate, scored, allRecords = [];
    if (flaggedMode) {
      const flaggedLines = els.flagged.value.split("\n").map(s => s.trim()).filter(s => s.length);
      const sys = systemFor("standard") + "\n\nFlagged-sentence mode: rewrite only the listed flagged sentences, in place. Keep every other sentence word-for-word unchanged, in the same order. Output only the full text.";
      candidate = await callProvider(sys,
        `Rewrite only these flagged sentences in the following ${focus} text, in place. Keep all other sentences word-for-word unchanged. Output only the full rewritten text.\n\nFLAGGED SENTENCES:\n${flaggedLines.join("\n")}\n\nTEXT:\n---\n${source}\n---`,
        maxTokens, countCall);
      scored = scoreCandidate(source, candidate, genre, flaggedLines);
      if (scored.pres && scored.pres.unmatched_flagged.length) {
        warnings.push(scored.pres.unmatched_flagged.length + " flagged line(s) did not match any sentence in the text. Check for copy/paste differences.");
      }
      allRecords = [{ text: candidate, scored }];
    } else {
      const chunks = n > CHUNK_WORDS ? splitChunks(source) : [source];
      const chunked = chunks.length > 1;
      if (chunked) els.status.textContent = "Rewriting " + chunks.length + " sections (" + strength + ")...";
      const outputs = [];
      for (const chunk of chunks) {
        if (calls >= MAX_CALLS) { outputs.push(chunk); warnings.push("Call cap reached; remaining text was left unrewritten."); continue; }
        const base = systemFor(strength, chunked);
        const variants = (chunked || n < 150 || strength === "light") ? [base] : [base, base + STRUCTURE_SUFFIX, base + RHYTHM_SUFFIX];
        const records = [];
        for (const variant of variants) {
          if (calls >= MAX_CALLS) break;
          const candText = await callProvider(variant, `Rewrite the following ${focus} text. Output only the rewritten text.\n\n---\n${chunk}\n---`, maxTokens, countCall);
          records.push({ text: candText, scored: scoreCandidate(chunk, candText, genre) });
        }
        if (!records.length) { outputs.push(chunk); warnings.push("Call cap reached; a section was left unrewritten."); continue; }
        let best = records[0];
        for (const r of records) if (tupleBetter(r.scored.tuple, best.scored.tuple)) best = r;
        if (!chunked && strength === "deep" && calls < MAX_CALLS &&
            (best.scored.ev.verdict !== true || best.scored.hits.length || !best.scored.faith.ok)) {
          const failures = failuresFor(best.scored);
          els.status.textContent = "Checks failed (" + failures.join("; ") + "). One repair call...";
          try {
            const repairedText = await callProvider(base,
              "Your rewrite failed these checks: " + failures.join("; ") + "\n\nRewrite again from the ORIGINAL text below, fixing the listed checks while preserving every number, name, and quoted span. Output only the rewritten text.\n\n---\n" + chunk + "\n---",
              maxTokens, countCall);
            const repaired = { text: repairedText, scored: scoreCandidate(chunk, repairedText, genre) };
            records.push(repaired);
            if (tupleBetter(repaired.scored.tuple, best.scored.tuple)) best = repaired;
          } catch (e) { /* keep best candidate within cap */ }
        }
        allRecords.push(...records);
        outputs.push(best.text);
      }
      candidate = outputs.join("\n\n");
      scored = scoreCandidate(source, candidate, genre);
    }
    els.output.value = candidate;
    renderAlternates(flaggedMode ? [] : allRecords.filter(r => r.text !== candidate || allRecords.length < 2));
    const warnHtml = [];
    if (!scored.faith.ok) warnHtml.push("<p>Faithfulness warning: " + escapeHtml(scored.faith.warnings.join("; ")) + ". Check numbers, names, and quotes before using this.</p>");
    for (const w of warnings) warnHtml.push("<p>" + escapeHtml(w) + "</p>");
    els.warnings.innerHTML = warnHtml.join("");
    renderScores(scored, calls);
    els.results.hidden = false;
    els.status.textContent = "Done. " + calls + " API call" + (calls === 1 ? "" : "s") + " charged to your key (cap " + MAX_CALLS + ").";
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
  els.strength.addEventListener("change", refresh);
  els.modeselect.addEventListener("change", () => { els.flaggedWrap.hidden = els.modeselect.value !== "flagged"; refresh(); });
  els.flagged.addEventListener("input", refresh);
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
