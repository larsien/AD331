import ast
import re
import subprocess
from collections.abc import Callable

from src.sandbox import Execution, SandboxError, run_tests
from src.schemas import CodeArtifact, QAReport

FORBIDDEN_IMPORTS = {"ctypes", "socket", "subprocess", "multiprocessing", "importlib"}
FORBIDDEN_CALLS = {
    "exec", "eval", "__import__", "system", "popen", "_exit", "exit",
    "skip", "skipif", "xfail",
}
SUMMARY = re.compile(r"^=+ (?P<counts>\d+ .+? in [\d.]+s) =+$", re.MULTILINE)


def review(artifact: CodeArtifact, runner: Callable[[CodeArtifact], Execution] = run_tests) -> QAReport:
    feedback = []
    for name, source in (
        ("solution.py", artifact.implementation_code), ("test_solution.py", artifact.test_code),
    ):
        try:
            tree = ast.parse(source, filename=name)
        except SyntaxError as exc:
            feedback.append(f"{name} line {exc.lineno}: {exc.msg}.")
            continue
        except RecursionError:
            feedback.append(f"{name} line 1: syntax is too deeply nested to review.")
            continue
        nodes = list(ast.walk(tree))
        for node in nodes:
            if isinstance(node, ast.Import) and any(
                item.name.split(".")[0] in FORBIDDEN_IMPORTS for item in node.names
            ) or isinstance(node, ast.ImportFrom) and (
                node.module or ""
            ).split(".")[0] in FORBIDDEN_IMPORTS:
                feedback.append(f"{name} line {node.lineno}: restricted import.")
            if isinstance(node, (ast.Name, ast.Attribute)) and (
                node.id if isinstance(node, ast.Name) else node.attr
            ) in FORBIDDEN_CALLS:
                feedback.append(f"{name} line {node.lineno}: restricted operation.")
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("pytest_"):
                feedback.append(f"{name} line {node.lineno}: generated pytest hook.")
        if name == "test_solution.py" and not any(
            isinstance(node, ast.Assert)
            or isinstance(node, ast.Attribute) and node.attr == "raises"
            for node in nodes
        ):
            feedback.append(f"{name} line 1: include assertions or pytest.raises checks.")

    output = ""
    tests_passed = False
    counts = {}
    if not feedback:
        try:
            result = runner(artifact)
        except subprocess.TimeoutExpired as exc:
            feedback.append(f"Sandbox timed out after {exc.timeout:g} seconds.")
        except SandboxError as exc:
            feedback.append(str(exc))
        else:
            output = f"Exit code: {result.exit_code}\n\nSTDOUT\n{result.stdout}\nSTDERR\n{result.stderr}"
            tests_passed = result.tests_passed
            summaries = list(SUMMARY.finditer(result.stdout))
            if summaries:
                counts = {
                    label: int(count)
                    for count, label in re.findall(r"(\d+) (\w+)", summaries[-1]["counts"])
                }
            if not tests_passed:
                feedback.append("Fix the pytest failure shown in the execution output.")
            elif not counts.get("passed") or any(counts.get(label) for label in (
                "failed", "error", "errors", "skipped", "xfailed", "xpassed", "deselected",
            )):
                feedback.append("The suite must report a nonempty set of fully passing tests.")

    failed = sum(counts.get(label, 0) for label in ("failed", "error", "errors"))
    total = failed + sum(counts.get(label, 0) for label in ("passed", "skipped", "xfailed", "xpassed"))
    return QAReport(
        tests_passed=tests_passed, total_tests=total, failed_tests=failed,
        execution_output=output, review_feedback=list(dict.fromkeys(feedback))[:20],
        status="NEEDS_REVISION" if feedback else "PASSED",
    )
