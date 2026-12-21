import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./evercart.db")
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
EMBEDDING_MODEL = "text-embedding-3-small"
AI_MODE = os.getenv("AI_MODE", "demo")
if AI_MODE not in {"demo", "openai"}:
    raise ValueError("AI_MODE must be demo or openai")
if AI_MODE == "openai" and not os.getenv("OPENAI_API_KEY"):
    raise ValueError("Set OPENAI_API_KEY to run in OpenAI mode")
OPENAI_ENABLED = AI_MODE == "openai"
USE_MCP = os.getenv("USE_MCP", "false").lower() == "true"
INTERNAL_API_URL = os.getenv("INTERNAL_API_URL", "http://127.0.0.1:8000")
INPUT_PRICE = float(os.getenv("INPUT_PRICE_PER_MILLION", "0.40"))
OUTPUT_PRICE = float(os.getenv("OUTPUT_PRICE_PER_MILLION", "1.60"))
EMBEDDING_PRICE = float(os.getenv("EMBEDDING_PRICE_PER_MILLION", "0.02"))
MAX_TOOL_ROUNDS = 4
MAX_OUTPUT_TOKENS = 500
