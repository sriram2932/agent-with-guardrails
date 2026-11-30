"""Tools the agent can call.

Each tool validates its own arguments before it runs. The guardrail
layer in guardrails.py checks the same rules first, so a bad call is
stopped before it reaches the code below. No tool here can change data.
"""

import ast
import math
import os
import re
import sqlite3

BLOCKED_SQL_KEYWORDS = (
    "delete",
    "drop",
    "update",
    "insert",
    "alter",
    "create",
    "truncate",
    "replace",
    "attach",
    "detach",
    "pragma",
    "write",
)

_KEYWORD_RE = re.compile(
    r"\b(" + "|".join(BLOCKED_SQL_KEYWORDS) + r")\b", re.IGNORECASE
)

MAX_QUERY_CHARS = 2000
MAX_EXPRESSION_CHARS = 200

STOPWORDS = {
    "the", "and", "for", "with", "what", "does", "say", "says", "said",
    "about", "from", "that", "this", "doc", "docs", "document",
    "how", "why", "when", "where", "which", "there", "here",
}


def check_sql_query(query):
    """Return an error string if the query is not safe, else None."""
    if not isinstance(query, str) or not query.strip():
        return "sql_query needs a non-empty query string."
    if len(query) > MAX_QUERY_CHARS:
        return "Query is too long. Keep it under 2000 characters."
    text = query.strip()
    match = _KEYWORD_RE.search(text)
    if match:
        return "Blocked keyword in query: %s." % match.group(1).lower()
    body = text[:-1].strip() if text.endswith(";") else text
    if ";" in body:
        return "Only one statement is allowed. Remove the extra statement."
    lowered = body.lower()
    if not (lowered.startswith("select") or lowered.startswith("with")):
        return "Only SELECT and WITH queries are allowed."
    return None


def sql_query(db_path, query, max_rows=100):
    """Run a read-only SELECT or WITH query and return rows as dicts."""
    error = check_sql_query(query)
    if error:
        raise ValueError(error)
    if not isinstance(max_rows, int) or isinstance(max_rows, bool):
        raise ValueError("max_rows must be an integer.")
    if max_rows < 1 or max_rows > 1000:
        raise ValueError("max_rows must be between 1 and 1000.")
    if not os.path.exists(db_path):
        raise FileNotFoundError("Database file not found: %s" % db_path)
    uri = "file:%s?mode=ro" % os.path.abspath(db_path)
    conn = sqlite3.connect(uri, uri=True)
    try:
        cursor = conn.execute(query)
        columns = [d[0] for d in cursor.description] if cursor.description else []
        rows = cursor.fetchmany(max_rows)
    finally:
        conn.close()
    return {
        "columns": columns,
        "rows": [list(row) for row in rows],
        "row_count": len(rows),
    }


def _score_doc(text, words):
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    score = 0
    for word in words:
        score += tokens.count(word)
    return score


def search_docs(docs_dir, query, top_k=3):
    """Keyword search over the local sample docs. Returns ranked hits."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("search_docs needs a non-empty query string.")
    if not isinstance(top_k, int) or isinstance(top_k, bool):
        raise ValueError("top_k must be an integer.")
    if top_k < 1 or top_k > 10:
        raise ValueError("top_k must be between 1 and 10.")
    words = re.findall(r"[a-z0-9]+", query.lower())
    words = [w for w in words if len(w) > 2 and w not in STOPWORDS]
    if not words:
        raise ValueError("search_docs needs a query with real words in it.")
    hits = []
    if not os.path.isdir(docs_dir):
        return {"results": [], "query": query}
    for name in sorted(os.listdir(docs_dir)):
        if not (name.endswith(".md") or name.endswith(".txt")):
            continue
        path = os.path.join(docs_dir, name)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        score = _score_doc(text, words)
        if score == 0:
            continue
        title = name
        best_line = ""
        best_line_score = 0
        for line in text.splitlines():
            if line.startswith("#"):
                title = line.lstrip("#").strip()
                continue
            tokens = re.findall(r"[a-z0-9]+", line.lower())
            line_score = sum(tokens.count(w) for w in words)
            if line_score > best_line_score:
                best_line_score = line_score
                best_line = line.strip()
        snippet = best_line
        if snippet == "":
            lines = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]
            snippet = lines[0] if lines else ""
        hits.append({"file": name, "title": title, "snippet": snippet, "score": score})
    hits.sort(key=lambda h: (-h["score"], h["file"]))
    return {"results": hits[:top_k], "query": query}


def check_expression(expression):
    """Return an error string if the expression is not safe, else None."""
    if not isinstance(expression, str) or not expression.strip():
        return "calculator needs a non-empty expression string."
    if len(expression) > MAX_EXPRESSION_CHARS:
        return "Expression is too long. Keep it under 200 characters."
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        return "That is not a valid arithmetic expression."
    for node in ast.walk(tree):
        if isinstance(node, ast.Expression):
            continue
        if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod)
        ):
            continue
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            continue
        if isinstance(node, ast.Load):
            continue
        if isinstance(
            node, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.UAdd, ast.USub)
        ):
            continue
        return "Only numbers and + - * / ** % and brackets are allowed."
    return None


def _eval_node(node):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            raise ValueError("Only plain numbers are allowed.")
        return node.value
    if isinstance(node, ast.UnaryOp):
        value = _eval_node(node.operand)
        if isinstance(node.op, ast.UAdd):
            return +value
        if isinstance(node.op, ast.USub):
            return -value
        raise ValueError("Only + and - are allowed in front of a number.")
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise ValueError("Division by zero is not allowed.")
            return left / right
        if isinstance(node.op, ast.Mod):
            if right == 0:
                raise ValueError("Division by zero is not allowed.")
            return left % right
        if isinstance(node.op, ast.Pow):
            if abs(right) > 100:
                raise ValueError("Exponent is too large. Keep it under 100.")
            result = left ** right
            if not math.isfinite(result):
                raise ValueError("Result is too large to use.")
            return result
    raise ValueError("Only numbers and + - * / ** % and brackets are allowed.")


def calculator(expression):
    """Evaluate safe arithmetic only. No eval of raw code, no names."""
    error = check_expression(expression)
    if error:
        raise ValueError(error)
    tree = ast.parse(expression, mode="eval")
    result = _eval_node(tree)
    if not isinstance(result, (int, float)) or not math.isfinite(result):
        raise ValueError("Result is not a finite number.")
    return {"expression": expression.strip(), "result": result}
