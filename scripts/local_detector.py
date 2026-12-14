#!/usr/bin/env python3
"""Local open-detector adapters for Phase 6 experiments. Optional deps only.

Adapters tried in order for --detector auto:
  1. binoculars        (pip package `binoculars`; needs torch + GPT-2 + Falcon-7B)
  2. onnx_gpt2         (onnxruntime + tokenizers; quantized GPT-2 ONNX downloaded
                        once from huggingface.co/Xenova/gpt2 into evals/phase6/models/)
  3. transformers_gpt2 (pip packages `transformers` + `torch`; GPT-2 perplexity)

Output contract (score_texts):
  {
    "detector": <name>,
    "ai_score": <float 0..1, higher = more AI-like, or None if not computable>,
    "metrics": {...},
    "sentence_scores": [{"sentence": str, "score": float}],  # score semantics per detector, documented below
    "note": "local open detector only; not a commercial detector"
  }

Sentence "score" semantics:
  - transformers_gpt2: perplexity of the sentence (lower = more predictable).
  - binoculars: per-sentence predict() value (Binoculars convention:
    higher = more human-like; inverted here into ai_score only at text level
    when the library returns a probability-like value, see adapter notes).

Nothing here is a commercial detector. Never report these numbers as
GPTZero/Turnitin/etc results. Without the optional deps this exits 2.
"""
import json
import math
import re
import sys
from pathlib import Path

SENT_RE = re.compile(r"[^.!?]+[.!?]+[\"')\]]*|[^.!?]+$")


def split_sentences(text):
    return [s.strip() for s in SENT_RE.findall(text.replace("\n", " ")) if s.strip()]


def _clamp01(x):
    return max(0.0, min(1.0, x))


def ai_score_from_ppl_metrics(mean_ppl, ppl_cv):
    """Documented experiment proxy, NOT a calibrated detector probability.

    Human text typically shows higher and more variable perplexity than
    model text. This maps low mean perplexity and low CV toward 1 (AI-like).
    Used only to rank candidates inside offline experiments; never publish
    it as a detector score.
    """
    low_ppl = _clamp01((60.0 - mean_ppl) / 50.0)
    low_cv = _clamp01((0.35 - ppl_cv) / 0.35)
    return round(0.5 * low_ppl + 0.5 * low_cv, 6)


class DetectorUnavailable(Exception):
    pass


def _score_binoculars(text):
    try:
        from binoculars import BinocularsDetector
    except ImportError as e:
        raise DetectorUnavailable("binoculars not installed (pip install binoculars; needs torch)") from e
    det = BinocularsDetector("gpt2", "falcon-7b")
    whole = float(det.predict(text))
    # Binoculars' predict returns a probability-like score (higher = more human
    # in the reference implementation). Invert to the ai_score convention and
    # clamp; if a future version changes semantics, metrics keep the raw value.
    ai_score = _clamp01(1.0 - whole) if 0.0 <= whole <= 1.0 else None
    sents = []
    for s in split_sentences(text):
        try:
            sents.append({"sentence": s, "score": float(det.predict(s))})
        except Exception:
            pass
    return {
        "detector": "binoculars",
        "ai_score": ai_score,
        "metrics": {"binoculars_raw": whole},
        "sentence_scores": sents,
        "note": "local open detector only; not a commercial detector",
    }


def _score_gpt2(text):
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as e:
        raise DetectorUnavailable(
            "transformers/torch not installed (pip install transformers torch; CPU wheels ok)"
        ) from e
    tok = AutoTokenizer.from_pretrained("gpt2")
    model = AutoModelForCausalLM.from_pretrained("gpt2")
    model.eval()

    def sent_ppl(s):
        ids = tok(s, return_tensors="pt")["input_ids"]
        if ids.shape[1] < 2:
            return None
        with torch.no_grad():
            out = model(ids, labels=ids)
        return float(torch.exp(out.loss).item())

    sents = []
    ppls = []
    for s in split_sentences(text):
        p = sent_ppl(s)
        if p is not None:
            sents.append({"sentence": s, "score": round(p, 4)})
            ppls.append(p)
    if not ppls:
        return {"detector": "transformers_gpt2", "ai_score": None, "metrics": {},
                "sentence_scores": sents, "note": "local open detector only; not a commercial detector"}
    mean_ppl = sum(ppls) / len(ppls)
    var = sum((x - mean_ppl) ** 2 for x in ppls) / len(ppls)
    cv = (math.sqrt(var) / mean_ppl) if mean_ppl else 0.0
    return {
        "detector": "transformers_gpt2",
        "ai_score": ai_score_from_ppl_metrics(mean_ppl, cv),
        "metrics": {"mean_ppl": round(mean_ppl, 4), "ppl_cv": round(cv, 4), "sentences": len(ppls)},
        "sentence_scores": sents,
        "note": "GPT-2 perplexity proxy for experiments only; not a commercial detector",
    }


def _download(url, dest):
    import urllib.request
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "humanizer-phase6"})
    done = 0
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if done % (50 << 20) < (1 << 20):
                print(f"downloading {dest.name}: {done >> 20} MB", file=sys.stderr)
    tmp.replace(dest)


def _score_onnx_gpt2(text):
    try:
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
    except ImportError as e:
        raise DetectorUnavailable("onnxruntime/tokenizers/numpy not installed (pip install onnxruntime tokenizers numpy)") from e
    cache = Path(__file__).resolve().parent.parent / "evals" / "phase6" / "models" / "gpt2"
    tok_path = cache / "tokenizer.json"
    model_path = cache / "model_int8.onnx"
    base = "https://huggingface.co/Xenova/gpt2/resolve/main"
    try:
        if not tok_path.exists():
            _download(f"{base}/tokenizer.json", tok_path)
        if not model_path.exists():
            _download(f"{base}/onnx/model_int8.onnx", model_path)
    except Exception as e:
        raise DetectorUnavailable(f"GPT-2 ONNX download failed ({e}); network access to huggingface.co is required once") from e
    tok = Tokenizer.from_file(str(tok_path))
    sess = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    input_meta = {i.name: i for i in sess.get_inputs()}
    want = set(input_meta)

    def _empty_past(name):
        shape = input_meta[name].shape
        heads = shape[1] if len(shape) > 1 and isinstance(shape[1], int) else 12
        dim = shape[3] if len(shape) > 3 and isinstance(shape[3], int) else 64
        return np.zeros((1, heads, 0, dim), dtype=np.float32)

    def token_nlls(full_text):
        """One contextual pass over the full text; per-token NLL for tokens 1..T-1.

        Returns (ids, offsets, nll array aligned to positions 1..T-1).
        Scoring sentences cold (no context) inflates perplexity into the
        hundreds and destroys the signal, so this is the only valid route.
        """
        enc = tok.encode(full_text)
        ids = enc.ids[:1024]
        offsets = enc.offsets[:1024]
        t = len(ids)
        if t < 2:
            return ids, offsets, None
        feed = {}
        if "input_ids" in want:
            feed["input_ids"] = np.array([ids], dtype=np.int64)
        if "attention_mask" in want:
            feed["attention_mask"] = np.ones((1, t), dtype=np.int64)
        if "position_ids" in want:
            feed["position_ids"] = np.arange(t, dtype=np.int64)[None, :]
        if "token_type_ids" in want:
            feed["token_type_ids"] = np.zeros((1, t), dtype=np.int64)
        for name in want:
            if name not in feed and name.startswith("past_key_values"):
                feed[name] = _empty_past(name)
            elif name == "use_cache_branch":
                feed[name] = np.array([False])
        out_name = "logits" if "logits" in [o.name for o in sess.get_outputs()] else sess.get_outputs()[0].name
        logits = sess.run([out_name], feed)[0][0]  # [T, V]
        lp = logits - logits.max(axis=1, keepdims=True)
        lp = lp - np.log(np.exp(lp).sum(axis=1, keepdims=True))
        nll = np.array([-lp[i, ids[i + 1]] for i in range(t - 1)])
        return ids, offsets, nll

    ids, offsets, nll = token_nlls(text)
    sents, ppls = [], []
    if nll is not None:
        # Group token losses by sentence using tokenizer char offsets.
        spans = [m.span() for m in SENT_RE.finditer(text)]
        for (a, b) in spans:
            sent_text = text[a:b].strip()
            if not sent_text:
                continue
            idx = [j for j in range(len(nll)) if a <= offsets[j + 1][0] < b]
            if idx:
                p = float(math.exp(float(nll[idx].mean())))
                sents.append({"sentence": sent_text, "score": round(p, 4)})
                ppls.append(p)
    if not ppls:
        return {"detector": "onnx_gpt2", "ai_score": None, "metrics": {}, "sentence_scores": sents,
                "note": "local open detector only; not a commercial detector"}
    mean_ppl = float(math.exp(float(nll.mean())))
    var = sum((x - mean_ppl) ** 2 for x in ppls) / len(ppls)
    cv = (math.sqrt(var) / mean_ppl) if mean_ppl else 0.0
    return {
        "detector": "onnx_gpt2",
        "ai_score": ai_score_from_ppl_metrics(mean_ppl, cv),
        "metrics": {"mean_ppl": round(mean_ppl, 4), "ppl_cv": round(cv, 4), "sentences": len(ppls)},
        "sentence_scores": sents,
        "note": "GPT-2 ONNX perplexity proxy for experiments only; not a commercial detector",
    }


ADAPTERS = {"binoculars": _score_binoculars, "onnx_gpt2": _score_onnx_gpt2, "transformers_gpt2": _score_gpt2}
AUTO_ORDER = ["binoculars", "onnx_gpt2", "transformers_gpt2"]


def score_texts(text, detector="auto", adapters=None):
    adapters = adapters or ADAPTERS
    if detector == "auto":
        errors = []
        for name in AUTO_ORDER:
            if name not in adapters:
                continue
            try:
                return adapters[name](text)
            except DetectorUnavailable as e:
                errors.append(f"{name}: {e}")
        raise DetectorUnavailable("no local detector available. " + " | ".join(errors))
    if detector not in adapters:
        raise DetectorUnavailable(f"unknown detector {detector!r}; choose auto or one of {sorted(adapters)}")
    return adapters[detector](text)


def main():
    args = sys.argv[1:]
    detector = "auto"
    if "--detector" in args:
        i = args.index("--detector")
        detector = args[i + 1] if i + 1 < len(args) else "auto"
        del args[i:i + 2]
    if len(args) != 1:
        sys.exit(__doc__)
    path = Path(args[0])
    text = path.read_text(encoding="utf-8")
    try:
        result = score_texts(text, detector)
    except DetectorUnavailable as e:
        print(f"error: {e}\nNo score was produced; this gate is optional and nothing was faked.", file=sys.stderr)
        sys.exit(2)
    result["file"] = str(path)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
