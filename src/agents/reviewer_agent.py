from src.sandbox import run_code_and_tests_in_sandbox
from src.schemas import CodeArtifact, QAReport, SpecArtifact


def run_reviewer_agent(
    spec: SpecArtifact,
    code: CodeArtifact,
    iteration: int,
    max_iterations: int = 4,
    timeout_seconds: int = 10,
) -> QAReport:
    sandbox_res = run_code_and_tests_in_sandbox(
        implementation_code=code.implementation_code,
        test_code=code.test_code,
        timeout_seconds=timeout_seconds,
    )

    tests_passed = sandbox_res.exit_code == 0 and not sandbox_res.timed_out
    total_tests = max(
        sandbox_res.passed_count + sandbox_res.failed_count,
        1 if sandbox_res.exit_code != 0 else sandbox_res.passed_count,
    )

    if tests_passed:
        return QAReport(
            tests_passed=True,
            total_tests=total_tests,
            failed_tests=0,
            execution_output=sandbox_res.combined_output or "All sandboxed pytest checks passed.",
            review_feedback=[f"LGTM on iteration {iteration} for '{spec.feature_name}'."],
            status="PASSED",
        )

    feedback = [
        f"Pytest exited with code {sandbox_res.exit_code} on iteration {iteration}.",
        "Inspect failure trace and fix implementation/test logic before next cycle.",
    ]
    if sandbox_res.timed_out:
        feedback.append("Sandbox terminated due to execution timeout; eliminate unbounded loops.")

    next_status = "MAX_CYCLES_EXCEEDED" if iteration >= max_iterations else "NEEDS_REVISION"
    return QAReport(
        tests_passed=False,
        total_tests=total_tests,
        failed_tests=max(sandbox_res.failed_count, 1),
        execution_output=sandbox_res.combined_output or "Test execution failed with no output.",
        review_feedback=feedback,
        status=next_status,
    )
