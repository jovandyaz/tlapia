# Tlapia

AI-assisted first notice of loss (FNOL) and claims triage for insurers in Mexico and Latin America, built on Google Cloud (ADK, Gemini on Vertex AI, Sensitive Data Protection, Cloud Run).

> **Status:** early development (M1: bilingual claim extraction with evals, see [EVALS.md](EVALS.md)). Not in production, no customers. All claims, policies and people in this repo are **synthetic**.

## What it does (planned)
A policyholder reports a loss with text, photos and documents. Tlapia:
1. de-identifies personal data before any model sees it;
2. extracts a structured claim;
3. checks it against the policy's coverage;
4. flags risk signals;
5. routes it to fast-track or human review.

It only recommends. A human adjuster confirms every decision, and Tlapia never pays or approves a claim by itself.

## Repository
- `api/`: Python service (ADK workflow, domain, evals).
- `docs/adr/`: architecture decisions. `docs/plans/`: milestone plans.

## The name
*Tlapia* is Nahuatl for "the one who guards something" (Alonso de Molina, *Vocabulario en lengua castellana y mexicana*, 1571; normalized spelling *tlapiya*, "to care for, to watch over", per the UNAM *Gran Diccionario Náhuatl*).

## License
MIT
