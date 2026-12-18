# tlapia: agent instructions

AI claims intake (FNOL) and triage on Google Cloud for the Mexico/LatAm insurance market. Python agent built with Google ADK and Gemini on Vertex AI; Sensitive Data Protection for PII; Cloud Run; Terraform.

## Rules
- Truthfulness: no users, customers or traffic exist. Never imply adoption. Every metric (eval scores, latency, cost) comes from a run actually executed, with the command and date next to it. Datasets are synthetic and labeled as such.
- The agent recommends; it never pays, approves or closes a claim. Any "ready for payment" state requires human confirmation.
- PII never reaches the model, logs or traces in clear. A PII-leak eval with canary values gates CI and must stay at 0.
- Secrets: none in the repo. Runtime uses the service account identity (ADC / Workload Identity Federation); placeholders only in `.env.example`.
- Workflow: one branch per task, tests or evals first (TDD), lint + typecheck + tests green before a task is done. Conventional Commits, one line, English, no agent trailers.
- Cost: scale-to-zero only; `terraform apply` and any new paid resource need the owner's explicit OK.

## Layout
- `api/`: Python package `tlapia` (uv, Python 3.13). `web/` (React, ADR 0002) arrives in M3.
- `docs/adr/`: decisions (read 0001 first). `docs/plans/`: milestone plans; tick steps as they land.

## Commands (run from `api/`)
- `uv sync`: install.
- `uv run ruff check && uv run ruff format --check && uv run pyright && uv run pytest`: the CI gate (offline; `live` tests excluded).
- `uv run pytest -m live`: calls Vertex AI (costs money, needs `gcloud auth application-default login` and `../.env` from `.env.example`).
- `uv run tlapia-eval --model gemini-3.5-flash-lite [--subset smoke]`: live eval; writes `evals/results/` and its numbers go to `EVALS.md` with command, commit and date.
