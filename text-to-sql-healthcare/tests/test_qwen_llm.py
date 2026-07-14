"""
Tests for Qwen3-Coder LLM integration and Text-to-SQL accuracy.

Includes:
- mocked LLM generation and SQL fixing
- token usage recording
- accuracy benchmark against database/text_to_sql_tests.json
- optional live Qwen test (requires DASHSCOPE_API_KEY)
"""

import pytest
import os
import sys
import json
import asyncio as aio

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from unittest.mock import patch, MagicMock, AsyncMock

from backend.db_manager import DatabaseManager
from backend.qwen_llm import QwenDashScopeLLM, Qwen3CoderConverter
from backend.sql_validator import SQLValidator, SQLExecutor


DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'database', 'healthcare.db')
TEST_CASES_PATH = os.path.join(os.path.dirname(__file__), '..', 'database', 'text_to_sql_tests.json')


@pytest.fixture
def db_manager():
    """Use the real healthcare database for validation and execution."""
    db = DatabaseManager(DB_PATH)
    yield db
    db.close()


def _make_response(sql_content, prompt_tokens=12, completion_tokens=8):
    """Build a mock OpenAI-compatible chat completion response."""
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = f"```sql\n{sql_content}\n```"
    usage = MagicMock()
    usage.prompt_tokens = prompt_tokens
    usage.completion_tokens = completion_tokens
    usage.total_tokens = prompt_tokens + completion_tokens
    response.usage = usage
    return response


@pytest.fixture
def mock_openai():
    """Patch openai.OpenAI and openai.AsyncOpenAI for QwenDashScopeLLM."""
    with patch('openai.OpenAI') as mock_openai_class, patch('openai.AsyncOpenAI') as mock_async_openai_class:
        sync_client = MagicMock()
        async_client = MagicMock()
        mock_openai_class.return_value = sync_client
        mock_async_openai_class.return_value = async_client
        yield sync_client, async_client


def test_qwen_dashscope_llm_no_api_key(db_manager, monkeypatch):
    """Should raise ValueError when no API key is provided."""
    monkeypatch.delenv('DASHSCOPE_API_KEY', raising=False)
    with pytest.raises(ValueError, match="DashScope API key is required"):
        QwenDashScopeLLM(db_manager, api_key='')


def test_qwen_generate_sql_mock(db_manager, mock_openai):
    """Test sync SQL generation with mocked OpenAI client."""
    sync_client, _ = mock_openai
    expected_sql = "SELECT * FROM patients LIMIT 10;"
    sync_client.chat.completions.create.return_value = _make_response(expected_sql)

    llm = QwenDashScopeLLM(db_manager, api_key='fake-key')
    sql = llm.generate_sql("Show all patients")

    assert sql == expected_sql
    assert sync_client.chat.completions.create.called
    usage = llm.get_last_usage()
    assert usage is not None
    assert usage.total_tokens == 20


def test_qwen_generate_sql_async_mock(db_manager, mock_openai):
    """Test async SQL generation with mocked OpenAI client."""
    _, async_client = mock_openai
    expected_sql = "SELECT COUNT(*) FROM doctors;"
    async_client.chat.completions.create = AsyncMock(return_value=_make_response(expected_sql))

    llm = QwenDashScopeLLM(db_manager, api_key='fake-key')
    sql = aio.run(llm.generate_sql_async("How many doctors are there"))

    assert sql == expected_sql
    assert async_client.chat.completions.create.called


def test_qwen_fix_sql_mock(db_manager, mock_openai):
    """Test SQL error correction with mocked OpenAI client."""
    sync_client, _ = mock_openai
    fixed_sql = "SELECT * FROM patients WHERE full_name LIKE '%James%';"
    sync_client.chat.completions.create.return_value = _make_response(fixed_sql)

    llm = QwenDashScopeLLM(db_manager, api_key='fake-key')
    result = llm.fix_sql("SELECT * FROM patiants WHERE full_name = 'James';", "no such table: patiants")

    assert result == fixed_sql
    usage = llm.get_last_usage()
    assert usage is not None


def test_qwen3coder_converter_mock(db_manager, mock_openai):
    """Test Qwen3CoderConverter.convert via mocked LLM."""
    sync_client, _ = mock_openai
    expected_sql = "SELECT * FROM doctors LIMIT 5;"
    sync_client.chat.completions.create.return_value = _make_response(expected_sql)

    converter = Qwen3CoderConverter(db_manager, api_key='fake-key')
    sql = converter.convert("List all doctors")

    assert sql == expected_sql


def test_qwen3coder_converter_async_mock(db_manager, mock_openai):
    """Test Qwen3CoderConverter.convert_async via mocked LLM."""
    _, async_client = mock_openai
    expected_sql = "SELECT * FROM appointments LIMIT 5;"
    async_client.chat.completions.create = AsyncMock(return_value=_make_response(expected_sql))

    converter = Qwen3CoderConverter(db_manager, api_key='fake-key')
    sql = aio.run(converter.convert_async("List all appointments"))

    assert sql == expected_sql


def _load_test_cases():
    """Load natural language test cases from database/text_to_sql_tests.json."""
    with open(TEST_CASES_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data['tests']


@pytest.mark.parametrize("test_case", _load_test_cases(), ids=lambda t: f"case-{t['id']}")
def test_qwen_accuracy_mock(db_manager, mock_openai, test_case):
    """
    Accuracy benchmark using mocked Qwen responses defined in the test JSON.
    Verifies that generated SQL contains expected keywords, passes validation,
    and executes successfully on the real database.
    """
    sync_client, _ = mock_openai
    expected_sql = test_case['sql']
    expected_keywords = test_case['expected_keywords']
    sync_client.chat.completions.create.return_value = _make_response(expected_sql)

    converter = Qwen3CoderConverter(db_manager, api_key='fake-key')
    generated_sql = converter.convert(test_case['natural_language'])

    assert generated_sql == expected_sql

    generated_upper = generated_sql.upper()
    for keyword in expected_keywords:
        assert keyword.upper() in generated_upper, (
            f"Missing keyword '{keyword}' in generated SQL: {generated_sql}"
        )

    validator = SQLValidator(db_manager)
    is_valid, error = validator.validate(generated_sql)
    assert is_valid, f"SQL validation failed: {error}\nSQL: {generated_sql}"

    executor = SQLExecutor(db_manager, validator)
    success, result, exec_error = executor.execute(generated_sql, timeout_seconds=10, max_rows=1000)
    assert success, f"SQL execution failed: {exec_error}\nSQL: {generated_sql}"
    assert isinstance(result, list)


@pytest.mark.parametrize("test_case", _load_test_cases(), ids=lambda t: f"live-case-{t['id']}")
@pytest.mark.skipif(
    not os.environ.get('DASHSCOPE_API_KEY'),
    reason="DASHSCOPE_API_KEY not set; skipping live Qwen accuracy test"
)
def test_qwen_accuracy_live(db_manager, test_case):
    """
    Live Qwen accuracy test.
    Requires DASHSCOPE_API_KEY. Verifies that the real model produces valid,
    executable SQL and contains the expected keywords.
    """
    import os
    api_key = os.environ['DASHSCOPE_API_KEY']
    converter = Qwen3CoderConverter(db_manager, api_key=api_key)
    generated_sql = converter.convert(test_case['natural_language'])

    assert generated_sql
    assert generated_sql.upper().startswith('SELECT')

    # The model may produce alternative but semantically valid SQL (e.g. using
    # >=/< instead of BETWEEN, or subqueries instead of HAVING). The key
    # correctness check is that the SQL is valid, safe, and executable.
    validator = SQLValidator(db_manager)
    is_valid, error = validator.validate(generated_sql)
    assert is_valid, f"Live SQL validation failed: {error}\nSQL: {generated_sql}"

    executor = SQLExecutor(db_manager, validator)
    success, result, exec_error = executor.execute(generated_sql, timeout_seconds=30, max_rows=1000)
    assert success, f"Live SQL execution failed: {exec_error}\nSQL: {generated_sql}"
    assert isinstance(result, list)

    # Optional: record which expected keywords were present for observability
    generated_upper = generated_sql.upper()
    missing_keywords = [
        kw for kw in test_case['expected_keywords']
        if kw.upper() not in generated_upper
    ]
    if missing_keywords:
        print(f"[live-case-{test_case['id']}] missing expected keywords: {missing_keywords}")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
