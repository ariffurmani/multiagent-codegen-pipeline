"""
Gradio front-end for the Natural Language to Code pipeline.

Wraps orchestrator.run_pipeline so judges can interact with it through
a browser instead of the console.
"""

import gradio as gr

from utils import require_api_key
from orchestrator import run_pipeline

# Validate the API key once at startup so the server fails fast with a
# clear message rather than crashing mid-request with an AuthenticationError.
require_api_key()


def handle_request(request: str, max_iterations: int):
    result = run_pipeline(request, max_iterations=int(max_iterations))

    language_label = result["language"].upper()
    mode_note = " (SQL mode — output is a self-contained Python wrapper)" if result["language"] == "sql" else ""

    status_line = (
        f"✅ Status: {result['status']} "
        f"(after {result['attempts']} attempt(s), language detected: {language_label}){mode_note}"
    )
    if result["status"] == "failed":
        status_line = (
            f"❌ Status: {result['status']} "
            f"(after {result['attempts']} attempt(s), language detected: {language_label}){mode_note}"
            f"\n\n{result['message']}"
        )

    return status_line, result["code"], result["tests"]


demo = gr.Interface(
    fn=handle_request,
    inputs=[
        gr.Textbox(
            label="Describe the code you want",
            lines=2,
            placeholder="Write a Python function that checks if a string is a palindrome",
        ),
        gr.Slider(minimum=1, maximum=5, step=1, value=3, label="Max retry attempts"),
    ],
    outputs=[
        gr.Textbox(label="Status"),
        gr.Code(label="Generated code", language="python"),
        gr.Code(label="Generated tests", language="python"),
    ],
    title="Natural Language to Code — Multi-Agent Pipeline",
    description=(
        "Router → Code agent → Test agent → Validator, with self-correction on failure.\n"
        "For SQL requests the output is a testable Python wrapper module, not raw SQL."
    ),
)

if __name__ == "__main__":
    demo.launch()
