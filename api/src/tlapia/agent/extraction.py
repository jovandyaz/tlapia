"""ADK adapter: a deterministic two-node workflow (extract with Gemini → validate in code)."""

import time
import uuid

from google.adk import Agent, Event, Workflow
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from tlapia.agent.prompts import build_instruction
from tlapia.domain.claim import ClaimExtraction, ClaimInput
from tlapia.domain.validation import ExtractionRejected, ValidatedClaim, validate_model_output
from tlapia.ports import ExtractionResult

APP_NAME = "tlapia"
USER_ID = "fnol-intake"


class AdkClaimExtractor:
    """Runs one workflow per claim with an in-memory session (ADR 0001)."""

    def __init__(self, model: str) -> None:
        self._model = model
        self._sessions = InMemorySessionService()

    async def extract(self, claim: ClaimInput) -> ExtractionResult:
        outcome: list[ValidatedClaim | ExtractionRejected] = []

        def validate(node_input: object) -> Event:
            result = validate_model_output(node_input, claim)
            outcome.append(result)
            status = "validated" if isinstance(result, ValidatedClaim) else "rejected"
            return Event(output={"status": status})

        extract_agent = Agent(
            name="extract_claim",
            model=self._model,
            instruction=build_instruction(claim),
            output_schema=ClaimExtraction,
            generate_content_config=types.GenerateContentConfig(temperature=0.0),
        )
        workflow = Workflow(name="claim_extraction", edges=[("START", extract_agent, validate)])
        runner = Runner(app_name=APP_NAME, node=workflow, session_service=self._sessions)
        session = await self._sessions.create_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=f"{claim.claim_id}-{uuid.uuid4().hex}"
        )
        message = types.Content(role="user", parts=[types.Part(text=claim.narrative)])

        input_tokens = output_tokens = 0
        started = time.perf_counter()
        async for event in runner.run_async(
            user_id=USER_ID, session_id=session.id, new_message=message
        ):
            usage = event.usage_metadata
            if usage is not None:
                input_tokens += usage.prompt_token_count or 0
                output_tokens += usage.candidates_token_count or 0
        latency_ms = int((time.perf_counter() - started) * 1000)
        await self._sessions.delete_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=session.id
        )

        result = outcome[0] if outcome else None
        return ExtractionResult(
            extraction=result.extraction if isinstance(result, ValidatedClaim) else None,
            rejected=result if isinstance(result, ExtractionRejected) else None,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            model=self._model,
        )
