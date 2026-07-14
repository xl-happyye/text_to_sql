"""
Performance and token consumption benchmark tests.
"""

import pytest
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from unittest.mock import patch, MagicMock

from backend.db_manager import DatabaseManager
from backend.text_to_sql import TextToSQLConverter
from backend.qwen_llm import QwenDashScopeLLM, Qwen3CoderConverter
from backend.sql_validator import SQLValidator, SQLExecutor
from backend.query_optimizer import QueryOptimizer


DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'database', 'healthcare.db')


@pytest.fixture
def db_manager():
    """Use the real healthcare database for performance benchmarks."""
    db = DatabaseManager(DB_PATH)
    yield db
    db.close()


def test_rule_converter_response_time(db_manager):
    """Rule-based converter should respond within a reasonable time."""
    converter = TextToSQLConverter(db_manager)
    query = "How many doctors are there"

    start = time.perf_counter()
    sql = converter.convert(query)
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert sql is not None
    assert "COUNT" in sql.upper()
    assert elapsed_ms < 500, f"Rule-based conversion took {elapsed_ms:.2f} ms"


def test_sql_execution_response_time(db_manager):
    """SQL execution should be fast for simple queries."""
    validator = SQLValidator(db_manager)
    executor = SQLExecutor(db_manager, validator)
    sql = "SELECT * FROM patients LIMIT 10"

    start = time.perf_counter()
    success, result, error = executor.execute(sql)
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert success, error
    assert len(result) == 10
    assert elapsed_ms < 500, f"SQL execution took {elapsed_ms:.2f} ms"


def test_query_optimizer_reports_time(db_manager):
    """QueryOptimizer should report execution time and suggestions."""
    optimizer = QueryOptimizer(db_manager)
    sql = "SELECT * FROM patients LIMIT 10"

    analysis = optimizer.analyze(sql)

    assert 'execution_time_ms' in analysis
    assert 'query_plan' in analysis
    assert 'suggestions' in analysis
    assert isinstance(analysis['execution_time_ms'], (int, float))


def test_query_optimizer_suggests_for_select_star(db_manager):
    """QueryOptimizer should warn about SELECT *."""
    optimizer = QueryOptimizer(db_manager)
    sql = "SELECT * FROM patients LIMIT 10"
    analysis = optimizer.analyze(sql)

    suggestions = [s.lower() for s in analysis['suggestions']]
    assert any('select *' in s for s in suggestions)


def test_qwen_token_usage_mock(db_manager):
    """QwenDashScopeLLM should record token usage after each call."""
    with patch('openai.OpenAI') as mock_openai_class:
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        usage = MagicMock()
        usage.prompt_tokens = 120
        usage.completion_tokens = 35
        usage.total_tokens = 155

        response = MagicMock()
        response.choices = [MagicMock()]
        response.choices[0].message.content = "SELECT * FROM patients LIMIT 10;"
        response.usage = usage
        mock_client.chat.completions.create.return_value = response

        llm = QwenDashScopeLLM(db_manager, api_key='fake-key')
        sql = llm.generate_sql("Show all patients")

        assert sql == "SELECT * FROM patients LIMIT 10;"
        last_usage = llm.get_last_usage()
        assert last_usage is not None
        assert last_usage.prompt_tokens == 120
        assert last_usage.completion_tokens == 35
        assert last_usage.total_tokens == 155


def test_qwen_converter_response_time_mock(db_manager):
    """Qwen3CoderConverter (mocked) should generate SQL within a reasonable wall-clock time."""
    with patch('openai.OpenAI') as mock_openai_class:
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        response = MagicMock()
        response.choices = [MagicMock()]
        response.choices[0].message.content = "SELECT COUNT(*) FROM doctors;"
        response.usage = None
        mock_client.chat.completions.create.return_value = response

        converter = Qwen3CoderConverter(db_manager, api_key='fake-key')

        start = time.perf_counter()
        sql = converter.convert("How many doctors are there")
        elapsed_ms = (time.perf_counter() - start) * 1000

        assert sql == "SELECT COUNT(*) FROM doctors;"
        assert elapsed_ms < 500, f"Converter (mocked) took {elapsed_ms:.2f} ms"


def test_cached_query_improves_performance(db_manager):
    """Query cache should reduce repeated query latency."""
    from backend.query_cache import QueryCache

    cache = QueryCache('memory')
    query = "SELECT COUNT(*) FROM doctors"
    cached_response = {
        'success': True,
        'sql': query,
        'result': [{'count': 100}],
        'row_count': 1
    }

    cache.set(query, cached_response, 'rule', scope='query')

    start = time.perf_counter()
    result = cache.get(query, 'rule', scope='query')
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert result == cached_response
    assert elapsed_ms < 50, f"Cache retrieval took {elapsed_ms:.2f} ms"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
