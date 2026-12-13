from src.orchestrator import run_squad_orchestration
from src.schemas import CodeArtifact, SpecArtifact


def test_clean_convergence_iteration_one():
    coder_calls = {"n": 0}

    def fake_spec_factory():
        class FakeSpecLLM:
            def with_structured_output(self, schema):
                class Runner:
                    def invoke(self, msgs):
                        return SpecArtifact(
                            feature_name="Adder",
                            requirements=["Add two numbers"],
                            test_cases=["Adds positive integers"],
                            interfaces="def add(a, b): ...",
                        )

                return Runner()

        return FakeSpecLLM()

    def fake_coder_factory():
        class FakeCoderLLM:
            def with_structured_output(self, schema):
                class Runner:
                    def invoke(self, msgs):
                        coder_calls["n"] += 1
                        return CodeArtifact(
                            implementation_code="def add(a, b):\n    return a + b\n",
                            test_code="from solution import add\n\ndef test_add():\n    assert add(1, 2) == 3\n",
                            iteration=coder_calls["n"],
                        )

                return Runner()

        return FakeCoderLLM()

    result = run_squad_orchestration(
        user_prompt="Create an adder function.",
        max_iterations=4,
        spec_llm_factory=fake_spec_factory,
        coder_llm_factory=fake_coder_factory,
    )
    assert result.status == "PASSED"
    assert result.iterations_completed == 1
    assert coder_calls["n"] == 1


def test_iteration_boundary_enforcement():
    def fake_spec_factory():
        class FakeSpecLLM:
            def with_structured_output(self, schema):
                class Runner:
                    def invoke(self, msgs):
                        return SpecArtifact(
                            feature_name="AlwaysFailing",
                            requirements=["Never passes in test"],
                            test_cases=["Deliberately fails"],
                            interfaces="def fail_fn(): ...",
                        )

                return Runner()

        return FakeSpecLLM()

    def fake_coder_factory():
        class FakeCoderLLM:
            def with_structured_output(self, schema):
                class Runner:
                    def invoke(self, msgs):
                        return CodeArtifact(
                            implementation_code="def fail_fn():\n    return False\n",
                            test_code="from solution import fail_fn\n\ndef test_always_fails():\n    assert fail_fn() is True\n",
                            iteration=1,
                        )

                return Runner()

        return FakeCoderLLM()

    result = run_squad_orchestration(
        user_prompt="Build something that keeps failing tests.",
        max_iterations=4,
        spec_llm_factory=fake_spec_factory,
        coder_llm_factory=fake_coder_factory,
    )
    assert result.iterations_completed == 4
    assert result.status == "MAX_CYCLES_EXCEEDED"
    assert result.latest_qa.tests_passed is False
