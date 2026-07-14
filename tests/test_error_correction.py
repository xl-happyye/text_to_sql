"""
Tests for SQL error correction including SQLValidator.suggest_correction and
QwenDashScopeLLM.fix_sql integration.
"""

import pytest
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from unittest.mock import patch, MagicMock

from backend.db_manager import DatabaseManager
from backend.sql_validator import SQLValidator, SQLExecutor
from backend.qwen_llm import QwenDashScopeLLM


@pytest.fixture
def temp_db():
    """Create a temporary database for error correction tests."""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)

    db = DatabaseManager(path)
    db.execute_query("""
        CREATE TABLE patients (
            patient_id INTEGER PRIMARY KEY,
            full_name TEXT NOT NULL,
            blood_type TEXT
        )
    """)
    db.execute_query("""
        INSERT INTO patients (patient_id, full_name, blood_type) VALUES
        (1, 'Alice', 'O+'),
        (2, 'Bob', 'A+')
    """)

    yield db
    db.close()
    os.unlink(path)


@pytest.fixture
def validator(temp_db):
    """SQL validator without LLM fixer."""
    return SQLValidator(temp_db)


@pytest.fixture
def executor(temp_db):
    """SQL executor with validator without LLM fixer."""
    return SQLExecutor(temp_db, SQLValidator(temp_db))


def test_validator_suggest_corrects_table_name(validator):
    """Heuristic correction should fix a misspelled table name."""
    sql = "SELECT * FROM patient"
    error = "Table 'patient' does not exist"
    corrected = validator.suggest_correction(sql, error)
    assert "patients" in corrected.lower()
    assert "SELECT" in corrected.upper()


def test_validator_suggest_corrects_column_name(validator):
    """Heuristic correction should fix a misspelled column name."""
    sql = "SELECT full_name FROM patients WHERE namez = 'Alice'"
    error = "Column 'namez' does not exist in any table"
    corrected = validator.suggest_correction(sql, error)
    assert "patients" in corrected.lower()


def test_executor_retries_with_heuristic_correction(executor):
    """SQLExecutor should retry and execute after heuristic correction."""
    sql = "SELECT * FROM patient"  # misspelled table
    success, result, error = executor.execute(sql, max_retries=2)
    assert success, error
    assert len(result) == 2


def test_qwen_fix_sql_correction(temp_db):
    """QwenDashScopeLLM.fix_sql should return cleaned, corrected SQL."""
    with patch('openai.OpenAI') as mock_openai_class:
        fixed_sql = "SELECT * FROM patients WHERE full_name = 'Alice';"
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        usage = MagicMock()
        usage.prompt_tokens = 15
        usage.completion_tokens = 7
        usage.total_tokens = 22

        response = MagicMock()
        response.choices = [MagicMock()]
        response.choices[0].message.content = f"```sql\n{fixed_sql}\n```"
        response.usage = usage
        mock_client.chat.completions.create.return_value = response

        llm = QwenDashScopeLLM(temp_db, api_key='fake-key')
        result = llm.fix_sql(
            "SELECT * FROM patiants WHERE full_name = 'Alice';",
            "no such table: patiants"
        )

        assert result == fixed_sql
        assert llm.get_last_usage().total_tokens == 22


def test_validator_suggest_correction_with_llm_fixer(temp_db):
    """SQLValidator should use an LLM fixer when available."""
    class FakeLLMFixer:
        def fix_sql(self, sql, error):
            return "SELECT * FROM patients WHERE full_name = 'Alice';"

    validator = SQLValidator(temp_db, llm_fixer=FakeLLMFixer())
    sql = "SELECT * FROM patients WHERE full_name = 'Alice';"
    error = "Table 'patients' does not exist"
    corrected = validator.suggest_correction(sql, error)
    assert "patients" in corrected.lower()


def test_executor_retries_with_llm_fixer(temp_db):
    """SQLExecutor should retry and execute SQL corrected by LLM fixer."""
    class FakeLLMFixer:
        def fix_sql(self, sql, error):
            return "SELECT * FROM patients WHERE full_name = 'Alice';"

    validator = SQLValidator(temp_db, llm_fixer=FakeLLMFixer())
    executor = SQLExecutor(temp_db, validator)

    sql = "SELECT * FROM nonexistent WHERE full_name = 'Alice';"
    success, result, error = executor.execute(sql, max_retries=2)
    assert success, error
    assert len(result) == 1
    assert result[0]['full_name'] == 'Alice'


def test_executor_rejects_after_max_retries(temp_db):
    """SQLExecutor should return failure after max retries if SQL cannot be fixed."""
    validator = SQLValidator(temp_db)
    executor = SQLExecutor(temp_db, validator)

    sql = "SELECT * FROM missing_table;"
    success, result, error = executor.execute(sql, max_retries=1)
    assert not success
    assert result is None
    assert error is not None


def test_correction_invalid_table_then_valid_execution(temp_db):
    """SQLExecutor should correct and execute a misspelled table name."""
    validator = SQLValidator(temp_db)
    executor = SQLExecutor(temp_db, validator)

    sql = "SELECT * FROM patient WHERE full_name = 'Alice';"
    success, result, error = executor.execute(sql, max_retries=2)
    assert success, error
    assert len(result) == 1
    assert result[0]['full_name'] == 'Alice'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
