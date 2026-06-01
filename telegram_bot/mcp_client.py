import base64
import json
from dataclasses import dataclass, field
from typing import Any

from mcp import ClientSession
from mcp.client.sse import sse_client


@dataclass
class McpFile:
    data: bytes
    mime_type: str
    filename: str = "file.bin"


@dataclass
class ToolCallResult:
    text: str
    files: list[McpFile] = field(default_factory=list)


class MCPClient:
    def __init__(self, server_url: str) -> None:
        self.server_url = server_url

    async def list_tools(self) -> list[dict[str, Any]]:
        async with sse_client(self.server_url) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools_result = await session.list_tools()
                return [
                    {
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description or "",
                            "parameters": tool.inputSchema,
                        },
                    }
                    for tool in tools_result.tools
                ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolCallResult:
        async with sse_client(self.server_url) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(name, arguments)
                if result.isError:
                    return ToolCallResult(
                        text=json.dumps(
                            {"error": _extract_text(result.content)},
                            ensure_ascii=False,
                        )
                    )
                return _parse_content(result.content)


def _block_type(block: Any) -> str | None:
    block_type = getattr(block, "type", None)
    if block_type:
        return str(block_type)
    if isinstance(block, dict):
        return block.get("type")
    return None


def _block_field(block: Any, name: str) -> Any:
    value = getattr(block, name, None)
    if value is not None:
        return value
    if isinstance(block, dict):
        return block.get(name)
    camel = name[0].lower() + name[1:]
    if isinstance(block, dict):
        return block.get(camel)
    return getattr(block, camel, None)


def _mime_to_filename(mime_type: str) -> str:
    mapping = {
        "image/png": "image.png",
        "image/jpeg": "image.jpg",
        "image/webp": "image.webp",
        "image/gif": "image.gif",
    }
    return mapping.get(mime_type, "file.bin")


def _parse_content(content: list[Any]) -> ToolCallResult:
    texts: list[str] = []
    files: list[McpFile] = []

    for block in content:
        block_type = _block_type(block)
        if block_type == "text":
            text = _block_field(block, "text")
            if text:
                texts.append(str(text))
            continue
        if block_type == "image":
            data_b64 = _block_field(block, "data")
            mime_type = _block_field(block, "mimeType") or "image/png"
            if data_b64:
                files.append(
                    McpFile(
                        data=base64.b64decode(data_b64),
                        mime_type=str(mime_type),
                        filename=_mime_to_filename(str(mime_type)),
                    )
                )

    return ToolCallResult(text="\n".join(texts) if texts else "[]", files=files)


def _extract_text(content: list[Any]) -> str:
    return _parse_content(content).text
