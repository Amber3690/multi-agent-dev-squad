from dotenv import load_dotenv
import streamlit as st

from src.orchestrator import MAX_REFINEMENT_CYCLES, SquadRunResult, run_squad_orchestration

load_dotenv()

st.set_page_config(
    page_title="3-Agent Dev Squad & Iterative QA Workbench",
    layout="wide",
)

if "squad_result" not in st.session_state:
    st.session_state.squad_result = None

st.title("3-Agent Collaborative Software Development Squad & Iterative QA")
st.caption(
    "Spec Agent -> Coder Agent -> Sandboxed Pytest Runner & Reviewer/QA Agent (Max Cycles = 4)"
)

default_req = (
    "Build a robust Python rate-limiting class using the Token Bucket algorithm with "
    "thread-safety, microsecond precision, burst allowance, and refill rate calculation."
)

req_input = st.text_area("Product / Engineering Request", value=default_req, height=95)
c1, c2, c3 = st.columns([1.2, 1.0, 1.0])
with c1:
    inject_bug = st.checkbox(
        "Adversarial Bug Injection Toggle (Sabotage Iteration 1)",
        value=False,
        help="Injects a missing refill bug on iteration 1 so QA catches it and the Coder self-corrects on iteration 2.",
    )
with c2:
    run_btn = st.button("Run Squad Loop", type="primary")
with c3:
    st.caption(f"Iteration Cap: {MAX_REFINEMENT_CYCLES} cycles | Sandbox Timeout: 10s")

if run_btn and req_input.strip():
    with st.spinner("Orchestrating Spec -> Coder -> QA sandbox loop..."):
        st.session_state.squad_result = run_squad_orchestration(
            user_prompt=req_input.strip(),
            max_iterations=MAX_REFINEMENT_CYCLES,
            timeout_seconds=10,
            inject_initial_bug=inject_bug,
        )

res: SquadRunResult | None = st.session_state.squad_result
if res is not None:
    badge_map = {
        "PASSED": "GREEN - CONVERGED (ALL TESTS PASS)",
        "MAX_CYCLES_EXCEEDED": "RED - TERMINATED (MAX CYCLES)",
        "NEEDS_REVISION": "YELLOW - IN PROGRESS",
    }
    m1, m2, m3 = st.columns(3)
    m1.metric("Iteration", f"{res.iterations_completed} / {MAX_REFINEMENT_CYCLES}")
    m2.metric("Convergence Status", badge_map.get(res.status, res.status))
    m3.metric("Tests Passed", f"{res.latest_qa.total_tests - res.latest_qa.failed_tests} / {res.latest_qa.total_tests}")

    tab_spec, tab_coder, tab_qa, tab_hist = st.tabs(
        ["Spec Board", "Coder Terminal", "QA Test Runner Console", "Iteration History"]
    )

    with tab_spec:
        st.subheader(res.spec.feature_name)
        st.markdown("**Requirements & Invariants:**")
        for r in res.spec.requirements:
            st.markdown(f"- {r}")
        st.markdown("**Acceptance / Test Scenarios:**")
        for tc in res.spec.test_cases:
            st.markdown(f"- {tc}")
        st.markdown("**Interfaces:**")
        st.code(res.spec.interfaces, language="python")

    with tab_coder:
        st.markdown(f"**Iteration {res.latest_code.iteration} — `solution.py`**")
        st.code(res.latest_code.implementation_code, language="python")
        st.markdown(f"**Iteration {res.latest_code.iteration} — `test_solution.py`**")
        st.code(res.latest_code.test_code, language="python")

    with tab_qa:
        st.markdown(f"**QA Status:** `{res.latest_qa.status}` | **tests_passed:** `{res.latest_qa.tests_passed}`")
        st.markdown("**Review Feedback:**")
        for fb in res.latest_qa.review_feedback:
            st.markdown(f"- {fb}")
        st.markdown("**Sandboxed Pytest Output:**")
        st.code(res.latest_qa.execution_output, language="text")

    with tab_hist:
        for item in res.history:
            with st.expander(f"Iteration {item['iteration']} — QA Status: {item['qa']['status']}", expanded=False):
                st.json(item["qa"])
