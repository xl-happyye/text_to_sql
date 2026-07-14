"""
Tests for Database Manager Module
"""

import pytest
import os
import sys
import tempfile

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.db_manager import DatabaseManager


@pytest.fixture
def temp_db():
    """Create a temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    db = DatabaseManager(path)
    
    # Initialize with test schema
    db.execute_query("""
        CREATE TABLE test_table (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            value INTEGER
        )
    """)
    
    db.execute_query("""
        INSERT INTO test_table (name, value) VALUES
        ('test1', 100),
        ('test2', 200),
        ('test3', 300)
    """)
    
    yield db
    
    # Cleanup
    db.close()
    os.unlink(path)


def test_database_connection(temp_db):
    """Test database connection"""
    assert temp_db is not None
    assert temp_db.db_path.endswith('.db')


def test_execute_query_select(temp_db):
    """Test SELECT query execution"""
    result = temp_db.execute_query("SELECT * FROM test_table")
    assert len(result) == 3
    assert result[0]['name'] == 'test1'
    assert result[0]['value'] == 100


def test_execute_query_insert(temp_db):
    """Test INSERT query execution"""
    result = temp_db.execute_query(
        "INSERT INTO test_table (name, value) VALUES ('test4', 400)"
    )
    assert result[0]['affected_rows'] == 1
    
    # Verify insertion
    result = temp_db.execute_query("SELECT * FROM test_table WHERE name = 'test4'")
    assert len(result) == 1
    assert result[0]['value'] == 400


def test_execute_query_update(temp_db):
    """Test UPDATE query execution"""
    result = temp_db.execute_query(
        "UPDATE test_table SET value = 999 WHERE name = 'test1'"
    )
    assert result[0]['affected_rows'] == 1
    
    # Verify update
    result = temp_db.execute_query("SELECT value FROM test_table WHERE name = 'test1'")
    assert result[0]['value'] == 999


def test_get_schema(temp_db):
    """Test schema extraction"""
    schema = temp_db.get_schema()
    
    assert 'tables' in schema
    assert 'relationships' in schema
    assert 'test_table' in schema['tables']
    
    table_info = schema['tables']['test_table']
    assert 'columns' in table_info
    assert 'primary_keys' in table_info
    assert len(table_info['columns']) == 3


def test_get_schema_for_prompt(temp_db):
    """Test schema formatting for prompts"""
    schema_text = temp_db.get_schema_for_prompt()
    
    assert 'Database Schema:' in schema_text
    assert 'test_table' in schema_text
    assert 'Columns:' in schema_text


def test_validate_sql_valid(temp_db):
    """Test SQL validation for valid query"""
    is_valid, error = temp_db.validate_sql("SELECT * FROM test_table")
    assert is_valid is True
    assert error == "SQL syntax is valid"


def test_validate_sql_invalid(temp_db):
    """Test SQL validation for invalid query"""
    is_valid, error = temp_db.validate_sql("SELECT * FROM nonexistent_table")
    assert is_valid is False
    assert "SQL syntax error" in error or "no such table" in error.lower()


def test_get_table_sample(temp_db):
    """Test getting sample data from table"""
    result = temp_db.get_table_sample('test_table', limit=2)
    assert len(result) == 2
    assert 'name' in result[0]
    assert 'value' in result[0]


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
