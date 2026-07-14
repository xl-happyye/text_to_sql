"""
Database Adapter Abstraction
Supports SQLite, MySQL, PostgreSQL, and other databases.
"""

import sqlite3
import os
import concurrent.futures
import threading
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from contextlib import contextmanager


class DatabaseAdapter(ABC):
    """Abstract base class for database adapters"""
    
    @abstractmethod
    def get_connection(self):
        """Get a database connection"""
        pass
    
    @abstractmethod
    def execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        """Execute a query and return results"""
        pass
    
    @abstractmethod
    def execute_query_with_timeout(self, query: str, params: Optional[tuple] = None, timeout_seconds: int = 30) -> List[Dict[str, Any]]:
        """Execute a query with timeout protection"""
        pass
    
    @abstractmethod
    def get_schema(self) -> Dict[str, Any]:
        """Get database schema"""
        pass
    
    @abstractmethod
    def get_schema_for_prompt(self) -> str:
        """Get schema formatted for LLM prompt"""
        pass
    
    @abstractmethod
    def validate_sql(self, sql: str) -> tuple:
        """Validate SQL syntax"""
        pass
    
    @abstractmethod
    def get_table_sample(self, table_name: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Get sample data from a table"""
        pass
    
    @abstractmethod
    def close(self):
        """Close any persistent connections"""
        pass


class SQLiteAdapter(DatabaseAdapter):
    """SQLite database adapter"""
    
    def __init__(self, db_path: str = "database/healthcare.db"):
        # Convert to absolute path if relative
        if not os.path.isabs(db_path):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(script_dir)
            self.db_path = os.path.join(project_root, db_path)
        else:
            self.db_path = db_path
        
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        # Use thread-local storage to avoid SQLite cross-thread issues
        self._local = threading.local()
        self._schema_cache = None
        self._schema_cache_time = 0
        self._schema_cache_ttl = 300
    
    @contextmanager
    def get_connection(self):
        """Context manager for SQLite connections with thread-local reuse"""
        if not hasattr(self._local, 'connection') or self._local.connection is None:
            self._local.connection = sqlite3.connect(self.db_path)
            self._local.connection.row_factory = sqlite3.Row
        try:
            yield self._local.connection
        except Exception:
            if self._local.connection:
                self._local.connection.close()
                self._local.connection = None
            raise
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith(('SELECT', 'EXPLAIN', 'WITH')):
                columns = [description[0] for description in cursor.description]
                results = []
                for row in cursor.fetchall():
                    results.append(dict(zip(columns, row)))
                return results
            else:
                conn.commit()
                return [{'affected_rows': cursor.rowcount}]
    
    def _execute_query_on_new_conn(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        """Execute query on a new connection (used for timeout isolation)"""
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            cursor = conn.cursor()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith(('SELECT', 'EXPLAIN', 'WITH')):
                columns = [description[0] for description in cursor.description]
                results = []
                for row in cursor.fetchall():
                    results.append(dict(zip(columns, row)))
                return results
            else:
                conn.commit()
                return [{'affected_rows': cursor.rowcount}]
        finally:
            conn.close()
    
    def execute_query_with_timeout(self, query: str, params: Optional[tuple] = None, timeout_seconds: int = 30) -> List[Dict[str, Any]]:
        """Execute query with a timeout. Note: SQLite on Windows cannot truly interrupt a running query; we can only return timeout if it doesn't finish in time."""
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(self._execute_query_on_new_conn, query, params)
            try:
                return future.result(timeout=timeout_seconds)
            except concurrent.futures.TimeoutError:
                raise Exception(f"Query execution timed out after {timeout_seconds} seconds")
    
    def get_schema(self, use_cache: bool = True) -> Dict[str, Any]:
        import time
        now = time.time()
        if use_cache and self._schema_cache and (now - self._schema_cache_time) < self._schema_cache_ttl:
            return self._schema_cache
        
        schema = {'tables': {}, 'relationships': []}
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
            tables = [row[0] for row in cursor.fetchall()]
            
            for table in tables:
                cursor.execute(f"PRAGMA table_info({table})")
                columns = []
                primary_keys = []
                for row in cursor.fetchall():
                    col_info = {
                        'name': row[1],
                        'type': row[2],
                        'not_null': bool(row[3]),
                        'default_value': row[4],
                        'primary_key': bool(row[5])
                    }
                    columns.append(col_info)
                    if row[5]:
                        primary_keys.append(row[1])
                
                schema['tables'][table] = {
                    'columns': columns,
                    'primary_keys': primary_keys
                }
            
            for table in tables:
                cursor.execute(f"PRAGMA foreign_key_list({table})")
                for row in cursor.fetchall():
                    schema['relationships'].append({
                        'from_table': table,
                        'from_column': row[3],
                        'to_table': row[2],
                        'to_column': row[4]
                    })
        
        self._schema_cache = schema
        self._schema_cache_time = now
        return schema
    
    def get_schema_for_prompt(self) -> str:
        schema = self.get_schema()
        schema_text = "Database Schema:\n\n"
        
        for table_name, table_info in schema['tables'].items():
            schema_text += f"Table: {table_name}\n"
            schema_text += "Columns:\n"
            for col in table_info['columns']:
                pk_marker = " (PRIMARY KEY)" if col['primary_key'] else ""
                null_marker = " NOT NULL" if col['not_null'] else ""
                schema_text += f"  - {col['name']}: {col['type']}{pk_marker}{null_marker}\n"
            schema_text += "\n"
        
        if schema['relationships']:
            schema_text += "Relationships (Foreign Keys):\n"
            for rel in schema['relationships']:
                schema_text += f"  - {rel['from_table']}.{rel['from_column']} -> {rel['to_table']}.{rel['to_column']}\n"
        
        return schema_text
    
    def validate_sql(self, sql: str) -> tuple:
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(f"EXPLAIN {sql}")
                return True, "SQL syntax is valid"
        except sqlite3.Error as e:
            return False, f"SQL syntax error: {str(e)}"
    
    def get_table_sample(self, table_name: str, limit: int = 3) -> List[Dict[str, Any]]:
        query = f"SELECT * FROM {table_name} LIMIT {limit}"
        return self.execute_query(query)
    
    def initialize_database(self, schema_file: str = "database/schema.sql", data_file: str = "database/database.sql"):
        if not os.path.isabs(schema_file):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(script_dir)
            schema_file = os.path.join(project_root, schema_file)
        
        if not os.path.isabs(data_file):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(script_dir)
            data_file = os.path.join(project_root, data_file)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if os.path.exists(schema_file):
                with open(schema_file, 'r', encoding='utf-8') as f:
                    cursor.executescript(f.read())
            if os.path.exists(data_file):
                with open(data_file, 'r', encoding='utf-8') as f:
                    cursor.executescript(f.read())
            conn.commit()
    
    def close(self):
        if hasattr(self._local, 'connection') and self._local.connection:
            self._local.connection.close()
            self._local.connection = None


class PostgreSQLAdapter(DatabaseAdapter):
    """PostgreSQL database adapter (placeholder)"""
    
    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self._connection = None
    
    def get_connection(self):
        try:
            import psycopg2
            if self._connection is None:
                self._connection = psycopg2.connect(self.connection_string)
            return self._connection
        except ImportError:
            raise ImportError("psycopg2 not installed. Install: pip install psycopg2-binary")
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        import psycopg2
        conn = self.get_connection()
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        
        if query.strip().upper().startswith('SELECT'):
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            return [dict(zip(columns, row)) for row in rows]
        else:
            conn.commit()
            return [{'affected_rows': cursor.rowcount}]
    
    def execute_query_with_timeout(self, query: str, params: Optional[tuple] = None, timeout_seconds: int = 30) -> List[Dict[str, Any]]:
        import psycopg2
        conn = self.get_connection()
        cursor = conn.cursor()
        # Set statement timeout in milliseconds
        cursor.execute(f"SET statement_timeout = {timeout_seconds * 1000}")
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith(('SELECT', 'EXPLAIN')):
                columns = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                return [dict(zip(columns, row)) for row in rows]
            else:
                conn.commit()
                return [{'affected_rows': cursor.rowcount}]
        except psycopg2.extensions.QueryCanceledError as e:
            raise Exception(f"Query execution timed out after {timeout_seconds} seconds") from e
    
    def get_schema(self, use_cache: bool = True) -> Dict[str, Any]:
        import psycopg2
        schema = {'tables': {}, 'relationships': []}
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            ORDER BY table_name
        """)
        tables = [row[0] for row in cursor.fetchall()]
        
        # Primary keys
        primary_keys = {}
        cursor.execute("""
            SELECT kcu.table_name, kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = 'public'
        """)
        for table_name, column_name in cursor.fetchall():
            if table_name not in primary_keys:
                primary_keys[table_name] = []
            primary_keys[table_name].append(column_name)
        
        # Foreign keys
        cursor.execute("""
            SELECT kcu.table_name, kcu.column_name,
                   ccu.table_name AS referenced_table,
                   ccu.column_name AS referenced_column
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            JOIN information_schema.constraint_column_usage ccu
                ON tc.constraint_name = ccu.constraint_name
                AND tc.table_schema = ccu.table_schema
            WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
        """)
        for row in cursor.fetchall():
            schema['relationships'].append({
                'from_table': row[0],
                'from_column': row[1],
                'to_table': row[2],
                'to_column': row[3]
            })
        
        for table in tables:
            cursor.execute("""
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns
                WHERE table_name = %s AND table_schema = 'public'
                ORDER BY ordinal_position
            """, (table,))
            columns = []
            for row in cursor.fetchall():
                columns.append({
                    'name': row[0],
                    'type': row[1],
                    'not_null': row[2] == 'NO',
                    'default_value': row[3],
                    'primary_key': row[0] in primary_keys.get(table, [])
                })
            schema['tables'][table] = {'columns': columns, 'primary_keys': primary_keys.get(table, [])}
        
        return schema
    
    def get_schema_for_prompt(self) -> str:
        return self._schema_to_text(self.get_schema())
    
    def _schema_to_text(self, schema: Dict[str, Any]) -> str:
        """Convert schema dict to prompt text"""
        schema_text = "Database Schema:\n\n"
        for table_name, table_info in schema['tables'].items():
            schema_text += f"Table: {table_name}\n"
            schema_text += "Columns:\n"
            for col in table_info['columns']:
                pk_marker = " (PRIMARY KEY)" if col.get('primary_key') else ""
                null_marker = " NOT NULL" if col.get('not_null') else ""
                schema_text += f"  - {col['name']}: {col['type']}{pk_marker}{null_marker}\n"
            schema_text += "\n"
        
        if schema['relationships']:
            schema_text += "Relationships (Foreign Keys):\n"
            for rel in schema['relationships']:
                schema_text += f"  - {rel['from_table']}.{rel['from_column']} -> {rel['to_table']}.{rel['to_column']}\n"
        
        return schema_text
    
    def validate_sql(self, sql: str) -> tuple:
        # Use EXPLAIN for validation
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(f"EXPLAIN {sql}")
            cursor.fetchall()
            return True, "SQL syntax is valid"
        except Exception as e:
            return False, f"SQL syntax error: {str(e)}"
    
    def get_table_sample(self, table_name: str, limit: int = 3) -> List[Dict[str, Any]]:
        query = f"SELECT * FROM {table_name} LIMIT {limit}"
        return self.execute_query(query)
    
    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None


class MySQLAdapter(DatabaseAdapter):
    """MySQL database adapter (placeholder)"""
    
    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self._connection = None
    
    def get_connection(self):
        try:
            import pymysql
            if self._connection is None:
                self._connection = pymysql.connect(self.connection_string)
            return self._connection
        except ImportError:
            raise ImportError("pymysql not installed. Install: pip install pymysql")
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        import pymysql
        conn = self.get_connection()
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        
        if query.strip().upper().startswith('SELECT'):
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            return [dict(zip(columns, row)) for row in rows]
        else:
            conn.commit()
            return [{'affected_rows': cursor.rowcount}]
    
    def execute_query_with_timeout(self, query: str, params: Optional[tuple] = None, timeout_seconds: int = 30) -> List[Dict[str, Any]]:
        import pymysql
        conn = self.get_connection()
        cursor = conn.cursor()
        # Set max execution time in milliseconds (for MySQL 5.7+)
        cursor.execute(f"SET SESSION MAX_EXECUTION_TIME={timeout_seconds * 1000}")
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith(('SELECT', 'EXPLAIN')):
                columns = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                return [dict(zip(columns, row)) for row in rows]
            else:
                conn.commit()
                return [{'affected_rows': cursor.rowcount}]
        except pymysql.err.OperationalError as e:
            if 'max_execution_time' in str(e).lower() or 'timeout' in str(e).lower():
                raise Exception(f"Query execution timed out after {timeout_seconds} seconds") from e
            raise
    
    def get_schema(self, use_cache: bool = True) -> Dict[str, Any]:
        import pymysql
        schema = {'tables': {}, 'relationships': []}
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'
            ORDER BY table_name
        """)
        tables = [row[0] for row in cursor.fetchall()]
        
        # Primary keys
        primary_keys = {}
        cursor.execute("""
            SELECT kcu.table_name, kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            WHERE tc.constraint_type = 'PRIMARY KEY'
              AND tc.table_schema = DATABASE()
        """)
        for table_name, column_name in cursor.fetchall():
            if table_name not in primary_keys:
                primary_keys[table_name] = []
            primary_keys[table_name].append(column_name)
        
        # Foreign keys
        cursor.execute("""
            SELECT kcu.table_name, kcu.column_name,
                   kcu.referenced_table_name,
                   kcu.referenced_column_name
            FROM information_schema.key_column_usage kcu
            WHERE kcu.table_schema = DATABASE()
              AND kcu.referenced_table_name IS NOT NULL
        """)
        for row in cursor.fetchall():
            schema['relationships'].append({
                'from_table': row[0],
                'from_column': row[1],
                'to_table': row[2],
                'to_column': row[3]
            })
        
        for table in tables:
            cursor.execute("""
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns
                WHERE table_name = %s AND table_schema = DATABASE()
                ORDER BY ordinal_position
            """, (table,))
            columns = []
            for row in cursor.fetchall():
                columns.append({
                    'name': row[0],
                    'type': row[1],
                    'not_null': row[2] == 'NO',
                    'default_value': row[3],
                    'primary_key': row[0] in primary_keys.get(table, [])
                })
            schema['tables'][table] = {'columns': columns, 'primary_keys': primary_keys.get(table, [])}
        
        return schema
    
    def get_schema_for_prompt(self) -> str:
        return self._schema_to_text(self.get_schema())
    
    def _schema_to_text(self, schema: Dict[str, Any]) -> str:
        """Convert schema dict to prompt text"""
        schema_text = "Database Schema:\n\n"
        for table_name, table_info in schema['tables'].items():
            schema_text += f"Table: {table_name}\n"
            schema_text += "Columns:\n"
            for col in table_info['columns']:
                pk_marker = " (PRIMARY KEY)" if col.get('primary_key') else ""
                null_marker = " NOT NULL" if col.get('not_null') else ""
                schema_text += f"  - {col['name']}: {col['type']}{pk_marker}{null_marker}\n"
            schema_text += "\n"
        
        if schema['relationships']:
            schema_text += "Relationships (Foreign Keys):\n"
            for rel in schema['relationships']:
                schema_text += f"  - {rel['from_table']}.{rel['from_column']} -> {rel['to_table']}.{rel['to_column']}\n"
        
        return schema_text
    
    def validate_sql(self, sql: str) -> tuple:
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(f"EXPLAIN {sql}")
            cursor.fetchall()
            return True, "SQL syntax is valid"
        except Exception as e:
            return False, f"SQL syntax error: {str(e)}"
    
    def get_table_sample(self, table_name: str, limit: int = 3) -> List[Dict[str, Any]]:
        query = f"SELECT * FROM {table_name} LIMIT {limit}"
        return self.execute_query(query)
    
    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None


def create_adapter(db_type: str = "sqlite", **kwargs) -> DatabaseAdapter:
    """
    Factory function to create database adapters
    
    Args:
        db_type: Type of database (sqlite, postgresql, mysql)
        **kwargs: Database-specific connection parameters
        
    Returns:
        DatabaseAdapter instance
    """
    db_type = db_type.lower()
    
    if db_type == "sqlite":
        return SQLiteAdapter(kwargs.get('db_path', 'database/healthcare.db'))
    elif db_type == "postgresql":
        return PostgreSQLAdapter(kwargs.get('connection_string'))
    elif db_type == "mysql":
        return MySQLAdapter(kwargs.get('connection_string'))
    else:
        raise ValueError(f"Unsupported database type: {db_type}")


if __name__ == "__main__":
    adapter = create_adapter("sqlite", db_path="database/healthcare.db")
    print(adapter.get_schema_for_prompt())
