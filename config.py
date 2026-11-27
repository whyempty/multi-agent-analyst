"""全局配置。"""
import os
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
MAX_AGENT_STEPS = int(os.getenv("MAX_AGENT_STEPS", "8"))
RETRY_LIMIT = int(os.getenv("RETRY_LIMIT", "2"))

DB_URL = "sqlite:///./data/sales.db"
