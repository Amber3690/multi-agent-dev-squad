import os
import textwrap
from typing import Any, Callable
from langchain_core.messages import HumanMessage, SystemMessage

from src.schemas import CodeArtifact, QAReport, SpecArtifact

CODER_SYSTEM_PROMPT = (
    "You are the Coder Agent in a 3-agent software engineering squad. "
    "Given a SpecArtifact and optional latest QAReport critique, output a CodeArtifact "
    "containing clean, self-contained `implementation_code` (for solution.py) and "
    "`test_code` (for test_solution.py importing from solution). "
    "Address any failed tests or review feedback directly."
)


def _token_bucket_code(buggy_first_pass: bool = False) -> tuple[str, str]:
    if buggy_first_pass:
        impl = textwrap.dedent(
            """
            import threading
            import time


            class TokenBucket:
                def __init__(self, capacity: float, refill_rate: float) -> None:
                    if capacity <= 0 or refill_rate <= 0:
                        raise ValueError("capacity and refill_rate must be positive")
                    self.capacity = float(capacity)
                    self.refill_rate = float(refill_rate)
                    self._tokens = float(capacity)
                    self._last_ns = time.monotonic_ns()
                    self._lock = threading.Lock()

                def consume(self, tokens: float = 1.0) -> bool:
                    if tokens <= 0:
                        raise ValueError("tokens must be positive")
                    with self._lock:
                        if self._tokens >= tokens:
                            self._tokens -= float(tokens)
                            return True
                        return False

                def available_tokens(self) -> float:
                    with self._lock:
                        return self._tokens
            """
        ).strip()
    else:
        impl = textwrap.dedent(
            """
            import threading
            import time


            class TokenBucket:
                def __init__(self, capacity: float, refill_rate: float) -> None:
                    if capacity <= 0 or refill_rate <= 0:
                        raise ValueError("capacity and refill_rate must be positive")
                    self.capacity = float(capacity)
                    self.refill_rate = float(refill_rate)
                    self._tokens = float(capacity)
                    self._last_ns = time.monotonic_ns()
                    self._lock = threading.Lock()

                def _refill_locked(self, now_ns: int) -> None:
                    if now_ns > self._last_ns:
                        elapsed_sec = (now_ns - self._last_ns) / 1_000_000_000.0
                        self._tokens = min(self.capacity, self._tokens + elapsed_sec * self.refill_rate)
                        self._last_ns = now_ns

                def consume(self, tokens: float = 1.0) -> bool:
                    if tokens <= 0:
                        raise ValueError("tokens must be positive")
                    with self._lock:
                        self._refill_locked(time.monotonic_ns())
                        if self._tokens >= tokens:
                            self._tokens -= float(tokens)
                            return True
                        return False

                def available_tokens(self) -> float:
                    with self._lock:
                        self._refill_locked(time.monotonic_ns())
                        return self._tokens
            """
        ).strip()

    tests = textwrap.dedent(
        """
        import time
        import pytest
        from solution import TokenBucket


        def test_burst_and_rejection():
            bucket = TokenBucket(capacity=5.0, refill_rate=2.0)
            assert bucket.consume(3.0) is True
            assert bucket.consume(2.0) is True
            assert bucket.consume(1.0) is False


        def test_refill_over_time():
            bucket = TokenBucket(capacity=5.0, refill_rate=20.0)
            assert bucket.consume(5.0) is True
            time.sleep(0.12)
            assert bucket.consume(2.0) is True


        def test_invalid_arguments():
            with pytest.raises(ValueError):
                TokenBucket(capacity=0, refill_rate=1.0)
            bucket = TokenBucket(capacity=3.0, refill_rate=1.0)
            with pytest.raises(ValueError):
                bucket.consume(0)
        """
    ).strip()
    return impl, tests


def _fallback_code(
    spec: SpecArtifact,
    iteration: int,
    previous_qa: QAReport | None,
    inject_initial_bug: bool,
) -> CodeArtifact:
    should_inject = inject_initial_bug and iteration == 1 and previous_qa is None
    if "bucket" in spec.feature_name.lower() or "tokenbucket" in spec.interfaces.lower():
        impl, tests = _token_bucket_code(buggy_first_pass=should_inject)
        return CodeArtifact(implementation_code=impl, test_code=tests, iteration=iteration)

    impl = textwrap.dedent(
        """
        def solve(value):
            if value is None:
                raise ValueError("value cannot be None")
            return value
        """
    ).strip()
    tests = textwrap.dedent(
        """
        import pytest
        from solution import solve


        def test_solve_valid():
            assert solve(42) == 42


        def test_solve_invalid():
            with pytest.raises(ValueError):
                solve(None)
        """
    ).strip()
    return CodeArtifact(implementation_code=impl, test_code=tests, iteration=iteration)


def run_coder_agent(
    spec: SpecArtifact,
    iteration: int,
    previous_qa: QAReport | None = None,
    inject_initial_bug: bool = False,
    llm_factory: Callable[[], Any] | None = None,
) -> CodeArtifact:
    api_key = os.getenv("OPENAI_API_KEY")
    if llm_factory is None and (
        not api_key or api_key == "your_openai_key" or api_key.startswith("sk-test")
    ):
        return _fallback_code(spec, iteration, previous_qa, inject_initial_bug)

    try:
        if llm_factory is not None:
            model = llm_factory()
        else:
            from langchain_openai import ChatOpenAI

            model = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, api_key=api_key)

        feedback_block = (
            f"Latest QA Failure Report:\n{previous_qa.model_dump_json(indent=2)}"
            if previous_qa is not None
            else "No prior QA failures; generate initial implementation and pytest suite."
        )
        structured = model.with_structured_output(CodeArtifact)
        raw = structured.invoke(
            [
                SystemMessage(content=CODER_SYSTEM_PROMPT),
                HumanMessage(
                    content=(
                        f"Iteration: {iteration}\n"
                        f"SpecArtifact:\n{spec.model_dump_json(indent=2)}\n\n"
                        f"{feedback_block}"
                    )
                ),
            ]
        )
        artifact = raw if isinstance(raw, CodeArtifact) else CodeArtifact.model_validate(raw)
        artifact.iteration = iteration
        return artifact
    except Exception:
        return _fallback_code(spec, iteration, previous_qa, inject_initial_bug)
