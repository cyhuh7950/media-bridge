"""DB-configured text-only LLM adapters used by the product Gateway."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from media_bridge.backends import (
    AnalysisBackend,
    AnalysisResult,
    BackendStatus,
    SecretConfigurationError,
    _chat_content,
    _failure_code,
    anthropic_text,
    post_model,
    read_credential,
)
from media_bridge.openai_chat import TextGenerationOptions, responses_input_to_chat
from media_bridge.reasoning import (
    ReasoningCapability,
    ReasoningEffort,
    reasoning_capability,
    reasoning_payload_fields,
)


class ProviderChatError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class _ProviderTextBackend:
    def __init__(
        self,
        *,
        endpoint: str,
        catalog_id: str,
        protocol: str,
        model: str,
        effort: ReasoningEffort,
        capability: ReasoningCapability | None,
        credential_loader: Callable[[], str],
        client: httpx.AsyncClient,
        read_timeout_seconds: int | None = None,
    ) -> None:
        self._endpoint = endpoint
        self._catalog_id = catalog_id
        self._protocol = protocol
        self._model = model
        self._effort = effort
        self._capability = capability
        self._credential_loader = credential_loader
        self._client = client
        self._read_timeout_seconds = read_timeout_seconds

    @property
    def supports_chat(self) -> bool:
        return self._protocol == "openai-chat-completions"

    @property
    def model_read_timeout(self) -> int | None:
        return self._read_timeout_seconds

    @property
    def supports_temperature(self) -> bool:
        # Only models whose Provider documents the 0 to 2 range are listed.
        return (
            self.supports_chat
            and self._catalog_id == "upstage-solar"
            and self._model in {"solar-pro4", "solar-pro-4"}
        )

    async def generate_chat(
        self, *, input_value: object, options: TextGenerationOptions, stream: bool,
    ) -> httpx.Response:
        if not self.supports_chat or (
            options.store is False and self._catalog_id != "openai"
            and (
                self._catalog_id != "upstage-solar"
                or self._endpoint != "https://api.upstage.ai/v1/chat/completions"
                or self._model not in {"solar-pro3", "solar-pro4", "solar-pro-4"}
            )
        ):
            raise ProviderChatError("unsupported_options")
        if options.temperature is not None and not self.supports_temperature:
            raise ProviderChatError("unsupported_options")
        messages = responses_input_to_chat(input_value)
        messages.insert(0, {"role": "system", "content": (
            options.instructions if options.instructions is not None
            else "Analyze only the supplied text context."
        )})
        payload: dict[str, Any] = {"model": self._model, "messages": messages}
        if options.max_output_tokens is not None:
            cap_field = "max_completion_tokens" if self._catalog_id == "openai" else "max_tokens"
            payload[cap_field] = options.max_output_tokens
        if options.output_format is not None:
            kind = options.output_format["type"]
            payload["response_format"] = (
                {
                    "type": "json_schema",
                    "json_schema": {
                        key: value for key, value in options.output_format.items() if key != "type"
                    },
                }
                if kind == "json_schema" else {"type": kind}
            )
        if options.store is False and self._catalog_id == "openai":
            payload["store"] = False
        for field in ("tools", "tool_choice", "parallel_tool_calls"):
            value = getattr(options, field)
            if value is not None:
                payload[field] = value
        if options.temperature is not None:
            payload["temperature"] = options.temperature
        if stream:
            payload["stream"] = True
            payload["stream_options"] = {"include_usage": True}
        try:
            payload.update(reasoning_payload_fields(self._capability, self._effort))
            secret = (await read_credential(self._credential_loader)).strip()
            if not secret:
                raise SecretConfigurationError("provider credential is empty")
        except (SecretConfigurationError, ValueError) as error:
            raise ProviderChatError("configuration") from error
        try:
            if not stream:
                response = await post_model(
                    self._client, self._endpoint, headers=self._headers(secret),
                    payload=payload, read_timeout_seconds=self._read_timeout_seconds,
                )
            else:
                deadline = (
                    time.monotonic() + self._read_timeout_seconds
                    if self._read_timeout_seconds is not None else None
                )
                timeout = self._client.timeout
                if self._read_timeout_seconds is not None:
                    timeout = httpx.Timeout(
                        connect=timeout.connect, read=self._read_timeout_seconds,
                        write=timeout.write, pool=timeout.pool,
                    )
                request = self._client.build_request(
                    "POST", self._endpoint, headers=self._headers(secret),
                    json=payload, timeout=timeout,
                )
                async with asyncio.timeout(self._read_timeout_seconds):
                    response = await self._client.send(request, stream=True)
                response.extensions["media_bridge_stream_deadline"] = deadline
        except (TimeoutError, httpx.TimeoutException) as error:
            raise ProviderChatError("timeout") from error
        except httpx.RequestError as error:
            raise ProviderChatError("transport") from error
        if response.status_code >= 300:
            code = _failure_code(response)
            await response.aclose()
            raise ProviderChatError(code)
        return response

    async def analyze(self, *, context: str, user_request: str) -> AnalysisResult:
        return await self._analyze(context=context, user_request=user_request, options=None)

    async def analyze_with_options(
        self,
        *,
        context: str,
        user_request: str,
        options: TextGenerationOptions,
    ) -> AnalysisResult:
        if self._protocol not in {"openai-chat-completions", "openai-responses"}:
            return AnalysisResult(BackendStatus.FAILURE, error_code="unsupported_options")
        # Solar's standard chat endpoint is stateless and has no store option.
        if (
            options.store is False
            and self._catalog_id != "openai"
            and (
                self._catalog_id != "upstage-solar"
                or self._endpoint != "https://api.upstage.ai/v1/chat/completions"
                or self._model not in {"solar-pro3", "solar-pro4"}
            )
        ):
            return AnalysisResult(BackendStatus.FAILURE, error_code="unsupported_options")
        if any(value is not None for value in (
            options.tools, options.tool_choice, options.parallel_tool_calls, options.include_usage,
            options.temperature,
        )):
            return AnalysisResult(BackendStatus.FAILURE, error_code="unsupported_options")
        return await self._analyze(context=context, user_request=user_request, options=options)

    async def _analyze(
        self,
        *,
        context: str,
        user_request: str,
        options: TextGenerationOptions | None,
    ) -> AnalysisResult:
        try:
            secret = (await read_credential(self._credential_loader)).strip()
            if not secret:
                raise SecretConfigurationError("provider credential is empty")
        except (SecretConfigurationError, ValueError):
            return AnalysisResult(BackendStatus.FAILURE, error_code="configuration")

        prompt = f"{user_request}\n\n{context}".strip()
        if self._protocol == "openai-chat-completions":
            payload: dict[str, Any] = {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": "Analyze only the supplied text context."},
                    {"role": "user", "content": prompt},
                ],
            }
        elif self._protocol == "openai-responses":
            payload = {"model": self._model, "input": prompt}
        elif self._protocol == "gemini-generate-content":
            payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
        else:
            payload = {
                "model": self._model,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
            }
        if options is not None:
            if options.store is False and self._catalog_id == "openai":
                payload["store"] = False
            if self._protocol == "openai-chat-completions":
                if options.instructions is not None:
                    payload["messages"][0]["content"] = options.instructions
                if options.max_output_tokens is not None:
                    cap_field = (
                        "max_completion_tokens" if self._catalog_id == "openai" else "max_tokens"
                    )
                    payload[cap_field] = options.max_output_tokens
                if options.output_format is not None:
                    kind = options.output_format["type"]
                    payload["response_format"] = (
                        {
                            "type": "json_schema",
                            "json_schema": {
                                key: value
                                for key, value in options.output_format.items()
                                if key != "type"
                            },
                        }
                        if kind == "json_schema"
                        else {"type": kind}
                    )
            else:
                if options.instructions is not None:
                    payload["instructions"] = options.instructions
                if options.max_output_tokens is not None:
                    payload["max_output_tokens"] = options.max_output_tokens
                if options.output_format is not None:
                    payload["text"] = {"format": options.output_format}
        try:
            payload.update(reasoning_payload_fields(self._capability, self._effort))
        except ValueError:
            return AnalysisResult(BackendStatus.FAILURE, error_code="configuration")

        try:
            response = await post_model(
                self._client,
                self._endpoint,
                headers=self._headers(secret),
                payload=payload,
                read_timeout_seconds=self._read_timeout_seconds,
            )
        except (TimeoutError, httpx.TimeoutException):
            return AnalysisResult(BackendStatus.FAILURE, error_code="timeout")
        except httpx.RequestError:
            return AnalysisResult(BackendStatus.FAILURE, error_code="transport")
        if response.status_code >= 400:
            return AnalysisResult(BackendStatus.FAILURE, error_code=_failure_code(response))
        try:
            body = response.json()
        except ValueError:
            body = None
        if self._protocol == "openai-chat-completions":
            text = _chat_content(body)
        elif self._protocol == "openai-responses":
            text = _responses_text(body)
        elif self._protocol == "gemini-generate-content":
            text = _gemini_text(body)
        else:
            text = anthropic_text(body)
        if text is None:
            return AnalysisResult(BackendStatus.FAILURE, error_code="invalid_response")
        return AnalysisResult(BackendStatus.SUCCESS, analysis=text)

    def _headers(self, secret: str) -> dict[str, str]:
        if self._protocol == "gemini-generate-content":
            return {"x-goog-api-key": secret}
        if self._protocol == "anthropic-messages":
            return {"x-api-key": secret, "anthropic-version": "2023-06-01"}
        return {"Authorization": f"Bearer {secret}"}


def _responses_text(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    direct = payload.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    output = payload.get("output")
    if not isinstance(output, list):
        return None
    texts: list[str] = []
    for item in output:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        content = item.get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if (
                isinstance(part, dict)
                and part.get("type") == "output_text"
                and isinstance(part.get("text"), str)
            ):
                texts.append(part["text"].strip())
    text = "\n".join(item for item in texts if item)
    return text or None


def _gemini_text(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        return None
    content = candidates[0].get("content")
    if not isinstance(content, dict) or not isinstance(content.get("parts"), list):
        return None
    texts = [
        part["text"].strip()
        for part in content["parts"]
        if isinstance(part, dict)
        and part.get("thought") is not True
        and isinstance(part.get("text"), str)
        and part["text"].strip()
    ]
    result = "\n".join(texts)
    return result or None


def _endpoint_for(protocol: str, endpoint: str, model: str) -> str:
    parsed = urlsplit(endpoint)
    if (
        parsed.scheme != "https"
        or parsed.hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("provider endpoint is invalid")
    path = parsed.path.rstrip("/")
    if protocol == "gemini-generate-content":
        if path.endswith("/v1beta/models"):
            final_path = f"{path}/{quote(model, safe='._-')}:generateContent"
        elif path.endswith(":generateContent"):
            final_path = path
        else:
            raise ValueError("provider endpoint path is invalid")
    else:
        suffix = {
            "openai-chat-completions": "/v1/chat/completions",
            "openai-responses": "/v1/responses",
            "anthropic-messages": "/v1/messages",
        }[protocol]
        if path.endswith(suffix):
            final_path = path
        elif path.endswith("/v1"):
            final_path = path + suffix.removeprefix("/v1")
        elif not path:
            final_path = suffix
        else:
            raise ValueError("provider endpoint path is invalid")
    return parsed._replace(path=final_path).geturl()


def build_llm_backend(
    provider: Mapping[str, object],
    *,
    credential_loader: Callable[[], str],
    client: httpx.AsyncClient,
    read_timeout_seconds: int | None = None,
) -> AnalysisBackend:
    """Build only an explicitly supported, text-only OpenAI protocol adapter."""

    catalog_id = provider.get("catalog_id")
    protocol = provider.get("protocol")
    model = provider.get("model_id")
    endpoint = provider.get("endpoint")
    effort_value = provider.get("reasoning_effort")
    required_values = (catalog_id, protocol, model, endpoint)
    if not all(isinstance(value, str) and value.strip() for value in required_values):
        raise ValueError("provider configuration is incomplete")
    catalog_id = str(catalog_id)
    protocol = str(protocol)
    model = str(model)
    endpoint = str(endpoint)
    allowed_pairs = {
        ("openai", "openai-chat-completions"),
        ("openai", "openai-responses"),
        ("upstage-solar", "openai-chat-completions"),
        ("gemini", "gemini-generate-content"),
        ("anthropic", "anthropic-messages"),
    }
    if (catalog_id, protocol) not in allowed_pairs:
        raise ValueError("provider protocol is unsupported")

    effort = str(effort_value or "provider_default")
    if effort not in {"provider_default", "none", "minimal", "low", "medium", "high", "xhigh"}:
        raise ValueError("provider reasoning effort is unsupported")
    capability = reasoning_capability(catalog_id, protocol, model)
    if effort != "provider_default" and (capability is None or effort not in capability.efforts):
        raise ValueError("provider reasoning effort is unsupported")
    return _ProviderTextBackend(
        endpoint=_endpoint_for(protocol, endpoint, model),
        catalog_id=catalog_id,
        protocol=protocol,
        model=model,
        effort=effort,  # type: ignore[arg-type]
        capability=capability,
        credential_loader=credential_loader,
        client=client,
        read_timeout_seconds=read_timeout_seconds,
    )
