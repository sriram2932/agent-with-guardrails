"""Guardrails: schema checks, type and range checks, blocked logging."""

import json

from agent.guardrails import validate_tool_call
from agent.log import log_tool_call


def test_unknown_tool_rejected():
    allowed, reason, cleaned = validate_tool_call("send_email", {})
    assert allowed is False
    assert "Unknown tool" in reason
    assert cleaned is None


def test_missing_required_argument():
    allowed, reason, _ = validate_tool_call("sql_query", {})
    assert allowed is False
    assert "Missing required argument" in reason


def test_unknown_argument_rejected():
    allowed, reason, _ = validate_tool_call(
        "calculator", {"expression": "1 + 1", "extra": 1}
    )
    assert allowed is False
    assert "Unknown argument" in reason


def test_wrong_type_rejected():
    allowed, reason, _ = validate_tool_call("calculator", {"expression": 42})
    assert allowed is False
    assert "must be text" in reason
    allowed, reason, _ = validate_tool_call("sql_query", {"query": "SELECT 1", "max_rows": "10"})
    assert allowed is False
    assert "whole number" in reason


def test_bool_is_not_an_int():
    allowed, _, _ = validate_tool_call("search_docs", {"query": "concrete", "top_k": True})
    assert allowed is False


def test_range_rejected():
    allowed, reason, _ = validate_tool_call(
        "search_docs", {"query": "concrete", "top_k": 99}
    )
    assert allowed is False
    assert "at most 10" in reason


def test_destructive_sql_rejected_by_guardrail():
    allowed, reason, _ = validate_tool_call(
        "sql_query", {"query": "DELETE FROM boq_items"}
    )
    assert allowed is False
    assert "delete" in reason


def test_valid_call_gets_defaults():
    allowed, reason, cleaned = validate_tool_call(
        "sql_query", {"query": "SELECT 1"}
    )
    assert allowed is True
    assert reason is None
    assert cleaned == {"query": "SELECT 1", "max_rows": 100}


def test_blocked_call_logged(log_path):
    log_tool_call(
        log_path, "sql_query", {"query": "DELETE FROM boq_items"}, False, "Blocked keyword in query: delete."
    )
    lines = open(log_path, encoding="utf-8").read().strip().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["tool"] == "sql_query"
    assert entry["allowed"] is False
    assert "delete" in entry["reason"]
    assert "timestamp" in entry


def test_allowed_call_logged(log_path):
    log_tool_call(log_path, "calculator", {"expression": "2 + 2"}, True, None)
    entry = json.loads(open(log_path, encoding="utf-8").read().strip())
    assert entry["allowed"] is True
    assert entry["reason"] is None
