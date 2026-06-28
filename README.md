# Natural Language to Code - Multi-Agent Pipeline

A small multi-agent system that turns a plain-English coding request into
working Python (or SQL) code, writes unit tests for it, runs those tests,
and self-corrects if they fail.

## How it works

1. **Router** (`agents/router.py`) - keyword check for whether the request
   wants Python or SQL. Requires at least two SQL keywords to co-occur to
   avoid false-positives (e.g. "join two lists" or "select the max element").
2. **Code agent** (`agents/code_agent.py`) - calls the LLM to generate code
   from the request. Also handles regenerating code when given a failing
   test's error output.
3. **Test agent** (`agents/test_agent.py`) - calls the LLM once to write
   pytest unit tests for the generated code. Tests stay fixed across retries.
4. **Validator** (`runner.py`) - actually executes the tests via `pytest` in
   a temp directory and reports pass/fail plus the raw output.
5. **Orchestrator** (`orchestrator.py`) - runs the above in sequence. If
   tests fail, it feeds the error back into the code agent and retries, up
   to `max_iterations` times (default 3), then fails gracefully with a
   clear message and the last attempt.

## Project structure

```
hackathon-project/
├── agents/
│   ├── __init__.py
│   ├── router.py        # language detection
│   ├── code_agent.py    # code generation & self-correction
│   └── test_agent.py    # test generation
├── orchestrator.py      # pipeline coordinator
├── runner.py            # pytest execution in temp sandbox
├── utils.py             # shared helpers (OpenAI client, fence stripping)
├── app.py               # Gradio web UI
├── requirements.txt
├── .env.example         # copy to .env and add your API key
└── README.md
```

### How SQL requests are validated

There's no real database to point a raw SQL query at, so for SQL requests
the Code Agent doesn't generate plain SQL text - it generates a small
Python module that makes the query self-contained and testable:

```python
SCHEMA_SQL = "CREATE TABLE ..."   # invented schema fitting the request
SEED_SQL   = "INSERT INTO ..."    # a handful of realistic sample rows
QUERY_SQL  = "SELECT ..."         # the actual answer to the request

def run_query(conn):
    ...  # runs the above against an sqlite3 connection, returns fetchall()
```

The Test Agent then writes pytest tests that open an in-memory sqlite3
connection (`sqlite3.connect(":memory:")`), call `run_query(conn)`, and
check structural properties of the result - non-empty, respects any limit
implied by the request ("top 3"), consistent row shape - rather than exact
values, since there's no ground-truth answer for an invented schema. The
upside of this approach: it reuses the exact same pytest-based Validator
that the Python path uses, with zero changes to `runner.py`.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set OPENAI_API_KEY=your-key-here
```

Alternatively, export the key in your shell:
```bash
export OPENAI_API_KEY="your-key-here"
```

## Run it

Console version:
```bash
python orchestrator.py
```

Gradio UI version (the +10 point stretch goal):
```bash
python app.py
```

## Example request

> Write a Python function that checks if a string is a palindrome.

## Design notes

- The OpenAI client is created lazily on first real use, not at import
  time - `import orchestrator` works fine even with no `OPENAI_API_KEY`
  set; you only need it once a request actually runs.
- Tests are generated once per request and never regenerated - only the
  code is retried. This keeps the target fixed so retries actually converge
  instead of chasing a moving spec.
- Any crash during test execution (syntax errors, import errors, etc.) is
  treated as a failed attempt and fed back into the retry loop the same way
  a failed assertion would be.
- Test runs are capped at 15 seconds — if generated code hangs or loops
  infinitely, the runner reports a clear timeout message back into the
  retry loop.
- `max_iterations` is capped at 5 in the Gradio slider to keep demo latency
  reasonable - each retry is a full LLM round trip.

## Requires Python 3.9+
