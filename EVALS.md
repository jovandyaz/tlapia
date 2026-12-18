# Evals

Every number here comes from a run that was actually executed. The command, model, commit and date are listed with each result. The dataset is **synthetic**: no real people, policies or insurers.

## Extraction (M1)

**Dataset:** `api/evals/datasets/claims_v1.jsonl`. It has 26 synthetic first-notice-of-loss narratives: 13 in `es-MX` and 13 in `en`, auto and home losses in Mexican cities, with MXN and USD policies. The tags cover:
- relative dates, including ones that cannot be resolved ("hace unos días", "a few days ago"), whose gold answer is null;
- amounts written in words or with separators, and an amount in a currency other than the policy's;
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
- `uv run tlapia-eval --model <id> [--subset smoke]`: the smoke subset is 8 cases, 4 per locale, including the mixed-language ones.

Besides field scores, the report counts:
- **summary language**: whether the summary is written in the claim's locale (a stopword heuristic);
- **warnings**: `CURRENCY_DIFFERS_FROM_POLICY` (amount kept, flagged for the adjuster) and `CONFIDENT_NULL` (a null field with confidence above 0.5);
- **errored cases**: infrastructure failures such as a 429. They are listed per case and kept out of the accuracy numbers.
- `uv run pytest -m live`: two live checks.

### Baseline: 2026-12-18
`uv run tlapia-eval --model gemini-3.5-flash-lite` · commit `81a5d6b` · Vertex AI `global` endpoint · temperature 0 · raw result in `api/evals/results/2026-12-18-gemini-3.5-flash-lite-81a5d6b.json`

| Metric | Value |
|---|---|
| Overall field accuracy | 93.6% |
| Accuracy `es-MX` / `en` | 91.5% / 95.7% |
| Hallucination rate (fields whose gold answer is null) | 17.1% |
| Rejected extractions / errored cases | 0 / 0 of 26 |
| Summary in the claim's language | 100% |
| Warning `CURRENCY_DIFFERS_FROM_POLICY` | 1 (es13, the expected one) |
| Tokens in / out (whole run) | 38,597 / 7,407 |
| Latency p50 / p95 | 2,245 / 2,788 ms |
| Mean confidence when correct / wrong | 0.79 / 0.85 |

| Field | Accuracy |
|---|---|
| `policy_number`, `loss_date`, `loss_type`, `estimated_loss` | 100% |
| `city`, `state`, `police_report` | 96.2% |
| `injuries`, `third_party_involved` | 76.9% |

An earlier run the same day (commit `2b8e49f`, 24 cases, before the unresolvable-date and currency cases existed) scored 92.1% overall and 20.3% hallucination; its file is kept in `api/evals/results/`. A run at commit `a2400e6` lost one case to a Vertex 429 and was discarded; that failure is why errored cases are now excluded from accuracy.

### What the baseline says
- **The model reads the hard parts well:** dates (including relative ones, and returning null when they cannot be resolved), amounts in words or in another currency, policy numbers and loss types are all correct.
- **Boolean fields are where it invents values.** It answers `injuries` and `third_party_involved` when the narrative is silent; 12 of the 15 non-correct fields are hallucinated booleans. Downstream routing must not trust these fields until this improves.
- **Confidence is not calibrated; it is inverted.** Mean confidence is higher on wrong fields than on correct ones (0.85 vs 0.79), so it cannot drive auto-routing as it stands.
- **Some misses come from ambiguous gold labels, not the model.** For example, es03's city and state ("Ecatepec", Estado de México) and es10's third party. Those labels are reviewed before they become a regression gate.

### Known gaps
- No images or documents yet, and no PII path; both come in M2.
- 26 cases is small, so differences of a few points between runs are within noise.
