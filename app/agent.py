"""Generate code, run it against tests, feed failures back, repeat."""
import re
import secrets
from dataclasses import asdict, dataclass, field
from typing import Callable

from app.sandbox import Result

LLM = Callable[[str], str]


@dataclass
class Solution:
    solved: bool = False
    code: str = ""
    attempts: list[dict] = field(default_factory=list)


def extract_code(reply: str) -> str:
    match = re.search(r"```(?:python)?\s*\n(.*?)```", reply, re.DOTALL)
    return (match.group(1) if match else reply).strip()


def check(code: str, tests: str, runner) -> Result:
    # Generated code could call exit(0) before the tests run and look like a pass.
    # Require a random marker that is printed only after the last test.
    marker = secrets.token_hex(16)
    result = runner.run(f"{code}\n\n{tests}\n\nprint('{marker}')\n")
    if result.ok and marker not in result.stdout:
        result.exit_code = 1
        result.stderr += "\nProgram exited before the tests finished."
    result.stdout = result.stdout.replace(marker, "").strip()
    return result


def build_prompt(task: str, tests: str, code: str, error: str) -> str:
    prompt = (
        f"Write Python code for this task.\n\nTask:\n{task}\n\n"
        f"It must pass these tests:\n{tests}\n\n"
        "Reply with one Python code block and nothing else. Do not include the tests."
    )
    if code:
        prompt += f"\n\nYour previous code:\n{code}\n\nIt failed with:\n{error}\n\nFix it."
    return prompt


def solve(task: str, tests: str, llm: LLM, runner, max_attempts: int = 3) -> Solution:
    solution = Solution()
    error = ""
    for number in range(1, max_attempts + 1):
        solution.code = extract_code(llm(build_prompt(task, tests, solution.code, error)))
        result = check(solution.code, tests, runner)
        solution.attempts.append({"number": number, "code": solution.code, **asdict(result)})
        if result.ok:
            solution.solved = True
            break
        # The end of a traceback is the useful part.
        error = "Timed out." if result.timed_out else result.stderr[-2000:]
    return solution
