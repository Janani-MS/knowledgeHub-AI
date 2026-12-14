import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"{name} is missing or empty.")
    return value


SUPABASE_URL: str = _required_env("SUPABASE_URL")
SUPABASE_SECRET_KEY: str = _required_env("SUPABASE_SECRET_KEY")
GEMINI_API_KEY: str = _required_env("GEMINI_API_KEY")
