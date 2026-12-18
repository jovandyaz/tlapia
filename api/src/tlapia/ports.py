"""Boundaries between the domain and adapters (ADK, Vertex AI)."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from tlapia.domain.claim import ClaimExtraction, ClaimInput
from tlapia.domain.validation import ExtractionRejected


class ExtractionResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    extraction: ClaimExtraction | None
    rejected: ExtractionRejected | None
    input_tokens: int
    output_tokens: int
    latency_ms: int
    model: str


class ClaimExtractor(Protocol):
    async def extract(self, claim: ClaimInput) -> ExtractionResult: ...
