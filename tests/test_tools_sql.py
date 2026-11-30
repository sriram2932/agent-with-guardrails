"""SQL tool: allowed reads and blocked writes."""

import pytest

from agent.tools import check_sql_query, search_docs, sql_query


def test_select_allowed(sample_db):
    result = sql_query(sample_db, "SELECT COUNT(*) AS n FROM boq_items")
    assert result["rows"] == [[14]]
    assert result["columns"] == ["n"]


def test_select_with_where(sample_db):
    result = sql_query(
        sample_db, "SELECT description FROM boq_items WHERE trade = 'Concrete'"
    )
    assert result["row_count"] == 3


def test_with_query_allowed(sample_db):
    result = sql_query(
        sample_db,
        "WITH c AS (SELECT * FROM boq_items) SELECT COUNT(*) AS n FROM c",
    )
    assert result["rows"] == [[14]]


def test_lowercase_select_allowed(sample_db):
    result = sql_query(sample_db, "select trade from boq_items limit 1")
    assert result["row_count"] == 1


def test_delete_blocked(sample_db):
    with pytest.raises(ValueError, match="Blocked keyword"):
        sql_query(sample_db, "DELETE FROM boq_items")


def test_drop_blocked(sample_db):
    with pytest.raises(ValueError, match="Blocked keyword"):
        sql_query(sample_db, "DROP TABLE boq_items")


def test_update_blocked(sample_db):
    with pytest.raises(ValueError, match="Blocked keyword"):
        sql_query(sample_db, "UPDATE boq_items SET rate = 1")


def test_insert_blocked(sample_db):
    with pytest.raises(ValueError, match="Blocked keyword"):
        sql_query(sample_db, "INSERT INTO boq_items VALUES (1, 'x', 'y', 'm3', 1, 1)")


def test_pragma_blocked(sample_db):
    with pytest.raises(ValueError, match="Blocked keyword"):
        sql_query(sample_db, "PRAGMA table_info(boq_items)")


def test_multiple_statements_blocked(sample_db):
    with pytest.raises(ValueError, match="Only one statement"):
        sql_query(sample_db, "SELECT 1; SELECT 2")


def test_keyword_in_comment_blocked():
    error = check_sql_query("SELECT 1 -- drop table boq_items")
    assert error is not None and "drop" in error


def test_max_rows_range(sample_db):
    with pytest.raises(ValueError):
        sql_query(sample_db, "SELECT * FROM boq_items", max_rows=0)
    with pytest.raises(ValueError):
        sql_query(sample_db, "SELECT * FROM boq_items", max_rows=1001)
    result = sql_query(sample_db, "SELECT * FROM boq_items", max_rows=2)
    assert result["row_count"] == 2


def test_search_docs_finds_concrete(tmp_docs):
    result = search_docs(tmp_docs, "concrete curing")
    assert len(result["results"]) == 1
    assert result["results"][0]["file"] == "a.md"
    assert "Curing" in result["results"][0]["snippet"]


def test_search_docs_no_match(tmp_docs):
    result = search_docs(tmp_docs, "excavator crane piling")
    assert result["results"] == []


def test_search_docs_top_k_range(tmp_docs):
    with pytest.raises(ValueError):
        search_docs(tmp_docs, "concrete", top_k=0)
    with pytest.raises(ValueError):
        search_docs(tmp_docs, "concrete", top_k=11)
