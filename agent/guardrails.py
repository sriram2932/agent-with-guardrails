"""Guardrail layer.

Every tool call goes through validate_tool_call before anything runs.
It checks the tool exists, the arguments match the schema, types and
ranges are sane, and the SQL and calculator rules hold. A call that
fails here is never executed. It is logged as blocked instead.
"""

from .tools import check_expression, check_sql_query

TOOL_SCHEMAS = {
    "sql_query": {
        "query": {"type": str, "required": True, "max_chars": 2000},
        "max_rows": {"type": int, "required": False, "min": 1, "max": 1000},
    },
    "search_docs": {
        "query": {"type": str, "required": True, "max_chars": 500},
        "top_k": {"type": int, "required": False, "min": 1, "max": 10},
    },
    "calculator": {
        "expression": {"type": str, "required": True, "max_chars": 200},
    },
}

DEFAULTS = {
    "sql_query": {"max_rows": 100},
    "search_docs": {"top_k": 3},
}


def validate_tool_call(tool, arguments):
    """Validate one tool call.

    Returns (allowed, reason, cleaned_arguments). When allowed is False,
    cleaned_arguments is None and reason explains why in plain words.
    """
    if tool not in TOOL_SCHEMAS:
        return False, "Unknown tool: %s." % tool, None
    if not isinstance(arguments, dict):
        return False, "Tool arguments must be an object with named fields.", None
    schema = TOOL_SCHEMAS[tool]
    unknown = sorted(set(arguments) - set(schema))
    if unknown:
        return False, "Unknown argument for %s: %s." % (tool, ", ".join(unknown)), None
    cleaned = dict(DEFAULTS.get(tool, {}))
    for name, spec in schema.items():
        if name not in arguments:
            if spec["required"]:
                return False, "Missing required argument: %s." % name, None
            continue
        value = arguments[name]
        expected = spec["type"]
        if expected is int and (not isinstance(value, int) or isinstance(value, bool)):
            return False, "Argument %s must be a whole number." % name, None
        if expected is str and not isinstance(value, str):
            return False, "Argument %s must be text." % name, None
        if expected is str:
            if not value.strip():
                return False, "Argument %s must not be empty." % name, None
            if "max_chars" in spec and len(value) > spec["max_chars"]:
                return False, "Argument %s is too long." % name, None
        if expected is int:
            if "min" in spec and value < spec["min"]:
                return False, "Argument %s must be at least %s." % (name, spec["min"]), None
            if "max" in spec and value > spec["max"]:
                return False, "Argument %s must be at most %s." % (name, spec["max"]), None
        cleaned[name] = value
    if tool == "sql_query":
        error = check_sql_query(cleaned["query"])
        if error:
            return False, error, None
    if tool == "calculator":
        error = check_expression(cleaned["expression"])
        if error:
            return False, error, None
    return True, None, cleaned
