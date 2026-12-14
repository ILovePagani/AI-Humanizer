import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import humanize as hz  # noqa: E402
import record_round as rr  # noqa: E402


def test_record_round_append_and_summary(tmp_path):
    p = tmp_path / "rounds.jsonl"
    rr.append_record(p, {"detector": "GPTZero", "output_pct": 100.0, "original_pct": 98.0, "flagged_pct": None})
    rr.append_record(p, {"detector": "GPTZero", "output_pct": 40.0, "original_pct": 90.0, "flagged_pct": 25.0})
    rr.append_record(p, {"detector": "QuillBot", "output_pct": 7.0, "original_pct": None, "flagged_pct": None})
    recs = rr.load_records(p)
    assert len(recs) == 3
    summ = rr.summarize(recs)
    assert summ["GPTZero"]["output_pct"] == {"n": 2, "median": 70.0, "min": 40.0, "max": 100.0}
    assert summ["GPTZero"]["flagged_pct"]["median"] == 25.0
    assert summ["QuillBot"]["output_pct"]["median"] == 7.0


def test_gate_verdict_thresholds():
    assert rr.gate_verdict(100, 75)["verdict"] == "repair_works"
    assert rr.gate_verdict(100, 80)["verdict"] == "repair_works"
    assert rr.gate_verdict(100, 95)["verdict"] == "repair_insufficient"
    assert rr.gate_verdict(100, 100)["verdict"] == "repair_insufficient"
    assert rr.gate_verdict(100, 85)["verdict"] == "repeat_once"
    assert rr.gate_verdict(100, 90)["verdict"] == "repeat_once"
    assert rr.gate_verdict(100, 60)["drop_points"] == 40.0


def test_record_round_pct_validation():
    rr._check_pct("output_pct", 0)
    rr._check_pct("output_pct", 100)
    try:
        rr._check_pct("output_pct", 101)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_probe_essay_is_300_plus_words():
    assert rr.count_words_in_file(ROOT / "evals" / "probe-essay.txt") >= 300


def test_prompt_v3_draft_opener_rule_only_in_v3():
    v3 = hz._load_prompts(version="rewrite-v3")
    assert v3["version"] == "rewrite-v3"
    assert "opener" in v3["main"].lower()
    assert set(v3["strengths"]) == {"light", "standard", "deep"}
    v2 = hz._load_prompts(version="rewrite-v2")
    assert "Sentence openers:" not in v2["main"]
    # default system (v2 standard) must not contain the experimental rule
    assert "Sentence openers:" not in hz._system_for("standard")
    assert "Sentence openers:" in hz._system_for("standard", version="rewrite-v3")
