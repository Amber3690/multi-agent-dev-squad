from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import sys
import tempfile


@dataclass
class SandboxExecutionResult:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False
    passed_count: int = 0
    failed_count: int = 0

    @property
    def combined_output(self) -> str:
        parts = []
        if self.stdout:
            parts.append(self.stdout.strip())
        if self.stderr:
            parts.append(self.stderr.strip())
        return "\n".join(parts).strip()


def _parse_pytest_counts(output: str) -> tuple[int, int]:
    passed_match = re.search(r"(\d+)\s+passed", output)
    failed_match = re.search(r"(\d+)\s+failed", output)
    passed = int(passed_match.group(1)) if passed_match else 0
    failed = int(failed_match.group(1)) if failed_match else 0
    return passed, failed


def run_code_and_tests_in_sandbox(
    implementation_code: str,
    test_code: str,
    timeout_seconds: int = 10,
) -> SandboxExecutionResult:
    with tempfile.TemporaryDirectory(prefix="squad_sandbox_") as tmp_dir:
        work_dir = Path(tmp_dir)
        sol_file = work_dir / "solution.py"
        test_file = work_dir / "test_solution.py"
        sol_file.write_text(implementation_code, encoding="utf-8")
        test_file.write_text(test_code, encoding="utf-8")

        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", str(test_file), "-q"],
                cwd=str(work_dir),
                shell=False,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
            merged = f"{proc.stdout}\n{proc.stderr}"
            passed, failed = _parse_pytest_counts(merged)
            if proc.returncode != 0 and failed == 0:
                failed = 1
            return SandboxExecutionResult(
                exit_code=proc.returncode,
                stdout=proc.stdout,
                stderr=proc.stderr,
                timed_out=False,
                passed_count=passed,
                failed_count=failed,
            )
        except subprocess.TimeoutExpired as exc:
            out_str = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err_str = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            return SandboxExecutionResult(
                exit_code=124,
                stdout=out_str,
                stderr=f"{err_str}\nExecution timed out after {timeout_seconds}s.".strip(),
                timed_out=True,
                passed_count=0,
                failed_count=1,
            )
