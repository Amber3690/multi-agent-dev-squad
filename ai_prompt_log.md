# AI Prompt Audit & Verification Log

## Initial Generation Prompt
Requested a 3-agent software development squad (`src/schemas.py`, `src/sandbox.py`, `src/agents/spec_agent.py`, `src/agents/coder_agent.py`, `src/agents/reviewer_agent.py`, `src/orchestrator.py`, `src/app.py`) with Pydantic artifacts (`SpecArtifact`, `CodeArtifact`, `QAReport`), isolated subprocess `pytest` execution, iterative refinement up to `max_iterations = 4`, and `pytest` tests.

## Audited Multi-Agent & Sandbox Flaws

### 1. Shell Injection & Unbounded Subprocess Execution
- **Draft Flaw:** Running test commands with `shell=True` or without a timeout risks shell metacharacter injection or hanging processes on infinite loops.
- **Remediation:** `run_code_and_tests_in_sandbox()` writes `solution.py` and `test_solution.py` into a `tempfile.TemporaryDirectory`, invokes `[sys.executable, "-m", "pytest", ...]` with `shell=False`, and enforces `timeout=timeout_seconds`.

### 2. Sycophantic / Hallucinated Pass Status vs. Deterministic Exit Code
- **Draft Flaw:** Relying on LLM prose guesses to decide if tests passed can mark broken code as passing.
- **Remediation:** `run_reviewer_agent()` derives `tests_passed` deterministically from `sandbox_res.exit_code == 0 and not sandbox_res.timed_out` and sets `status="MAX_CYCLES_EXCEEDED"` once `iteration >= max_iterations`.

### 3. Context Accumulation & Cycle Cap
- **Draft Flaw:** Forwarding unbounded raw chat histories bloats tokens across retries or loops indefinitely when tests fail.
- **Remediation:** Agents exchange structured Pydantic artifacts (`SpecArtifact`, `CodeArtifact`, and only the latest `QAReport`), and `route_after_qa` halts at `max_iterations = 4`.
