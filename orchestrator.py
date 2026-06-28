"""
Orchestrator (Integration Agent).

Runs Router -> Code Agent -> Test Agent -> Validator in sequence. If
the generated code fails its tests, the Code Agent gets another shot
armed with the actual error output, up to max_iterations times. Tests
themselves are never regenerated mid-loop - only the code is retried.
"""

from agents.router import detect_language
from agents.code_agent import generate_code, fix_code
from agents.test_agent import generate_tests
from runner import run_tests


def run_pipeline(user_request: str, max_iterations: int = 3) -> dict:
    language = detect_language(user_request)
    code = generate_code(user_request, language)
    tests = generate_tests(code, language, request=user_request)

    history = []
    for attempt in range(1, max_iterations + 1):
        try:
            passed, output = run_tests(code, tests)
        except Exception as exc:
            passed, output = False, f"Runner crashed: {exc}"

        history.append({"attempt": attempt, "passed": passed, "output": output})

        if passed:
            return {
                "status": "success",
                "language": language,
                "code": code,
                "tests": tests,
                "attempts": attempt,
                "history": history,
            }

        if attempt < max_iterations:
            code = fix_code(user_request, code, output, language)

    return {
        "status": "failed",
        "language": language,
        "code": code,
        "tests": tests,
        "attempts": max_iterations,
        "history": history,
        "message": (
            f"Could not get all tests passing after {max_iterations} attempts. "
            "Showing the closest attempt and the last failure below."
        ),
    }


if __name__ == "__main__":
    from utils import require_api_key
    require_api_key()

    request = input("Describe the code you want: ")
    result = run_pipeline(request)

    print(f"\nLanguage: {result['language']}")
    print(f"Attempts: {result['attempts']}")
    print(f"Status: {result['status']}\n")
    print("Generated code:\n" + result["code"])
    print("\nGenerated tests:\n" + result["tests"])

    if result["status"] == "failed":
        print("\n" + result["message"])
        print(result["history"][-1]["output"])
