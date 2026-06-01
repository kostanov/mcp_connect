import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any

import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.filters import CommandStart
from aiogram.types import BufferedInputFile, Message
from openai import AsyncOpenAI

from config import Config, load_config
from mcp_client import MCPClient, ToolCallResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Ты — помощник магазина товаров в Telegram.

У тебя есть инструменты MCP для работы с каталогом:
- list_products(offset, limit) — страница каталога (по умолчанию limit=20)
- find_product — найти товар по имени
- find_by_category — найти товары по категории (мясо, фрукты, напитки и т.д.)
- list_categories — список всех категорий
- add_product — добавить товар (name, category, price)
- calculate — безопасный калькулятор
- generate_product_qr — создать QR-код с наименованием товара

Правила:
1. Если нужны данные из каталога или расчёт — вызывай подходящий инструмент.
2. Отвечай на русском языке, структурированно и дружелюбно.
3. Для списков товаров используй компактный формат: «id. название — категория, цена».
4. Если пользователь просит товары категории («мясо», «фрукты») — используй find_by_category, не find_product.
5. list_products возвращает total, has_more и products — показывай диапазон позиций и total.
6. Если пользователь просит «все товары» — вызови list_products с limit=null (без лимита).
7. Если просит «ещё», «дальше», «следующие» — вызови list_products с offset = предыдущий offset + count.
8. Если has_more=true — сообщи, что можно запросить следующую страницу.
9. Если категория не найдена — вызови list_categories и предложи варианты.
10. Если запрос неясен — задай один короткий уточняющий вопрос.
11. Не выдумывай товары — используй только данные из инструментов.
12. Если просят QR-код товара — вызови generate_product_qr с названием товара.
13. После generate_product_qr не пиши про ссылки и скачивание — QR-код бот отправит изображением в чат.
"""

MAX_MESSAGE_LENGTH = 4000


@dataclass
class BotFile:
    data: bytes
    mime_type: str
    filename: str
    caption: str = ""
    url: str | None = None


@dataclass
class AgentResponse:
    text: str
    files: list[BotFile] = field(default_factory=list)


def split_message(text: str, max_len: int = MAX_MESSAGE_LENGTH) -> list[str]:
    if len(text) <= max_len:
        return [text]

    chunks: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        if len(line) > max_len:
            if current:
                chunks.append(current.rstrip())
                current = ""
            for index in range(0, len(line), max_len):
                chunks.append(line[index : index + max_len].rstrip())
            continue
        if len(current) + len(line) > max_len:
            chunks.append(current.rstrip())
            current = line
        else:
            current += line
    if current.strip():
        chunks.append(current.rstrip())
    return chunks or [text[:max_len]]


async def send_file(message: Message, file: BotFile, *, prefer_url: bool = False) -> None:
    caption = file.caption[:1024] if file.caption else None
    is_image = file.mime_type.startswith("image/")

    async def send_by_url() -> bool:
        if not file.url:
            return False
        if is_image:
            await message.answer_photo(file.url, caption=caption)
        else:
            await message.answer_document(file.url, caption=caption)
        return True

    async def send_by_upload() -> None:
        input_file = BufferedInputFile(file.data, filename=file.filename)
        if is_image:
            await message.answer_photo(input_file, caption=caption)
            return
        await message.answer_document(input_file, caption=caption)

    if prefer_url and await send_by_url():
        return

    try:
        await send_by_upload()
        return
    except Exception:
        logger.warning("Прямая отправка файла не сработала, пробую URL")

    if await send_by_url():
        return

    raise RuntimeError("Не удалось отправить файл ни upload, ни URL")


async def deliver_answer(
    message: Message,
    wait_message: Message,
    text: str,
    files: list[BotFile] | None = None,
    *,
    prefer_url: bool = False,
) -> None:
    if files:
        try:
            await wait_message.delete()
        except Exception:
            pass
        sent_count = 0
        for file in files:
            try:
                await send_file(message, file, prefer_url=prefer_url)
                sent_count += 1
            except Exception:
                logger.exception("Не удалось отправить файл %s", file.filename)
                await message.answer(
                    f"Файл «{file.caption or file.filename}» создан, но отправить не удалось."
                )
        if sent_count == len(files):
            return

    if not text.strip():
        if not files:
            try:
                await wait_message.edit_text("Готово.")
            except Exception:
                await message.answer("Готово.")
        return

    if files:
        chunks = split_message(text)
        for chunk in chunks:
            await message.answer(chunk)
        return

    chunks = split_message(text)
    try:
        await wait_message.edit_text(chunks[0])
    except Exception:
        logger.warning("Не удалось отредактировать сообщение, отправляю новое")
        try:
            await wait_message.delete()
        except Exception:
            pass
        await message.answer(chunks[0])
    for chunk in chunks[1:]:
        await message.answer(chunk)


def create_bot(config: Config) -> Bot:
    if config.bot_base_url:
        base = config.bot_base_url.rstrip("/")
        file_base = (config.bot_base_file_url or config.bot_base_url).rstrip("/")
        api = TelegramAPIServer(
            base=f"{base}/bot{{token}}/{{method}}",
            file=f"{file_base}/file/bot{{token}}/{{path}}",
        )
        session = AiohttpSession(api=api)
        return Bot(token=config.bot_token, session=session)
    return Bot(token=config.bot_token)


def create_openai_client(config: Config) -> AsyncOpenAI:
    http_client = None
    if config.openai_proxy:
        http_client = httpx.AsyncClient(proxy=config.openai_proxy)

    kwargs: dict[str, Any] = {"api_key": config.openai_api_key}
    if config.openai_base_url:
        kwargs["base_url"] = config.openai_base_url
    if http_client:
        kwargs["http_client"] = http_client

    return AsyncOpenAI(**kwargs)


def _metadata_from_tool_text(text: str) -> dict[str, Any]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _caption_from_tool_text(text: str) -> str:
    metadata = _metadata_from_tool_text(text)
    product = metadata.get("product")
    if isinstance(product, dict):
        name = product.get("name")
        if isinstance(name, str):
            return name
    return str(metadata.get("qr_payload", ""))


def _llm_tool_content(text: str) -> str:
    metadata = _metadata_from_tool_text(text)
    if not metadata:
        return text
    metadata.pop("image_url", None)
    return json.dumps(metadata, ensure_ascii=False)


def _tool_files_from_result(tool_result: ToolCallResult) -> list[BotFile]:
    metadata = _metadata_from_tool_text(tool_result.text)
    caption = _caption_from_tool_text(tool_result.text)
    image_url = metadata.get("image_url")
    url = image_url if isinstance(image_url, str) else None
    return [
        BotFile(
            data=file.data,
            mime_type=file.mime_type,
            filename=file.filename,
            caption=caption,
            url=url,
        )
        for file in tool_result.files
    ]


async def run_agent(
    client: AsyncOpenAI,
    mcp: MCPClient,
    config: Config,
    user_text: str,
) -> AgentResponse:
    tools = await mcp.list_tools()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_text},
    ]
    files: list[BotFile] = []

    for _ in range(6):
        response = await client.chat.completions.create(
            model=config.openai_model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        choice = response.choices[0]
        assistant_message = choice.message

        if not assistant_message.tool_calls:
            text = assistant_message.content or "Не удалось сформировать ответ."
            return AgentResponse(text=text, files=files)

        messages.append(
            {
                "role": "assistant",
                "content": assistant_message.content,
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in assistant_message.tool_calls
                ],
            }
        )

        for call in assistant_message.tool_calls:
            args = json.loads(call.function.arguments or "{}")
            logger.info("MCP tool call: %s(%s)", call.function.name, args)
            tool_result = await mcp.call_tool(call.function.name, args)
            files.extend(_tool_files_from_result(tool_result))
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": _llm_tool_content(tool_result.text),
                }
            )

    return AgentResponse(
        text="Слишком много шагов обработки. Попробуйте переформулировать запрос.",
        files=files,
    )


async def main() -> None:
    config = load_config()
    bot = create_bot(config)
    dp = Dispatcher()
    openai_client = create_openai_client(config)
    mcp = MCPClient(config.mcp_server_url)

    @dp.message(CommandStart())
    async def handle_start(message: Message) -> None:
        await message.answer(
            "Привет! Я бот каталога товаров.\n\n"
            "Примеры запросов:\n"
            "• покажи все товары\n"
            "• найди чай\n"
            "• покажи товары категории мясо\n"
            "• добавь товар яблоки 120 фрукты\n"
            "• сделай QR-код для товара чай\n"
            "• посчитай (15 + 7) * 2"
        )

    @dp.message(F.text)
    async def handle_text(message: Message) -> None:
        if not message.text:
            return
        wait_message = await message.answer("Обрабатываю запрос...")
        try:
            response = await run_agent(openai_client, mcp, config, message.text)
            await deliver_answer(
                message,
                wait_message,
                response.text,
                response.files,
                prefer_url=bool(config.bot_base_url),
            )
        except Exception as exc:
            logger.exception("Ошибка обработки сообщения")
            error_text = f"Произошла ошибка: {exc}"
            try:
                await wait_message.edit_text(error_text[:MAX_MESSAGE_LENGTH])
            except Exception:
                await message.answer(error_text[:MAX_MESSAGE_LENGTH])

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
