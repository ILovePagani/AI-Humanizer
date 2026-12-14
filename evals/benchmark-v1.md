# Benchmark v1 — dated results

Status: NOT YET RUN. No numbers below are measured yet. Fill this in from an
actual run; do not copy numbers from other projects or detectors' marketing.

## What this benchmark is

- Writing-quality tool validation. Passing the human-writing profile does not
  guarantee any AI detector will pass the output, and no detector is promised.
- Detectors tested manually (free web tiers, small subset) are listed with
  date and score. Turnitin is NOT tested: it has no public API.
- The local open detector (`scripts/local_detector.py`) is a regression
  signal only, not a commercial detector.

## Run provenance (fill per run)

| Field | Value |
|---|---|
| Date | TBD |
| Provider + model (rewrite) | TBD |
| Prompt version | rewrite-v1 |
| measure.py / audit.py config | skills/humanizer/config (commit TBD) |

## Results to fill

| Genre | N | Raw measure pass | Humanized measure pass | Raw audit flags | Humanized audit flags | Faithfulness failures | Blind naturalness (1-5) |
|---|---|---|---|---|---|---|---|
| academic | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| blog | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| creative | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| email | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| essay | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| social | 5 | TBD | TBD | TBD | TBD | TBD | TBD |

Manual free-detector checks (subset, 1 text per genre, raw vs humanized):

| Detector | Date | Text | Raw verdict/score | Humanized verdict/score |
|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD |

## Release gates (from plan)

- Humanized measure pass rate materially above raw baseline (report both).
- Audit flags reduced vs raw on every genre.
- Faithfulness failures at most 5% of outputs, each disclosed above.
- Owner blind naturalness at least 4.0/5 average on humanized outputs.
- Local detector distributions shift toward the human control
  (`tests/fixtures/rebuilt_automation.txt`), reported as distributions.
- `python -m pytest -q tests` green.
