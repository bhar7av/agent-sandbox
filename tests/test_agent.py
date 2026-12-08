from app.agent import check, extract_code, solve
from app.sandbox import Result


class FakeRunner:
    """Runs nothing real: lets the loop be tested without Docker."""

    def __init__(self, *results):
        self.results = list(results)

    def run(self, program):
        result = self.results.pop(0)
        if result.ok and result.stdout == "PASS":
            result.stdout = program.rsplit("print('", 1)[1].split("'")[0]
        return result


def test_extract_code():
    assert extract_code("here\n```python\nx = 1\n```") == "x = 1"


def test_retries_with_the_error_then_succeeds():
    prompts = []

    def llm(prompt):
        prompts.append(prompt)
        return "```python\nx = 1\n```"

    runner = FakeRunner(Result(1, "", "NameError: boom"), Result(0, "PASS", ""))
    solution = solve("task", "assert x", llm, runner)
    assert solution.solved and len(solution.attempts) == 2
    assert "NameError: boom" in prompts[1]


def test_early_exit_is_not_a_pass():
    assert not check("raise SystemExit(0)", "assert False", FakeRunner(Result(0, "", ""))).ok


def test_stops_at_max_attempts():
    runner = FakeRunner(Result(1, "", "e"), Result(1, "", "e"))
    solution = solve("t", "assert 0", lambda p: "x=1", runner, max_attempts=2)
    assert not solution.solved and len(solution.attempts) == 2
