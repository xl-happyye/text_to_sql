"""
Text-to-SQL Converter Module
Handles conversion of natural language to SQL using LLM
"""

import re
from typing import Optional, Dict, Any, List
from backend.db_manager import DatabaseManager


class TextToSQLConverter:
    """Converts natural language queries to SQL using LLM"""
    
    def __init__(self, db_manager: DatabaseManager, model_name: str = "gpt-3.5-turbo"):
        """
        Initialize the Text-to-SQL converter
        
        Args:
            db_manager: DatabaseManager instance
            model_name: Name of the LLM model to use
        """
        self.db_manager = db_manager
        self.model_name = model_name
        self.schema_info = db_manager.get_schema_for_prompt()
        
        # For demo purposes, we'll use a rule-based approach
        # In production, integrate with actual LLM (OpenAI, HuggingFace, etc.)
        self._setup_rules()
    
    def _setup_rules(self):
        """Setup rule-based patterns for common query types"""
        self.patterns = {
            # Simple SELECT queries
            r'(?i)(show|list|display|get|find|what|which|how many)\s+(.+?)\s+(from|in)\s+(\w+)': 
                self._handle_simple_select,
            
            # COUNT queries
            r'(?i)(how many|count|number of)\s+(.+?)\s+(in|from)\s+(\w+)':
                self._handle_count,
            
            # Queries with WHERE conditions
            r'(?i)(show|list|display|get|find)\s+(.+?)\s+(where|with|who|whose)\s+(.+?)\s+(in|from)\s+(\w+)':
                self._handle_where_select,
            
            # JOIN queries
            r'(?i)(show|list|display|get|find)\s+(.+?)\s+from\s+(\w+)\s+(?:and|with|join)\s+(\w+)':
                self._handle_join,
        }
    
    def _handle_simple_select(self, match):
        """Handle simple SELECT queries"""
        columns = match.group(2).strip()
        table = match.group(4).strip()
        
        # Map natural language to column names
        column_map = {
            'patients': '*',
            'doctors': '*',
            'appointments': '*',
            'medical records': '*',
            'prescriptions': '*',
            'departments': '*',
            'all': '*'
        }
        
        # Handle specific column requests
        if columns.lower() in ['all', 'everything']:
            columns = '*'
        elif columns.lower() in ['patient', 'patients']:
            columns = '*'
        elif columns.lower() in ['doctor', 'doctors']:
            columns = '*'
        else:
            columns = '*'
        
        return f"SELECT {columns} FROM {table}"
    
    def _handle_count(self, match):
        """Handle COUNT queries"""
        entity = match.group(2).strip()
        table = match.group(4).strip()
        
        return f"SELECT COUNT(*) as count FROM {table}"
    
    def _handle_where_select(self, match):
        """Handle SELECT with WHERE clause"""
        columns = match.group(2).strip()
        condition = match.group(4).strip()
        table = match.group(6).strip()
        
        # Parse condition
        where_clause = self._parse_condition(condition, table)
        
        return f"SELECT * FROM {table} WHERE {where_clause}"
    
    def _handle_join(self, match):
        """Handle JOIN queries"""
        columns = match.group(2).strip()
        table1 = match.group(3).strip()
        table2 = match.group(4).strip()
        
        # Find relationship between tables
        schema = self.db_manager.get_schema()
        join_condition = self._find_join_condition(table1, table2, schema)
        
        if join_condition:
            return f"SELECT * FROM {table1} JOIN {table2} ON {join_condition}"
        else:
            return f"SELECT * FROM {table1}, {table2}"
    
    def _parse_condition(self, condition: str, table: str) -> str:
        """Parse natural language condition to SQL WHERE clause"""
        condition = condition.lower().strip()
        
        # Common patterns
        if 'name is' in condition or 'named' in condition:
            name = condition.split('is')[-1].split('named')[-1].strip()
            return f"first_name LIKE '%{name}%' OR last_name LIKE '%{name}%'"
        
        elif 'diagnosis' in condition:
            diagnosis = condition.replace('diagnosis', '').replace('is', '').strip()
            return f"diagnosis LIKE '%{diagnosis}%'"
        
        elif 'department' in condition or 'cardiology' in condition or 'neurology' in condition or 'orthopedics' in condition or 'pediatrics' in condition:
            # Handle department names
            if 'cardiology' in condition:
                return f"department_id = (SELECT department_id FROM departments WHERE department_name LIKE '%Cardiology%')"
            elif 'neurology' in condition:
                return f"department_id = (SELECT department_id FROM departments WHERE department_name LIKE '%Neurology%')"
            elif 'orthopedics' in condition:
                return f"department_id = (SELECT department_id FROM departments WHERE department_name LIKE '%Orthopedics%')"
            elif 'pediatrics' in condition:
                return f"department_id = (SELECT department_id FROM departments WHERE department_name LIKE '%Pediatrics%')"
            else:
                dept = condition.replace('department', '').replace('in', '').replace('is', '').strip()
                return f"department_id IN (SELECT department_id FROM departments WHERE department_name LIKE '%{dept}%')"
        
        elif 'specialty' in condition:
            specialty = condition.replace('specialty', '').replace('is', '').strip()
            return f"specialty LIKE '%{specialty}%'"
        
        elif 'status' in condition:
            status = condition.replace('status', '').replace('is', '').strip()
            return f"status = '{status}'"
        
        elif 'after' in condition:
            date = condition.replace('after', '').strip()
            return f"appointment_date > '{date}'"
        
        elif 'before' in condition:
            date = condition.replace('before', '').strip()
            return f"appointment_date < '{date}'"
        
        else:
            # Default: try to match as text
            return f"first_name LIKE '%{condition}%' OR last_name LIKE '%{condition}%'"
    
    def _find_join_condition(self, table1: str, table2: str, schema: Dict) -> Optional[str]:
        """Find foreign key relationship between two tables"""
        for rel in schema['relationships']:
            if (rel['from_table'] == table1 and rel['to_table'] == table2):
                return f"{table1}.{rel['from_column']} = {table2}.{rel['to_column']}"
            elif (rel['from_table'] == table2 and rel['to_table'] == table1):
                return f"{table1}.{rel['to_column']} = {table2}.{rel['from_column']}"
        return None
    
    def _get_tables(self) -> List[str]:
        """Return list of table names in the database"""
        return list(self.db_manager.get_schema().get('tables', {}).keys())
    
    def _resolve_table(self, phrase: str) -> str:
        """Map a natural language phrase to a database table name"""
        phrase = phrase.strip().lower()
        # Multi-word table aliases
        aliases = {
            'medical records': 'medical_records',
            'medical record': 'medical_records',
            'prescription items': 'prescription_items',
            'prescription item': 'prescription_items',
            'all patients': 'patients',
            'all doctors': 'doctors',
            'all appointments': 'appointments',
            'all departments': 'departments',
            'all prescriptions': 'prescriptions',
        }
        if phrase in aliases:
            return aliases[phrase]
        # Direct table name
        if phrase in [t.lower() for t in self._get_tables()]:
            return phrase
        # Remove trailing 's' and try
        if phrase.endswith('s') and phrase[:-1] in [t.lower() for t in self._get_tables()]:
            return phrase[:-1]
        return phrase.replace(' ', '_')

    def convert(self, natural_query: str) -> str:
        """
        Convert natural language query to SQL
        
        Args:
            natural_query: Natural language query string
            
        Returns:
            SQL query string
        """
        query = natural_query.strip()
        if not query:
            return "SELECT * FROM patients LIMIT 5"
        q_lower = query.lower()
        tables = set(t.lower() for t in self._get_tables())
        
        # Count query: "How many X are there?" / "How many X in Y?"
        count_match = re.search(
            r"(?:how many|count the number of|number of)\s+([a-z0-9_ ]+?)(?:\s+are there|\s+are in|\s+in)?\s*\?*$",
            q_lower,
        )
        if count_match:
            entity = count_match.group(1).strip()
            table = self._resolve_table(entity)
            if table.lower() in tables:
                return f"SELECT COUNT(*) as count FROM {table}"
        
        # Join query: "Show appointments from patients and doctors"
        join_match = re.search(
            r"(?:show|list|display|get|find)(?:\s+all)?\s+([a-z0-9_ ]+?)\s+from\s+([a-z0-9_]+)\s+(?:and|with|join)\s+([a-z0-9_]+)\s*$",
            q_lower,
        )
        if join_match:
            main_table = self._resolve_table(join_match.group(1).strip())
            table1 = self._resolve_table(join_match.group(2).strip())
            table2 = self._resolve_table(join_match.group(3).strip())
            if main_table.lower() in tables:
                join_clauses = []
                for other in [table1, table2]:
                    if other.lower() in tables and other.lower() != main_table.lower():
                        cond = self._find_join_condition(main_table, other, self.db_manager.get_schema())
                        if cond:
                            join_clauses.append(f"JOIN {other} ON {cond}")
                sql = f"SELECT * FROM {main_table}"
                if join_clauses:
                    sql += " " + " ".join(join_clauses)
                return sql
        
        # Where query: "Show patients where name is James"
        where_match = re.search(
            r"(?:show|list|display|get|find)(?:\s+all)?\s+([a-z0-9_ ]+?)\s+(?:where|with|who|whose)\s+(.+)\s*$",
            q_lower,
        )
        if where_match:
            table = self._resolve_table(where_match.group(1).strip())
            condition = where_match.group(2).strip()
            if table.lower() in tables:
                where_clause = self._parse_condition(condition, table)
                return f"SELECT * FROM {table} WHERE {where_clause}"
        
        # Simple select: "Show all patients" / "Show prescriptions" / "List all departments"
        simple_match = re.search(
            r"(?:show|list|display|get|find)(?:\s+all)?\s+(?:the\s+)?([a-z0-9_ ]+?)\s*$",
            q_lower,
        )
        if simple_match:
            table = self._resolve_table(simple_match.group(1).strip())
            if table.lower() in tables:
                return f"SELECT * FROM {table}"
        
        # If no pattern matches, fall back to LLM/keyword fallback
        return self._llm_convert(natural_query)
    
    def _llm_convert(self, natural_query: str) -> str:
        """
        Use LLM to convert query (simulated for demo)
        In production, replace with actual LLM API call
        
        Args:
            natural_query: Natural language query
            
        Returns:
            SQL query string
        """
        # This is a placeholder for actual LLM integration
        # In production, you would use:
        # - OpenAI API: openai.ChatCompletion.create()
        # - HuggingFace: transformers pipeline
        # - Local models: llama.cpp, etc.
        
        prompt = f"""
Convert the following natural language question to SQL query.

Database Schema:
{self.schema_info}

Question: {natural_query}

SQL Query:
"""
        
        # For demo, return a simple default query
        # In production, send prompt to LLM and parse response
        print(f"LLM Prompt: {prompt}")
        
        # Simple heuristic fallback
        if 'patient' in natural_query.lower():
            return "SELECT * FROM patients LIMIT 10"
        elif 'doctor' in natural_query.lower():
            return "SELECT * FROM doctors LIMIT 10"
        elif 'appointment' in natural_query.lower():
            return "SELECT * FROM appointments LIMIT 10"
        elif 'medical record' in natural_query.lower():
            return "SELECT * FROM medical_records LIMIT 10"
        else:
            return "SELECT * FROM patients LIMIT 5"


class AdvancedTextToSQLConverter(TextToSQLConverter):
    """Advanced converter with actual LLM integration"""
    
    def __init__(self, db_manager: DatabaseManager, api_key: Optional[str] = None):
        """
        Initialize advanced converter with LLM API
        
        Args:
            db_manager: DatabaseManager instance
            api_key: API key for the LLM service
        """
        super().__init__(db_manager)
        self.api_key = api_key
        
        # Try to import LLM libraries
        try:
            import openai
            self.openai = openai
            self.use_openai = True
        except ImportError:
            self.use_openai = False
            print("OpenAI not available, using rule-based approach")
        
        try:
            from transformers import pipeline
            self.pipeline = pipeline
            self.use_transformers = True
        except ImportError:
            self.use_transformers = False
    
    def _llm_convert(self, natural_query: str) -> str:
        """
        Use actual LLM to convert query
        
        Args:
            natural_query: Natural language query
            
        Returns:
            SQL query string
        """
        prompt = self._build_prompt(natural_query)
        
        if self.use_openai and self.api_key:
            return self._convert_with_openai(prompt)
        elif self.use_transformers:
            return self._convert_with_transformers(prompt)
        else:
            return super()._llm_convert(natural_query)
    
    def _build_prompt(self, natural_query: str) -> str:
        """Build prompt for LLM"""
        return f"""You are a SQL expert. Convert the following natural language question to a SQL query based on the given database schema.

Database Schema:
{self.schema_info}

Instructions:
- Generate only the SQL query, no explanations
- Use proper SQL syntax
- Only use tables and columns that exist in the schema
- Use appropriate JOINs when querying multiple tables
- Include LIMIT clause to prevent large result sets

Question: {natural_query}

SQL Query:"""
    
    def _convert_with_openai(self, prompt: str) -> str:
        """Convert using OpenAI API"""
        try:
            self.openai.api_key = self.api_key
            response = self.openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a SQL expert. Convert natural language to SQL queries."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=500
            )
            
            sql = response.choices[0].message.content.strip()
            # Clean up the response
            sql = re.sub(r'^```sql\n?', '', sql)
            sql = re.sub(r'\n?```$', '', sql)
            return sql.strip()
            
        except Exception as e:
            print(f"OpenAI API error: {e}")
            return super()._llm_convert(prompt)
    
    def _convert_with_transformers(self, prompt: str) -> str:
        """Convert using HuggingFace transformers"""
        try:
            # Use a text-to-SQL model from HuggingFace
            # This is a placeholder - actual implementation would use a specific model
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            
            model_name = "google/flan-t5-large"  # Example model
            tokenizer = AutoTokenizer.from_pretrained(model_name)
            model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
            
            inputs = tokenizer(prompt, return_tensors="pt", max_length=512, truncation=True)
            outputs = model.generate(**inputs, max_length=256)
            sql = tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            return sql.strip()
            
        except Exception as e:
            print(f"Transformers error: {e}")
            return super()._llm_convert(prompt)


if __name__ == "__main__":
    # Test the converter
    db = DatabaseManager()
    converter = TextToSQLConverter(db)
    
    test_queries = [
        "Show all patients",
        "How many doctors are there",
        "Show patients where name is James",
        "List appointments from patients and doctors",
        "Display medical records"
    ]
    
    for query in test_queries:
        sql = converter.convert(query)
        print(f"Natural: {query}")
        print(f"SQL: {sql}\n")
