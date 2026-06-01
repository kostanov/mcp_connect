import ast
import operator
from typing import Any

from db import add_product, find_by_category, find_product, list_categories, list_products
from qr_codes import generate_qr_file
from settings import PUBLIC_URL

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError("Допускаются только числа")
    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _BIN_OPS:
            raise ValueError(f"Оператор {op_type.__name__} не поддерживается")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        return float(_BIN_OPS[op_type](left, right))
    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _UNARY_OPS:
            raise ValueError(f"Унарный оператор {op_type.__name__} не поддерживается")
        return float(_UNARY_OPS[op_type](_eval_node(node.operand)))
    raise ValueError(f"Выражение не поддерживается: {type(node).__name__}")


def safe_calculate(expression: str) -> float:
    cleaned = expression.strip()
    if not cleaned:
        raise ValueError("Пустое выражение")
    tree = ast.parse(cleaned, mode="eval")
    return _eval_node(tree.body)


def tool_list_products(offset: int = 0, limit: int | None = 20) -> dict[str, Any]:
    if offset < 0:
        raise ValueError("offset не может быть отрицательным")
    if limit is not None and limit <= 0:
        raise ValueError("limit должен быть положительным")
    return list_products(offset=offset, limit=limit)


def tool_find_product(name: str) -> list[dict[str, Any]]:
    return find_product(name)


def tool_find_by_category(category: str) -> list[dict[str, Any]]:
    return find_by_category(category)


def tool_list_categories() -> list[str]:
    return list_categories()


def tool_add_product(name: str, category: str, price: float) -> dict[str, Any]:
    if price < 0:
        raise ValueError("Цена не может быть отрицательной")
    return add_product(name, category, price)


def tool_calculate(expression: str) -> dict[str, Any]:
    result = safe_calculate(expression)
    return {"expression": expression, "result": result}


def tool_generate_product_qr(name: str) -> dict[str, Any] | tuple[dict[str, Any], bytes]:
    products = find_product(name)
    if not products:
        raise ValueError(f"Товар «{name}» не найден")
    if len(products) > 1:
        return {
            "status": "ambiguous",
            "message": "Найдено несколько товаров, уточните название",
            "matches": products,
        }
    product = products[0]
    payload = product["name"]
    filename, png_bytes = generate_qr_file(payload)
    metadata = {
        "status": "ok",
        "product": product,
        "qr_payload": payload,
        "mime_type": "image/png",
        "filename": filename,
        "image_url": f"{PUBLIC_URL}/qr/{filename}",
    }
    return metadata, png_bytes
