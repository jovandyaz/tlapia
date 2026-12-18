# ADR 0001: Single Cloud Run service with a deterministic ADK workflow

- Status: Accepted
- Date: 2026-12-18

## Context
Tlapia takes a first notice of loss (FNOL) from a policyholder: free text, photos and documents. It returns a structured claim, a coverage check, risk signals and a routing recommendation, and an adjuster confirms the result. The constraints are:
- Mexico/LatAm market, with `es-MX` and `en`.
- Personal data must never reach the model, logs or traces in clear.
- The service must cost close to nothing when idle.
- All data is synthetic.

The design follows Google's reference architecture [Single-agent AI system using ADK and Cloud Run](https://docs.cloud.google.com/architecture/single-agent-ai-system-adk-cloud-run). It also borrows the per-field confidence plus human correction pattern from [Automate utilization-review of health insurance claims using generative AI](https://docs.cloud.google.com/architecture/use-generative-ai-utilization-management).

## Decision
1. **One Cloud Run service** (scale to zero, max one instance) hosts the API, the UI's static build and the workflow.
2. **The workflow is a deterministic ADK 2.x graph, not an agent choosing tools.** The steps are de-identify → extract → validate → check coverage → risk signals → route. Google's [design-pattern guide](https://docs.cloud.google.com/architecture/choose-design-pattern-agentic-ai-system) recommends non-agentic solutions for predictable workloads. The LLM reads unstructured input (extraction, coverage reading). Validation, risk rules and routing are code.
3. **Gemini on Vertex AI with structured output** (Pydantic `output_schema`). The default model is `gemini-3.5-flash-lite`, and the model id is pinned rather than `*-latest`. Verified on 2026-12-18 that it is served from the `global` endpoint; `us-central1` returned 404.
4. **PII takes three paths.**
   - Structured identifiers come from form fields and never go to the model.
   - Free text is de-identified with Sensitive Data Protection, using custom infoTypes for RFC, INE and policy numbers; only `MEXICO_CURP_NUMBER` and `MEXICO_PASSPORT` are built in.
   - Images are redacted with SDP.
5. **Model Armor** screens prompts and responses through ADK's `ModelArmorPlugin`. Tool results are not screened by the plugin and need their own validation.
6. **Human in the loop is a claim state machine in Firestore**: `RECEIVED → EXTRACTED → TRIAGED → CONFIRMED | OVERRIDDEN`. The adjuster's decision is an authenticated request from the UI. The agent never pays, approves or closes a claim.
7. **Identity instead of keys.** The service account uses Application Default Credentials. Deploys go through Workload Identity Federation, and Identity-Aware Proxy protects the adjuster UI.
8. **Evals gate changes.**
   - Each PR runs a cheap smoke subset; the full set runs on demand.
   - Metrics: per-field accuracy, hallucination rate, per-locale accuracy, PII-leak count (must be 0), tokens and latency.

## Rejected alternatives
- **ADK tool confirmation for HITL.** Its [known limitations](https://adk.dev/tools-custom/confirmation/#known-limitations) exclude `DatabaseSessionService` and `VertexAiSessionService`. The adjuster acts later and is a different user.
- **Agent Runtime (Vertex AI Agent Engine).** It scales to zero, but it cannot host the UI and would be a second deployment.
- **Document AI.** Costs USD 30 per 1,000 pages. Gemini multimodal plus per-field confidence covers the synthetic documents.
- **RAG.** Synthetic policies fit in context. Vertex AI Search is the scale path.
- **Multi-agent, A2A/MCP, Pub/Sub intake.** No workload justifies them yet. Intake is idempotent and channel-agnostic, so WhatsApp can be added later.
- **An ADK Firestore session service.** It exists only for ADK Java. Each claim run uses an in-memory session, and Firestore holds the domain state.

## Consequences
- Cheap and simple to operate. Splitting the UI and the workflow into separate services is the next step under real load.
- No Gemini model processes data in a Mexico region. Data residency is a documented trade-off.
- A budget alert only notifies; it does not cap spend.
