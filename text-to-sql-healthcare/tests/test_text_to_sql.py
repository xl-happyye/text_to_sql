"""
Tests for Text-to-SQL Converter Module
"""

import pytest
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.db_manager import DatabaseManager
from backend.text_to_sql import TextToSQLConverter


@pytest.fixture
def converter():
    """Create a Text-to-SQL converter for testing"""
    # Use a test database path
    db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'healthcare.db')
    db = DatabaseManager(db_path)
    converter = TextToSQLConverter(db)
    return converter


def test_simple_select_query(converter):
    """Test simple SELECT query conversion"""
    query = "Show all patients"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "SELECT" in sql.upper()
    assert "patients" in sql.lower()


def test_count_query(converter):
    """Test COUNT query conversion"""
    query = "How many doctors are there"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "COUNT" in sql.upper()
    assert "doctors" in sql.lower()


def test_where_query(converter):
    """Test WHERE clause query conversion"""
    query = "Show patients where name is James"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "SELECT" in sql.upper()
    assert "patients" in sql.lower()
    assert "WHERE" in sql.upper()


def test_join_query(converter):
    """Test JOIN query conversion"""
    query = "Show appointments from patients and doctors"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "SELECT" in sql.upper()
    assert "appointments" in sql.lower()


def test_medical_records_query(converter):
    """Test medical records query"""
    query = "Display medical records"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "SELECT" in sql.upper()
    assert "medical_records" in sql.lower()


def test_prescriptions_query(converter):
    """Test prescriptions query"""
    query = "Show prescriptions"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "SELECT" in sql.upper()
    assert "prescriptions" in sql.lower()


def test_departments_query(converter):
    """Test departments query"""
    query = "List all departments"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "SELECT" in sql.upper()
    assert "departments" in sql.lower()


def test_complex_query(converter):
    """Test more complex query"""
    query = "Find patients with hypertension diagnosis"
    sql = converter.convert(query)
    
    assert sql is not None
    assert "SELECT" in sql.upper()


def test_empty_query(converter):
    """Test empty query handling"""
    query = ""
    sql = converter.convert(query)
    
    # Should return a default query
    assert sql is not None


def test_case_insensitivity(converter):
    """Test case insensitive query processing"""
    query1 = "SHOW ALL PATIENTS"
    query2 = "show all patients"
    query3 = "Show All Patients"
    
    sql1 = converter.convert(query1)
    sql2 = converter.convert(query2)
    sql3 = converter.convert(query3)
    
    # All should generate valid SQL
    assert sql1 is not None
    assert sql2 is not None
    assert sql3 is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
