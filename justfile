default:
    @just --list

mcp:
    uv run python mcp_server/server.py

bot:
    uv run python telegram_bot/bot.py

run:
    @echo "Запустите MCP-сервер и бота в разных терминалах:"
    @echo "  just mcp"
    @echo "  just bot"

lint:
    uv run ruff check mcp_server telegram_bot

fix:
    uv run ruff check --fix mcp_server telegram_bot

format:
    uv run ruff format mcp_server telegram_bot
