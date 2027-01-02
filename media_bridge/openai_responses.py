"""Strict OpenAI Responses request normalization into Media Bridge contracts."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from typing import Any, Literal, NoReturn, cast
from urllib.parse import urlsplit

from pydantic import ValidationError

from media_bridge.audio_input import (
    AudioPart,
    InputPart,
    ModelInputRequest,
    audio_format,
    contains_audio_reference,
)
from media_bridge.contracts import (
    MAX_MEDIA_BYTES,
    AssetSource,
    Base64Source,
    MediaPart,
    PrepareForModelRequest,
    TargetModel,
    TextPart,
    UrlSource,
)
from media_bridge.responses_state import ResponsesStateRecord
from media_bridge.speech import AUDIO_EXTENSIONS

_IMAGE_MIMES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
_PDF_MIME = "application/pdf"
# Browsers call a recording without a picture a video.
_AUDIO_FORMATS = {**AUDIO_EXTENSIONS, "video/webm": "webm"}
_MAX_CONVERSATION_MEDIA = 32
ConversionProfile = Literal["generic", "error_screenshot", "document"]


class ResponsesNormalizationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message


@dataclass(frozen=True, slots=True)
class EarlierMediaMessage:
    """An earlier user message whose media must become text before it is sent."""

    index: int
    content: list[InputPart]
    conversion_profile: ConversionProfile


@dataclass(frozen=True, slots=True)
class NormalizedResponsesRequest:
    request: PrepareForModelRequest
    current_user_text: str
    input_had_media: bool
    previous_state: ResponsesStateRecord | None
    earlier_media: tuple[EarlierMediaMessage, ...] = ()


def _raise(code: str, message: str) -> NoReturn:
    raise ResponsesNormalizationError(code, message)


def _contains_media_reference(value: object) -> bool:
    return contains_audio_reference(value) or _contains_visual_reference(value)


def _contains_visual_reference(value: object) -> bool:
    if isinstance(value, str):
        lowered = value.lower()
        return lowered.startswith("data:image/") or lowered.startswith(
            "data:application/pdf"
        )
    if isinstance(value, list):
        return any(_contains_visual_reference(item) for item in value)
    if not isinstance(value, dict):
        return False
    item = cast(dict[object, object], value)
    item_type = item.get("type")
    if isinstance(item_type, str) and item_type in {"input_image", "input_file", "image_url"}:
        return True
    for key in ("image_url", "file_data", "file_id", "file_url", "asset_id"):
        locator = item.get(key)
        if isinstance(locator, str) and locator:
            return True
    return any(_contains_visual_reference(child) for child in item.values())


def _decode_data_uri(value: str, *, allowed_mimes: set[str]) -> tuple[str, str]:
    if not value.startswith("data:") or ";base64," not in value:
        _raise("unsupported_media_locator", "Media locator is not supported.")
    header, encoded = value.split(",", 1)
    mime_type = header.removeprefix("data:").removesuffix(";base64")
    if header != f"data:{mime_type};base64" or mime_type not in allowed_mimes or not encoded:
        _raise("unsupported_media_locator", "Media locator is not supported.")
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        _raise("invalid_request", "Media data is not valid base64.")
    if not decoded or len(decoded) > MAX_MEDIA_BYTES:
        _raise("invalid_request", "Media data is empty or oversized.")
    return mime_type, encoded


def _asset_source(value: str) -> AssetSource:
    try:
        return AssetSource(asset_id=value)
    except ValidationError:
        _raise("unsupported_media_locator", "Asset identifier is not supported.")


def _image_part(item: dict[str, Any]) -> MediaPart:
    if item.get("file_id") is not None or item.get("file_url") is not None:
        _raise("unsupported_media_locator", "Provider media identifiers are not supported.")
    if not set(item).issubset(
        {"type", "image_url", "asset_id", "detail", "file_id", "file_url"}
    ):
        _raise("invalid_request", "Image input contains unsupported fields.")
    detail = item.get("detail")
    if detail is not None and detail not in {"auto", "low", "high"}:
        _raise("invalid_request", "Image detail value is invalid.")
    asset_id = item.get("asset_id")
    locator = item.get("image_url")
    if asset_id is not None:
        if locator is not None or not isinstance(asset_id, str):
            _raise("unsupported_media_locator", "Image locator is not supported.")
        return MediaPart(media_type="image", source=_asset_source(asset_id))
    if not isinstance(locator, str):
        _raise("unsupported_media_locator", "Image locator is not supported.")
    if locator.startswith("data:"):
        mime_type, encoded = _decode_data_uri(locator, allowed_mimes=_IMAGE_MIMES)
        return MediaPart(
            media_type="image",
            source=Base64Source(data=encoded),
            declared_mime=mime_type,
        )
    parsed = urlsplit(locator)
    if (
        parsed.scheme != "https"
        or parsed.hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        _raise("unsupported_media_locator", "Image locator is not supported.")
    return MediaPart(media_type="image", source=UrlSource(url=locator))


def _pdf_part(item: dict[str, Any]) -> MediaPart:
    if item.get("file_id") is not None or item.get("file_url") is not None:
        _raise("unsupported_media_locator", "Provider file identifiers are not supported.")
    if not set(item).issubset(
        {"type", "file_data", "asset_id", "filename", "file_id", "file_url"}
    ):
        _raise("invalid_request", "File input contains unsupported fields.")
    asset_id = item.get("asset_id")
    locator = item.get("file_data")
    if asset_id is not None:
        if locator is not None or not isinstance(asset_id, str):
            _raise("unsupported_media_locator", "File locator is not supported.")
        filename = item.get("filename")
        if filename is not None and not isinstance(filename, str):
            _raise("invalid_request", "File name is invalid.")
        return MediaPart(
            media_type="pdf",
            source=_asset_source(asset_id),
            filename=filename,
            declared_mime=_PDF_MIME,
        )
    if not isinstance(locator, str):
        _raise("unsupported_media_locator", "File locator is not supported.")
    mime_type, encoded = _decode_data_uri(locator, allowed_mimes={_PDF_MIME})
    filename = item.get("filename")
    if filename is not None and not isinstance(filename, str):
        _raise("invalid_request", "File name is invalid.")
    return MediaPart(
        media_type="pdf",
        source=Base64Source(data=encoded),
        filename=filename,
        declared_mime=mime_type,
    )


def _audio_part(item: dict[str, Any]) -> AudioPart:
    locator = item.get("audio_url")
    if (
        item.get("file_id") is not None
        or item.get("input_audio") is not None
        or not isinstance(locator, str)
    ):
        _raise("unsupported_media_locator", "Send audio as a base64 data URL in audio_url.")
    if set(item) != {"type", "audio_url"}:
        _raise("invalid_request", "Audio input contains unsupported fields.")
    header, _, encoded = locator.partition(",")
    # A codec note such as "codecs=opus" may follow the type; the content decides anyway.
    mime_type = header.removeprefix("data:").partition(";")[0].strip().lower()
    if header.startswith("data:") and header.endswith(";base64"):
        locator = f"data:{mime_type};base64,{encoded}"
    _, encoded = _decode_data_uri(locator, allowed_mimes=set(_AUDIO_FORMATS))
    found = audio_format(base64.b64decode(encoded[:64]))
    if found is None or found != _AUDIO_FORMATS[mime_type]:
        _raise("unsupported_audio", "The audio does not match its declared format.")
    return AudioPart(format=found, source=Base64Source(data=encoded))


def _current_content(value: object) -> tuple[list[InputPart], str]:
    if isinstance(value, str):
        if not value:
            _raise("current_user_required", "Current user input is required.")
        return [TextPart(text=value)], value
    if not isinstance(value, list) or not value:
        _raise("current_user_required", "Current user input is required.")

    parts: list[InputPart] = []
    text_sections: list[str] = []
    for raw_part in value:
        if not isinstance(raw_part, dict) or not all(isinstance(key, str) for key in raw_part):
            _raise("invalid_request", "Current user content is malformed.")
        part = cast(dict[str, Any], raw_part)
        part_type = part.get("type")
        if part_type == "input_text":
            if set(part) != {"type", "text"} or not isinstance(part.get("text"), str):
                _raise("invalid_request", "Text input is malformed.")
            text = cast(str, part["text"])
            parts.append(TextPart(text=text))
            text_sections.append(text)
        elif part_type == "input_image":
            parts.append(_image_part(part))
        elif part_type == "input_file":
            parts.append(_pdf_part(part))
        elif part_type == "input_audio":
            parts.append(_audio_part(part))
        else:
            _raise("invalid_request", "Current user content type is not supported.")
    if not parts:
        _raise("current_user_required", "Current user input is required.")
    return parts, "\n".join(text_sections).strip()


def _user_message_content(message: dict[str, Any]) -> object:
    allowed = {"id", "type", "status", "role", "content"}
    if not set(message).issubset(allowed) or message.get("type") not in {None, "message"}:
        _raise("invalid_request", "User message is malformed.")
    if message.get("id") is not None and not isinstance(message.get("id"), str):
        _raise("invalid_request", "User message is malformed.")
    if message.get("status") not in {None, "in_progress", "completed"}:
        _raise("invalid_request", "User message is malformed.")
    if "content" not in message:
        _raise("current_user_required", "Current user input is required.")
    return message["content"]


def _profile(parts: list[InputPart]) -> ConversionProfile:
    has_pdf = any(isinstance(part, MediaPart) and part.media_type == "pdf" for part in parts)
    return "document" if has_pdf else "generic"


def _count_media(parts: list[InputPart]) -> int:
    return sum(isinstance(part, MediaPart | AudioPart) for part in parts)


def _earlier_media(value: object, current_index: int) -> tuple[EarlierMediaMessage, ...]:
    """Accept earlier media only as attachments that a user message carries."""

    earlier: list[EarlierMediaMessage] = []
    for index, item in enumerate(cast(list[object], value)):
        if index == current_index or not _contains_media_reference(item):
            continue
        parts: list[InputPart] = []
        if isinstance(item, dict) and item.get("role") == "user":
            parts, _ = _current_content(_user_message_content(cast(dict[str, Any], item)))
        if not _count_media(parts):
            _raise("unsafe_history_media", "Media in Responses history is not permitted.")
        earlier.append(EarlierMediaMessage(index, parts, _profile(parts)))
    return tuple(earlier)


def _select_current_input(
    value: object,
) -> tuple[object, list[object], tuple[EarlierMediaMessage, ...]]:
    if isinstance(value, str):
        return value, [], ()
    if not isinstance(value, list) or not value:
        _raise("current_user_required", "Current user input is required.")
    user_indices = [
        index
        for index, item in enumerate(value)
        if isinstance(item, dict) and item.get("role") == "user"
    ]
    if not user_indices:
        _raise("current_user_required", "Current user input is required.")
    current_index = user_indices[-1]
    history = [item for index, item in enumerate(value) if index != current_index]
    current = value[current_index]
    if not isinstance(current, dict):  # pragma: no cover - selected above
        _raise("invalid_request", "Current user input is malformed.")
    return _user_message_content(current), history, _earlier_media(value, current_index)


def normalize_responses_request(
    payload: object,
    state: ResponsesStateRecord | None,
) -> NormalizedResponsesRequest:
    if not isinstance(payload, dict) or not all(isinstance(key, str) for key in payload):
        _raise("invalid_request", "Responses request must be a JSON object.")
    request_payload = cast(dict[str, Any], payload)
    if request_payload.get("conversation") is not None:
        _raise("conversation_unsupported", "Server-side conversation state is not supported.")

    previous_id = request_payload.get("previous_response_id")
    if previous_id is not None and not isinstance(previous_id, str):
        _raise("invalid_request", "Previous response identifier is invalid.")
    if previous_id is None and state is not None:
        _raise("state_unavailable", "Responses state is unavailable.")
    if previous_id is not None and (state is None or state.response_id != previous_id):
        _raise("state_unavailable", "Responses state is unavailable.")

    for key, value in request_payload.items():
        if key != "input" and _contains_media_reference(value):
            _raise("unsafe_media_reference", "Media outside current input is not permitted.")

    if "input" not in request_payload:
        _raise("current_user_required", "Current user input is required.")
    try:
        selected_input, _history, earlier_media = _select_current_input(request_payload["input"])
        if state is not None and earlier_media:
            # The stored state replaces the earlier turns, so this media would be lost.
            _raise("unsafe_history_media", "Media in Responses history is not permitted.")
        current_parts, current_user_text = _current_content(selected_input)
        media_count = _count_media(current_parts) + sum(
            _count_media(message.content) for message in earlier_media
        )
        if media_count > _MAX_CONVERSATION_MEDIA:
            _raise("invalid_request", "The conversation contains too many media items.")
        # A tool round trip uses a full client-supplied, text-only conversation.
        # Its most recent output must also respect the text-part boundary.
        if state is None:
            for item in _history:
                if isinstance(item, dict) and item.get("type") == "function_call_output":
                    output = item.get("output")
                    if not isinstance(output, str):
                        _raise("invalid_request", "Function output must be text.")
                    TextPart(text=output)
        model_id = request_payload.get("model")
        if not isinstance(model_id, str):
            _raise("invalid_request", "Target model identifier is invalid.")
        target = TargetModel(registry_id=model_id)
        content: list[InputPart] = []
        if state is not None and state.sanitized_text:
            content.append(TextPart(text=state.sanitized_text))
        content.extend(current_parts)
        has_audio = any(isinstance(part, AudioPart) for part in content)
        request = (ModelInputRequest if has_audio else PrepareForModelRequest)(
            content=content,  # type: ignore[arg-type]
            target=target,
            conversion_profile=_profile(current_parts),
        )
    except ValidationError:
        _raise("invalid_request", "Responses request fields are invalid.")

    return NormalizedResponsesRequest(
        request=request,
        current_user_text=current_user_text,
        input_had_media=media_count > 0,
        previous_state=state,
        earlier_media=earlier_media,
    )
