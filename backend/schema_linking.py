"""
Schema Linking Module
Filters relevant tables based on natural language query
"""

import re
from typing import List, Dict, Set
from backend.db_manager import DatabaseManager


class SchemaLinking:
    """Identifies relevant tables and columns for a given query"""
    
    def __init__(self, db_manager: DatabaseManager):
        """
        Initialize Schema Linking
        
        Args:
            db_manager: DatabaseManager instance
        """
        self.db_manager = db_manager
        self.schema = db_manager.get_schema()
        self._build_keyword_index()
    
    def _build_keyword_index(self):
        """Build keyword to table/column mapping"""
        self.keyword_index = {}
        
        # Table name keywords
        for table_name in self.schema['tables'].keys():
            keywords = self._extract_keywords(table_name)
            for keyword in keywords:
                if keyword not in self.keyword_index:
                    self.keyword_index[keyword] = {'tables': set(), 'columns': set()}
                self.keyword_index[keyword]['tables'].add(table_name)
        
        # Column name keywords
        for table_name, table_info in self.schema['tables'].items():
            for col in table_info['columns']:
                keywords = self._extract_keywords(col['name'])
                for keyword in keywords:
                    if keyword not in self.keyword_index:
                        self.keyword_index[keyword] = {'tables': set(), 'columns': set()}
                    self.keyword_index[keyword]['columns'].add(f"{table_name}.{col['name']}")
    
    def _extract_keywords(self, text: str) -> Set[str]:
        """Extract keywords from table/column names"""
        text = text.lower()
        keywords = set()
        
        # Split by common separators
        parts = re.split(r'[_\s]+', text)
        keywords.update(parts)
        
        # Add singular/plural forms
        for part in parts:
            if part.endswith('s'):
                keywords.add(part[:-1])  # singular
            else:
                keywords.add(part + 's')  # plural
        
        # Add the original
        keywords.add(text)
        
        return keywords
    
    def find_relevant_tables(self, query: str) -> List[str]:
        """
        Find tables relevant to the query
        
        Args:
            query: Natural language query
            
        Returns:
            List of relevant table names
        """
        query_lower = query.lower()
        table_scores = {}
        
        # Score each table based on keyword matches
        for table_name in self.schema['tables'].keys():
            score = 0
            
            # Direct table name match
            if table_name.lower() in query_lower:
                score += 10
            
            # Keyword matches
            table_keywords = self._extract_keywords(table_name)
            for keyword in table_keywords:
                if keyword in query_lower:
                    score += 5
            
            # Column name matches
            for col in self.schema['tables'][table_name]['columns']:
                col_name = col['name'].lower()
                if col_name in query_lower:
                    score += 3
                
                col_keywords = self._extract_keywords(col_name)
                for keyword in col_keywords:
                    if keyword in query_lower:
                        score += 2
            
            if score > 0:
                table_scores[table_name] = score
        
        # Sort by score and return top tables
        sorted_tables = sorted(table_scores.items(), key=lambda x: x[1], reverse=True)
        
        # Return tables with score > 0
        return [table for table, score in sorted_tables if score > 0]
    
    def find_relevant_columns(self, query: str, table_name: str) -> List[str]:
        """
        Find columns in a table relevant to the query
        
        Args:
            query: Natural language query
            table_name: Table name
            
        Returns:
            List of relevant column names
        """
        if table_name not in self.schema['tables']:
            return []
        
        query_lower = query.lower()
        column_scores = {}
        
        for col in self.schema['tables'][table_name]['columns']:
            col_name = col['name']
            score = 0
            
            # Direct column name match
            if col_name.lower() in query_lower:
                score += 10
            
            # Keyword matches
            col_keywords = self._extract_keywords(col_name)
            for keyword in col_keywords:
                if keyword in query_lower:
                    score += 5
            
            if score > 0:
                column_scores[col_name] = score
        
        # Sort by score
        sorted_columns = sorted(column_scores.items(), key=lambda x: x[1], reverse=True)
        return [col for col, score in sorted_columns]
    
    def get_filtered_schema(self, query: str) -> Dict:
        """
        Get schema filtered to relevant tables and columns
        
        Args:
            query: Natural language query
            
        Returns:
            Filtered schema dictionary
        """
        relevant_tables = self.find_relevant_tables(query)
        
        if not relevant_tables:
            # If no tables found, return all tables
            relevant_tables = list(self.schema['tables'].keys())
        
        filtered_schema = {
            'tables': {},
            'relationships': []
        }
        
        # Add relevant tables
        for table_name in relevant_tables:
            filtered_schema['tables'][table_name] = self.schema['tables'][table_name]
        
        # Add relevant relationships
        for rel in self.schema['relationships']:
            if rel['from_table'] in relevant_tables and rel['to_table'] in relevant_tables:
                filtered_schema['relationships'].append(rel)
        
        return filtered_schema
    
    def get_filtered_schema_text(self, query: str) -> str:
        """
        Get filtered schema as text for LLM prompt
        
        Args:
            query: Natural language query
            
        Returns:
            Formatted schema text
        """
        filtered_schema = self.get_filtered_schema(query)
        
        schema_text = "Database Schema:\n\n"
        
        # Add tables and columns
        for table_name, table_info in filtered_schema['tables'].items():
            schema_text += f"Table: {table_name}\n"
            schema_text += "Columns:\n"
            for col in table_info['columns']:
                pk_marker = " (PRIMARY KEY)" if col['primary_key'] else ""
                null_marker = " NOT NULL" if col['not_null'] else ""
                schema_text += f"  - {col['name']}: {col['type']}{pk_marker}{null_marker}\n"
            schema_text += "\n"
        
        # Add relationships
        if filtered_schema['relationships']:
            schema_text += "Relationships (Foreign Keys):\n"
            for rel in filtered_schema['relationships']:
                schema_text += f"  - {rel['from_table']}.{rel['from_column']} -> {rel['to_table']}.{rel['to_column']}\n"
        
        return schema_text


if __name__ == "__main__":
    # Test schema linking
    db = DatabaseManager()
    linker = SchemaLinking(db)
    
    test_queries = [
        "Show all patients",
        "List appointments in cardiology",
        "Count doctors by department",
        "Show medical records for hypertension"
    ]
    
    for query in test_queries:
        print(f"\nQuery: {query}")
        print(f"Relevant tables: {linker.find_relevant_tables(query)}")
        print(f"Filtered schema:\n{linker.get_filtered_schema_text(query)}")
