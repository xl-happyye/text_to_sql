import os
import sys
from dotenv import load_dotenv

# Make sure tests can import backend modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Load environment variables from .env so tests can use the DASHSCOPE_API_KEY
# configured by the user without requiring it to be exported manually.
load_dotenv()
