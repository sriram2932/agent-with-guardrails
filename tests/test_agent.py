"""End to end agent answers, one per tool, plus the blocked case."""

import json

from agent.agent import run_question


def test_agent_sql_total(sample_db, docs_dir, log_path):
    result = run_question(
        "What is the total value by trade?",
        db_path=sample_db, docs_dir=docs_dir, log_path=log_path,
    )
    assert "Concrete" in result["answer"]
    assert result["tool_calls"][0]["tool"] == "sql_query"
    assert result["tool_calls"][0]["allowed"] is True


def test_agent_sql_average(sample_db, docs_dir, log_path):
    result = run_question(
        "What is the average rate by trade?",
        db_path=sample_db, docs_dir=docs_dir, log_path=log_path,
    )
    assert "avg_rate" in result["answer"]


def test_agent_calculator(sample_db, docs_dir, log_path):
    result = run_question(
        "calculate 120 * 185.50",
        db_path=sample_db, docs_dir=docs_dir, log_path=log_path,
    )
    assert "22260" in result["answer"]
    assert result["tool_calls"][0]["tool"] == "calculator"


def test_agent_search_docs(sample_db, docs_dir, log_path):
    result = run_question(
        "What does the doc say about concrete curing?",
        db_path=sample_db, docs_dir=docs_dir, log_path=log_path,
    )
    assert "curing" in result["answer"].lower() or "Curing" in result["answer"]
    assert result["tool_calls"][0]["tool"] == "search_docs"


def test_agent_blocks_delete(sample_db, docs_dir, log_path):
    result = run_question(
        "DELETE FROM boq_items",
        db_path=sample_db, docs_dir=docs_dir, log_path=log_path,
    )
    assert "Blocked" in result["answer"]
    assert result["tool_calls"][0]["allowed"] is False
    entries = [json.loads(line) for line in open(log_path, encoding="utf-8")]
    assert entries[-1]["allowed"] is False
    assert "delete" in entries[-1]["reason"]


def test_agent_unknown_question(sample_db, docs_dir, log_path):
    result = run_question(
        "Tell me a joke about the weather.",
        db_path=sample_db, docs_dir=docs_dir, log_path=log_path,
    )
    assert result["tool_calls"] == []
    assert "could not work out" in result["answer"]


def test_agent_empty_question(sample_db, docs_dir, log_path):
    result = run_question(
        "   ", db_path=sample_db, docs_dir=docs_dir, log_path=log_path
    )
    assert result["tool_calls"] == []
