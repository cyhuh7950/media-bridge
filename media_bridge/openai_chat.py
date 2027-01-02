"""Small, bounded OpenAI Chat Completions compatibility translation."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, cast, get_args

from media_bridge.audio_input import AudioFormat


class ChatNormalizationError(ValueError):
    def __init__(self, code: str, message: str, fields: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message
        self.fields = fields


def _error(message: str, *fields: str) -> ChatNormalizationError:
    return ChatNormalizationError("invalid_request", message, fields)


def _json_format(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise _error("JSON response format is malformed.")
    kind = value.get("type")
    if not isinstance(kind, str):
        raise _error("JSON response format type must be text.")
    if kind in {"text", "json_object"} and set(value) == {"type"}:
        return dict(value)
    if kind != "json_schema" or not set(value).issubset(
        {"type", "name", "schema", "strict", "description"}
    ):
        raise _error("JSON response format is unsupported.")
    if (
        not isinstance(value.get("name"), str)
        or not value["name"].strip()
        or not isinstance(value.get("schema"), dict)
        or ("strict" in value and type(value["strict"]) is not bool)
        or ("description" in value and not isinstance(value["description"], str))
    ):
        raise _error("JSON schema format is malformed.")
    try:
        return cast(dict[str, Any], json.loads(json.dumps(value, allow_nan=False)))
    except (ValueError, TypeError, RecursionError) as error:
        raise _error("JSON schema format is malformed.") from error


@dataclass(frozen=True, slots=True)
class TextGenerationOptions:
    """Validated text generation fields, never media or conversation state."""

    instructions: str | None = field(default=None, repr=False)
    output_format: dict[str, Any] | None = field(default=None, repr=False)
    max_output_tokens: int | None = None
    store: bool | None = None
    tools: list[dict[str, Any]] | None = field(default=None, repr=False)
    tool_choice: str | dict[str, Any] | None = None
    parallel_tool_calls: bool | None = None
    include_usage: bool | None = None
    temperature: float | None = None
    # Applied through the Provider configuration, so it is not part of `specified`.
    reasoning_effort: str | None = None

    def __post_init__(self) -> None:
        if self.instructions is not None and not isinstance(self.instructions, str):
            raise _error("Instructions must be text.")
        if self.max_output_tokens is not None and (
            type(self.max_output_tokens) is not int or self.max_output_tokens <= 0
        ):
            raise _error("Output token limit must be a positive integer.")
        if self.output_format is not None:
            object.__setattr__(self, "output_format", _json_format(self.output_format))
        if self.store is not None and self.store is not False:
            raise _error("Only store=false is supported.")
        if self.temperature is not None and (
            type(self.temperature) not in {int, float} or not 0 <= self.temperature <= 2
        ):
            raise _error("Temperature must be a number from 0 to 2.", "temperature")

    @property
    def specified(self) -> bool:
        return any(
            value is not None
            for value in (
                self.instructions,
                self.output_format,
                self.max_output_tokens,
                self.store,
                self.tools,
                self.tool_choice,
                self.parallel_tool_calls,
                self.include_usage,
                self.temperature,
            )
        )


def _reasoning_effort(payload: dict[str, Any]) -> str | None:
    """Read `reasoning.effort`; a requested summary is accepted but never returned."""

    reasoning = payload.get("reasoning")
    if reasoning is None:
        return None
    if not isinstance(reasoning, dict):
        raise _error("Reasoning options are malformed.", "reasoning")
    extra = set(reasoning) - {"effort", "summary"}
    if extra:
        raise _error(
            "Reasoning options are unsupported.", *(f"reasoning.{name}" for name in extra)
        )
    if reasoning.get("summary") not in (None, "auto", "concise", "detailed"):
        raise _error("Reasoning summary is unsupported.", "reasoning.summary")
    effort = reasoning.get("effort")
    if effort not in (None, "low", "medium", "high"):
        raise _error("Reasoning effort is unsupported.", "reasoning.effort")
    other = payload.get("reasoning_effort")
    if effort is not None and other is not None and effort != other:
        raise _error("Reasoning efforts conflict.", "reasoning.effort", "reasoning_effort")
    return cast(str | None, effort)


def responses_generation_options(payload: dict[str, Any]) -> TextGenerationOptions:
    unsupported = set(payload) - {
        "model",
        "input",
        "stream",
        "reasoning_effort",
        "instructions",
        "text",
        "max_output_tokens",
        "store",
        "tools",
        "tool_choice",
        "parallel_tool_calls",
        "stream_options",
        "temperature",
        "reasoning",
        "include",
    }
    if unsupported:
        raise _error("Text Provider request contains unsupported fields.", *unsupported)
    effort = _reasoning_effort(payload)
    # Reasoning items are never returned, so there is no encrypted content to include.
    include = payload.get("include")
    if include is not None and (
        not isinstance(include, list)
        or any(item != "reasoning.encrypted_content" for item in include)
    ):
        raise _error("Include is unsupported.", "include")
    instructions = payload.get("instructions")
    if "instructions" in payload and not isinstance(instructions, str):
        raise _error("Instructions must be text.", "instructions")
    cap = payload.get("max_output_tokens")
    if "max_output_tokens" in payload and (type(cap) is not int or cap <= 0):
        raise _error("Output token limit must be a positive integer.", "max_output_tokens")
    output_format = None
    if "text" in payload:
        text = payload["text"]
        if not isinstance(text, dict) or set(text) != {"format"}:
            extra = set(text) - {"format"} if isinstance(text, dict) else set()
            raise _error(
                "Text response format is malformed.",
                *([f"text.{name}" for name in extra] or ["text"]),
            )
        try:
            output_format = _json_format(text["format"])
        except ChatNormalizationError as error:
            error.fields = ("text.format",)
            raise
    if "store" in payload and payload["store"] is not False:
        raise _error("Only store=false is supported.", "store")
    streaming = payload.get("stream", False)
    if type(streaming) is not bool:
        raise _error("Stream must be boolean.", "stream")
    tools = None
    names: set[str] = set()
    if "tools" in payload:
        raw_tools = payload["tools"]
        if not isinstance(raw_tools, list) or not raw_tools:
            raise _error("Tools must contain function declarations.", "tools")
        tools = []
        for raw in raw_tools:
            if not isinstance(raw, dict) or raw.get("type") != "function":
                raise _error("Only function tools are supported.", "tools")
            function = raw.get("function", {k: v for k, v in raw.items() if k != "type"})
            if "function" in raw and set(raw) != {"type", "function"}:
                raise _error("Function declaration is malformed.", "tools")
            if (
                not isinstance(function, dict)
                or not set(function).issubset({"name", "description", "parameters", "strict"})
                or not isinstance(function.get("name"), str)
                or not function["name"]
                or function["name"] in names
                or not isinstance(function.get("parameters", {}), dict)
                or ("description" in function and not isinstance(function["description"], str))
                or ("strict" in function and type(function["strict"]) is not bool)
            ):
                raise _error("Function declaration is malformed.", "tools")
            names.add(function["name"])
            tools.append({"type": "function", "function": function})
    choice = payload.get("tool_choice")
    if "tool_choice" in payload:
        if isinstance(choice, str):
            if choice not in {"none", "auto", "required"} or (choice == "required" and not names):
                raise _error("Tool choice is unsupported.", "tool_choice")
        elif isinstance(choice, dict) and choice.get("type") == "function":
            function = choice.get("function", {"name": choice.get("name")})
            if (
                set(choice) not in ({"type", "function"}, {"type", "name"})
                or not isinstance(function, dict)
                or set(function) != {"name"}
                or not isinstance(function["name"], str)
                or function["name"] not in names
            ):
                raise _error("Tool choice does not name a declared function.", "tool_choice")
            choice = {"type": "function", "function": function}
        else:
            raise _error("Tool choice is unsupported.", "tool_choice")
    parallel = payload.get("parallel_tool_calls")
    if "parallel_tool_calls" in payload and type(parallel) is not bool:
        raise _error("Parallel tool calls must be boolean.", "parallel_tool_calls")
    include_usage = None
    if "stream_options" in payload:
        stream_options = payload["stream_options"]
        if (
            not streaming
            or not isinstance(stream_options, dict)
            or set(stream_options) != {"include_usage"}
            or type(stream_options["include_usage"]) is not bool
        ):
            raise _error("Stream options are unsupported.", "stream_options")
        include_usage = stream_options["include_usage"]
    return TextGenerationOptions(
        instructions, output_format, cap, payload.get("store"),
        tools, choice, parallel, include_usage,
        payload.get("temperature"), effort,
    )


def _text_part(value: object) -> dict[str, str]:
    if not isinstance(value, str):
        raise _error("Chat message content is malformed.")
    return {"type": "input_text", "text": value}


def _user_content(value: object) -> list[dict[str, Any]]:
    if isinstance(value, str):
        return [_text_part(value)]
    if not isinstance(value, list) or not value:
        raise _error("Chat message content is malformed.")
    parts: list[dict[str, Any]] = []
    for raw in value:
        if not isinstance(raw, dict) or not isinstance(raw.get("type"), str):
            raise _error("Chat message content is malformed.")
        item_type = raw["type"]
        if item_type == "text":
            if set(raw) != {"type", "text"}:
                raise _error("Chat text content is malformed.")
            parts.append(_text_part(raw["text"]))
        elif item_type == "image_url":
            locator = raw.get("image_url")
            if isinstance(locator, dict):
                locator = locator.get("url")
            if not isinstance(locator, str) or not locator:
                raise _error("Chat image content is malformed.")
            parts.append({"type": "input_image", "image_url": locator})
        elif item_type == "input_audio":
            audio = raw.get("input_audio")
            if (
                set(raw) != {"type", "input_audio"}
                or not isinstance(audio, dict)
                or set(audio) != {"data", "format"}
                or not isinstance(audio["data"], str)
                or audio["format"] not in get_args(AudioFormat)
            ):
                raise _error("Chat audio needs base64 data and a supported format.")
            parts.append({
                "type": "input_audio",
                "audio_url": f"data:audio/{audio['format']};base64,{audio['data']}",
            })
        else:
            raise _error("Chat message content type is not supported.")
    return parts


def _message_content(role: str, value: object) -> list[dict[str, Any]]:
    if role == "user":
        return _user_content(value)
    if isinstance(value, str):
        output_type = "output_text" if role == "assistant" else "input_text"
        return [{"type": output_type, "text": value}]
    if role == "assistant" and isinstance(value, list):
        if not all(
            isinstance(part, dict) and part.get("type") == "text"
            and set(part) == {"type", "text"} and isinstance(part["text"], str)
            for part in value
        ):
            raise _error("Assistant content is malformed.")
        return [{"type": "output_text", "text": part["text"]} for part in value]
    if value is None and role == "assistant":
        return []
    raise _error("Chat message content is malformed.")


def _tool_items(message: dict[str, Any]) -> list[dict[str, Any]]:
    calls = message.get("tool_calls")
    if calls is None:
        return []
    if not isinstance(calls, list):
        raise _error("Chat tool calls are malformed.")
    items: list[dict[str, Any]] = []
    for call in calls:
        if not isinstance(call, dict):
            raise _error("Chat tool calls are malformed.")
        function = call.get("function")
        if (
            call.get("type") != "function"
            or not isinstance(function, dict)
            or not isinstance(call.get("id"), str)
            or not isinstance(function.get("name"), str)
            or not isinstance(function.get("arguments"), str)
        ):
            raise _error("Chat tool calls are malformed.")
        items.append(
            {
                "type": "function_call",
                "call_id": call["id"],
                "name": function["name"],
                "arguments": function["arguments"],
            }
        )
    return items


def chat_request_to_responses(payload: object) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise _error("Chat request must be a JSON object.")
    model = payload.get("model")
    messages = payload.get("messages")
    if not isinstance(model, str) or not model or not isinstance(messages, list) or not messages:
        raise _error("Chat request requires a model and messages.")

    instructions: list[str] = []
    input_items: list[dict[str, Any]] = []
    for message in messages:
        if not isinstance(message, dict) or not isinstance(message.get("role"), str):
            raise _error("Chat message is malformed.")
        role = message["role"]
        if role in {"system", "developer"}:
            content = message.get("content")
            if not isinstance(content, str):
                raise _error("System message content is malformed.")
            if content.strip():
                instructions.append(content)
            continue
        if role not in {"user", "assistant", "tool"}:
            raise _error("Chat message role is not supported.")
        if role == "tool":
            call_id = message.get("tool_call_id")
            output = message.get("content")
            if isinstance(output, list) and all(
                isinstance(part, dict) and part.get("type") == "text"
                and set(part) == {"type", "text"} and isinstance(part["text"], str)
                for part in output
            ):
                output = "\n".join(part["text"] for part in output)
            if not isinstance(call_id, str) or not isinstance(output, str):
                raise _error("Chat tool message is malformed.")
            input_items.append(
                {"type": "function_call_output", "call_id": call_id, "output": output}
            )
            continue
        item: dict[str, Any] = {
            "role": role,
            "content": _message_content(role, message.get("content")),
        }
        input_items.append(item)
        input_items.extend(_tool_items(message))

    result: dict[str, Any] = {
        key: value
        for key, value in payload.items()
        if key not in {"messages", "max_tokens", "max_completion_tokens", "response_format"}
    }
    result["model"] = model
    result["input"] = input_items
    if instructions:
        result["instructions"] = "\n\n".join(instructions)
    caps = [
        payload[key]
        for key in (
            "max_tokens",
            "max_completion_tokens",
            "max_output_tokens",
        )
        if key in payload
    ]
    if caps:
        if any(type(cap) is not int or cap <= 0 for cap in caps) or len(set(caps)) != 1:
            raise _error("Output token limits are invalid or conflicting.")
        result["max_output_tokens"] = caps[0]
    if "response_format" in payload:
        value = payload["response_format"]
        if not isinstance(value, dict):
            raise _error("Chat response format is malformed.")
        if value.get("type") == "json_schema":
            if set(value) != {"type", "json_schema"} or not isinstance(value["json_schema"], dict):
                raise _error("Chat JSON schema format is malformed.")
            if "type" in value["json_schema"]:
                raise _error("Chat JSON schema format is malformed.")
            value = {"type": "json_schema", **value["json_schema"]}
        normalized_format = _json_format(value)
        if "text" in result:
            raise _error("Response format fields conflict.")
        result["text"] = {"format": normalized_format}
    return result


def responses_input_to_chat(value: object) -> list[dict[str, Any]]:
    """Convert sealed text and function history into provider conversation messages."""
    if isinstance(value, str):
        return [{"role": "user", "content": value}]
    if not isinstance(value, list) or not value:
        raise _error("Text conversation is malformed.")
    messages: list[dict[str, Any]] = []
    pending: set[str] = set()
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            raise _error("Conversation item is malformed.")
        kind = item.get("type")
        if kind == "function_call":
            call_id, name, arguments = (item.get(k) for k in ("call_id", "name", "arguments"))
            if (
                not isinstance(call_id, str) or not call_id or call_id in seen
                or not isinstance(name, str) or not name
                or not isinstance(arguments, str)
            ):
                raise _error("Function call is malformed.")
            if messages and messages[-1]["role"] == "tool" and pending:
                raise _error("Function calls cannot interrupt pending results.")
            if not messages or messages[-1]["role"] != "assistant":
                messages.append({"role": "assistant", "content": None})
            messages[-1].setdefault("tool_calls", []).append({
                "id": call_id, "type": "function",
                "function": {"name": name, "arguments": arguments},
            })
            seen.add(call_id)
            pending.add(call_id)
        elif kind == "function_call_output":
            call_id, output = item.get("call_id"), item.get("output")
            if (
                not isinstance(call_id, str) or call_id not in pending
                or not isinstance(output, str)
            ):
                raise _error("Function output has no matching call.")
            messages.append({"role": "tool", "tool_call_id": call_id, "content": output})
            pending.remove(call_id)
        else:
            role, content = item.get("role"), item.get("content")
            if pending or kind not in {None, "message"} or role not in {"user", "assistant"}:
                raise _error("Conversation item is unsupported.")
            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                parts = []
                for part in content:
                    if (
                        not isinstance(part, dict)
                        or part.get("type") not in {"input_text", "output_text"}
                        or not isinstance(part.get("text"), str)
                    ):
                        raise _error("Only gated text is supported.")
                    parts.append(part["text"])
                text = "\n".join(parts)
            else:
                raise _error("Message content is malformed.")
            messages.append({"role": role, "content": text or None})
    if pending:
        raise _error("Function calls require matching results.")
    return messages


def _output_text(payload: dict[str, Any]) -> str:
    direct = payload.get("output_text")
    if isinstance(direct, str):
        return direct
    sections: list[str] = []
    output = payload.get("output")
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if not isinstance(content, list):
                continue
            for part in content:
                if isinstance(part, dict) and part.get("type") == "output_text":
                    text = part.get("text")
                    if isinstance(text, str):
                        sections.append(text)
    return "".join(sections)


def chat_response_from_responses(body: bytes, *, request_model: str) -> bytes:
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Responses response is not valid JSON.") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("id"), str):
        raise ValueError("Responses response is malformed.")
    text = _output_text(payload)
    calls = []
    for item in payload.get("output", []) or []:
        if not isinstance(item, dict) or item.get("type") != "function_call":
            continue
        if not all(isinstance(item.get(key), str) for key in ("call_id", "name", "arguments")):
            raise ValueError("Responses function call is malformed.")
        calls.append({
            "id": item["call_id"], "type": "function",
            "function": {"name": item["name"], "arguments": item["arguments"]},
        })
    message: dict[str, Any] = {"role": "assistant", "content": text if text or not calls else None}
    if calls:
        message["tool_calls"] = calls
    completion: dict[str, Any] = {
        "id": payload["id"],
        "object": "chat.completion",
        "created": int(time.time()),
        "model": payload.get("model", request_model),
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": (
                    "length" if payload.get("status") == "incomplete"
                    else "tool_calls" if calls else "stop"
                ),
            }
        ],
    }
    if isinstance(payload.get("usage"), dict):
        completion["usage"] = chat_usage(payload["usage"])
    return json.dumps(completion, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def chat_usage(usage: dict[str, Any]) -> dict[str, Any]:
    return {
        {
            "input_tokens": "prompt_tokens", "output_tokens": "completion_tokens",
            "input_tokens_details": "prompt_tokens_details",
            "output_tokens_details": "completion_tokens_details",
        }.get(key, key): value for key, value in usage.items()
    }


async def chat_stream_from_responses(
    source: AsyncIterator[bytes],
    *,
    response_id: str,
    request_model: str,
    include_usage: bool = True,
) -> AsyncIterator[bytes]:
    emitted_role = False
    buffer = b""
    finished = False
    calls: dict[int, int] = {}
    terminal: dict[str, Any] | None = None

    def chunk(delta: dict[str, Any], finish_reason: str | None = None) -> bytes:
        body = {
            "id": response_id,
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": request_model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        return f"data: {json.dumps(body, ensure_ascii=False, separators=(',', ':'))}\n\n".encode()

    # Drain the transaction iterator before emitting DONE, so completion and state
    # persistence cannot be confused with early disconnect or a failed source.
    try:
        async for raw in source:
            buffer += raw
            buffer = buffer.replace(b"\r\n", b"\n")
            while b"\n\n" in buffer:
                event, buffer = buffer.split(b"\n\n", 1)
                data = b"\n".join(
                    line[5:].strip() for line in event.splitlines() if line.startswith(b"data:")
                )
                if not data or data == b"[DONE]":
                    continue
                event_body = json.loads(data)
                if not isinstance(event_body, dict):
                    raise ValueError("Malformed response event.")
                event_type = event_body.get("type")
                if finished:
                    raise ValueError("Event received after terminal response.")
                if not emitted_role and event_type in (
                    "response.output_text.delta", "response.output_item.added",
                    "response.function_call_arguments.delta",
                ):
                    yield chunk({"role": "assistant", "content": ""})
                    emitted_role = True
                if event_type == "response.output_text.delta":
                    yield chunk({"content": event_body["delta"]})
                elif event_type == "response.output_item.added":
                    item = event_body["item"]
                    if item.get("type") == "function_call":
                        index = event_body["output_index"]
                        calls[index] = len(calls)
                        yield chunk({"tool_calls": [{
                            "index": calls[index], "id": item["call_id"], "type": "function",
                            "function": {"name": item["name"], "arguments": ""},
                        }]})
                elif event_type == "response.function_call_arguments.delta":
                    yield chunk({"tool_calls": [{
                        "index": calls[event_body["output_index"]],
                        "function": {"arguments": event_body["delta"]},
                    }]})
                elif event_type in {"response.completed", "response.incomplete"}:
                    terminal = event_body.get("response") or {}
                    if event_type == "response.incomplete":
                        terminal = {**terminal, "status": "incomplete"}
                    finished = True
                elif event_type in {"response.failed", "error", "media_bridge.error"}:
                    raise ValueError("Provider response failed.")
        if not finished or terminal is None or buffer.strip():
            raise ValueError("Response stream did not complete.")
        if not emitted_role:
            yield chunk({"role": "assistant", "content": ""})
        reason = "length" if terminal.get("status") == "incomplete" else (
            "tool_calls" if calls else "stop"
        )
        yield chunk({}, reason)
        usage = terminal.get("usage")
        if include_usage and isinstance(usage, dict):
            body = {
                "id": response_id, "object": "chat.completion.chunk", "created": int(time.time()),
                "model": request_model, "choices": [], "usage": chat_usage(usage),
            }
            yield f"data: {json.dumps(body, separators=(',', ':'))}\n\n".encode()
        yield b"data: [DONE]\n\n"
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Malformed response event.") from error
    finally:
        close = getattr(source, "aclose", None)
        if callable(close):
            await close()


__all__ = [
    "ChatNormalizationError",
    "chat_request_to_responses",
    "chat_response_from_responses",
    "chat_stream_from_responses",
]
