import os
import re, json, statistics as st
import numpy as np, pandas as pd
import nltk
from nltk.tokenize import sent_tokenize, word_tokenize
nltk.data.path.append(os.environ.get("NLTK_DATA_DIR", "research/nltk_data"))
from nltk.corpus import brown

import os
DATA = os.environ.get("HERBOLD_CSV", "research/data/chatgpt-student-essay-study/data/essays-without-markers.csv")

TRANS = ["additionally", "moreover", "furthermore", "however", "overall", "ultimately",
         "in conclusion", "in addition", "therefore", "thus", "consequently", "in summary",
         "to conclude", "for example", "for instance", "firstly", "secondly", "finally"]
AI_OPEN = ["additionally", "moreover", "furthermore", "in conclusion", "overall", "ultimately", "in summary", "to conclude"]
MODALS = {"can", "could", "may", "might", "should", "would", "must", "will", "shall"}
FIRST = {"i", "me", "my", "mine", "myself", "we", "our", "us", "ours"}
HEDGE = re.compile(r"\b(i think|i believe|in my opinion|i feel|i guess|maybe|perhaps|probably|i would say|i suppose|seems? to)\b", re.I)
CONTR = re.compile(r"\b\w+(n't|'re|'ll|'ve|'m|'d)\b|\b(it|he|she|that|there|what|who|let)'s\b", re.I)
TRIPLET = re.compile(r"\b(\w+(?: \w+){0,2}), (\w+(?: \w+){0,2}),? (?:and|or) (\w+(?: \w+){0,2})\b", re.I)
NEGPAR = re.compile(r"\bnot only\b.{0,80}\bbut\b|\bnot just\b|\bisn'?t just\b|\bit'?s not\b.{0,40}\bit'?s\b", re.I)
NOMIN = re.compile(r"\b\w{4,}(tion|tions|ment|ments|ance|ances|ence|ences|ity|ities|ness)\b", re.I)


def mattr(tokens, w=50):
    if len(tokens) < w:
        return np.nan
    vals = [len(set(tokens[i:i + w])) / w for i in range(0, len(tokens) - w + 1, 5)]
    return float(np.mean(vals))


def features(text, sents=None, paras=None):
    """sents: optional list of token lists (Brown). paras: optional list of paragraph strings."""
    if sents is None:
        sents_txt = [s.strip() for s in sent_tokenize(text) if s.strip()]
    else:
        sents_txt = [re.sub(r" ([,.;:!?)])", r"\1", re.sub(r"([(]) ", r"\1", " ".join(s))) for s in sents]
    words_by_sent = []
    for s in sents_txt:
        toks = [t for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", s)]
        words_by_sent.append(toks)
    lens = np.array([len(w) for w in words_by_sent if len(w) > 0])
    allw = [w for ws in words_by_sent for w in ws]
    low = [w.lower() for w in allw]
    n = max(len(low), 1)
    per1k = lambda c: 1000.0 * c / n
    full = " ".join(sents_txt)
    f = {}
    f["words"] = n
    f["sent_len_mean"] = lens.mean()
    f["sent_len_sd"] = lens.std(ddof=0)
    f["sent_len_cv"] = lens.std(ddof=0) / lens.mean()
    f["sent_len_local_change"] = np.mean(np.abs(np.diff(lens))) if len(lens) > 1 else np.nan
    f["short_sents_pct"] = 100 * np.mean(lens <= 8)
    f["long_sents_pct"] = 100 * np.mean(lens >= 30)
    f["max_sent_len"] = lens.max()
    f["mattr50"] = mattr(low)
    f["avg_word_len"] = np.mean([len(w) for w in allw])
    f["long_words_pct"] = 100 * np.mean([len(w) >= 7 for w in allw])
    f["nominalizations_per1k"] = per1k(len(NOMIN.findall(full)))
    f["modals_per1k"] = per1k(sum(w in MODALS for w in low))
    f["first_person_per1k"] = per1k(sum(w in FIRST for w in low))
    f["you_per1k"] = per1k(sum(w in {"you", "your", "yours"} for w in low))
    f["contractions_per1k"] = per1k(len(CONTR.findall(full)))
    f["hedges_per1k"] = per1k(len(HEDGE.findall(full)))
    f["commas_per_sent"] = full.count(",") / len(sents_txt)
    f["semicolons_per1k"] = per1k(full.count(";"))
    f["colons_per1k"] = per1k(full.count(":"))
    f["parens_per1k"] = per1k(full.count("("))
    f["dashes_per1k"] = per1k(len(re.findall(r"—|–|--| - ", full)))
    f["questions_per1k"] = per1k(full.count("?"))
    f["exclaims_per1k"] = per1k(full.count("!"))
    f["numbers_per1k"] = per1k(len(re.findall(r"\b\d[\d,.]*\b", full)))
    # capitalised words not at sentence start (rough proper-noun / named-thing proxy)
    caps = 0
    for ws in words_by_sent:
        caps += sum(1 for w in ws[1:] if w[0].isupper() and w not in ("I",) and not w.startswith("I'"))
    f["midsentence_caps_per1k"] = per1k(caps)
    f["triplets_per1k"] = per1k(len(TRIPLET.findall(full)))
    f["negparallel_per1k"] = per1k(len(NEGPAR.findall(full)))
    firsts = [ws[0].lower() for ws in words_by_sent if ws]
    f["open_word_unique_pct"] = 100 * len(set(firsts)) / len(firsts)
    starts = [s.lower() for s in sents_txt]
    f["ai_transition_open_per100sent"] = 100.0 * sum(any(s.startswith(t) for t in AI_OPEN) for s in starts) / len(starts)
    f["any_transition_open_per100sent"] = 100.0 * sum(any(s.startswith(t) for t in TRANS) for s in starts) / len(starts)
    f["sentences"] = len(lens)
    if paras is not None:
        pl = [len(re.findall(r"\w+", p)) for p in paras if p.strip()]
        f["paragraphs"] = len(pl)
        f["para_len_cv"] = (np.std(pl) / np.mean(pl)) if len(pl) > 1 else np.nan
        last = paras[-1].strip().lower() if paras else ""
        f["concl_para_formula"] = float(bool(re.match(r"(in conclusion|to conclude|in summary|overall|ultimately|in the end|to sum up)", last)))
    return f


def herbold():
    d = pd.read_csv(DATA, sep=";")
    rows = []
    for _, r in d.iterrows():
        for col, label in [("Student", "student (human)"), ("ChatGPT-3", "ChatGPT-3"), ("ChatGPT-4", "ChatGPT-4")]:
            t = str(r[col]).replace("\r", "")
            t = re.sub(r"^\s*(?:T|t)?itle\s*:[^\n]*\n+", "", t)
            paras = [p for p in re.split(r"\n\s*\n|\n", t) if p.strip()]
            f = features(t, paras=paras)
            f["group"] = label
            f["topic"] = r["Topic"]
            rows.append(f)
    return pd.DataFrame(rows)


def brown_df():
    rows = []
    for cat, label in [("learned", "Brown learned (academic, 1961)"),
                       ("belles_lettres", "Brown belles-lettres (essays, 1961)"),
                       ("editorial", "Brown editorials (1961)")]:
        for fid in brown.fileids(categories=cat):
            sents = [s for s in brown.sents(fid)]
            f = features(None, sents=sents)
            f["group"] = label
            rows.append(f)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    h = herbold()
    b = brown_df()
    h.to_csv("research/herbold_features.csv", index=False)
    b.to_csv("research/brown_features.csv", index=False)
    print(h.groupby("group").size()); print(b.groupby("group").size())
