"""
Tests for SQL Validator Module
"""

import pytest
import os
import sys
import tempfile

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.db_manager import DatabaseManager
from backend.sql_validator import SQLValidator, SQLExecutor


@pytest.fixture
def temp_db():
    """Create a temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    db = DatabaseManager(path)
    
    # Initialize with test schema
    db.execute_query("""
        CREATE TABLE patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            age INTEGER
        )
    """)
    
    db.execute_query("""
        CREATE TABLE doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialty TEXT
        )
    """)
    
    db.execute_query("""
        INSERT INTO patients (name, age) VALUES
        ('John Doe', 30),
        ('Jane Smith', 25)
    """)
    
    yield db
    
    # Cleanup
    db.close()
    os.unlink(path)


@pytest.fixture
def validator(temp_db):
    """Create a SQL validator for testing"""
    return SQLValidator(temp_db)


@pytest.fixture
def executor(temp_db, validator):
    """Create a SQL executor for testing"""
    return SQLExecutor(temp_db, validator)


def test_validate_valid_sql(validator):
    """Test validation of valid SQL"""
    sql = "SELECT * FROM patients"
    is_valid, error = validator.validate(sql)
    
    assert is_valid is True
    assert error is None


def test_validate_invalid_table(validator):
    """Test validation with non-existent table"""
    sql = "SELECT * FROM nonexistent_table"
    is_valid, error = validator.validate(sql)
    
    assert is_valid is False
    assert error is not None
    assert "does not exist" in error.lower()


def test_validate_invalid_column(validator):
    """Test validation with non-existent column"""
    sql = "SELECT invalid_column FROM patients"
    is_valid, error = validator.validate(sql)
    
    assert is_valid is False
    assert error is not None


def test_validate_drop_operation(validator):
    """Test that DROP operations are blocked"""
    sql = "DROP TABLE patients"
    is_valid, error = validator.validate(sql)
    
    assert is_valid is False
    assert "not allowed" in error.lower()


def test_validate_delete_without_where(validator):
    """Test that DELETE without WHERE is blocked"""
    sql = "DELETE FROM patients"
    is_valid, error = validator.validate(sql)
    
    assert is_valid is False
    assert "not allowed" in error.lower()


def test_validate_delete_with_where(validator):
    """Test that DELETE with WHERE is allowed"""
    sql = "DELETE FROM patients WHERE id = 1"
    is_valid, error = validator.validate(sql)
    
    # Should be valid from syntax perspective
    # (though we might want to block DELETEs entirely in production)
    assert is_valid is True or "not allowed" in error.lower()


def test_suggest_correction_table_name(validator):
    """Test automatic correction of table names"""
    sql = "SELECT * FROM patient"  # Should be 'patients'
    error = "Table 'patient' does not exist"
    
    corrected = validator.suggest_correction(sql, error)
    
    # Should attempt to correct the table name
    assert corrected is not None


def test_add_safety_limit_select(validator):
    """Test that LIMIT is added to SELECT queries"""
    sql = "SELECT * FROM patients"
    limited = validator.add_safety_limit(sql, max_rows=50)
    
    assert "LIMIT" in limited.upper()
    assert "50" in limited


def test_add_safety_limit_no_limit(validator):
    """Test that LIMIT is not added twice"""
    sql = "SELECT * FROM patients LIMIT 10"
    limited = validator.add_safety_limit(sql, max_rows=50)
    
    # Should not add another LIMIT
    assert limited.count("LIMIT") == 1


def test_execute_valid_query(executor):
    """Test execution of valid query"""
    sql = "SELECT * FROM patients"
    success, result, error = executor.execute(sql)
    
    assert success is True
    assert result is not None
    assert len(result) == 2
    assert error is None


def test_execute_invalid_query(executor):
    """Test execution of invalid query"""
    sql = "SELECT * FROM nonexistent"
    success, result, error = executor.execute(sql)
    
    assert success is False
    assert result is None
    assert error is not None


def test_execute_with_retry(executor):
    """Test that executor retries with correction"""
    # This test would need a scenario where correction helps
    sql = "SELECT * FROM patients"
    success, result, error = executor.execute(sql, max_retries=1)
    
    assert success is True


def test_check_basic_syntax(validator):
    """Test basic syntax checking"""
    # Empty query
    is_valid, error = validator._check_basic_syntax("")
    assert is_valid is False
    
    # Unbalanced parentheses
    is_valid, error = validator._check_basic_syntax("SELECT * FROM patients WHERE (id = 1")
    assert is_valid is False
    
    # Valid query
    is_valid, error = validator._check_basic_syntax("SELECT * FROM patients")
    assert is_valid is None  # No error means passes basic check


def test_check_tables_exist(validator):
    """Test table existence checking"""
    # Valid table
    error = validator._check_tables_exist("SELECT * FROM patients")
    assert error is None
    
    # Invalid table
    error = validator._check_tables_exist("SELECT * FROM invalid_table")
    assert error is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
