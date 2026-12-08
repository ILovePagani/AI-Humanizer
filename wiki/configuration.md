# Configuration Design (Planned)

## Goals

- Single source of truth for all thresholds, word lists, patterns
- Versioned, schema-validated, editable without code changes
- Loadable by `measure.py`, `audit.py`, future `humanize_core.py`
- Per-genre overrides (general, academic, exam, creative, business, casual)

## File Structure

```
config/
├── schema.json                 # JSON Schema for validation
├── thresholds.json             # All numeric thresholds
├── vocab.json                  # Word/phrase lists
└── genres/
    ├── general.json            # Base (default)
    ├── academic.json           # Overrides for academic
    ├── exam.json               # Overrides for AP/SAT
    ├── creative.json
    ├── business.json
    └── casual.json
```

## thresholds.json

```json
{
  "$schema": "schema.json#",
  "version": "1.0.0",
  "min_words_for_verdict": 150,
  "pass_threshold": 0.6,
  "checks": {
    "sent_len_cv": { "min": 0.33, "description": "Sentence length variation (SD/mean)" },
    "short_sent_pct": { "min": 3.0, "description": "% sentences ≤8 words" },
    "long_sent_pct": { "min": 7.0, "description": "% sentences ≥30 words" },
    "avg_word_len": { "max": 5.5, "description": "Average word length (letters)" },
    "nominalizations_per1k": { "max": 55, "description": "Abstract nouns per 1000 words" },
    "importance_per1k": { "max": 6, "description": "Importance words per 1000 words" },
    "connector_open_per100": { "max": 10, "description": "Connector openers per 100 sentences" },
    "triplets_per1k": { "max": 8, "description": "Lists of three per 1000 words" },
    "para_len_cv": { "min": 0.25, "min_paragraphs": 3, "description": "Paragraph length variation" },
    "formula_conclusion": { "forbidden_openers": ["in conclusion", "to conclude", "in summary", "overall", "ultimately", "in the end", "all in all"] }
  },
  "academic_overrides": {
    "skip_checks": ["avg_word_len", "nominalizations_per1k", "connector_open_per100"],
    "short_sent_pct_min": 2.0
  }
}
```

## vocab.json

```json
{
  "$schema": "schema.json#",
  "version": "1.0.0",
  "importance_words": [
    "important", "importance", "crucial", "essential", "significant", "significance",
    "vital", "beneficial", "valuable", "foster", "fosters", "fostering",
    "enhance", "enhances", "enhancing"
  ],
  "ai_vocab_hard": [
    "delve", "delves", "delving", "tapestry", "testament", "pivotal", "crucial",
    "intricate", "intricacies", "meticulous", "meticulously", "vibrant",
    "garner", "garnered", "interplay", "foster", "fosters", "fostering",
    "enhance", "enhances", "enhancing", "showcase", "showcases", "showcasing",
    "underscore", "underscores", "underscoring", "emphasizing", "enduring",
    "bolstered", "boasts", "nestled", "groundbreaking", "renowned",
    "breathtaking", "indelible", "profound"
  ],
  "ai_vocab_soft": [
    "key", "landscape", "highlight", "highlights", "highlighting",
    "valuable", "rich", "stunning", "seamless", "seamlessly"
  ],
  "connectors": [
    "additionally", "moreover", "furthermore", "in conclusion", "overall",
    "ultimately", "in summary", "to conclude", "in addition", "consequently",
    "thus", "therefore", "for example", "for instance", "firstly", "secondly", "finally"
  ],
  "ai_connectors": [
    "additionally", "moreover", "furthermore", "in conclusion", "overall",
    "ultimately", "in summary", "to conclude"
  ],
  "formula_conclusion_openers": [
    "in conclusion", "to conclude", "in summary", "to sum up",
    "overall", "ultimately", "in the end", "all in all"
  ],
  "negative_parallelism_patterns": [
    "not only.*but", "not just", "isn't just", "it's not.*it's",
    "not.*, but", "no.*, no.*, (just|only)"
  ],
  "trailing_ing_patterns": [
    "highlighting", "underscoring", "emphasizing", "showcasing",
    "reflecting", "symbolizing", "contributing", "fostering",
    "ensuring", "cultivating", "demonstrating", "illustrating",
    "encompassing", "enhancing"
  ],
  "significance_claim_patterns": [
    "stands? as", "serves? as", "is a (testament|reminder)",
    "(vital|crucial|pivotal|significant|key) (role|moment)",
    "underscores? (its|the|their)", "highlights? (its|the|their)",
    "broader (movement|trend|context|history)", "evolving landscape"
  ],
  "promotional_patterns": [
    "(rich|diverse) (cultural )?(heritage|tapestry|array)",
    "in the heart of", "commitment to", "natural beauty"
  ],
  "vague_attribution_patterns": [
    "industry reports", "observers have", "experts (argue|say|agree)",
    "some critics", "several (sources|publications)"
  ],
  "notability_padding_patterns": [
    "(active|strong) (social media|digital) presence",
    "independent coverage",
    "featured in.*and other"
  ],
  "chatbot_leftover_patterns": [
    "i hope this", "certainly!", "of course!", "you're absolutely right",
    "let me know", "would you like", "here is a", "here's a",
    "is there anything else"
  ],
  "disclaimer_patterns": [
    "as of my last", "knowledge (cutoff|update)",
    "not widely (documented|available)",
    "based on (the )?available (information|sources)",
    "keeps? (a )?(low profile|personal details private)"
  ],
  "placeholder_patterns": [
    "\\[[A-Z][^\\]]{2,60}\\]", "20\\d\\d-XX-XX", "INSERT_", "PASTE_"
  ]
}
```

## Genre Override Files

### genres/academic.json
```json
{
  "extends": "general",
  "overrides": {
    "thresholds": {
      "skip_checks": ["avg_word_len", "nominalizations_per1k", "connector_open_per100"],
      "short_sent_pct_min": 2.0
    },
    "audit_skip_categories": [
      "trailing -ing commentary",
      "AI connector",
      "closing summary"
    ]
  }
}
```

### genres/exam.json
```json
{
  "extends": "academic",
  "overrides": {
    "thresholds": {
      "formula_conclusion": { "strict": true }
    }
  }
}
```

## Loading Code (to add to measure.py / audit.py)

```python
import json
from pathlib import Path
from jsonschema import validate

CONFIG_DIR = Path(__file__).parent.parent / "config"

def load_config(genre="general"):
    base = json.loads((CONFIG_DIR / "thresholds.json").read_text())
    vocab = json.loads((CONFIG_DIR / "vocab.json").read_text())
    
    if genre != "general":
        override_path = CONFIG_DIR / "genres" / f"{genre}.json"
        if override_path.exists():
            override = json.loads(override_path.read_text())
            # Deep merge logic here
            base = deep_merge(base, override.get("overrides", {}).get("thresholds", {}))
            vocab["audit_skip_categories"] = override.get("overrides", {}).get("audit_skip_categories", [])
    
    return base, vocab
```

## Schema Validation

- `schema.json` validates all config files on load
- CI step: `python -m jsonschema -i config/thresholds.json config/schema.json`
- Version field enables migration logic later

## Migration Path

1. Create config files with current hardcoded values
2. Update `measure.py` and `audit.py` to load config (with fallback to hardcoded)
3. Run tests — must pass identically
4. Remove hardcoded constants
5. Add `--config` flag for custom config path