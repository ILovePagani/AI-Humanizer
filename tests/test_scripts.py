import importlib.util, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "skills" / "humanizer" / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

measure, audit = load("measure"), load("audit")
read = lambda n: (FIX / n).read_text(encoding="utf-8")

def test_ai_style_essays_fail_academic_profile():
    for n in ("gatsby.txt", "hamlet.txt", "frost.txt"):
        _, _, _, verdict = measure.evaluate(read(n), "academic")
        assert verdict is False, n

def test_rebuilt_essay_passes_default_profile():
    _, _, passed, verdict = measure.evaluate(read("rebuilt_automation.txt"))
    assert verdict is True and passed >= 8

def test_short_text_gets_no_verdict():
    _, _, _, verdict = measure.evaluate("Your shipment arrived three days late. I'd like a 5% credit.")
    assert verdict is None

def test_academic_mode_skips_register_checks():
    _, rows, _, _ = measure.evaluate(read("gatsby.txt"), "academic")
    keys = {r[1] for r in rows}
    assert not keys & {"avg_word_len", "nominalizations_per1k", "connector_open_per100"}

def test_audit_flags_known_tells():
    cats = {h[1] for h in audit.audit("Certainly! It is not just a tool, it is a testament to craft \u2014 truly pivotal.")}
    assert {"chatbot leftover", "negative parallelism", "em dash", "AI vocabulary"} <= cats

def test_audit_academic_skips_connectors():
    assert audit.audit("Moreover, the line stresses loss.", "academic") == []
