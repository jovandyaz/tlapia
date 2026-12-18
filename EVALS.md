# Evals

Every number here comes from a run that was actually executed. The command, model, commit and date are listed with each result. The dataset is **synthetic**: no real people, policies or insurers.

## Extraction (M1)

**Dataset:** `api/evals/datasets/claims_v1.jsonl`. It has 24 synthetic first-notice-of-loss narratives: 12 in `es-MX` and 12 in `en`, auto and home losses in Mexican cities, with MXN and USD policies. The tags cover:
- relative dates;
- amounts written in words or with separators;
- a missing policy number;
- mixed Spanish and English;
- injuries;
- questions where no loss happened.

**Metrics** (`api/src/tlapia/evals/scoring.py`). Each of nine fields is scored as one of:
- `CORRECT`;
- `MISS`: the gold answer has a value and the model returned null;
- `WRONG`: a different value;
- `HALLUCINATION`: the gold answer is null and the model returned a value.

The free-text `summary` is not scored exactly. Text comparison ignores case and accents. The **hallucination rate** is computed only over fields whose gold answer is null.

**Commands** (from `api/`):
- `uv run tlapia-eval --model <id> [--subset smoke]`: the smoke subset is 8 cases, 4 per locale.
- `uv run pytest -m live`: two live checks.

### Baseline: 2026-12-18
`uv run tlapia-eval --model gemini-3.5-flash-lite` · commit `2b8e49f` · Vertex AI `global` endpoint · temperature 0 · raw result in `api/evals/results/2026-12-18-gemini-3.5-flash-lite-2b8e49f.json`

| Metric | Value |
|---|---|
| Overall field accuracy | 92.1% |
| Accuracy `es-MX` / `en` | 90.7% / 93.5% |
| Hallucination rate (fields whose gold answer is null) | 20.3% |
| Rejected extractions | 0 of 24 |
| Tokens in / out (whole run) | 35,636 / 7,056 |
| Latency p50 / p95 | 2,415 / 2,630 ms |
| Mean confidence when correct / wrong | 0.82 / 0.79 |

| Field | Accuracy |
|---|---|
| `policy_number`, `loss_date`, `loss_type`, `estimated_loss` | 100% |
| `city` | 95.8% |
| `police_report` | 95.8% |
| `state` | 91.7% |
| `injuries` | 75.0% |
| `third_party_involved` | 70.8% |

### What the baseline says
- **The model reads the hard parts well:** dates (including relative ones), amounts in words or with separators, policy numbers and loss types are all correct.
- **Boolean fields are where it invents values.** It answers `injuries` and `third_party_involved` when the narrative is silent; 13 of the 17 non-correct fields are hallucinated booleans. Downstream routing must not trust these fields until this improves.
- **Confidence is not calibrated yet.** Mean confidence is almost the same on correct and wrong fields (0.82 vs 0.79), so it cannot drive auto-routing as it stands.
- **Some misses come from ambiguous gold labels, not the model.** For example, es03's city ("Ecatepec") and en04's state ("Mexico City"). Those labels are reviewed before they become a regression gate.

### Known gaps
- No images or documents yet, and no PII path; both come in M2.
- 24 cases is small, so differences of a few points between runs are within noise.
