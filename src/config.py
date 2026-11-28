"""
Central place for configuration. Reads from a .env file (see .env.example)
so nobody hardcodes API keys into source files.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# "anthropic" -> real API calls. "mock" -> canned offline responses for demo/testing.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
