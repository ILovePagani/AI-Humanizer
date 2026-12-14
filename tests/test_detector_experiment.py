import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import detector_experiment as dx  # noqa: E402
from local_detector import DetectorUnavailable, ai_score_from_ppl_metrics, score_texts  # noqa: E402


def cand(**kw):
    base = {"text": "t", "faithfulness_ok": True, "detector_ai_score": 0.5,
            "measure_pass_rate": 0.8, "audit_flags": 1, "naturalness": 4.5}
    base.update(kw)
    return base


def test_select_picks_lowest_detector_among_passing():
    r = dx.select_candidate([cand(detector_ai_score=0.9), cand(detector_ai_score=0.2)])
    assert r["selected_index"] == 1


def test_select_faithfulness_failure_vetoes_even_best_score():
    r = dx.select_candidate([cand(faithfulness_ok=False, detector_ai_score=0.01), cand(detector_ai_score=0.9)])
    assert r["selected_index"] == 1
    assert r["considered"][0]["failed_gates"] == ["faithfulness"]


def test_select_naturalness_floor_vetoes():
    r = dx.select_candidate([cand(naturalness=3.0, detector_ai_score=0.01), cand(naturalness=4.2, detector_ai_score=0.8)])
    assert r["selected_index"] == 1


def test_select_all_gated_out_returns_none():
    r = dx.select_candidate([cand(faithfulness_ok=False), cand(naturalness=2.0)])
    assert r["selected_index"] is None


def test_select_unrated_naturalness_is_assumed_and_recorded():
    r = dx.select_candidate([cand(naturalness=None)])
    assert r["selected_index"] == 0
    assert r["considered"][0]["assumed"]


def test_targeted_repair_prompt_lists_sentences_and_preserves_rest():
    prompt = dx.build_targeted_repair_prompt("Body text here.", ["Bad sentence one.", "Bad sentence two."])
    assert "Bad sentence one." in prompt
    assert "word-for-word unchanged" in prompt
    assert "numbers, name, quote" in prompt or "number, name, quote" in prompt


def test_ai_score_proxy_direction():
    ai_like = ai_score_from_ppl_metrics(mean_ppl=12.0, ppl_cv=0.05)
    human_like = ai_score_from_ppl_metrics(mean_ppl=55.0, ppl_cv=0.40)
    assert ai_like > human_like
    assert 0.0 <= human_like <= 1.0


class FakeScorer:
    def __call__(self, text):
        # Lower perplexity for text containing the marker word = more AI-like.
        ppl = 10.0 if "genericmarker" in text else 45.0
        return {"detector": "transformers_gpt2", "ai_score": ai_score_from_ppl_metrics(ppl, 0.1),
                "metrics": {"mean_ppl": ppl},
                "sentence_scores": [{"sentence": "A genericmarker sentence.", "score": ppl},
                                    {"sentence": "Ordinary sentence here.", "score": 50.0}]}


class FakeClient:
    model = "fake"
    def __init__(self):
        self.calls = 0
    def rewrite(self, system, user):
        self.calls += 1
        if "FLAGGED SENTENCES" in user:
            return "Ordinary sentence here. Rewritten specific sentence."
        return "A genericmarker sentence. Ordinary sentence here."


def test_run_generate_one_repairs_flagged_and_selects():
    src = "A genericmarker sentence. Ordinary sentence here."
    res = dx.run_generate_one(src, "essay", FakeClient(), FakeScorer(), "SYS", candidates_wanted=2)
    assert len(res["candidates"]) == 2
    # second candidate (repair) has no marker -> human-like ppl -> lower ai score -> selected
    assert res["selection"]["selected_index"] == 1
    flagged = res["candidates"][0]["worst_sentences"][0]["sentence"]
    assert flagged == "A genericmarker sentence."


def test_score_texts_auto_without_deps_raises_unavailable():
    try:
        score_texts("hello world", "auto", adapters={
            "binoculars": lambda t: (_ for _ in ()).throw(DetectorUnavailable("nope")),
            "transformers_gpt2": lambda t: (_ for _ in ()).throw(DetectorUnavailable("nope2")),
        })
        raise AssertionError("expected DetectorUnavailable")
    except DetectorUnavailable as e:
        assert "no local detector available" in str(e)
