"""Solar's real Chat protocol exercised through a synthetic transport."""

import json
from collections.abc import AsyncIterator

import httpx
import pytest

from media_bridge.llm_backends import build_llm_backend
from media_bridge.openai_chat import (
    chat_request_to_responses,
    chat_response_from_responses,
    chat_stream_from_responses,
)
from media_bridge.receipts import GateReceiptSigner
from media_bridge_gateway.contracts import DownstreamError, GatewayResponse
from media_bridge_gateway.downstream import ProviderResponsesDownstream
from tests.gateway.unit.test_provider_responses_downstream import _s18_sealed, _snapshot

TOOLS = [{"type": "function", "function": {"name": "lookup", "parameters": {
    "type": "object", "properties": {}, "additionalProperties": False,
}}}]
USAGE = {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}
CALL = {"id": "call_1", "type": "function", "function": {
    "name": "lookup", "arguments": "{}",
}}


async def invoke(client: httpx.AsyncClient, **payload: object) -> GatewayResponse:
    signer = GateReceiptSigner(secret=b"r" * 32)
    downstream = ProviderResponsesDownstream(
        snapshot=_snapshot(), receipt_signer=signer,
        backend_factory=lambda provider: build_llm_backend(
            provider, credential_loader=lambda: "fixture", client=client,
        ),
    )
    return await downstream.invoke(_s18_sealed(signer, chat_request_to_responses({
        "model": "solar-alias", **payload,
    })))


@pytest.mark.asyncio
@pytest.mark.parametrize("provider_finish_reason", ["tool_calls", "stop"])
async def test_tool_call_and_result_preserved(provider_finish_reason: str) -> None:
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        message = {"content": None, "tool_calls": [CALL]} if len(requests) == 1 else {
            "content": "done",
        }
        return httpx.Response(200, json={"choices": [{
            "message": message,
            "finish_reason": provider_finish_reason if len(requests) == 1 else "stop",
        }], "usage": USAGE})

    messages = [{"role": "user", "content": "Look up the value."}]
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await invoke(client, messages=messages, tools=TOOLS, tool_choice="required")
        result = json.loads(chat_response_from_responses(first.body, request_model="solar-alias"))
        assert result["choices"][0]["message"]["tool_calls"] == [CALL]
        assert result["choices"][0]["finish_reason"] == "tool_calls"
        assert result["usage"] == USAGE
        second = await invoke(client, messages=[
            *messages, {"role": "assistant", "content": None, "tool_calls": [CALL]},
            {"role": "tool", "tool_call_id": "call_1", "content": "value=42"},
        ], tools=TOOLS, tool_choice="auto")
    assert requests[0]["tools"] == TOOLS
    assert requests[0]["tool_choice"] == "required"
    assert requests[1]["messages"][-1] == {
        "role": "tool", "tool_call_id": "call_1", "content": "value=42",
    }
    assert requests[1]["messages"][-2]["tool_calls"] == [CALL]
    assert json.loads(second.body)["output"][0]["content"][0]["text"] == "done"


class NativeStream(httpx.AsyncByteStream):
    closed = False
    exhausted = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        frames = [
            {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "안녕"},
                          "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            {"choices": [], "usage": USAGE},
        ]
        for frame in frames:
            yield ("data: " + json.dumps(frame, ensure_ascii=False) + "\r\n\r\n").encode()
        self.exhausted = True
        yield b"data: [DONE]\r\n\r\n"

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_native_sse_usage_and_terminal_preserved() -> None:
    native = NativeStream()

    def respond(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is True
        assert body["stream_options"] == {"include_usage": True}
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=native)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await invoke(client, messages=[{"role": "user", "content": "Hi"}],
                              stream=True, stream_options={"include_usage": True})
        assert result.stream is not None
        assert not native.exhausted
        frames = [chunk async for chunk in chat_stream_from_responses(
            result.stream, response_id=result.response_id, request_model="solar-alias",
        )]
    assert native.closed
    assert frames[-1] == b"data: [DONE]\n\n"
    data = [json.loads(frame[6:]) for frame in frames[:-1]]
    assert any(x.get("usage") == USAGE for x in data)
    assert any(x["choices"] and x["choices"][0]["delta"].get("content") == "안녕" for x in data)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["truncated", "cancel", "tool", "tool_stop"])
async def test_stream_error_cancel_and_tool_deltas(mode: str) -> None:
    class Stream(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self) -> AsyncIterator[bytes]:
            if mode in {"tool", "tool_stop"}:
                deltas = [
                    {"tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                     "function": {"name": "lookup", "arguments": "{"}}]},
                    {"tool_calls": [{"index": 0, "function": {"arguments": "}"}}]},
                ]
            else:
                deltas = [{"content": "first"}]
            for delta in deltas:
                body = {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
                yield f"data: {json.dumps(body)}\n\n".encode()
            if mode in {"tool", "tool_stop"}:
                reason = "stop" if mode == "tool_stop" else "tool_calls"
                body = {"choices": [{"delta": {}, "finish_reason": reason}]}
                yield f"data: {json.dumps(body)}\n\n".encode()
                yield b"data: [DONE]\n\n"

        async def aclose(self) -> None:
            self.closed = True

    native = Stream()
    async with httpx.AsyncClient(transport=httpx.MockTransport(
        lambda _: httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=native)
    )) as client:
        result = await invoke(client, messages=[{"role": "user", "content": "Hi"}],
                              stream=True, tools=TOOLS, tool_choice="auto")
        assert result.stream is not None
        stream = chat_stream_from_responses(
            result.stream, response_id=result.response_id, request_model="solar-alias",
        )
        if mode == "cancel":
            await anext(stream)
            await stream.aclose()
        elif mode == "truncated":
            frames = []
            with pytest.raises(DownstreamError):
                async for chunk in stream:
                    frames.append(chunk)
            assert all(b"[DONE]" not in frame for frame in frames)
        else:
            frames = [chunk async for chunk in stream]
            assert frames[-1] == b"data: [DONE]\n\n"
            assert any(b'"finish_reason":"tool_calls"' in frame for frame in frames)
            assert any(b'"id":"call_1"' in frame for frame in frames)
            arguments = []
            for frame in frames[:-1]:
                choice = json.loads(frame[6:])["choices"][0]
                for call in choice["delta"].get("tool_calls", []):
                    arguments.append(call["function"].get("arguments", ""))
            assert "".join(arguments) == "{}"
    assert native.closed
