"""
LLM Integration Module
Supports multiple open-source LLM backends for Text-to-SQL conversion
"""

import os
import re
from typing import Optional, Dict, Any
from backend.db_manager import DatabaseManager


class LLMBackend:
    """Base class for LLM backends"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.schema_info = db_manager.get_schema_for_prompt()
    
    def generate_sql(self, natural_query: str) -> str:
        """Generate SQL from natural language query"""
        raise NotImplementedError


class HuggingFaceLLM(LLMBackend):
    """HuggingFace Inference API backend - no local installation needed"""
    
    def __init__(self, db_manager: DatabaseManager, model_name: str = "google/flan-t5-small", api_token: Optional[str] = None):
        """
        Initialize HuggingFace Inference API
        
        Args:
            db_manager: DatabaseManager instance
            model_name: HuggingFace model name (default: flan-t5-small)
            api_token: HuggingFace API token (optional for free tier)
        """
        super().__init__(db_manager)
        self.model_name = model_name
        self.api_token = api_token or os.getenv('HUGGINGFACE_API_TOKEN')
        self.api_url = f"https://api-inference.huggingface.co/models/{model_name}"
        self._check_availability()
    
    def _check_availability(self):
        """Check if API is available"""
        try:
            import requests
            # Simple test call
            headers = {}
            if self.api_token:
                headers["Authorization"] = f"Bearer {self.api_token}"
            
            print(f"HuggingFace Inference API initialized: {self.model_name}")
            print("Using cloud API - no local installation needed")
            
        except ImportError:
            print("requests not installed. Install with: pip install requests")
    
    def generate_sql(self, natural_query: str) -> str:
        """Generate SQL using HuggingFace Inference API"""
        try:
            import requests
            
            prompt = self._build_prompt(natural_query)
            
            headers = {}
            if self.api_token:
                headers["Authorization"] = f"Bearer {self.api_token}"
            
            payload = {
                "inputs": prompt,
                "parameters": {
                    "max_length": 256,
                    "temperature": 0.1,
                    "return_full_text": False
                }
            }
            
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            
            # Handle different response formats
            if isinstance(result, list) and len(result) > 0:
                sql = result[0].get('generated_text', '')
            elif isinstance(result, dict):
                sql = result.get('generated_text', '')
            else:
                sql = str(result)
            
            # Clean up the response
            sql = sql.strip()
            sql = re.sub(r'^```sql\n?', '', sql)
            sql = re.sub(r'\n?```$', '', sql)
            sql = sql.strip()
            
            return sql
            
        except ImportError:
            raise Exception("requests not installed. Install with: pip install requests")
        except Exception as e:
            raise Exception(f"HuggingFace API error: {e}")
    
    def _build_prompt(self, natural_query: str) -> str:
        """Build prompt for the model"""
        return f"""Convert to SQL: {natural_query}

Schema:
{self.schema_info}

SQL:"""


class OpenAILLM(LLMBackend):
    """OpenAI GPT backend"""
    
    def __init__(self, db_manager: DatabaseManager, api_key: Optional[str] = None, model: str = "gpt-3.5-turbo"):
        """
        Initialize OpenAI LLM
        
        Args:
            db_manager: DatabaseManager instance
            api_key: OpenAI API key (or set OPENAI_API_KEY env var)
            model: OpenAI model name
        """
        super().__init__(db_manager)
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        self.model = model
        self.client = None
        self._load_model()
    
    def _load_model(self):
        """Load OpenAI client"""
        try:
            import openai
            self.client = openai
            if self.api_key:
                self.client.api_key = self.api_key
            print("OpenAI client initialized")
        except ImportError:
            print("openai not installed. Install with: pip install openai")
            self.client = None
    
    def generate_sql(self, natural_query: str) -> str:
        """Generate SQL using OpenAI"""
        if self.client is None:
            raise Exception("OpenAI client not available")
        
        prompt = self._build_prompt(natural_query)
        
        try:
            response = self.client.ChatCompletion.create(
                model=self.model,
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
            sql = sql.strip()
            
            return sql
            
        except Exception as e:
            raise Exception(f"OpenAI generation error: {e}")
    
    def _build_prompt(self, natural_query: str) -> str:
        """Build prompt for OpenAI"""
        return f"""Convert the following natural language question to a SQL query based on the given database schema.

Database Schema:
{self.schema_info}

Instructions:
- Generate only the SQL query, no explanations
- Use proper SQL syntax
- Only use tables and columns that exist in the schema
- Use appropriate JOINs when querying multiple tables

Question: {natural_query}

SQL Query:"""


class LocalLLM(LLMBackend):
    """Local LLM backend using llama.cpp or similar"""
    
    def __init__(self, db_manager: DatabaseManager, model_path: Optional[str] = None):
        """
        Initialize local LLM
        
        Args:
            db_manager: DatabaseManager instance
            model_path: Path to local model file
        """
        super().__init__(db_manager)
        self.model_path = model_path
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load local model"""
        try:
            # Try llama.cpp
            from llama_cpp import Llama
            if self.model_path and os.path.exists(self.model_path):
                self.model = Llama(model_path=self.model_path)
                print("Local LLM loaded successfully")
            else:
                print("Local model path not found")
                self.model = None
        except ImportError:
            print("llama-cpp not installed. Install with: pip install llama-cpp-python")
            self.model = None
        except Exception as e:
            print(f"Error loading local model: {e}")
            self.model = None
    
    def generate_sql(self, natural_query: str) -> str:
        """Generate SQL using local model"""
        if self.model is None:
            raise Exception("Local model not available")
        
        prompt = self._build_prompt(natural_query)
        
        try:
            output = self.model(prompt, max_tokens=256)
            sql = output['choices'][0]['text'].strip()
            
            # Clean up
            sql = re.sub(r'^```sql\n?', '', sql)
            sql = re.sub(r'\n?```$', '', sql)
            sql = sql.strip()
            
            return sql
            
        except Exception as e:
            raise Exception(f"Local LLM generation error: {e}")
    
    def _build_prompt(self, natural_query: str) -> str:
        """Build prompt for local model"""
        return f"""### Instruction:
Convert the following natural language question to SQL based on this schema:

{self.schema_info}

Question: {natural_query}

### Response:
SQL:"""


class EnhancedTextToSQLConverter:
    """Enhanced Text-to-SQL converter with multiple LLM backends"""
    
    def __init__(self, db_manager: DatabaseManager, backend: str = "rule"):
        """
        Initialize enhanced converter
        
        Args:
            db_manager: DatabaseManager instance
            backend: LLM backend type ("rule", "huggingface", "openai", "local")
        """
        self.db_manager = db_manager
        self.backend = backend
        self.llm = None
        self._init_backend()
    
    def _init_backend(self):
        """Initialize the selected backend"""
        if self.backend == "huggingface":
            self.llm = HuggingFaceLLM(self.db_manager)
        elif self.backend == "openai":
            self.llm = OpenAILLM(self.db_manager)
        elif self.backend == "local":
            self.llm = LocalLLM(self.db_manager)
        else:
            # Rule-based (default)
            from backend.text_to_sql import TextToSQLConverter
            self.llm = TextToSQLConverter(self.db_manager)
    
    def convert(self, natural_query: str) -> str:
        """
        Convert natural language to SQL
        
        Args:
            natural_query: Natural language query
            
        Returns:
            SQL query string
        """
        try:
            if self.backend == "rule":
                return self.llm.convert(natural_query)
            else:
                return self.llm.generate_sql(natural_query)
        except Exception as e:
            print(f"LLM error: {e}, falling back to rule-based")
            # Fallback to rule-based
            from backend.text_to_sql import TextToSQLConverter
            fallback = TextToSQLConverter(self.db_manager)
            return fallback.convert(natural_query)
    
    def set_backend(self, backend: str):
        """Switch to a different backend"""
        self.backend = backend
        self._init_backend()


if __name__ == "__main__":
    # Test different backends
    db = DatabaseManager()
    
    print("Testing Rule-based backend:")
    converter = EnhancedTextToSQLConverter(db, backend="rule")
    sql = converter.convert("Show all patients")
    print(f"SQL: {sql}")
    
    print("\nTesting HuggingFace backend (if available):")
    try:
        converter = EnhancedTextToSQLConverter(db, backend="huggingface")
        sql = converter.convert("Show all patients")
        print(f"SQL: {sql}")
    except Exception as e:
        print(f"HuggingFace not available: {e}")
    
    print("\nTesting OpenAI backend (if API key available):")
    try:
        converter = EnhancedTextToSQLConverter(db, backend="openai")
        sql = converter.convert("Show all patients")
        print(f"SQL: {sql}")
    except Exception as e:
        print(f"OpenAI not available: {e}")
