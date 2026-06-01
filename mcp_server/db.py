import random
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "products.db"

CATEGORIES = [
    "фрукты",
    "овощи",
    "молочные",
    "мясо",
    "напитки",
    "бакалея",
    "снеки",
    "заморозка",
]

PRODUCT_NAMES = {
    "фрукты": [
        "Яблоки",
        "Бананы",
        "Апельсины",
        "Груши",
        "Виноград",
        "Киви",
        "Манго",
        "Ананас",
        "Персики",
        "Слива",
    ],
    "овощи": [
        "Морковь",
        "Картофель",
        "Помидоры",
        "Огурцы",
        "Капуста",
        "Лук",
        "Чеснок",
        "Перец",
        "Брокколи",
        "Шпинат",
    ],
    "молочные": [
        "Молоко",
        "Кефир",
        "Сметана",
        "Творог",
        "Сыр",
        "Йогурт",
        "Масло",
        "Сливки",
    ],
    "мясо": [
        "Курица",
        "Говядина",
        "Свинина",
        "Индейка",
        "Колбаса",
        "Фарш",
        "Сосиски",
    ],
    "напитки": [
        "Чай",
        "Кофе",
        "Сок",
        "Вода",
        "Лимонад",
        "Какао",
        "Компот",
    ],
    "бакалея": [
        "Рис",
        "Гречка",
        "Макароны",
        "Мука",
        "Сахар",
        "Соль",
        "Масло подсолнечное",
    ],
    "снеки": [
        "Печенье",
        "Шоколад",
        "Чипсы",
        "Орехи",
        "Сухарики",
        "Конфеты",
    ],
    "заморозка": [
        "Пельмени",
        "Мороженое",
        "Овощная смесь",
        "Рыба замороженная",
        "Пицца",
    ],
}


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            _seed_products(conn)


def _seed_products(conn: sqlite3.Connection) -> None:
    products: list[tuple[str, str, float]] = []
    used_names: set[str] = set()

    while len(products) < 100:
        category = random.choice(CATEGORIES)
        base_name = random.choice(PRODUCT_NAMES[category])
        suffix = random.choice(["", " премиум", " органик", " классик", " lite"])
        variant = f"{base_name}{suffix}"
        if len(products) > 50:
            variant = f"{variant} #{len(products)}"
        if variant in used_names:
            continue
        used_names.add(variant)
        price = round(random.uniform(29.0, 999.0), 2)
        products.append((variant, category, price))

    conn.executemany(
        "INSERT INTO products (name, category, price) VALUES (?, ?, ?)",
        products,
    )
    conn.commit()


def list_products(offset: int = 0, limit: int | None = None) -> dict:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if limit is None:
            rows = conn.execute(
                """
                SELECT id, name, category, price
                FROM products
                ORDER BY id
                LIMIT -1 OFFSET ?
                """,
                (offset,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, name, category, price
                FROM products
                ORDER BY id
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
    items = [dict(row) for row in rows]
    fetched = len(items)
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "count": fetched,
        "has_more": offset + fetched < total,
        "products": items,
    }


def find_product(name: str) -> list[dict]:
    needle = name.strip().casefold()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, category, price FROM products ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows if needle in row["name"].casefold()]


def find_by_category(category: str) -> list[dict]:
    needle = category.strip().casefold()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, category, price FROM products ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows if needle in row["category"].casefold()]


def list_categories() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM products ORDER BY category"
        ).fetchall()
    return [row["category"] for row in rows]


def add_product(name: str, category: str, price: float) -> dict:
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO products (name, category, price) VALUES (?, ?, ?)",
            (name.strip(), category.strip(), price),
        )
        conn.commit()
        product_id = cursor.lastrowid
        row = conn.execute(
            "SELECT id, name, category, price FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
    return dict(row)
