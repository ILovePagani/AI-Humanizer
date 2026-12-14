/* JS port of skills/humanizer/scripts/measure.py + audit.py + scripts/faithfulness.py.
   Config is the shared copy in web/config (parity-tested against the Python originals).
   Keep rules in sync: config changes land in both implementations plus parity tests. */
(function (root) {
  "use strict";
  let CFG = null, VOCAB = null;
  function setConfig(cfg, vocab) { CFG = cfg; VOCAB = vocab; }
  function requireConfig() {
    if (!CFG || !VOCAB) throw new Error("Scoring config has not loaded yet. Wait a moment and try again.");
  }

  const WORD_RE = /[A-Za-z0-9][A-Za-z0-9'\u2019-]*/g;
  function wordsOf(s) { return s.match(WORD_RE) || []; }

  function splitSentences(text) {
    let t = text;
    for (const a of CFG.abbrev) t = t.split(a + ".").join(a + "\u0001");
    const parts = t.split(/(?<=[.!?])["')\]]*\s+(?=["'(\[]?[A-Z0-9])/);
    return parts.map(p => p.replace(/\u0001/g, ".").trim()).filter(p => p.length);
  }
  function paragraphsOf(text) {
    return text.split(/\n\s*\n|\n/).map(p => p.trim()).filter(p => p.length);
  }
  function mean(xs) { return xs.reduce((a, b) => a + b, 0) / xs.length; }
  function pstdev(xs) {
    const m = mean(xs);
    return Math.sqrt(xs.reduce((a, b) => a + (b - m) * (b - m), 0) / xs.length);
  }

  function heuristicPerplexity(text) {
    const raw = text.trim().split(/\s+/).filter(Boolean);
    const words = raw.map(w => w.replace(/^[.,!?;:"'()[\]{}]+|[.,!?;:"'()[\]{}]+$/g, "").toLowerCase());
    if (!words.length) return 50.0;
    const vc = new Set(CFG.heuristic_perplexity.very_common);
    const cm = new Set(CFG.heuristic_perplexity.common);
    let sum = 0;
    for (const w of words) {
      if (vc.has(w)) sum += 1.0;
      else if (cm.has(w)) sum += 2.5;
      else if (w.length <= 3) sum += 3.5;
      else if (w.length <= 6) sum += 5.0;
      else sum += 7.0;
    }
    let avg = sum / words.length;
    const sentences = text.replace(/!/g, ".").replace(/\?/g, ".").split(".").filter(s => s.trim().length);
    const avgSentLen = words.length / Math.max(sentences.length, 1);
    if (avgSentLen > 25) avg *= 0.85; else if (avgSentLen < 8) avg *= 1.15;
    const uniq = new Set(words).size / words.length;
    avg *= (1.5 - 0.5 * uniq);
    return Math.max(15.0, Math.min(120.0, avg * 8));
  }

  function metrics(text) {
    const paras = paragraphsOf(text);
    let sents = [];
    for (const p of paras) sents = sents.concat(splitSentences(p));
    const wl = sents.map(s => wordsOf(s));
    const lens = wl.filter(w => w.length).map(w => w.length);
    const allw = [];
    for (const ws of wl) for (const w of ws) allw.push(w);
    const n = allw.length;
    const m = { words: n, sentences: lens.length, paragraphs: paras.length };
    if (n === 0 || lens.length < 2) return m;
    const meanLen = mean(lens);
    m.sent_len_mean = meanLen;
    m.sent_len_cv = pstdev(lens) / meanLen;
    m.short_sent_pct = 100 * lens.filter(x => x <= 8).length / lens.length;
    m.long_sent_pct = 100 * lens.filter(x => x >= 30).length / lens.length;
    m.avg_word_len = mean(allw.map(w => w.length));
    const imp = new Set(CFG.importance);
    m.importance_per1k = 1000 * allw.filter(w => imp.has(w.toLowerCase())).length / n;
    const joined = sents.join(" ");
    m.nominalizations_per1k = 1000 * (joined.match(/\b\w{4,}(?:tion|tions|ment|ments|ance|ances|ence|ences|ity|ities|ness)\b/gi) || []).length / n;
    m.triplets_per1k = 1000 * (joined.match(/\b(\w+(?: \w+){0,2}), (\w+(?: \w+){0,2}),? (?:and|or) (\w+(?: \w+){0,2})\b/gi) || []).length / n;
    const low = sents.map(s => s.toLowerCase());
    m.connector_open_per100 = 100 * low.filter(s => CFG.connectors.some(c => s.startsWith(c))).length / low.length;
    if (paras.length >= 3) {
      const pl = paras.map(p => wordsOf(p).length);
      m.para_len_cv = pstdev(pl) / mean(pl);
      const re = new RegExp("^(" + CFG.formula_end_openers.join("|") + ")\\b", "i");
      m.formula_conclusion = re.test(paras[paras.length - 1]);
    }
    const ppls = text.replace(/!/g, ".").replace(/\?/g, ".").split(".").filter(s => s.trim().length).map(s => heuristicPerplexity(s.trim()));
    if (ppls.length) {
      m.ppl_mean = mean(ppls);
      m.ppl_stdev = ppls.length > 1 ? pstdev(ppls) : 0.0;
      m.ppl_cv = m.ppl_mean > 0 ? m.ppl_stdev / m.ppl_mean : 0.0;
    }
    return m;
  }

  function testOp(op, value, v) {
    if (op === ">=") return v >= value;
    if (op === "<=") return v <= value;
    if (op === "range") return v >= value[0] && v <= value[1];
    if (op === "is_false") return v === false;
    return false;
  }

  function evaluate(text, genre) {
    requireConfig();
    genre = genre || "essay";
    const m = metrics(text);
    const rows = [];
    for (const c of CFG.checks) {
      let check = c;
      if (genre === "academic") {
        if (CFG.academic_skip.includes(c.key)) continue;
        if (CFG.academic_override[c.key]) check = Object.assign({}, c, CFG.academic_override[c.key]);
      }
      if (c.key in m) rows.push({ check: check.name, key: c.key, value: m[c.key], target: check.target, pass: testOp(check.op, check.value, m[c.key]) });
    }
    const passed = rows.filter(r => r.pass).length;
    let verdict = null;
    if (m.words >= CFG.min_words && rows.length) verdict = passed / rows.length >= CFG.pass_at;
    return { metrics: m, rows, passed, of: rows.length, verdict };
  }

  function audit(text, genre) {
    requireConfig();
    genre = genre || "essay";
    const hits = [];
    const hard = new RegExp("\\b(" + VOCAB.hard_words.join("|") + ")\\b", "gi");
    const soft = new RegExp("\\b(" + VOCAB.soft_words.join("|") + ")\\b", "gi");
    const phrases = VOCAB.phrases.map(([p, c]) => [new RegExp(p, "gi"), c]);
    const emoji = /[\u{1F300}-\u{1FAFF}\u2600-\u27BF\u2B50\u2B06\u2705\u274C]/u;
    const lines = text.split("\n");
    lines.forEach((line, idx) => {
      const n = idx + 1;
      let mm;
      hard.lastIndex = 0; while ((mm = hard.exec(line)) !== null) hits.push([n, "AI vocabulary", mm[0]]);
      soft.lastIndex = 0; while ((mm = soft.exec(line)) !== null) hits.push([n, "soft word, check context", mm[0]]);
      for (const [rx, cat] of phrases) { rx.lastIndex = 0; while ((mm = rx.exec(line)) !== null) { hits.push([n, cat, mm[0]]); if (mm[0].length === 0) rx.lastIndex++; } }
      if (line.includes("\u2014")) hits.push([n, "em dash", line.trim().slice(0, 60)]);
      if (line.includes("\u2013")) hits.push([n, "en dash used as punctuation", line.trim().slice(0, 60)]);
      if (/[\u201c\u201d\u2018\u2019]/.test(line)) hits.push([n, "curly quote or apostrophe", line.trim().slice(0, 60)]);
      const em = line.match(emoji); if (em) hits.push([n, "emoji", em[0]]);
      const bold = line.match(/\*\*[^*]+\*\*/); if (bold) hits.push([n, "boldface", bold[0]]);
      if (/^\s*(?:[-*\u2022]|\d+\.)\s+\*\*[^*]+\*\*\s*:?/.test(line)) hits.push([n, "inline-header list item", line.trim().slice(0, 60)]);
      if (/^\s*-{3,}\s*$/.test(line)) hits.push([n, "horizontal rule", line.trim()]);
      if (/^\s*subject:/i.test(line)) hits.push([n, "subject line, fine only in an email", line.trim().slice(0, 60)]);
      const h = line.match(/^\s*#{1,6}\s+(.*)$/);
      if (h) {
        const ws = (h[1].match(/[A-Za-z][A-Za-z'-]*/g) || []).filter(w => w.length > 3);
        if (ws.length >= 3 && ws.filter(w => /[A-Z]/.test(w[0])).length / ws.length > 0.8) hits.push([n, "title case heading", h[1]]);
      }
    });
    lines.forEach((line, idx) => {
      const rx = /\b(\w+(?: \w+){0,2}), (\w+(?: \w+){0,2}),? (?:and|or) (\w+(?: \w+){0,2})\b/gi;
      let mm; while ((mm = rx.exec(line)) !== null) hits.push([idx + 1, "possible triplet, keep only if the count is real", mm[0]]);
    });
    if (genre === "academic") return hits.filter(h => !VOCAB.academic_skip_categories.includes(h[1]));
    return hits;
  }

  /* faithfulness mirror */
  function normNum(s) { return s.replace(/\s+/g, "").replace(/,/g, "").toLowerCase(); }
  function norm(s) { return s.trim().toLowerCase().replace(/\s+/g, " ").replace(/\u2019/g, "'").replace(/[\u201c\u201d]/g, '"'); }
  function extractNumbers(t) { return new Set((t.match(/\d[\d,]*(?:\.\d+)?\s*(?:%|percent)?/gi) || []).map(normNum)); }
  function extractQuotes(t) {
    const out = new Set(); const re = /\u201c([^\u201d]{3,})\u201d|"([^"]{3,})"/g; let mm;
    while ((mm = re.exec(t)) !== null) { const s = mm[1] || mm[2] || ""; if (s.trim().length >= 3) out.add(norm(s)); }
    return out;
  }
  function extractNames(t) {
    const out = new Set(); const re = /\b[A-ZÀ-Þ][a-zà-ÿ]+(?:\s+[A-ZÀ-Þ][a-zà-ÿ]+)+\b/g; let mm;
    while ((mm = re.exec(t)) !== null) {
      const before = t.slice(0, mm.index).trimEnd();
      const atStart = mm.index === 0 || /[.!?\n]$/.test(before);
      const toks = mm[0].split(/\s+/);
      out.add(norm(atStart && toks.length > 1 ? toks.slice(1).join(" ") : mm[0]));
    }
    return out;
  }
  function checkFaithfulness(source, output) {
    requireConfig();
    const sw = wordsOf(source).length, ow = wordsOf(output).length;
    const ratio = sw ? ow / sw : 0;
    const diff = (a, b) => [...a].filter(x => !b.has(x)).sort();
    const missingNumbers = diff(extractNumbers(source), extractNumbers(output));
    const outNorm = norm(output);
    const missingQuotes = [...extractQuotes(source)].filter(q => !outNorm.includes(q)).sort();
    const missingNames = [...extractNames(source)].filter(nm => !outNorm.includes(nm)).sort();
    let lengthOk = true;
    if (sw >= 150) lengthOk = ratio >= 0.6 && ratio <= 1.4;
    const ok = !missingNumbers.length && !missingQuotes.length && !missingNames.length && lengthOk;
    const warnings = [];
    if (missingNumbers.length) warnings.push("missing numbers: " + missingNumbers.join(", "));
    if (missingQuotes.length) warnings.push("missing quoted spans (" + missingQuotes.length + ")");
    if (missingNames.length) warnings.push("missing names: " + missingNames.join(", "));
    if (!lengthOk) warnings.push("length ratio " + ratio.toFixed(2) + " outside 0.60-1.40");
    return { ok, missing_numbers: missingNumbers, missing_quotes: missingQuotes, missing_names: missingNames, length_ratio: Math.round(ratio * 1000) / 1000, warnings };
  }

  function splitSentenceTexts(t) {
    return (t.match(/[^.!?]+[.!?]+["')\]]*|[^.!?]+/g) || []).map(s => s.trim()).filter(s => s.length);
  }
  function checkUnflaggedPreserved(source, output, flagged) {
    const outNorm = norm(output), srcNorm = norm(source);
    const flaggedNorm = new Set((flagged || []).filter(f => f.trim()).map(f => norm(f)));
    const unmatched = (flagged || []).filter(f => f.trim() && !srcNorm.includes(norm(f)));
    const altered = [];
    for (const s of splitSentenceTexts(source)) {
      const n = norm(s);
      if (flaggedNorm.has(n)) continue;
      if (!outNorm.includes(n)) altered.push(s);
    }
    return { ok: altered.length === 0, altered_unflagged: altered.slice(0, 5), unmatched_flagged: unmatched };
  }

  const api = { setConfig, evaluate, audit, checkFaithfulness, checkUnflaggedPreserved, metrics };
  root.HumanizerScoring = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
