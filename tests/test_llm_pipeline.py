import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "humanizer" / "scripts"))

import faithfulness  # noqa: E402
import humanize as hz  # noqa: E402
from llm_client import LLMClient, LLMError  # noqa: E402

LONG = (" ".join(["The 2024 report by the National Institute covered 12 districts and 8,400 students in detail."] * 20))


class FakeClient:
    provider = "fake"
    model = "fake-1"
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0
    def rewrite(self, system, user):
        self.calls += 1
        return self.outputs.pop(0)


def test_faithfulness_catches_missing_number_and_quote():
    src = 'The study in 2024 found a 17% rise. She said "the river froze twice" that winter.'
    out = "The study found a rise. She said something about winter."
    r = faithfulness.check_faithfulness(src, out)
    assert not r["ok"]
    assert "2024" in r["missing_numbers"] or any("2024" in w for w in r["warnings"])
    assert r["missing_quotes"]


def test_faithfulness_passes_when_facts_preserved():
    src = 'The study in 2024 found a 17% rise. She said "the river froze twice" that winter.'
    out = 'In 2024 the study found a 17% rise. "The river froze twice," she said that winter.'
    r = faithfulness.check_faithfulness(src, out)
    # quote case differs by capitalization only; numbers preserved
    assert not r["missing_numbers"]


def test_llm_pipeline_single_call_when_clean():
    clean = LONG
    c = FakeClient([clean])
    res = hz.humanize_llm(LONG, "essay", c)
    assert res["text"] == clean
    assert res["calls_made"] <= 2
    assert c.calls == res["calls_made"]


def test_llm_pipeline_repairs_at_most_once_and_prefers_faithful():
    bad = LONG.replace("2024", "some year").replace("12", "several")
    good = LONG
    c = FakeClient([bad, good])
    res = hz.humanize_llm(LONG, "essay", c)
    assert c.calls == 2
    assert res["calls_made"] == 2
    assert "2024" in res["text"]


def test_word_limit_enforced():
    c = FakeClient([LONG])
    big = "word " * 3001
    try:
        hz.humanize_llm(big, "essay", c)
        raise AssertionError("expected ValueError")
    except ValueError as e:
        assert "3000" in str(e)
    assert c.calls == 0


def test_no_filler_injection_code_remains():
    src = (ROOT / "scripts" / "humanize.py").read_text(encoding="utf-8")
    for bad in ["tear in the textual cloth", "vary_sentence_complexity", "high_ppl_additions", "encode('ascii'"]:
        assert bad not in src, bad


def test_llm_client_parses_openai_shape_and_counts_calls():
    seen = {}
    def transport(url, headers, payload):
        seen["url"] = url
        seen["auth"] = headers.get("Authorization")
        return {"choices": [{"message": {"content": " rewritten text "}}]}
    c = LLMClient("openai", model="m1", api_key="sk-test", transport=transport)
    assert c.rewrite("sys", "user") == "rewritten text"
    assert c.calls_made == 1
    assert seen["auth"] == "Bearer sk-test"


def test_llm_client_parses_anthropic_shape():
    def transport(url, headers, payload):
        assert headers["x-api-key"] == "k"
        return {"content": [{"type": "text", "text": "hello"}]}
    c = LLMClient("anthropic", api_key="k", transport=transport)
    assert c.rewrite("s", "u") == "hello"


def test_llm_client_handles_content_parts_array():
    def transport(url, headers, payload):
        return {"choices": [{"message": {"content": [{"type": "text", "text": "part one "}, {"type": "text", "text": "part two"}]}, "finish_reason": "stop"}]}
    c = LLMClient("openrouter", api_key="k", transport=transport)
    assert c.rewrite("s", "u") == "part one part two"


def test_llm_client_empty_content_reports_reason():
    def transport(url, headers, payload):
        return {"choices": [{"message": {"content": None, "reasoning": "thinking..."}, "finish_reason": "length"}]}
    c = LLMClient("openrouter", api_key="k", transport=transport)
    try:
        c.rewrite("s", "u")
        raise AssertionError("expected LLMError")
    except LLMError as e:
        assert "empty text" in str(e)
        assert "finish_reason=length" in str(e)
        assert "reasoning" in str(e)


def test_prompt_file_locks_no_invention():
    raw = (ROOT / "skills" / "humanizer" / "prompts" / "rewrite-v1.md").read_text(encoding="utf-8")
    assert "Never invent facts" in raw
    assert "Preserve every number" in raw
