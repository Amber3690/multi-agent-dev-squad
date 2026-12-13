import os
from typing import Any, Callable
from langchain_core.messages import HumanMessage, SystemMessage

from src.schemas import SpecArtifact

SPEC_SYSTEM_PROMPT = (
    "You are the Product Spec Agent in a 3-agent software engineering squad. "
    "Translate the user request into a concise, deterministic technical specification: "
    "feature_name, requirements (list of concise engineering & concurrency invariants), "
    "test_cases (list of unit test scenarios), and interfaces (clean class/function signatures)."
)


def _fallback_spec(prompt: str) -> SpecArtifact:
    lower = prompt.lower()
    if "token bucket" in lower or "rate limit" in lower or "rate-limit" in lower:
        return SpecArtifact(
            feature_name="Thread-Safe Token Bucket Rate Limiter",
            requirements=[
                "Track tokens with high-resolution monotonic microsecond timing (time.monotonic_ns).",
                "Protect token consumption and refill mutations with a threading.Lock.",
                "Support burst capacity up to capacity and continuous refill at rate_per_sec.",
                "Reject non-positive capacity, refill rate, or requested token counts with ValueError.",
            ],
            test_cases=[
                "Burst consumption up to capacity succeeds and subsequent excess request fails until refilled.",
                "Elapsed time advances tokens proportionally to rate_per_sec without exceeding capacity.",
                "Concurrent threads calling consume() never over-allocate tokens past capacity.",
                "Invalid capacity, refill rate, or token request raises ValueError.",
            ],
            interfaces=(
                "class TokenBucket:\n"
                "    def __init__(self, capacity: float, refill_rate: float) -> None: ...\n"
                "    def consume(self, tokens: float = 1.0) -> bool: ...\n"
                "    def available_tokens(self) -> float: ..."
            ),
        )

    return SpecArtifact(
        feature_name="Requested Python Module",
        requirements=[
            f"Implement clean, deterministic behavior for: {prompt.strip()}",
            "Validate inputs and raise clear exceptions on invalid arguments.",
            "Keep module self-contained and compatible with pytest.",
        ],
        test_cases=[
            "Nominal execution returns expected output.",
            "Boundary and invalid inputs are handled cleanly.",
        ],
        interfaces="def solve(value):\n    ...",
    )


def run_spec_agent(
    user_prompt: str,
    llm_factory: Callable[[], Any] | None = None,
) -> SpecArtifact:
    api_key = os.getenv("OPENAI_API_KEY")
    if llm_factory is None and (
        not api_key or api_key == "your_openai_key" or api_key.startswith("sk-test")
    ):
        return _fallback_spec(user_prompt)

    try:
        if llm_factory is not None:
            model = llm_factory()
        else:
            from langchain_openai import ChatOpenAI

            model = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, api_key=api_key)

        structured = model.with_structured_output(SpecArtifact)
        result = structured.invoke(
            [
                SystemMessage(content=SPEC_SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ]
        )
        if isinstance(result, SpecArtifact):
            return result
        return SpecArtifact.model_validate(result)
    except Exception:
        return _fallback_spec(user_prompt)
