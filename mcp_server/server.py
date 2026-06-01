import json
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.utilities.types import Image
from mcp.types import TextContent

from starlette.requests import Request
from starlette.responses import FileResponse, Response

from db import init_db
from qr_codes import QR_CACHE_DIR
from settings import HOST, PORT
from tools import (
    tool_add_product,
    tool_calculate,
    tool_find_by_category,
    tool_find_product,
    tool_generate_product_qr,
    tool_list_categories,
    tool_list_products,
)

init_db()

mcp = FastMCP(
    "product-mcp",
    instructions="MCP-сервер каталога товаров с инструментами поиска, добавления и калькулятором.",
    host=HOST,
    port=PORT,
)


@mcp.tool()
def list_products(offset: int = 0, limit: int | None = 20) -> dict[str, Any]:
    """Возвращает страницу каталога товаров с полями total, has_more, products."""
    return tool_list_products(offset=offset, limit=limit)


@mcp.tool()
def find_product(name: str) -> list[dict[str, Any]]:
    """Ищет товары по частичному совпадению имени."""
    return tool_find_product(name)


@mcp.tool()
def find_by_category(category: str) -> list[dict[str, Any]]:
    """Ищет товары по категории (например: мясо, фрукты, напитки)."""
    return tool_find_by_category(category)


@mcp.tool()
def list_categories() -> list[str]:
    """Возвращает список всех категорий в каталоге."""
    return tool_list_categories()


@mcp.tool()
def add_product(name: str, category: str, price: float) -> dict[str, Any]:
    """Добавляет новый товар в каталог."""
    return tool_add_product(name, category, price)


@mcp.tool()
def calculate(expression: str) -> dict[str, Any]:
    """Безопасно вычисляет математическое выражение (+, -, *, /, //, %, **, скобки)."""
    return tool_calculate(expression)


@mcp.tool(structured_output=False)
def generate_product_qr(name: str):
    """Создаёт QR-код с наименованием товара. Ищет товар по имени."""
    result = tool_generate_product_qr(name)
    if isinstance(result, tuple):
        metadata, png_bytes = result
        return [
            TextContent(type="text", text=json.dumps(metadata, ensure_ascii=False)),
            Image(data=png_bytes, format="png"),
        ]
    return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False))]


@mcp.custom_route("/qr/{filename}", methods=["GET"])
async def get_qr_image(request: Request) -> Response:
    filename = request.path_params["filename"]
    if ".." in filename or "/" in filename or "\\" in filename:
        return Response(status_code=400)
    file_path = QR_CACHE_DIR / filename
    if not file_path.is_file():
        return Response(status_code=404)
    return FileResponse(file_path, media_type="image/png")


if __name__ == "__main__":
    mcp.run(transport="sse")
