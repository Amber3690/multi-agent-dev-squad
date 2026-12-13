from dataclasses import dataclass, field
from typing import Any, Callable, Literal
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from src.agents.coder_agent import run_coder_agent
from src.agents.reviewer_agent import run_reviewer_agent
from src.agents.spec_agent import run_spec_agent
from src.schemas import CodeArtifact, QAReport, SpecArtifact

MAX_REFINEMENT_CYCLES = 4


@dataclass
class SquadRunResult:
    spec: SpecArtifact
    latest_code: CodeArtifact
    latest_qa: QAReport
    iterations_completed: int
    status: Literal["PASSED", "NEEDS_REVISION", "MAX_CYCLES_EXCEEDED"]
    history: list[dict[str, Any]] = field(default_factory=list)


class _SquadGraphState(TypedDict):
    user_prompt: str
    max_iterations: int
    timeout_seconds: int
    inject_initial_bug: bool
    current_iteration: int
    spec: SpecArtifact | None
    current_code: CodeArtifact | None
    latest_qa: QAReport | None
    history: list[dict[str, Any]]


def run_squad_orchestration(
    user_prompt: str,
    max_iterations: int = MAX_REFINEMENT_CYCLES,
    timeout_seconds: int = 10,
    inject_initial_bug: bool = False,
    spec_llm_factory: Callable[[], Any] | None = None,
    coder_llm_factory: Callable[[], Any] | None = None,
) -> SquadRunResult:
    bounded_max = max(1, int(max_iterations))

    def spec_step(state: _SquadGraphState) -> dict[str, Any]:
        spec = run_spec_agent(state["user_prompt"], llm_factory=spec_llm_factory)
        return {"spec": spec}

    def coder_step(state: _SquadGraphState) -> dict[str, Any]:
        spec = state["spec"]
        assert spec is not None
        next_iter = int(state.get("current_iteration", 0)) + 1
        code = run_coder_agent(
            spec=spec,
            iteration=next_iter,
            previous_qa=state.get("latest_qa"),
            inject_initial_bug=bool(state.get("inject_initial_bug", False)),
            llm_factory=coder_llm_factory,
        )
        return {
            "current_iteration": next_iter,
            "current_code": code,
        }

    def qa_step(state: _SquadGraphState) -> dict[str, Any]:
        spec = state["spec"]
        code = state["current_code"]
        assert spec is not None and code is not None
        iter_num = int(state["current_iteration"])
        qa = run_reviewer_agent(
            spec=spec,
            code=code,
            iteration=iter_num,
            max_iterations=int(state["max_iterations"]),
            timeout_seconds=int(state["timeout_seconds"]),
        )
        entry = {
            "iteration": iter_num,
            "code": code.model_dump(),
            "qa": qa.model_dump(),
        }
        updated_history = [*list(state.get("history", [])), entry]
        return {
            "latest_qa": qa,
            "history": updated_history,
        }

    def route_after_qa(state: _SquadGraphState) -> Literal["coder_step", "__end__"]:
        qa = state.get("latest_qa")
        if qa is None:
            return "__end__"
        if qa.status == "PASSED":
            return "__end__"
        if int(state.get("current_iteration", 0)) >= int(state["max_iterations"]):
            return "__end__"
        return "coder_step"

    builder = StateGraph(_SquadGraphState)
    builder.add_node("spec_step", spec_step)
    builder.add_node("coder_step", coder_step)
    builder.add_node("qa_step", qa_step)

    builder.add_edge(START, "spec_step")
    builder.add_edge("spec_step", "coder_step")
    builder.add_edge("coder_step", "qa_step")
    builder.add_conditional_edges("qa_step", route_after_qa)

    compiled = builder.compile()
    final_state = compiled.invoke(
        {
            "user_prompt": user_prompt,
            "max_iterations": bounded_max,
            "timeout_seconds": timeout_seconds,
            "inject_initial_bug": inject_initial_bug,
            "current_iteration": 0,
            "spec": None,
            "current_code": None,
            "latest_qa": None,
            "history": [],
        }
    )

    final_spec = final_state["spec"]
    final_code = final_state["current_code"]
    final_qa = final_state["latest_qa"]
    assert final_spec is not None and final_code is not None and final_qa is not None

    return SquadRunResult(
        spec=final_spec,
        latest_code=final_code,
        latest_qa=final_qa,
        iterations_completed=int(final_state["current_iteration"]),
        status=final_qa.status,
        history=list(final_state.get("history", [])),
    )
