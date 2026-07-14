"""
Flask Web Application for Text-to-SQL System
Provides REST API and web interface
"""

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import os
import sys
import asyncio

# Load .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # Manual .env loading as fallback
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ.setdefault(key.strip(), value.strip())

# Add parent directory to path to import backend modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db_manager import DatabaseManager
from backend.database_adapter import create_adapter
from backend.query_cache import create_query_cache
from backend.conversation_manager import get_conversation_manager
from backend.sql_summarizer import create_summarizer
from backend.query_optimizer import create_query_optimizer
from backend.text_to_sql import TextToSQLConverter, AdvancedTextToSQLConverter
from backend.sql_validator import SQLValidator, SQLExecutor
from backend.llm_integration import EnhancedTextToSQLConverter
from backend.qwen_llm import Qwen3CoderConverter


app = Flask(__name__)
CORS(app)

# Initialize database adapter (supports sqlite, postgresql, mysql)
db_type = os.getenv('DB_TYPE', 'sqlite')
db_path = os.getenv('DB_PATH', 'database/healthcare.db')

try:
    if db_type == 'sqlite':
        db_manager = create_adapter('sqlite', db_path=db_path)
    else:
        connection_string = os.getenv('DB_CONNECTION_STRING')
        db_manager = create_adapter(db_type, connection_string=connection_string)
    print(f"Database adapter initialized: {db_type}")
except Exception as e:
    print(f"Adapter init failed, falling back to DatabaseManager: {e}")
    db_manager = DatabaseManager(db_path)

sql_validator = SQLValidator(db_manager)
sql_executor = SQLExecutor(db_manager, sql_validator)
query_cache = create_query_cache()
summarizer = create_summarizer()
conversation_manager = get_conversation_manager()
query_optimizer = create_query_optimizer(db_manager)

# Later we may re-initialize sql_validator with LLM fixer when text_to_sql is ready
llm_fixer = None

# Try to initialize database if it doesn't exist
try:
    if not os.path.exists("database/healthcare.db"):
        db_manager.initialize_database()
        print("Database initialized successfully")
except Exception as e:
    print(f"Database initialization note: {e}")

# Initialize converter - support multiple modes
# Default to qwen mode if DASHSCOPE_API_KEY is set
if os.getenv('DASHSCOPE_API_KEY') and not os.getenv('PIPELINE_MODE'):
    os.environ['PIPELINE_MODE'] = 'qwen'

pipeline_mode = os.getenv('PIPELINE_MODE', 'rule')  # Options: rule, single, qwen

if pipeline_mode == 'qwen':
    # Qwen3-Coder via OpenAI-compatible API (default: DashScope, configurable via DASHSCOPE_BASE_URL)
    try:
        dashscope_key = os.getenv('DASHSCOPE_API_KEY')
        text_to_sql = Qwen3CoderConverter(db_manager, dashscope_key)
        print("Qwen3-Coder converter initialized")
    except Exception as e:
        print(f"Qwen3-Coder init failed, falling back to rule mode: {e}")
        pipeline_mode = 'rule'

if pipeline_mode == 'single':
    # Single model with HuggingFace
    backend_type = os.getenv('LLM_BACKEND', 'huggingface')
    try:
        text_to_sql = EnhancedTextToSQLConverter(db_manager, backend=backend_type)
        print(f"Text-to-SQL converter initialized with {backend_type} backend")
    except Exception as e:
        print(f"Enhanced converter init failed, using rule-based: {e}")
        pipeline_mode = 'rule'

if pipeline_mode == 'rule':
    # Rule-based only
    text_to_sql = TextToSQLConverter(db_manager)
    print("Rule-based Text-to-SQL converter initialized")


@app.route('/')
def index():
    """Serve the main web page"""
    return render_template('index.html')


@app.route('/api/schema', methods=['GET'])
def get_schema():
    """Get database schema"""
    try:
        schema = db_manager.get_schema()
        return jsonify({
            'success': True,
            'schema': schema
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/convert', methods=['POST'])
async def convert_to_sql():
    """Convert natural language to SQL"""
    try:
        data = request.get_json()
        natural_query = data.get('query', '')
        
        if not natural_query:
            return jsonify({
                'success': False,
                'error': 'Query is required'
            }), 400
        
        # Check cache first (convert scope)
        cached = query_cache.get(natural_query, pipeline_mode, scope='convert')
        if cached:
            cached['cached'] = True
            return jsonify(cached)
        
        # Convert to SQL (handle both single and dual pipeline)
        if pipeline_mode == 'dual' and hasattr(text_to_sql, 'process_query'):
            # Use dual pipeline
            result = text_to_sql.process_query(natural_query)
            response = {
                'success': result['success'],
                'natural_query': natural_query,
                'sql': result['sql'],
                'steps': result['steps'],
                'relevant_tables': result.get('relevant_tables', []),
                'error': result.get('error')
            }
        else:
            # Use single model (async if available)
            if hasattr(text_to_sql, 'convert_async') and asyncio.iscoroutinefunction(text_to_sql.convert_async):
                sql = await text_to_sql.convert_async(natural_query)
            else:
                sql = text_to_sql.convert(natural_query)
            
            # Validate SQL
            is_valid, validation_error = sql_validator.validate(sql)
            
            response = {
                'success': True,
                'natural_query': natural_query,
                'sql': sql,
                'is_valid': is_valid,
                'validation_error': validation_error
            }
        
        # Cache successful conversions
        if response.get('success'):
            query_cache.set(natural_query, response, pipeline_mode, scope='convert')
        
        return jsonify(response)
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/execute', methods=['POST'])
def execute_query():
    """Execute SQL query"""
    try:
        data = request.get_json()
        sql = data.get('sql', '')
        
        if not sql:
            return jsonify({
                'success': False,
                'error': 'SQL query is required'
            }), 400
        
        # Execute query
        success, result, error = sql_executor.execute(sql)
        
        if success:
            return jsonify({
                'success': True,
                'result': result,
                'row_count': len(result) if isinstance(result, list) else 0
            })
        else:
            return jsonify({
                'success': False,
                'error': error
            }), 400
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/query', methods=['POST'])
async def full_query():
    """Complete pipeline: convert natural language to SQL, execute, summarize and optimize"""
    try:
        data = request.get_json()
        natural_query = data.get('query', '')
        session_id = data.get('session_id', 'default')
        
        if not natural_query:
            return jsonify({
                'success': False,
                'error': 'Query is required'
            }), 400
        
        # Check cache first (query scope)
        cached = query_cache.get(natural_query, pipeline_mode, scope='query')
        if cached:
            cached['cached'] = True
            return jsonify(cached)
        
        # Inject conversation context into prompt if available
        conversation_context = conversation_manager.build_context_prompt(session_id, natural_query)
        
        # Convert to SQL (async if available)
        if hasattr(text_to_sql, 'convert_async') and asyncio.iscoroutinefunction(text_to_sql.convert_async):
            sql = await text_to_sql.convert_async(conversation_context)
        else:
            sql = text_to_sql.convert(conversation_context)
        
        # Execute query
        max_rows = int(os.getenv('MAX_QUERY_ROWS', '1000'))
        timeout = int(os.getenv('QUERY_TIMEOUT_SECONDS', '30'))
        success, result, error = sql_executor.execute(sql, timeout_seconds=timeout, max_rows=max_rows)
        
        # Natural language summary
        summary = ""
        if success and result:
            summary = summarizer.summarize(natural_query, sql, result)
        
        # Performance analysis
        performance = None
        if success:
            try:
                performance = query_optimizer.analyze(sql)
            except Exception:
                pass
        
        response = {
            'success': success,
            'natural_query': natural_query,
            'sql': sql,
            'result': result,
            'row_count': len(result) if isinstance(result, list) else 0,
            'summary': summary,
            'performance': performance,
            'error': error
        }
        
        # Save conversation turn
        if success:
            conversation_manager.add_turn(session_id, natural_query, sql, result, summary)
        
        if success:
            query_cache.set(natural_query, response, pipeline_mode, scope='query')
            return jsonify(response)
        else:
            return jsonify(response), 400
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/tables', methods=['GET'])
def get_tables():
    """Get list of all tables"""
    try:
        schema = db_manager.get_schema()
        tables = list(schema['tables'].keys())
        return jsonify({
            'success': True,
            'tables': tables
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/table/<table_name>', methods=['GET'])
def get_table_data(table_name):
    """Get sample data from a specific table"""
    try:
        limit = request.args.get('limit', 5, type=int)
        data = db_manager.get_table_sample(table_name, limit)
        
        return jsonify({
            'success': True,
            'table': table_name,
            'data': data,
            'row_count': len(data)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/validate', methods=['POST'])
def validate_sql():
    """Validate SQL query"""
    try:
        data = request.get_json()
        sql = data.get('sql', '')
        
        if not sql:
            return jsonify({
                'success': False,
                'error': 'SQL query is required'
            }), 400
        
        is_valid, error = sql_validator.validate(sql)
        
        return jsonify({
            'success': True,
            'is_valid': is_valid,
            'error': error
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    try:
        # Test database connection
        schema = db_manager.get_schema()
        return jsonify({
            'success': True,
            'status': 'healthy',
            'database': 'connected',
            'tables': len(schema['tables'])
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'status': 'unhealthy',
            'error': str(e)
        }), 500


if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    template_dir = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'templates')
    static_dir = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'static')
    
    os.makedirs(template_dir, exist_ok=True)
    os.makedirs(static_dir, exist_ok=True)
    
    app.template_folder = template_dir
    app.static_folder = static_dir
    
    print(f"Templates directory: {template_dir}")
    print(f"Static directory: {static_dir}")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
