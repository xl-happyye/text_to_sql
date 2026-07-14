"""
Qwen3-Coder Integration via DashScope API (Alibaba Cloud)
Supports OpenAI-compatible SDK
"""

import os
import re
import asyncio
from typing import Optional
from backend.db_manager import DatabaseManager


class QwenDashScopeLLM:
    """Qwen3-Coder via DashScope API with OpenAI SDK"""
    
    def __init__(
        self,
        db_manager: DatabaseManager,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None
    ):
        """
        Initialize Qwen3-Coder via DashScope
        
        Args:
            db_manager: DatabaseManager instance
            api_key: DashScope API key
            base_url: DashScope API base URL
            model: Qwen3-Coder model name
        """
        self.db_manager = db_manager
        self.schema_info = db_manager.get_schema_for_prompt()
        self.api_key = api_key or os.getenv('DASHSCOPE_API_KEY')
        self.base_url = base_url or os.getenv('QWEN_BASE_URL') or os.getenv('DASHSCOPE_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
        self.model = model or os.getenv('DASHSCOPE_MODEL', 'qwen3-coder-plus')
        self.client = None
        self.async_client = None
        self.last_usage = None
        self._load_client()

    def get_last_usage(self):
        """Return token usage of the most recent API call, or None."""
        return self.last_usage

    def _load_client(self):
        """Load OpenAI-compatible clients (sync and async)"""
        try:
            from openai import OpenAI, AsyncOpenAI

            if not self.api_key:
                raise ValueError("DashScope API key is required")

            self.client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
            self.async_client = AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
            print(f"Qwen3-Coder (DashScope) client initialized with model: {self.model}")

        except ImportError:
            raise ImportError("openai package is required for DashScope API. Install: pip install openai")
    
    def generate_sql(self, natural_query: str) -> str:
        """
        Generate SQL from natural language query
        
        Args:
            natural_query: Natural language query
            
        Returns:
            SQL query string
        """
        if not self.client:
            raise Exception("DashScope client not initialized")
        
        prompt = self._build_prompt(natural_query)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a SQL expert. Convert natural language questions to SQL queries. Output only the SQL, no explanations."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0,
                max_tokens=500
            )
            
            sql = response.choices[0].message.content.strip()

            # Record token usage if available
            self.last_usage = getattr(response, 'usage', None)

            # Clean up the response - remove markdown code blocks
            sql = re.sub(r'^```sql\s*\n?', '', sql)
            sql = re.sub(r'\n?\s*```\s*$', '', sql)
            sql = sql.strip()

            return sql

        except Exception as e:
            raise Exception(f"Qwen3-Coder API error: {e}")

    async def generate_sql_async(self, natural_query: str) -> str:
        """
        Generate SQL from natural language query (async version)
        
        Args:
            natural_query: Natural language query
            
        Returns:
            SQL query string
        """
        if not self.async_client:
            raise Exception("Async DashScope client not initialized")
        
        prompt = self._build_prompt(natural_query)
        
        try:
            response = await self.async_client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a SQL expert. Convert natural language questions to SQL queries. Output only the SQL, no explanations."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0,
                max_tokens=500
            )
            
            sql = response.choices[0].message.content.strip()

            # Record token usage if available
            self.last_usage = getattr(response, 'usage', None)

            # Clean up the response - remove markdown code blocks
            sql = re.sub(r'^```sql\s*\n?', '', sql)
            sql = re.sub(r'\n?\s*```\s*$', '', sql)
            sql = sql.strip()

            return sql

        except Exception as e:
            raise Exception(f"Qwen3-Coder API error: {e}")

    def fix_sql(self, sql: str, error_message: str) -> str:
        """
        Fix SQL based on error message
        
        Args:
            sql: Original SQL query
            error_message: Error message
            
        Returns:
            Fixed SQL query
        """
        if not self.client:
            raise Exception("DashScope client not initialized")
        
        prompt = f"""Fix the SQL query based on the error message.

Database Schema:
{self.schema_info}

Original SQL:
{sql}

Error:
{error_message}

Output only the fixed SQL, no explanations."""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a SQL expert. Fix SQL errors. Output only the SQL, no explanations."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.1,
                max_tokens=500
            )
            
            fixed_sql = response.choices[0].message.content.strip()

            # Record token usage if available
            self.last_usage = getattr(response, 'usage', None)

            # Clean up
            fixed_sql = re.sub(r'^```sql\s*', '', fixed_sql)
            fixed_sql = re.sub(r'\s*```\s*$', '', fixed_sql)
            fixed_sql = fixed_sql.strip()

            return fixed_sql

        except Exception as e:
            raise Exception(f"Qwen3-Coder fix error: {e}")
    
    def _build_prompt(self, natural_query: str) -> str:
        """Build prompt for Qwen3-Coder"""
        return f"""Convert the following natural language question to a SQL query based on the database schema.

Database Schema:
{self.schema_info}

Instructions:
- Generate only the SQL query, no explanations
- Use proper SQLite syntax
- Use only tables and columns that exist in the schema
- Use JOINs when querying multiple tables

Question: {natural_query}

SQL Query:"""


class Qwen3CoderConverter:
    """Enhanced Text-to-SQL converter with Qwen3-Coder via OpenAI-compatible API"""

    def __init__(
        self,
        db_manager: DatabaseManager,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None
    ):
        """
        Initialize Qwen3-Coder converter

        Args:
            db_manager: DatabaseManager instance
            api_key: API key for the endpoint
            base_url: OpenAI-compatible API base URL
            model: Model name, e.g. qwen3-coder-next
        """
        self.db_manager = db_manager
        self.llm = QwenDashScopeLLM(db_manager, api_key, base_url, model)

    def convert(self, natural_query: str) -> str:
        """
        Convert natural language to SQL
        
        Args:
            natural_query: Natural language query
            
        Returns:
            SQL query string
        """
        return self.llm.generate_sql(natural_query)
    
    async def convert_async(self, natural_query: str) -> str:
        """
        Convert natural language to SQL (async version)
        
        Args:
            natural_query: Natural language query
            
        Returns:
            SQL query string
        """
        return await self.llm.generate_sql_async(natural_query)


if __name__ == "__main__":
    # Test Qwen3-Coder
    db = DatabaseManager()
    
    try:
        converter = Qwen3CoderConverter(db)
        sql = converter.convert("Show all patients")
        print(f"SQL: {sql}")
    except Exception as e:
        print(f"Error: {e}")
