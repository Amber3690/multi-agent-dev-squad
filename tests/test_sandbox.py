from src.sandbox import run_code_and_tests_in_sandbox


def test_passing_execution():
    impl = "def add(a: int, b: int) -> int:\n    return a + b\n"
    tests = "from solution import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"
    res = run_code_and_tests_in_sandbox(impl, tests, timeout_seconds=10)
    assert res.exit_code == 0
    assert res.timed_out is False
    assert res.passed_count >= 1


def test_failing_assertion_capture():
    impl = "def broken() -> int:\n    return 1\n"
    tests = "from solution import broken\n\ndef test_fail():\n    assert broken() == 2\n"
    res = run_code_and_tests_in_sandbox(impl, tests, timeout_seconds=10)
    assert res.exit_code != 0
    assert "AssertionError" in res.combined_output
    assert res.failed_count >= 1


def test_infinite_loop_timeout():
    impl = "def hang() -> None:\n    while True:\n        pass\n"
    tests = "from solution import hang\n\ndef test_hang():\n    hang()\n"
    res = run_code_and_tests_in_sandbox(impl, tests, timeout_seconds=1)
    assert res.timed_out is True
    assert res.exit_code != 0
