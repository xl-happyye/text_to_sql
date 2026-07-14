"""
Tests for complex SQL queries: subqueries, window functions, and CASE expressions.
"""

import pytest
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.db_manager import DatabaseManager
from backend.sql_validator import SQLValidator, SQLExecutor


@pytest.fixture
def temp_db():
    """Create a temporary database with realistic schema for complex query tests."""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)

    db = DatabaseManager(path)

    db.execute_query("""
        CREATE TABLE appointments (
            appointment_id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            appointment_date TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)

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
        (2, 'Bob', 'A+'),
        (3, 'Carol', 'O+'),
        (4, 'David', 'B-')
    """)

    db.execute_query("""
        INSERT INTO appointments (appointment_id, patient_id, doctor_id, appointment_date, status) VALUES
        (1, 1, 10, '2024-01-10', 'completed'),
        (2, 1, 10, '2024-03-15', 'completed'),
        (3, 2, 20, '2024-02-20', 'completed'),
        (4, 3, 10, '2024-04-01', 'completed'),
        (5, 1, 30, '2024-05-12', 'scheduled'),
        (6, 4, 20, '2024-06-18', 'completed')
    """)

    yield db

    db.close()
    os.unlink(path)


@pytest.fixture
def executor(temp_db):
    """SQL executor for the temporary database."""
    validator = SQLValidator(temp_db)
    return SQLExecutor(temp_db, validator)


def test_subquery_in_clause(executor):
    """Test subquery used with IN clause."""
    sql = """
        SELECT full_name FROM patients
        WHERE patient_id IN (
            SELECT patient_id FROM appointments
            WHERE status = 'completed' AND appointment_date BETWEEN '2024-01-01' AND '2024-06-30'
        )
    """
    success, result, error = executor.execute(sql)
    assert success, error
    names = {row['full_name'] for row in result}
    assert names == {'Alice', 'Bob', 'Carol', 'David'}


def test_subquery_correlated(executor):
    """Test correlated subquery in SELECT clause."""
    sql = """
        SELECT p.full_name,
               (SELECT COUNT(*) FROM appointments a WHERE a.patient_id = p.patient_id) AS visit_count
        FROM patients p
        ORDER BY p.full_name
    """
    success, result, error = executor.execute(sql)
    assert success, error
    assert len(result) == 4
    visit_counts = {row['full_name']: row['visit_count'] for row in result}
    assert visit_counts['Alice'] == 3
    assert visit_counts['Bob'] == 1


def test_window_function_row_number(executor):
    """Test ROW_NUMBER window function ordered by appointment date."""
    sql = """
        SELECT patient_id, appointment_date,
               ROW_NUMBER() OVER (PARTITION BY patient_id ORDER BY appointment_date) AS rn
        FROM appointments
    """
    success, result, error = executor.execute(sql)
    assert success, error
    assert len(result) == 6
    alice_rows = [row for row in result if row['patient_id'] == 1]
    assert sorted(row['rn'] for row in alice_rows) == [1, 2, 3]


def test_window_function_rank_dense_rank(executor):
    """Test RANK and DENSE_RANK window functions."""
    sql = """
        SELECT patient_id,
               RANK() OVER (ORDER BY patient_id DESC) AS rnk,
               DENSE_RANK() OVER (ORDER BY patient_id DESC) AS dense_rnk
        FROM appointments
    """
    success, result, error = executor.execute(sql)
    assert success, error
    assert len(result) == 6


def test_case_expression_simple(executor):
    """Test simple CASE expression."""
    sql = """
        SELECT full_name,
               CASE
                   WHEN blood_type = 'O+' THEN 'O type'
                   ELSE 'Other type'
               END AS blood_group
        FROM patients
        ORDER BY full_name
    """
    success, result, error = executor.execute(sql)
    assert success, error
    alice_row = [r for r in result if r['full_name'] == 'Alice'][0]
    assert alice_row['blood_group'] == 'O type'
    bob_row = [r for r in result if r['full_name'] == 'Bob'][0]
    assert bob_row['blood_group'] == 'Other type'


def test_case_expression_with_aggregation(executor):
    """Test CASE expression inside aggregation."""
    sql = """
        SELECT COUNT(CASE WHEN blood_type = 'O+' THEN 1 END) AS o_type_count,
               COUNT(CASE WHEN blood_type != 'O+' THEN 1 END) AS other_count
        FROM patients
    """
    success, result, error = executor.execute(sql)
    assert success, error
    assert result[0]['o_type_count'] == 2
    assert result[0]['other_count'] == 2


def test_cte_with_subquery(executor):
    """Test Common Table Expression (CTE) combined with subquery."""
    sql = """
        WITH completed_visits AS (
            SELECT patient_id, COUNT(*) AS visit_count
            FROM appointments
            WHERE status = 'completed'
            GROUP BY patient_id
        )
        SELECT p.full_name, cv.visit_count
        FROM patients p
        JOIN completed_visits cv ON p.patient_id = cv.patient_id
        ORDER BY cv.visit_count DESC
    """
    success, result, error = executor.execute(sql)
    assert success, error
    assert result[0]['full_name'] == 'Alice'
    assert result[0]['visit_count'] == 2


def test_nested_subquery_and_case(executor):
    """Test combination of nested subquery and CASE expression."""
    sql = """
        SELECT p.full_name,
               CASE
                   WHEN p.patient_id IN (
                       SELECT patient_id FROM appointments
                       GROUP BY patient_id HAVING COUNT(*) > 1
                   ) THEN 'frequent'
                   ELSE 'normal'
               END AS patient_type
        FROM patients p
        ORDER BY p.full_name
    """
    success, result, error = executor.execute(sql)
    assert success, error
    types = {row['full_name']: row['patient_type'] for row in result}
    assert types['Alice'] == 'frequent'
    assert types['David'] == 'normal'


def test_scalar_subquery_in_where(executor):
    """Test scalar subquery in WHERE clause."""
    sql = """
        SELECT full_name FROM patients
        WHERE patient_id = (SELECT patient_id FROM appointments
                            ORDER BY appointment_date DESC LIMIT 1)
    """
    success, result, error = executor.execute(sql)
    assert success, error
    assert len(result) == 1
    assert result[0]['full_name'] == 'David'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
