# SPDX-License-Identifier: Apache-2.0
"""A stdio MCP server whose tools are read-only.

The server does not expose a write tool. A call that asks to update, delete,
insert, or otherwise change data is refused.
"""

from __future__ import annotations

import json
import re
import sys
from typing import Any

from utility_knowledge_layer.questions import (
    ask,
    describe_concept,
    get_source_record,
    is_write_request,
    list_questions,
)

PROTOCOL = "2024-11-05"
WRITE_TOOL = re.compile(r"write|update|delete|insert|drop|create|put|remove|merge", re.IGNORECASE)

TOOLS = [
    {
        "name": "list_questions",
        "description": "List the published read-only cross-system questions.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ask",
        "description": "Answer one published question, or a read-only SPARQL SELECT, and cite source records. Refuses writes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "question_id": {"type": "string"},
            },
        },
    },
    {
        "name": "get_source_record",
        "description": "Read one source record's label, file, pull time, and content hash.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "system": {"type": "string"},
                "local_id": {"type": "string"},
            },
            "required": ["system", "local_id"],
        },
    },
    {
        "name": "describe_concept",
        "description": "Read a class label and comment from the ontology.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
]


def handle_message(message: dict[str, Any], store) -> dict[str, Any] | None:
    method = message.get("method", "")
    msg_id = message.get("id")
    if method.startswith("notifications/"):
        return None
    if method == "initialize":
        return _result(
            msg_id,
            {
                "protocolVersion": PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "utility-knowledge-layer", "version": "0.1.0"},
            },
        )
    if method == "ping":
        return _result(msg_id, {})
    if method == "tools/list":
        return _result(msg_id, {"tools": TOOLS})
    if method == "tools/call":
        params = message.get("params") or {}
        return _result(msg_id, _call_tool(str(params.get("name", "")), params.get("arguments") or {}, store))
    return _error(msg_id, -32601, "Method not found. This server only lists and calls read-only tools.")


def _call_tool(name: str, arguments: dict, store) -> dict[str, Any]:
    if name not in {tool["name"] for tool in TOOLS}:
        if WRITE_TOOL.search(name) or is_write_request(name):
            return _tool_error(
                "Refused. This server has no write tools and will not change a system of record or the graph."
            )
        return _tool_error(f"Unknown tool {name}. The published tools are read-only.")
    if name == "list_questions":
        return _tool_text(json.dumps(list_questions(), indent=2))
    if name == "ask":
        text = str(arguments.get("text", ""))
        question_id = str(arguments.get("question_id", ""))
        if text and is_write_request(text):
            answer = ask(store, text=text)
            return _tool_error(answer.text())
        answer = ask(store, text=text, question_id=question_id)
        if answer.refused:
            return _tool_error(answer.text())
        return _tool_text(_with_citations(answer))
    if name == "get_source_record":
        answer = get_source_record(store, str(arguments.get("system", "")), str(arguments.get("local_id", "")))
        return _tool_text(_with_citations(answer))
    if name == "describe_concept":
        answer = describe_concept(store, str(arguments.get("name", "")))
        return _tool_text(answer.text())
    return _tool_error("Refused.")


def serve(store) -> None:
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        message = _read_message(stdin)
        if message is None:
            return
        response = handle_message(message, store)
        if response is not None:
            _write_message(stdout, response)


def _with_citations(answer) -> str:
    lines = [answer.question, answer.text()]
    if answer.citations:
        lines.append("Citations:")
        for citation in answer.citations:
            lines.append(
                f"- {citation['system']}:{citation['local_id']} "
                f"{citation['file']} pulled {citation['pulled_at']} {citation['content_hash']}"
            )
    return "\n".join(lines)


def _tool_text(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": False}


def _tool_error(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": True}


def _result(msg_id, payload: dict) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": payload}


def _error(msg_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _read_message(stdin) -> dict | None:
    headers = {}
    while True:
        line = stdin.readline()
        if not line:
            return None
        if line in {b"\r\n", b"\n"}:
            break
        decoded = line.decode("utf-8").strip()
        if ":" in decoded:
            key, value = decoded.split(":", 1)
            headers[key.lower()] = value.strip()
    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None
    body = stdin.read(length)
    return json.loads(body.decode("utf-8"))


def _write_message(stdout, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    stdout.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii"))
    stdout.write(body)
    stdout.flush()
