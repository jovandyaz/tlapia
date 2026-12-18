# M1: Bilingual claim extraction with evals first — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local ADK workflow that turns a synthetic FNOL narrative (es-MX or en) into a validated, structured claim with per-field confidence, measured by an eval harness that exists before the workflow.

**Architecture:** Python project in `api/`. Pure domain (Pydantic schemas, validation, scoring) has no SDK imports and is fully unit-tested offline. An `AdkClaimExtractor` adapter runs an ADK 2.x `Workflow` (`START → extract (LlmAgent, output_schema) → validate (code node)`) against Gemini on Vertex AI. The eval runner depends only on a `ClaimExtractor` protocol, so it scores both a fake and the live adapter. `web/` (React) arrives in M3; nothing frontend is built here.

**Tech Stack:** Python 3.13 (uv), google-adk 2.17.x, Pydantic v2, pytest + pytest-asyncio, ruff, pyright (strict), GitHub Actions. Gemini `gemini-3.5-flash-lite` on Vertex AI (project `tlapia-dev`).

**Spec:** `docs/adr/0001-architecture.md` (written in Task 1 from the approved architecture review of 2026-12-18).

## Global Constraints
- Python `3.13` pinned in `.python-version`. `google-adk>=2.17,<3`.
- Locales: exactly `es-MX` and `en`. Domain enums and field names are English and language-neutral; only free-text fields (`summary`) are written in the claim's locale.
- Money: integer minor units plus ISO 4217 code (`MXN`, `USD`). Never `float`.
- Public types: Pydantic v2 `frozen=True`, `strict=True`; pyright strict; no `Any` in public APIs.
- M1 extracts **no direct identifiers** (names, phone, email, CURP, RFC, addresses below city level). They arrive through structured form fields in M2 and never reach the model.
- Every dataset file starts with a `"_synthetic": true` marker. No real people, policies or insurers.
- Unit tests never call the network. Live calls are marked `@pytest.mark.live` and excluded by default.
- Every reported metric is written with its command, model id, date and git SHA.
- Branch `feat/tlapia-m1-extraction`. Conventional Commits, one line, English, no agent trailers.

## Review Focus
1. **Relative dates** ("el martes pasado", "yesterday") must resolve against `report_date`, never against today's clock. Expected: correct ISO date or `null` with confidence ≤ 0.5. Owned by Task 3 (validation) and Task 4 (dataset cases).
2. **Amount formats**: "$15,000", "15.000 pesos", "quince mil pesos", "15k" must parse to `1_500_000` MXN minor units. A currency the narrative does not state defaults to the policy currency, not to USD. Owned by Tasks 3 and 4.
3. **Missing information must stay missing.** No policy number in the text means `policy_number.value is None`, not an invented one; the scorer counts a hallucinated value as an error distinct from a miss. Owned by Task 5.
4. **Mixed-language narratives** (Spanglish, an English note inside a Spanish claim) keep the declared claim locale for `summary`. Owned by Task 4 (cases) and Task 6 (prompt).
5. **Model output that violates the schema or business rules** (future loss date, negative amount, confidence outside 0–1) is rejected by the `validate` node with a typed error, never passed through. Owned by Task 3.

---

### Task 1: Scaffold, tooling, CI and ADR 0001

**Files:**
- Create: `api/pyproject.toml`, `api/src/tlapia/__init__.py`, `api/tests/test_smoke.py`, `.python-version`, `.github/workflows/ci.yml`, `.env.example`, `docs/adr/0001-architecture.md`, `docs/adr/0002-react-ui-and-i18n.md`
- Modify: `AGENTS.md` (Commands section), `README.md` (repo layout)

**Interfaces:**
- Produces: package `tlapia` importable; commands `uv run pytest`, `uv run ruff check`, `uv run pyright` from `api/`.

- [x] **Step 1:** Write `tests/test_smoke.py::test_package_imports` asserting `tlapia.__version__ == "0.1.0"`; run `uv run pytest`, expect FAIL (module missing).
- [x] **Step 2:** `uv init --package` in `api/`; add deps `google-adk>=2.17,<3`, `pydantic>=2`; dev deps `pytest`, `pytest-asyncio`, `ruff`, `pyright`. Configure ruff (select `E,F,I,UP,B,SIM`), pyright `strict`, pytest `markers = live` and `addopts = -m "not live"`.
- [x] **Step 3:** Run `uv run pytest && uv run ruff check && uv run pyright`; expect PASS.
- [x] **Step 4:** `.env.example` with placeholders only: `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_PROJECT=tlapia-dev`, `GOOGLE_CLOUD_LOCATION=`, `TLAPIA_MODEL=gemini-3.5-flash-lite`. Location stays empty until Task 6 verifies which endpoint serves the model.
- [x] **Step 5:** CI: on PR, `uv sync --locked`, ruff, pyright, `pytest -m "not live"`. No cloud credentials in CI for M1.
- [x] **Step 6:** ADR 0001 records the approved architecture and its rejected alternatives (Agent Runtime, Document AI, RAG, multi-agent, Pub/Sub, ADK tool confirmation, HTMX), citing the official references. ADR 0002 records React (Vite + TS, static build served by FastAPI from the same Cloud Run service, typed client generated from OpenAPI) and i18n (`es-MX` default, `en`; UI strings in message catalogs; library chosen in M3 after checking current docs).
- [x] **Step 7:** Commit `chore: scaffold api project with tooling and ci` and `docs: add architecture and ui adrs`.

### Task 2: Domain schemas

**Files:**
- Create: `api/src/tlapia/domain/claim.py`, `api/tests/domain/test_claim.py`

**Interfaces:**
- Produces:
  - `Locale(StrEnum)`: `ES_MX="es-MX"`, `EN="en"`
  - `LossType(StrEnum)`: `AUTO_COLLISION`, `AUTO_THEFT`, `HOME_WATER_DAMAGE`, `HOME_FIRE`, `HOME_THEFT`, `OTHER`
  - `Currency(StrEnum)`: `MXN`, `USD`
  - `Money(amount_minor: int ≥ 0, currency: Currency)`
  - Confidence-carrying fields: `TextField(value: str | None, confidence: float)`, `DateField(value: date | None, ...)`, `BoolField`, `MoneyField`, `LossTypeField`; `confidence` constrained to `[0.0, 1.0]`
  - `ClaimExtraction(policy_number: TextField, loss_date: DateField, loss_type: LossTypeField, city: TextField, state: TextField, estimated_loss: MoneyField, injuries: BoolField, police_report: BoolField, third_party_involved: BoolField, summary: TextField)`
  - `ClaimInput(claim_id: str, locale: Locale, report_date: date, policy_currency: Currency, narrative: str)`

- [x] **Step 1:** Tests: `test_money_rejects_negative`, `test_confidence_out_of_range_rejected` (1.2 and -0.1 raise `ValidationError`), `test_claim_extraction_roundtrips_json`, `test_models_are_frozen`, `test_locale_values` (`{"es-MX", "en"}`).
- [x] **Step 2:** Run; expect FAIL.
- [x] **Step 3:** Implement in `domain/claim.py`.
- [x] **Step 4:** Run; expect PASS. Commit `feat: add claim domain schemas`.

### Task 3: Business validation

**Files:**
- Create: `api/src/tlapia/domain/validation.py`, `api/tests/domain/test_validation.py`

**Interfaces:**
- Consumes: Task 2 types.
- Produces: `validate_extraction(extraction: ClaimExtraction, claim: ClaimInput) -> ValidatedClaim | ExtractionRejected`, where `ExtractionRejected(reasons: tuple[RejectReason, ...])` and `RejectReason(StrEnum)`: `LOSS_DATE_AFTER_REPORT`, `LOSS_DATE_TOO_OLD` (> 365 days before `report_date`), `CURRENCY_MISMATCH`, `EMPTY_SUMMARY`. `ValidatedClaim` wraps the extraction plus `warnings: tuple[str, ...]`. Also `parse_amount(text: str) -> int | None` for the deterministic fallback used by the eval normalizer (digits with `,` or `.` thousands separators, `k`/`mil`).

- [x] **Step 1:** Tests: `test_future_loss_date_rejected`, `test_loss_date_older_than_a_year_rejected`, `test_currency_must_match_policy_currency`, `test_valid_extraction_passes`, and parametrized `test_parse_amount` with `("$15,000", 1_500_000)`, `("15.000 pesos", 1_500_000)`, `("15k", 1_500_000)`, `("15 mil", 1_500_000)`, `("sin monto", None)`.
- [x] **Step 2:** Run; expect FAIL.
- [x] **Step 3:** Implement. Number words ("quince mil") are the model's job, not the parser's; the parser covers digits only.
- [x] **Step 4:** Run; expect PASS. Commit `feat: validate extracted claims against business rules`.

### Task 4: Synthetic bilingual dataset

**Files:**
- Create: `api/evals/datasets/claims_v1.jsonl`, `api/src/tlapia/evals/dataset.py`, `api/tests/evals/test_dataset.py`

**Interfaces:**
- Produces: `EvalCase(input: ClaimInput, expected: ClaimExtraction, tags: frozenset[str])` and `load_cases(path: Path) -> tuple[EvalCase, ...]`. Expected confidences are ignored by scoring and set to `1.0`.

- [x] **Step 1:** Tests: `test_dataset_is_marked_synthetic` (first line `{"_synthetic": true, ...}`), `test_dataset_balance` (≥ 12 `es-MX` and ≥ 12 `en` cases), `test_required_tags_present` (each of `relative-date`, `amount-in-words`, `amount-separators`, `missing-policy`, `mixed-language`, `injury`, `non-claim-inquiry` appears at least once), `test_expected_values_pass_validation` (every gold case passes `validate_extraction`).
- [x] **Step 2:** Run; expect FAIL.
- [x] **Step 3:** Write 24 cases (12 es-MX, 12 en): auto and home losses, Mexican cities and states, MXN and USD policies. Gold `summary` is one sentence in the claim's locale.
- [x] **Step 4:** Run; expect PASS. Commit `test: add synthetic bilingual claims dataset`.

### Task 5: Eval harness (offline-first)

**Files:**
- Create: `api/src/tlapia/evals/scoring.py`, `api/src/tlapia/evals/runner.py`, `api/src/tlapia/ports.py`, `api/tests/evals/test_scoring.py`, `api/tests/evals/test_runner.py`

**Interfaces:**
- Consumes: Tasks 2–4.
- Produces:
  - `ClaimExtractor(Protocol)`: `async def extract(self, claim: ClaimInput) -> ExtractionResult`, where `ExtractionResult(extraction: ClaimExtraction | None, rejected: ExtractionRejected | None, input_tokens: int, output_tokens: int, latency_ms: int, model: str)`
  - `FieldOutcome(StrEnum)`: `CORRECT`, `MISS` (gold has a value, prediction None), `HALLUCINATION` (gold None, prediction has a value), `WRONG`
  - `score_case(expected: ClaimExtraction, predicted: ClaimExtraction) -> dict[str, FieldOutcome]`. Comparison: strings casefolded and accent-stripped; dates exact; money exact on `amount_minor` and `currency`; `summary` excluded from exact scoring (reported as non-empty and locale-matched only).
  - `run_eval(cases, extractor, *, subset: str | None) -> EvalReport` with per-field accuracy, hallucination rate, per-locale accuracy, rejection count, total tokens, p50/p95 latency, and mean confidence on correct vs. wrong fields.
  - CLI `tlapia-eval --model <id> [--subset smoke]` writing `evals/results/<UTC date>-<model>-<git sha>.json` and printing a markdown table. `smoke` is a fixed 8-case subset (4 per locale).

- [x] **Step 1:** Tests: `test_hallucinated_policy_number_scored_as_hallucination`, `test_missing_value_scored_as_miss`, `test_accent_and_case_insensitive_text_match` (`"Querétaro"` vs `"queretaro"` → CORRECT), `test_runner_with_fake_extractor_reports_perfect_scores` (fake returns gold → accuracy 1.0, hallucination 0.0), `test_runner_counts_rejections`, `test_report_includes_model_sha_and_date`.
- [x] **Step 2:** Run; expect FAIL.
- [x] **Step 3:** Implement. The runner calls the extractor with bounded concurrency (4).
- [x] **Step 4:** Run; expect PASS. Commit `feat: add offline-first eval harness`.

### Task 6: ADK extraction workflow on Vertex AI

**Files:**
- Create: `api/src/tlapia/agent/extraction.py`, `api/src/tlapia/agent/prompts.py`, `api/tests/agent/test_extraction_live.py`, `api/tests/agent/test_prompts.py`

**Interfaces:**
- Consumes: `ClaimExtractor`, `validate_extraction`, Task 2 types.
- Produces: `AdkClaimExtractor(model: str)` implementing `ClaimExtractor`; ADK `Workflow` named `claim_extraction` with edges `("START", extract_agent, validate_node)`. `extract_agent` is an `LlmAgent` with `output_schema=ClaimExtraction`; `validate_node` is a `@node` calling `validate_extraction`. One `InMemorySessionService` session per claim. Token counts come from the ADK event usage metadata.

- [x] **Step 1: Verify the live setup before writing code.** Read the current ADK pages (`adk.dev/graphs/`, `adk.dev/agents/llm-agents/`, `adk.dev/get-started/` for Vertex env vars), then make one `google-genai` call to `gemini-3.5-flash-lite` with `GOOGLE_CLOUD_LOCATION=global`, and with `us-central1` if `global` fails. Record which works in `.env.example` and ADR 0001. Cost: under USD 0.01.
- [x] **Step 2:** Offline tests in `test_prompts.py`: `test_prompt_states_report_date`, `test_prompt_requires_summary_in_claim_locale` (instruction for `es-MX` claims asks for Mexican Spanish), `test_prompt_forbids_inventing_values` (instruction tells the model to return null with low confidence when absent). Run; expect FAIL; implement `build_instruction(claim: ClaimInput) -> str`; expect PASS.
- [x] **Step 3:** Live tests (`@pytest.mark.live`): `test_extracts_simple_es_mx_collision` and `test_extracts_simple_en_water_damage` (loss_type and loss_date correct; `summary` language matches). Run `uv run pytest -m live`; expect FAIL (no adapter).
- [x] **Step 4:** Implement `AdkClaimExtractor` using the workflow API exactly as the docs read in Step 1 show.
- [x] **Step 5:** Run `uv run pytest -m live`; expect PASS. Run the full offline suite, ruff and pyright; expect PASS. Commit `feat: extract claims with an adk workflow on vertex ai`.

### Task 7: Baseline run and EVALS.md

**Files:**
- Create: `api/evals/results/<file from the run>.json`, `EVALS.md`
- Modify: `README.md` (status line), `AGENTS.md` (eval commands)

- [x] **Step 1:** Run `uv run tlapia-eval --model gemini-3.5-flash-lite` on all 24 cases. Expected cost: about USD 0.30 (review estimate of ~USD 0.011 per claim).
- [x] **Step 2:** Write `EVALS.md`: dataset (synthetic, 24 cases, 12 per locale), metrics and definitions, the baseline table copied from the run, command, date, model and SHA, and known gaps (no images and no PII path until M2).
- [x] **Step 3:** Verify with `verifying-change`; commit `docs: record m1 extraction baseline`; push, open the PR, and merge when review, CI and checks are green.

---

## Out of M1 (planned)
- M2: structured identifiers via form fields, SDP de-identification of text and images, custom infoTypes (RFC, INE, policy number), PII canary eval at 0.
- M3: coverage and risk nodes, routing table, Firestore claim state machine, React adjuster screen with i18n.
- M4: Terraform, Cloud Run, IAP, WIF deploy, Model Armor, tracing without PII.
