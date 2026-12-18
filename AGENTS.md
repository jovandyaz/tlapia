# tlapia: agent instructions

AI claims intake (FNOL) and triage on Google Cloud for the Mexico/LatAm insurance market. Python agent built with Google ADK and Gemini on Vertex AI; Sensitive Data Protection for PII; Cloud Run; Terraform.

## Rules
- Truthfulness: no users, customers or traffic exist. Never imply adoption. Every metric (eval scores, latency, cost) comes from a run actually executed, with the command and date next to it. Datasets are synthetic and labeled as such.
- The agent recommends; it never pays, approves or closes a claim. Any "ready for payment" state requires human confirmation.
- PII never reaches the model, logs or traces in clear. A PII-leak eval with canary values gates CI and must stay at 0.
- Secrets: none in the repo. Runtime uses the service account identity (ADC / Workload Identity Federation); placeholders only in `.env.example`.
- Workflow: one branch per task, tests or evals first (TDD), lint + typecheck + tests green before a task is done. Conventional Commits, one line, English, no agent trailers.
- Cost: scale-to-zero only; `terraform apply` and any new paid resource need the owner's explicit OK.

## Commands
To be added with the scaffold (uv, ruff, pyright strict, pytest, adk).
