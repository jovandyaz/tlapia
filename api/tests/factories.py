from datetime import date

from tlapia.domain.claim import (
    BoolField,
    ClaimExtraction,
    Currency,
    DateField,
    LossType,
    LossTypeField,
    Money,
    MoneyField,
    TextField,
)


def make_extraction() -> ClaimExtraction:
    return ClaimExtraction(
        policy_number=TextField(value="AUT-123456", confidence=0.9),
        loss_date=DateField(value=date(2026, 12, 1), confidence=0.8),
        loss_type=LossTypeField(value=LossType.AUTO_COLLISION, confidence=0.95),
        city=TextField(value="Querétaro", confidence=0.9),
        state=TextField(value="Querétaro", confidence=0.9),
        estimated_loss=MoneyField(
            value=Money(amount_minor=1_500_000, currency=Currency.MXN), confidence=0.7
        ),
        injuries=BoolField(value=False, confidence=0.9),
        police_report=BoolField(value=None, confidence=0.2),
        third_party_involved=BoolField(value=True, confidence=0.8),
        summary=TextField(value="Choque por alcance en avenida.", confidence=0.9),
    )
