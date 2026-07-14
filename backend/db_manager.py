"""
Database Manager Module
Handles database connections, schema extraction, and query execution
"""

import sqlite3
import json
import os
import time
from typing import List, Dict, Any, Optional
from contextlib import contextmanager


class DatabaseManager:
    """Manages database connections and operations for the Text-to-SQL system"""
    
    def __init__(self, db_path: str = "database/healthcare.db"):
        """
        Initialize the database manager
        
        Args:
            db_path: Path to the SQLite database file
        """
        # Convert to absolute path if relative
        if not os.path.isabs(db_path):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(script_dir)
            self.db_path = os.path.join(project_root, db_path)
        else:
            self.db_path = db_path
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        self._connection = None
        self._schema_cache = None
        self._schema_cache_time = 0
        self._schema_cache_ttl = 300  # Cache schema for 5 minutes
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections with reuse"""
        if self._connection is None:
            self._connection = sqlite3.connect(self.db_path)
            self._connection.row_factory = sqlite3.Row
        try:
            yield self._connection
        except Exception:
            # On error, close and reset connection
            if self._connection:
                self._connection.close()
                self._connection = None
            raise
    
    def close(self):
        """Close the persistent database connection"""
        if self._connection:
            self._connection.close()
            self._connection = None
        self._schema_cache = None
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        """
        Execute a SQL query and return results as list of dictionaries
        
        Args:
            query: SQL query string
            params: Optional parameters for parameterized queries
            
        Returns:
            List of dictionaries representing rows
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                # For SELECT / EXPLAIN / WITH (CTE) queries, return results
                if query.strip().upper().startswith(('SELECT', 'EXPLAIN', 'WITH')):
                    columns = [description[0] for description in cursor.description]
                    results = []
                    for row in cursor.fetchall():
                        results.append(dict(zip(columns, row)))
                    return results
                else:
                    # For INSERT, UPDATE, DELETE, commit and return affected rows
                    conn.commit()
                    return [{'affected_rows': cursor.rowcount}]
                    
        except sqlite3.Error as e:
            raise Exception(f"Database error: {str(e)}")
    
    def get_schema(self, use_cache: bool = True) -> Dict[str, Any]:
        """
        Extract database schema including tables, columns, and relationships
        
        Args:
            use_cache: Whether to use cached schema
            
        Returns:
            Dictionary containing schema information
        """
        now = time.time()
        if use_cache and self._schema_cache and (now - self._schema_cache_time) < self._schema_cache_ttl:
            return self._schema_cache
        
        schema = {
            'tables': {},
            'relationships': []
        }
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Get all tables
                cursor.execute("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name NOT LIKE 'sqlite_%'
                    ORDER BY name
                """)
                tables = [row[0] for row in cursor.fetchall()]
                
                # Get columns for each table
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
                
                # Get foreign keys (relationships)
                for table in tables:
                    cursor.execute(f"PRAGMA foreign_key_list({table})")
                    for row in cursor.fetchall():
                        relationship = {
                            'from_table': table,
                            'from_column': row[3],
                            'to_table': row[2],
                            'to_column': row[4]
                        }
                        schema['relationships'].append(relationship)
                
                # Cache schema
                self._schema_cache = schema
                self._schema_cache_time = now
                
                return schema
                
        except sqlite3.Error as e:
            raise Exception(f"Error extracting schema: {str(e)}")
    
    def get_schema_for_prompt(self) -> str:
        """
        Format schema information for inclusion in LLM prompts
        
        Returns:
            Formatted string representation of schema
        """
        schema = self.get_schema()
        schema_text = "Database Schema:\n\n"
        
        # Add tables and columns
        for table_name, table_info in schema['tables'].items():
            schema_text += f"Table: {table_name}\n"
            schema_text += "Columns:\n"
            for col in table_info['columns']:
                pk_marker = " (PRIMARY KEY)" if col['primary_key'] else ""
                null_marker = " NOT NULL" if col['not_null'] else ""
                schema_text += f"  - {col['name']}: {col['type']}{pk_marker}{null_marker}\n"
            schema_text += "\n"
        
        # Add relationships
        if schema['relationships']:
            schema_text += "Relationships (Foreign Keys):\n"
            for rel in schema['relationships']:
                schema_text += f"  - {rel['from_table']}.{rel['from_column']} -> {rel['to_table']}.{rel['to_column']}\n"
        
        return schema_text
    
    def validate_sql(self, sql: str) -> tuple[bool, str]:
        """
        Validate SQL syntax without executing it
        
        Args:
            sql: SQL query string
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Use sqlite3's explain to validate syntax
                cursor.execute(f"EXPLAIN {sql}")
                return True, "SQL syntax is valid"
        except sqlite3.Error as e:
            return False, f"SQL syntax error: {str(e)}"
    
    def get_table_sample(self, table_name: str, limit: int = 3) -> List[Dict[str, Any]]:
        """
        Get sample data from a table for better understanding
        
        Args:
            table_name: Name of the table
            limit: Number of rows to return
            
        Returns:
            List of dictionaries representing sample rows
        """
        query = f"SELECT * FROM {table_name} LIMIT {limit}"
        return self.execute_query(query)
    
    def initialize_database(self, schema_file: str = "database/schema.sql", 
                           data_file: str = "database/sample_data.sql"):
        """
        Initialize database with schema and sample data
        
        Args:
            schema_file: Path to schema SQL file
            data_file: Path to sample data SQL file
        """
        try:
            # Convert to absolute paths
            if not os.path.isabs(schema_file):
                script_dir = os.path.dirname(os.path.abspath(__file__))
                project_root = os.path.dirname(script_dir)
                schema_file = os.path.join(project_root, schema_file)
            
            if not os.path.isabs(data_file):
                script_dir = os.path.dirname(os.path.abspath(__file__))
                project_root = os.path.dirname(script_dir)
                data_file = os.path.join(project_root, data_file)
            
            # Read and execute schema
            with open(schema_file, 'r', encoding='utf-8') as f:
                schema_sql = f.read()
            
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.executescript(schema_sql)
                conn.commit()
            
            # Read and execute sample data
            with open(data_file, 'r', encoding='utf-8') as f:
                data_sql = f.read()
            
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.executescript(data_sql)
                conn.commit()
                
            print("Database initialized successfully")
            
        except Exception as e:
            raise Exception(f"Error initializing database: {str(e)}")


if __name__ == "__main__":
    # Test the database manager
    db = DatabaseManager()
    
    # Initialize database
    try:
        db.initialize_database()
        print("Database setup complete")
    except Exception as e:
        print(f"Database already initialized or error: {e}")
    
    # Get schema
    schema = db.get_schema()
    print("\nDatabase Schema:")
    print(json.dumps(schema, indent=2))
    
    # Get schema for prompt
    print("\nSchema for Prompt:")
    print(db.get_schema_for_prompt())
    
    # Test query
    result = db.execute_query("SELECT * FROM patients LIMIT 2")
    print("\nSample patients:")
    print(json.dumps(result, indent=2))
