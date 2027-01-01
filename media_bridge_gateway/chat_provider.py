"""Bridge a gated Chat Completions provider to the Responses wire contract."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from media_bridge_gateway.contracts import DownstreamError

_MAX_BYTES = 8 * 1024 * 1024
OUTPUT_LIMIT_CODE = "downstream_output_limit"


def _invalid() -> DownstreamError:
    return DownstreamError("downstream_invalid_response", "Provider response is invalid.")


def _output_limit() -> DownstreamError:
    """The model stopped at its output limit, usually while reasoning, with no answer.

    An incomplete response would read as an empty answer, so callers get an error instead.
    """
    return DownstreamError(
        OUTPUT_LIMIT_CODE, "Model used its whole output limit before answering."
    )


def response_usage(value: object) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise _invalid()
    result = {}
    for source, target in (
        ("prompt_tokens", "input_tokens"),
        ("completion_tokens", "output_tokens"),
        ("total_tokens", "total_tokens"),
    ):
        count = value.get(source)
        if type(count) is not int or count < 0:
            raise _invalid()
        result[target] = count
    for source, target in (
        ("prompt_tokens_details", "input_tokens_details"),
        ("completion_tokens_details", "output_tokens_details"),
    ):
        if isinstance(value.get(source), dict):
            result[target] = value[source]
    return result


def response_body(
    response_id: str, model: str, output: list[dict[str, Any]],
    usage: dict[str, Any] | None, reason: str,
) -> dict[str, Any]:
    return {
        "id": response_id, "object": "response", "model": model,
        "status": "incomplete" if reason == "length" else "completed",
        "output": output, "usage": usage,
        "incomplete_details": {"reason": "max_output_tokens"} if reason == "length" else None,
    }


def finish_reason(value: object) -> str:
    if value not in ("stop", "length", "tool_calls", "content_filter"):
        raise _invalid()
    if value == "content_filter":
        raise DownstreamError("downstream_content_filter", "Provider filtered the response.")
    return str(value)


def _function_item(call: dict[str, Any]) -> dict[str, Any]:
    function = call.get("function")
    if (
        call.get("type") != "function"
        or not isinstance(call.get("id"), str) or not call["id"]
        or not isinstance(function, dict)
        or not isinstance(function.get("name"), str) or not function["name"]
        or not isinstance(function.get("arguments"), str)
    ):
        raise _invalid()
    return {
        "type": "function_call", "id": call["id"], "call_id": call["id"],
        "name": function["name"], "arguments": function["arguments"], "status": "completed",
    }


def translate_chat_response(
    response: httpx.Response, *, response_id: str, model: str,
) -> dict[str, Any]:
    try:
        if len(response.content) > _MAX_BYTES:
            raise _invalid()
        body = response.json()
        choices = body["choices"]
        if len(choices) != 1:
            raise _invalid()
        choice = choices[0]
        message = choice["message"]
        text = message.get("content")
        calls = message.get("tool_calls") or []
        reason = finish_reason(choice.get("finish_reason", "stop"))
        # Solar can report stop alongside valid function calls. The structured
        # calls determine the client action, while length remains incomplete.
        if not isinstance(calls, list):
            raise _invalid()
        if reason == "length" and not text and not calls:
            raise _output_limit()
        output = []
        if isinstance(text, str):
            output.append({"type": "message", "role": "assistant", "content": [
                {"type": "output_text", "text": text},
            ]})
        output.extend(_function_item(call) for call in calls)
        if not output or (reason == "tool_calls" and not calls):
            raise _invalid()
        return response_body(response_id, model, output, response_usage(body.get("usage")), reason)
    except (TypeError, KeyError, ValueError, AttributeError) as error:
        raise _invalid() from error


def _event(kind: str, **payload: Any) -> bytes:
    body = json.dumps({"type": kind, **payload}, ensure_ascii=False, separators=(",", ":"))
    return f"event: {kind}\ndata: {body}\n\n".encode()


async def chat_provider_stream(
    response: httpx.Response, *, response_id: str, model: str, timeout: float | None,
    require_usage: bool = False,
) -> AsyncIterator[bytes]:
    """Keep upstream chunks incremental; commit completion only after its terminal marker."""
    usage = None
    reason = None
    calls: dict[int, dict[str, Any]] = {}
    output_indices: dict[int, int] = {}
    output_order: list[int] = []
    text_parts: list[str] = []
    text_index: int | None = None
    text_id = f"{response_id}_message"
    sequence = 0
    total = 0
    deadline = response.extensions.get("media_bridge_stream_deadline")
    if deadline is None and timeout is not None:
        deadline = time.monotonic() + timeout
    # Bound raw bytes before buffering a line, including streams that never
    # provide an SSE newline.
    async def bounded_lines() -> AsyncIterator[str]:
        nonlocal total
        buffer = b""
        async for chunk in response.aiter_bytes():
            total += len(chunk)
            if total > _MAX_BYTES:
                raise _invalid()
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                yield line.rstrip(b"\r").decode("utf-8")
        if buffer:
            yield buffer.decode("utf-8")

    lines = bounded_lines()
    data: list[str] = []

    def event(kind: str, **payload: Any) -> bytes:
        nonlocal sequence
        result = _event(kind, sequence_number=sequence, **payload)
        sequence += 1
        return result

    try:
        yield event("response.created", response={
            "id": response_id, "object": "response", "model": model, "status": "in_progress",
            "output": [], "usage": None,
        })
        while True:
            try:
                remaining = max(0, deadline - time.monotonic()) if deadline is not None else None
                async with asyncio.timeout(remaining):
                    line = await anext(lines)
            except StopAsyncIteration:
                raise _invalid() from None
            if line.startswith("data:"):
                data.append(line[5:].lstrip())
                continue
            if line or not data:
                continue
            frame = "\n".join(data)
            data.clear()
            if frame == "[DONE]":
                if (
                    reason is None or (reason == "tool_calls" and not calls)
                    or (require_usage and usage is None)
                ):
                    raise _invalid()
                break
            try:
                body = json.loads(frame)
                if not isinstance(body, dict) or body.get("error") is not None:
                    raise _invalid()
                if body.get("usage") is not None:
                    usage = response_usage(body["usage"])
                choices = body.get("choices")
                if not isinstance(choices, list) or len(choices) > 1:
                    raise _invalid()
                if not choices:
                    continue
                choice = choices[0]
                if reason is not None or choice.get("index", 0) != 0:
                    raise _invalid()
                delta = choice.get("delta")
                if not isinstance(delta, dict):
                    raise _invalid()
                content = delta.get("content")
                if isinstance(content, str) and content:
                    if text_index is None:
                        text_index = len(output_order)
                        output_order.append(-1)
                        yield event("response.output_item.added", output_index=text_index, item={
                            "type": "message", "id": text_id, "role": "assistant",
                            "status": "in_progress", "content": [],
                        })
                        yield event("response.content_part.added", output_index=text_index,
                                    item_id=text_id, content_index=0,
                                    part={"type": "output_text", "text": "", "annotations": []})
                    text_parts.append(content)
                    yield event("response.output_text.delta", delta=content,
                                output_index=text_index, item_id=text_id, content_index=0)
                for tool in delta.get("tool_calls") or []:
                    index = tool.get("index")
                    if type(index) is not int or not 0 <= index < 128:
                        raise _invalid()
                    function = tool.get("function") or {}
                    if index not in calls:
                        if tool.get("id") in {call["id"] for call in calls.values()}:
                            raise _invalid()
                        calls[index] = {
                            "id": tool.get("id"), "type": tool.get("type", "function"),
                            "function": {"name": function.get("name"), "arguments": ""},
                        }
                        item = _function_item(calls[index])
                        output_indices[index] = len(output_order)
                        output_order.append(index)
                        yield event("response.output_item.added",
                                    output_index=output_indices[index], item={
                            **item, "status": "in_progress",
                        })
                    call = calls[index]
                    if (
                        ("id" in tool and tool["id"] != call["id"])
                        or ("name" in function and function["name"] != call["function"]["name"])
                    ):
                        raise _invalid()
                    arguments = function.get("arguments")
                    if isinstance(arguments, str) and arguments:
                        call["function"]["arguments"] += arguments
                        yield event(
                            "response.function_call_arguments.delta",
                            output_index=output_indices[index],
                            item_id=call["id"], delta=arguments,
                        )
                if choice.get("finish_reason") is not None:
                    reason = finish_reason(choice["finish_reason"])
            except (TypeError, AttributeError, KeyError, ValueError) as error:
                raise _invalid() from error
        output = []
        for output_index, index in enumerate(output_order):
            if index == -1:
                part = {"type": "output_text", "text": "".join(text_parts), "annotations": []}
                item = {"type": "message", "id": text_id, "role": "assistant",
                        "status": "completed", "content": [part]}
                yield event("response.output_text.done", output_index=output_index,
                            item_id=text_id, content_index=0, text=part["text"])
                yield event("response.content_part.done", output_index=output_index,
                            item_id=text_id, content_index=0, part=part)
            else:
                item = _function_item(calls[index])
                yield event("response.function_call_arguments.done", output_index=output_index,
                            item_id=item["id"], arguments=item["arguments"])
            output.append(item)
            yield event("response.output_item.done", output_index=output_index, item=item)
        assert reason is not None
        if not output:
            raise _output_limit() if reason == "length" else _invalid()
        yield event(
            "response.incomplete" if reason == "length" else "response.completed",
            response=response_body(response_id, model, output, usage, reason),
        )
    except UnicodeDecodeError as error:
        raise _invalid() from error
    except (TimeoutError, httpx.TimeoutException) as error:
        raise DownstreamError("downstream_timeout", "Model response timed out.") from error
    except httpx.RequestError as error:
        raise DownstreamError("downstream_transport", "Model stream failed.") from error
    finally:
        await response.aclose()
