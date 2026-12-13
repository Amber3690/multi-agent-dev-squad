# 3-Agent Collaborative Software Development Squad & Iterative QA Convergence

## System Architecture & Collaboration Flow
User Request -> `spec_step` (`SpecArtifact`) -> `coder_step` (`CodeArtifact`) -> `qa_step` (`run_code_and_tests_in_sandbox` -> `QAReport`).
If `qa.status == "PASSED"` or `current_iteration >= max_iterations` (`4`), the graph terminates; otherwise it routes back to `coder_step` with the latest `QAReport`.

## Installation & Setup Instructions
- Python `3.11+` and `uv`
- Run `uv sync`
- Copy `.env.example` to `.env` and set `OPENAI_API_KEY` for live LLM runs

## Agent & Schema Specifications
- `SpecArtifact`: `feature_name`, `requirements`, `test_cases`, `interfaces`
- `CodeArtifact`: `implementation_code`, `test_code`, `iteration`
- `QAReport`: `tests_passed`, `total_tests`, `failed_tests`, `execution_output`, `review_feedback`, `status` (`"PASSED" | "NEEDS_REVISION" | "MAX_CYCLES_EXCEEDED"`)

Least-privilege context passing sends `SpecArtifact`, `CodeArtifact`, and only the latest `QAReport` rather than accumulating full raw transcripts.

## Sandbox Security Boundaries
`run_code_and_tests_in_sandbox()` executes `pytest` in a fresh `tempfile.TemporaryDirectory` using `shell=False` and a strict `timeout` (`10s` default), catching `subprocess.TimeoutExpired` and returning captured stdout, stderr, and exit codes.

## Execution Commands
- Launch Streamlit UI: `uv run streamlit run src/app.py`
- Run test suite: `uv run pytest -v`

## AI Audit Log Summary
See `ai_prompt_log.md` for details on non-shell sandbox timeouts, exit-code-grounded QA verdicts, and bounded refinement cycles (`max_iterations = 4`).
