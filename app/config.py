import os

from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RATE_LIMIT = int(os.getenv("RATE_LIMIT", "5"))
WINDOW_SECONDS = int(os.getenv("WINDOW_SECONDS", "60"))
