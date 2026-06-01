import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
load_dotenv()

HOST = os.getenv("MCP_HOST", "127.0.0.1")
PORT = int(os.getenv("MCP_PORT", "8000"))
PUBLIC_URL = os.getenv("MCP_PUBLIC_URL", f"http://{HOST}:{PORT}").rstrip("/")
