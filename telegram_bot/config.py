import os
from dataclasses import dataclass

from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    openai_api_key: str
    openai_model: str
    openai_base_url: str | None
    openai_proxy: str | None
    mcp_server_url: str
    bot_base_url: str | None
    bot_base_file_url: str | None


def load_config() -> Config:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not bot_token:
        raise ValueError("BOT_TOKEN не задан в .env")
    if not openai_api_key:
        raise ValueError("OPENAI_API_KEY не задан в .env")

    return Config(
        bot_token=bot_token,
        openai_api_key=openai_api_key,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "").strip() or None,
        openai_proxy=os.getenv("OPENAI_PROXY", "").strip() or None,
        mcp_server_url=os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/sse").strip(),
        bot_base_url=os.getenv("BOT_BASE_URL", "").strip() or None,
        bot_base_file_url=os.getenv("BOT_BASE_FILE_URL", "").strip() or None,
    )
