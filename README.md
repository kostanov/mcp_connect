# mcp_connect

Проект из двух компонентов: MCP-сервер каталога товаров и Telegram-бот с OpenAI.

## Структура

```
mcp_server/     — MCP product-mcp (SQLite, SSE/HTTP)
telegram_bot/   — Telegram-бот (aiogram + OpenAI + MCP client)
```

## Снимки работы

### Старт и список товаров
![Старт и список товаров](screenshots/chat-1.png)
![Продолжение списка товаров](screenshots/chat-2.png)

### Список категорий
![Список категорий](screenshots/chat-3.png)

### Поиск по категориям
![Категория мясо](screenshots/chat-4.png)
![Категория снеки](screenshots/chat-5.png)

### Добавление товара
![Добавление товара](screenshots/chat-6.png)

### Генерация QR-кода
![QR-код товара](screenshots/chat-7.png)

### Калькулятор
![Пример вычисления](screenshots/chat-8.png)

## Требования

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (рекомендуется) или pip

## Установка

```bash
# Клонировать репозиторий и перейти в каталог
cd mcp_connect

# Установить зависимости
uv sync

# Настроить переменные окружения
cp .env.example .env
# Отредактируйте .env: BOT_TOKEN, OPENAI_API_KEY
```

## Запуск

### 1. MCP Server

```bash
# Из корня проекта
uv run mcp_server/server.py

# Или из каталога mcp_server
cd mcp_server && uv run server.py
```

Сервер поднимается на `http://127.0.0.1:8000`, SSE endpoint: `/sse`.
При первом запуске создаётся `mcp_server/products.db` с 100 тестовыми товарами.

### 2. Telegram Bot

В отдельном терминале:

```bash
uv run telegram_bot/bot.py
```

## Переменные окружения

| Переменная | Описание |
|---|---|
| `BOT_TOKEN` | Токен Telegram-бота |
| `OPENAI_API_KEY` | Ключ OpenAI API |
| `OPENAI_MODEL` | Модель (по умолчанию `gpt-4o-mini`) |
| `OPENAI_PROXY` | HTTP(S)-прокси для OpenAI |
| `OPENAI_BASE_URL` | Альтернативный base URL OpenAI API |
| `MCP_SERVER_URL` | URL SSE MCP-сервера |
| `BOT_BASE_URL` | Base URL эмулятора Telegram Bot API |
| `BOT_BASE_FILE_URL` | Base URL эмулятора Telegram File API |
| `MCP_HOST`, `MCP_PORT` | Хост/порт MCP-сервера |

## MCP Tools

| Tool | Описание |
|---|---|
| `list_products(offset, limit)` | Страница каталога (по умолчанию 20; `limit=null` — все) |
| `find_product(name)` | Поиск по имени |
| `find_by_category(category)` | Поиск по категории |
| `list_categories()` | Список категорий |
| `add_product(name, category, price)` | Добавление товара |
| `calculate(expression)` | Безопасный калькулятор (AST, без eval) |
| `generate_product_qr(name)` | QR-код с наименованием товара |

## Примеры запросов боту

- «покажи все товары»
- «найди чай»
- «добавь товар яблоки 120 фрукты»
- «посчитай (100 - 15) * 1.2»

## Команды just

```bash
just          # список команд
just mcp
just bot
just lint
just fix
just format
```

## Запуск без uv

```bash
pip install -r mcp_server/requirements.txt
pip install -r telegram_bot/requirements.txt
python mcp_server/server.py
python telegram_bot/bot.py
```
