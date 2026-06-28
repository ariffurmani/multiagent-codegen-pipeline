"""
Router Agent.

Decides whether a request wants Python or SQL code, based on keywords.
Kept deliberately simple per the hackathon brief - this step doesn't
need an LLM call to do its job well.

False-positive prevention: a single generic keyword like "join", "select",
or "table" is common in plain Python requests ("join two lists", "select
the largest element", "lookup table"). We require at least two SQL keywords
to co-occur before routing to SQL, and we check for Python override signals
that should always win.
"""

SQL_KEYWORDS = ["sql", "query", "select", "database", "table", "join", "insert", "update", "delete", "where", "from"]

# If any of these appear, it's almost certainly a Python request regardless
# of SQL keyword matches.
PYTHON_OVERRIDE_PHRASES = ["in python", "python function", "python script", "python class"]


def detect_language(request: str) -> str:
    """Return 'sql' if the request looks database-flavored, else 'python'.

    Requires at least 2 SQL keywords to co-occur to avoid false-positives
    from everyday words like 'join', 'select', or 'table'.
    """
    lowered = request.lower()

    # Explicit Python signals always win
    if any(phrase in lowered for phrase in PYTHON_OVERRIDE_PHRASES):
        return "python"

    sql_hits = sum(1 for kw in SQL_KEYWORDS if kw in lowered)
    return "sql" if sql_hits >= 2 else "python"
