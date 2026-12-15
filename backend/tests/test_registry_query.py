"""The Registry query's text, without a database."""

from app.repositories.registry import Filters, registry_sql


def test_no_query_hides_its_row_count_from_the_planner():
    """`= ANY(ARRAY(SELECT ...))` is estimated at a handful of rows whatever it holds; IN lets Postgres size it."""
    for q in ("", "x"):
        sql, _ = registry_sql(Filters(q=q), None)
        assert "ARRAY(SELECT" not in sql and "%(ids)s" not in sql


def test_the_search_text_is_built_only_for_a_search():
    assert "search AS" not in registry_sql(Filters(), None)[0]
    assert "search AS" in registry_sql(Filters(q="water"), None)[0]
