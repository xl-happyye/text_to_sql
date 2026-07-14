"""
SQL Validator Module
Handles SQL validation, error detection, and correction
"""

import re
import sqlite3
import threading
from typing import Tuple, List, Optional
from backend.db_manager import DatabaseManager


class SQLValidator:
    """Validates SQL queries and provides error correction suggestions"""
    
    def __init__(self, db_manager: DatabaseManager, llm_fixer=None):
        """
        Initialize the SQL validator
        
        Args:
            db_manager: DatabaseManager instance
            llm_fixer: Optional LLM-based SQL fixer (object with fix_sql method)
        """
        self.db_manager = db_manager
        self.schema = db_manager.get_schema()
        self.llm_fixer = llm_fixer
    
    def validate(self, sql: str) -> Tuple[bool, Optional[str]]:
        """
        Validate SQL query
        
        Args:
            sql: SQL query string
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Basic syntax checks
        is_valid, syntax_error = self._check_basic_syntax(sql)
        if is_valid is False:
            return False, syntax_error
        
        # Check table existence
        table_error = self._check_tables_exist(sql)
        if table_error:
            return False, table_error
        
        # Check column existence
        column_error = self._check_columns_exist(sql)
        if column_error:
            return False, column_error
        
        # Validate with database
        is_valid, db_error = self.db_manager.validate_sql(sql)
        if not is_valid:
            return False, db_error
        
        # Check for dangerous operations
        security_error = self._check_security(sql)
        if security_error:
            return False, security_error
        
        return True, None
    
    def _check_basic_syntax(self, sql: str) -> Tuple[Optional[bool], Optional[str]]:
        """Check basic SQL syntax, returns (is_valid, error). None means no error."""
        sql = sql.strip()
        
        # Check if query is empty
        if not sql:
            return False, "Empty SQL query"
        
        # Check for balanced parentheses
        if sql.count('(') != sql.count(')'):
            return False, "Unbalanced parentheses"
        
        # Check for basic SQL structure (allow WITH/CTE statements that are SELECT-based)
        if not re.match(r'^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|WITH)', sql, re.IGNORECASE):
            return False, "Query must start with SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, or WITH"
        
        # Check for semicolon at end (optional but recommended)
        if not sql.endswith(';'):
            # It's okay, but we might want to add it
            pass
        
        return None, None
    
    def _check_tables_exist(self, sql: str) -> Optional[str]:
        """Check if all tables in the query exist in the database"""
        # Extract table names from SQL
        table_pattern = r'(?:FROM|JOIN|INTO|UPDATE|TABLE)\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        matches = re.findall(table_pattern, sql, re.IGNORECASE)

        valid_tables = set(self.schema['tables'].keys())

        # CTE names defined by WITH clause are also valid for this query
        valid_tables |= set(self._extract_cte_names(sql))

        for table in matches:
            if table.lower() not in [t.lower() for t in valid_tables]:
                return f"Table '{table}' does not exist in database"

        return None

    def _extract_cte_names(self, sql: str) -> List[str]:
        """Extract CTE names defined in a WITH clause."""
        # Match WITH <name> [(cols)] AS or , <name> [(cols)] AS
        cte_pattern = r'(?:WITH|,\s*)\s+([a-zA-Z_][a-zA-Z0-9_]*)(?:\s*\([^)]*\))?\s+AS'
        return re.findall(cte_pattern, sql, re.IGNORECASE)
    
    def _check_columns_exist(self, sql: str) -> Optional[str]:
        """Check if all columns in the query exist"""
        # Extract column names from SELECT clause
        select_pattern = r'SELECT\s+(.+?)\s+FROM'
        match = re.search(select_pattern, sql, re.IGNORECASE)
        
        if match:
            columns_str = match.group(1)
            
            # Skip if it's SELECT *
            if columns_str.strip() == '*':
                return None
            
            # Parse columns (handle commas, functions, etc.)
            columns = self._parse_columns(columns_str)
            
            for col in columns:
                # Skip if it's a function call or aggregate
                if '(' in col or col in ('*',):
                    continue
                
                # Skip if it's a SQL keyword
                if col.upper() in ('COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'DISTINCT'):
                    continue
                
                # Check if column exists in any table
                found = False
                for table_name, table_info in self.schema['tables'].items():
                    table_columns = [c['name'].lower() for c in table_info['columns']]
                    if col.lower() in table_columns:
                        found = True
                        break
                
                if not found:
                    return f"Column '{col}' does not exist in any table"
        
        return None
    
    def _parse_columns(self, columns_str: str) -> List[str]:
        """Parse column names from SELECT clause"""
        columns = []
        
        # Split by comma, but respect parentheses
        parts = []
        current = ""
        paren_count = 0
        
        for char in columns_str:
            if char == '(':
                paren_count += 1
                current += char
            elif char == ')':
                paren_count -= 1
                current += char
            elif char == ',' and paren_count == 0:
                parts.append(current.strip())
                current = ""
            else:
                current += char
        
        if current.strip():
            parts.append(current.strip())
        
        # Extract column names from each part
        for part in parts:
            # Remove function call arguments first to avoid accidentally treating
            # dotted column names inside function calls as table aliases.
            part = re.sub(r'\([^)]*\)', '', part)

            # Remove AS aliases (case-insensitive)
            if re.search(r'\s+as\s+', part, re.IGNORECASE):
                part = re.split(r'\s+as\s+', part, flags=re.IGNORECASE, maxsplit=1)[0].strip()

            # Remove table aliases (e.g., patients.first_name -> first_name)
            if '.' in part:
                part = part.split('.')[-1]

            # Clean up
            part = part.strip()
            if part and part != '*':
                columns.append(part)
        
        return columns
    
    def _check_security(self, sql: str) -> Optional[str]:
        """Check for potentially dangerous SQL operations"""
        sql_upper = sql.upper()

        # Allow read-only queries: SELECT, EXPLAIN, and SELECT-based CTEs (WITH ... SELECT)
        if not re.match(r'^\s*(SELECT|EXPLAIN|WITH)\b', sql, re.IGNORECASE):
            return "Only SELECT/EXPLAIN/WITH-SELECT queries are allowed; non-SELECT operations are not allowed"

        # WITH statements must contain SELECT and not INSERT/UPDATE/DELETE as the main command
        if re.match(r'^\s*WITH\b', sql, re.IGNORECASE):
            if not re.search(r'\bSELECT\b', sql, re.IGNORECASE):
                return "WITH statement must contain SELECT"
            if re.search(r'\b(INSERT|UPDATE|DELETE)\b', sql, re.IGNORECASE):
                return "Only SELECT-based CTEs are allowed; INSERT/UPDATE/DELETE inside CTE are not allowed"

        # Block destructive DDL operations
        if re.search(r'\bDROP\s+(TABLE|DATABASE|INDEX|VIEW)\b', sql, re.IGNORECASE):
            return "DROP operations are not allowed"

        if re.search(r'\bTRUNCATE\s+TABLE\b', sql, re.IGNORECASE):
            return "TRUNCATE operations are not allowed"

        if re.search(r'\bALTER\s+TABLE\b', sql, re.IGNORECASE):
            return "ALTER operations are not allowed"

        if re.search(r'\bCREATE\s+(TABLE|DATABASE|INDEX|VIEW)\b', sql, re.IGNORECASE):
            return "CREATE operations are not allowed"

        # Block multiple statements (prevent injection)
        if sql.count(';') > 1:
            return "Multiple SQL statements are not allowed"

        return None
    
    def suggest_correction(self, sql: str, error: str) -> str:
        """
        Suggest a correction for invalid SQL
        
        Args:
            sql: Invalid SQL query
            error: Error message
            
        Returns:
            Corrected SQL query
        """
        sql = sql.strip()
        
        # Add missing semicolon
        if not sql.endswith(';'):
            sql += ';'
        
        # Try LLM-based correction if available
        if self.llm_fixer and hasattr(self.llm_fixer, 'fix_sql'):
            try:
                fixed = self.llm_fixer.fix_sql(sql, error)
                if fixed:
                    return fixed
            except Exception:
                pass
        
        # Fix table names
        if "does not exist" in error:
            table_match = re.search(r"Table '([^']+)' does not exist", error)
            if table_match:
                invalid_table = table_match.group(1)
                valid_tables = list(self.schema['tables'].keys())
                closest = self._find_closest_match(invalid_table, valid_tables)
                if closest:
                    sql = re.sub(r'\b' + re.escape(invalid_table) + r'\b', closest, sql, flags=re.IGNORECASE)
        
        # Fix column names
        if "does not exist" in error and "Column" in error:
            col_match = re.search(r"Column '([^']+)' does not exist", error)
            if col_match:
                invalid_col = col_match.group(1)
                all_columns = []
                for table_info in self.schema['tables'].values():
                    all_columns.extend([c['name'] for c in table_info['columns']])
                closest = self._find_closest_match(invalid_col, all_columns)
                if closest:
                    sql = re.sub(r'\b' + re.escape(invalid_col) + r'\b', closest, sql, flags=re.IGNORECASE)
        
        # Fix missing quotes around string literals in WHERE clause (heuristic)
        # Example: WHERE status = completed -> WHERE status = 'completed'
        def quote_bare_strings(match):
            return f" = '{match.group(1)}'"
        sql = re.sub(r"=\s+([^\s'\"0-9][^\s'\";]*)", quote_bare_strings, sql, flags=re.IGNORECASE)
        
        # Add safety LIMIT if missing (for SELECT queries)
        if sql.upper().startswith('SELECT') and 'LIMIT' not in sql.upper():
            sql = sql.rstrip(';')
            sql += ' LIMIT 100;'
        
        return sql
    
    def _find_closest_match(self, target: str, candidates: List[str]) -> Optional[str]:
        """Find the closest matching string using simple similarity"""
        target = target.lower()
        
        # First try exact match (case-insensitive)
        for candidate in candidates:
            if candidate.lower() == target:
                return candidate
        
        # Try contains
        for candidate in candidates:
            if target in candidate.lower() or candidate.lower() in target:
                return candidate
        
        # Try simple similarity (starts with)
        for candidate in candidates:
            if candidate.lower().startswith(target[:3]):
                return candidate
        
        return None
    
    def add_safety_limit(self, sql: str, max_rows: int = 100, add_limit: bool = True) -> str:
        """
        Add LIMIT clause to SELECT queries for safety
        
        Args:
            sql: SQL query
            max_rows: Maximum number of rows to return
            add_limit: Whether to add LIMIT (default: True)
            
        Returns:
            SQL query with LIMIT clause (if add_limit=True)
        """
        sql = sql.strip()
        
        # Only add LIMIT to SELECT queries if requested
        if add_limit and sql.upper().startswith('SELECT'):
            # Check if LIMIT already exists
            if 'LIMIT' not in sql.upper():
                sql = sql.rstrip(';')
                sql += f' LIMIT {max_rows}'
                if not sql.endswith(';'):
                    sql += ';'
        
        return sql


class SQLExecutor:
    """Executes SQL queries with error handling, timeout, and retry logic"""
    
    def __init__(self, db_manager: DatabaseManager, validator: SQLValidator):
        """
        Initialize the SQL executor
        
        Args:
            db_manager: DatabaseManager instance
            validator: SQLValidator instance
        """
        self.db_manager = db_manager
        self.validator = validator
    
    def execute(self, sql: str, max_retries: int = 2, timeout_seconds: int = 30, max_rows: int = 1000) -> Tuple[bool, any, Optional[str]]:
        """
        Execute SQL query with validation, timeout, and retry logic
        
        Args:
            sql: SQL query string
            max_retries: Maximum number of retry attempts
            timeout_seconds: Maximum query execution time
            max_rows: Maximum rows to return (safety limit)
            
        Returns:
            Tuple of (success, result, error_message)
        """
        original_sql = sql
        
        for attempt in range(max_retries + 1):
            try:
                # Validate SQL
                is_valid, error = self.validator.validate(sql)
                if not is_valid:
                    if attempt < max_retries:
                        # Try to correct with LLM if available
                        sql = self.validator.suggest_correction(sql, error)
                        continue
                    else:
                        return False, None, error
                
                # Execute query with timeout and safety limit
                result = self._execute_with_timeout(sql, timeout_seconds, max_rows)
                return True, result, None
                
            except Exception as e:
                if attempt < max_retries:
                    # Try to correct
                    sql = self.validator.suggest_correction(sql, str(e))
                    continue
                else:
                    return False, None, str(e)
        
        return False, None, "Max retries exceeded"
    
    def _execute_with_timeout(self, sql: str, timeout_seconds: int, max_rows: int):
        """Execute SQL with safety limits and adapter-level timeout"""
        # Add safety LIMIT for SELECT if not present
        safe_sql = sql.strip()
        if safe_sql.upper().startswith('SELECT') and 'LIMIT' not in safe_sql.upper():
            safe_sql = safe_sql.rstrip(';')
            safe_sql += f' LIMIT {max_rows + 1}'
        
        # Use adapter-level timeout if available, otherwise fallback
        if hasattr(self.db_manager, 'execute_query_with_timeout'):
            rows = self.db_manager.execute_query_with_timeout(safe_sql, timeout_seconds=timeout_seconds)
        else:
            rows = self.db_manager.execute_query(safe_sql)
        
        # Check if too many rows
        if len(rows) > max_rows:
            return rows[:max_rows]
        
        return rows


if __name__ == "__main__":
    # Test the validator
    db = DatabaseManager()
    validator = SQLValidator(db)
    executor = SQLExecutor(db, validator)
    
    # Test queries
    test_queries = [
        "SELECT * FROM patients",
        "SELECT * FROM invalid_table",
        "SELECT invalid_column FROM patients",
        "DROP TABLE patients",
        "SELECT first_name, last_name FROM patients"
    ]
    
    for query in test_queries:
        print(f"Query: {query}")
        is_valid, error = validator.validate(query)
        print(f"Valid: {is_valid}")
        if error:
            print(f"Error: {error}")
            corrected = validator.suggest_correction(query, error)
            print(f"Corrected: {corrected}")
        
        # Try execution
        success, result, exec_error = executor.execute(query)
        print(f"Executed: {success}")
        if exec_error:
            print(f"Execution error: {exec_error}")
        print()
