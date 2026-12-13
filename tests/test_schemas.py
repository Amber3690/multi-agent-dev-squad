import pytest
from pydantic import ValidationError

from src.schemas import CodeArtifact, QAReport, SpecArtifact


def test_schema_serialization_and_validation():
    spec = SpecArtifact(
        feature_name="TokenBucket",
        requirements=["Thread-safe consume", "Monotonic refill"],
        test_cases=["Burst test", "Refill test"],
        interfaces="class TokenBucket: ...",
    )
    code = CodeArtifact(
        implementation_code="class TokenBucket:\n    pass\n",
        test_code="def test_ok():\n    assert True\n",
        iteration=1,
    )
    qa = QAReport(
        tests_passed=True,
        total_tests=1,
        failed_tests=0,
        execution_output="1 passed",
        review_feedback=["LGTM"],
        status="PASSED",
    )
    assert spec.model_dump()["feature_name"] == "TokenBucket"
    assert code.iteration == 1
    assert qa.status == "PASSED"

    with pytest.raises(ValidationError):
        CodeArtifact(implementation_code="", test_code="def test_ok(): pass", iteration=1)

    with pytest.raises(ValidationError):
        QAReport(tests_passed=True, status="INVALID_STATUS")
