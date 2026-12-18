"""Instructions for the extraction step. Code validates afterwards; the prompt only guides."""

from tlapia.domain.claim import ClaimInput, Locale

_SUMMARY_LANGUAGE = {
    Locale.ES_MX: "Mexican Spanish (español de México)",
    Locale.EN: "English",
}


def build_instruction(claim: ClaimInput) -> str:
    language = _SUMMARY_LANGUAGE[claim.locale]
    return f"""You read a first notice of loss (FNOL) sent by an insurance policyholder and \
return a structured claim. The narrative may mix Spanish and English.

Context:
- Report date: {claim.report_date.isoformat()}. Resolve relative dates ("ayer", "el martes \
pasado", "last Sunday", "two days ago") against this date, never against today.
- Policy currency: {claim.policy_currency.value}.

Rules:
- Never invent values. If the narrative does not state a field, return null for its value \
with a confidence of 0.3 or lower.
- confidence is your probability (0.0 to 1.0) that the value is correct.
- policy_number: copy it exactly as written.
- estimated_loss: an integer amount in minor units (cents), so 15,000 pesos is 1500000. \
Read amounts written in words. Use the policy currency unless the narrative states another one.
- city and state: use the official Spanish names of Mexican places (for example \
"Ciudad de México" for Mexico City, "Nuevo León", "Querétaro").
- loss_type: AUTO_COLLISION (any impact to a vehicle), AUTO_THEFT (theft of a vehicle or its \
parts), HOME_WATER_DAMAGE, HOME_FIRE, HOME_THEFT, or OTHER (including questions where no loss \
has happened; then loss_date, city, state and estimated_loss are null).
- injuries, police_report, third_party_involved: true or false only when the narrative says \
so; otherwise null.
- summary: one sentence written in {language}, without names, phone numbers or addresses.
- Do not extract names, contact details or government identifiers.
"""
