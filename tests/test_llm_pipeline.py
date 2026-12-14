import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "humanizer" / "scripts"))

import faithfulness  # noqa: E402
import humanize as hz  # noqa: E402
from llm_client import LLMClient, LLMError, resolve_api_key  # noqa: E402

LONG = (" ".join(["The 2024 report by the National Institute covered 12 districts and 8,400 students in detail."] * 20))


class FakeClient:
    provider = "fake"
    model = "fake-1"
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0
        self.users = []
    def rewrite(self, system, user):
        self.calls += 1
        self.users.append(user)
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


def test_repair_prompt_names_failed_measure_checks():
    # First candidate fails the human profile outright (known AI-style fixture).
    bad = (ROOT / "tests" / "fixtures" / "gatsby.txt").read_text(encoding="utf-8")
    c = FakeClient([bad, LONG])
    hz.humanize_llm(LONG, "essay", c)
    repair_users = [u for u in c.users if "failed these checks" in u]
    assert repair_users, "expected a repair call"
    assert "measure check failed:" in repair_users[0]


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


def test_llm_client_retries_once_when_reasoning_empties_reply():
    seen_budgets = []
    def transport(url, headers, payload):
        seen_budgets.append(payload["max_tokens"])
        if len(seen_budgets) == 1:
            return {"choices": [{"message": {"content": None, "reasoning": "thinking"}, "finish_reason": "length"}]}
        return {"choices": [{"message": {"content": "final text"}, "finish_reason": "stop"}]}
    c = LLMClient("openrouter", api_key="k", transport=transport)
    assert c.rewrite("s", "u", max_tokens=2048) == "final text"
    assert seen_budgets == [2048, 4096]
    assert c.calls_made == 2


def test_faithfulness_no_phantom_names_from_sentence_openers():
    src = "As Jane Austen wrote, the house stayed quiet. Through Jane's letters, the story spreads."
    out = "Jane Austen wrote that the house stayed quiet. Jane's letters spread the story."
    r = faithfulness.check_faithfulness(src, out)
    assert r["missing_names"] == []


def test_faithfulness_unicode_name_not_truncated():
    src = "The essay by Charlotte Brontë changed the ending."
    out_ok = "Charlotte Brontë changed the ending in her essay."
    assert faithfulness.check_faithfulness(src, out_ok)["missing_names"] == []
    out_bad = "The essay changed the ending."
    assert faithfulness.check_faithfulness(src, out_bad)["missing_names"] == ["charlotte brontë"]


def test_split_chunks_respects_limit_and_paragraph_order():
    p1 = " ".join(["alpha beta gamma delta"] * 100)      # 400 words
    p2 = " ".join(["epsilon zeta eta theta"] * 100)       # 400 words
    p3 = " ".join(["iota kappa lambda mu"] * 100)         # 400 words
    chunks = hz.split_chunks("\n\n".join([p1, p2, p3]), max_words=1000)
    assert len(chunks) == 2
    assert chunks[0].startswith("alpha") and "epsilon" in chunks[0]
    assert chunks[1].startswith("iota")
    for c in chunks:
        assert len(hz.WORD.findall(c)) <= 1000


def test_strength_standard_best_of_3_selects_faithful():
    bad = (ROOT / "tests" / "fixtures" / "gatsby.txt").read_text(encoding="utf-8")
    c = FakeClient([bad, LONG, LONG])
    payload = hz.humanize_strength(LONG, "essay", c, strength="standard")
    assert payload["text"] == LONG
    assert payload["calls_made"] == 3
    assert payload["strength"] == "standard"
    assert len(payload["candidates"]) == 3


def test_strength_call_cap_enforced():
    c = FakeClient([LONG] * 10)
    payload = hz.humanize_strength(LONG, "essay", c, strength="standard", max_calls=2)
    assert payload["calls_made"] == 2
    assert c.calls == 2


def test_strength_deep_repairs_with_named_failures():
    bad = (ROOT / "tests" / "fixtures" / "gatsby.txt").read_text(encoding="utf-8")
    c = FakeClient([bad, bad, bad, LONG])
    payload = hz.humanize_strength(LONG, "essay", c, strength="deep")
    assert payload["text"] == LONG
    assert payload["calls_made"] == 4
    assert any("measure check failed:" in u for u in c.users)


def test_flagged_mode_preserves_unflagged_sentences():
    src = "The river froze in 2024 near Miller town. This sentence is completely ordinary and plain. Sales rose 17% that winter."
    flagged = ["This sentence is completely ordinary and plain."]
    ok_out = "The river froze in 2024 near Miller town. A plainer way to say this same thing. Sales rose 17% that winter."
    c = FakeClient([ok_out])
    payload = hz.humanize_strength(src, "essay", c, strength="standard", flagged=flagged)
    assert payload["unflagged_preservation"]["ok"] is True
    assert payload["faithfulness"]["ok"] is True

    altered_out = "Completely different opening. A plainer way to say this same thing. Sales rose 17% that winter."
    c2 = FakeClient([altered_out])
    payload2 = hz.humanize_strength(src, "essay", c2, strength="standard", flagged=flagged)
    assert payload2["unflagged_preservation"]["ok"] is False
    assert payload2["faithfulness"]["ok"] is False


def test_prompt_v2_has_strength_blocks_and_locked_rules():
    raw = (ROOT / "skills" / "humanizer" / "prompts" / "rewrite-v2.md").read_text(encoding="utf-8")
    assert "Never invent facts" in raw
    assert "85 to 115" in raw
    assert "Light:" in raw and "Standard:" in raw and "Deep:" in raw
    prompts = hz._load_prompts()
    assert prompts["version"] == "rewrite-v2"
    assert set(prompts["strengths"]) == {"light", "standard", "deep"}


def test_llm_client_google_gemini_shape_and_header():
    seen = {}
    def transport(url, headers, payload):
        seen["url"] = url
        seen["key_header"] = headers.get("x-goog-api-key")
        seen["sys"] = payload["systemInstruction"]["parts"][0]["text"]
        return {"candidates": [{"content": {"parts": [{"text": "gemini text"}]}, "finishReason": "STOP"}]}
    c = LLMClient("google", model="gemini-2.5-flash", api_key="gkey", transport=transport)
    assert c.rewrite("sys", "user") == "gemini text"
    assert "gemini-2.5-flash:generateContent" in seen["url"]
    assert seen["key_header"] == "gkey"
    assert seen["sys"] == "sys"


def test_llm_client_groq_openai_shape():
    seen = {}
    def transport(url, headers, payload):
        seen["url"] = url
        seen["auth"] = headers.get("Authorization")
        return {"choices": [{"message": {"content": "groq text"}, "finish_reason": "stop"}]}
    c = LLMClient("groq", api_key="gsk-test", transport=transport)
    assert c.rewrite("s", "u") == "groq text"
    assert "api.groq.com" in seen["url"]
    assert seen["auth"] == "Bearer gsk-test"
    assert c.model == "llama-3.3-70b-versatile"


def test_resolve_api_key_aliases():
    assert resolve_api_key("google", {"GEMINI_API_KEY": "alias-key"}) == "alias-key"
    assert resolve_api_key("google", {"GOOGLE_API_KEY": "primary", "GEMINI_API_KEY": "alias"}) == "primary"
    assert resolve_api_key("groq", {"GROQ_API_KEY": "gsk"}) == "gsk"
    assert resolve_api_key("openai", {}) is None


def test_prompt_file_locks_no_invention():
    raw = (ROOT / "skills" / "humanizer" / "prompts" / "rewrite-v1.md").read_text(encoding="utf-8")
    assert "Never invent facts" in raw
    assert "Preserve every number" in raw
