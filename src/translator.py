from __future__ import annotations

import json
import os
import re
from html.parser import HTMLParser
from typing import Any, Dict, List

from app_config import SetupError


def is_html(text: str) -> bool:
    stripped = text.strip()
    return bool(re.search(r"<(p|div|html|body|article|section|h[1-6]|ul|ol|li)\b", stripped, re.IGNORECASE))


def translate_article(text: str, model: str, language: str = "zh-TW") -> str:
    """Translate article text (plain or HTML) to Traditional Chinese.

    Returns the translated plain text, regardless of input format.
    """
    if is_html(text):
        plain = _extract_text_from_html(text)
    else:
        plain = text

    paragraphs = _split_paragraphs(plain)
    if not paragraphs:
        return ""

    client = _build_openai_client()
    translated = _translate_segments_batched(client, paragraphs, model=model, language=language)
    return "\n\n".join(t for t in translated if t.strip())


def _extract_text_from_html(source_html: str) -> str:
    class TextExtractor(HTMLParser):
        SKIP_TAGS = {"script", "style", "head"}

        def __init__(self) -> None:
            super().__init__()
            self.parts: List[str] = []
            self._skip_depth = 0
            self._block_tags = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "pre", "article", "section"}

        def handle_starttag(self, tag: str, attrs) -> None:
            if tag.lower() in self.SKIP_TAGS:
                self._skip_depth += 1

        def handle_endtag(self, tag: str) -> None:
            lowered = tag.lower()
            if lowered in self.SKIP_TAGS and self._skip_depth:
                self._skip_depth -= 1
            if lowered in self._block_tags:
                self.parts.append("\n\n")

        def handle_data(self, data: str) -> None:
            if self._skip_depth:
                return
            if data.strip():
                self.parts.append(data)

    parser = TextExtractor()
    parser.feed(source_html)
    parser.close()
    raw = "".join(parser.parts)
    raw = re.sub(r"\n{3,}", "\n\n", raw)
    return raw.strip()


def _split_paragraphs(text: str) -> List[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _build_openai_client() -> Any:
    if not os.environ.get("OPENAI_API_KEY"):
        raise SetupError("OPENAI_API_KEY is not set. Add it to .env.local or export it in your shell.")
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise SetupError("Missing OpenAI SDK. Run: pip install -r requirements.txt") from exc
    return OpenAI()


def _translate_segments_batched(client: Any, segments: List[str], model: str, language: str) -> List[str]:
    results: List[str] = []
    for batch in _chunk_segments(segments, max_chars=12000, max_items=80):
        results.extend(_translate_batch(client, batch, model=model, language=language))
    return _restore_order(segments, results)


def _translate_batch(client: Any, batch: List[str], model: str, language: str) -> List[str]:
    try:
        translated = _request_batch(client, batch, model=model, language=language)
        if len(translated) == len(batch):
            return translated
    except (SetupError, ValueError, json.JSONDecodeError, KeyError, TypeError):
        pass
    return [_translate_single(client, seg, model=model, language=language) for seg in batch]


def _request_batch(client: Any, batch: List[str], model: str, language: str) -> List[str]:
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": (
                    f"You translate articles into Traditional Chinese ({language}). "
                    "Output JSON only as {\"translations\":[...]}. "
                    "Return exactly one translation per input segment, preserving order. "
                    "Write natural, fluent Mandarin as used in Taiwan. "
                    "Preserve facts, names, numbers, and dates exactly. "
                    "Do not summarize or add commentary."
                ),
            },
            {"role": "user", "content": json.dumps({"segments": batch}, ensure_ascii=False)},
        ],
    )
    payload = _parse_json_object(response.output_text)
    translated = payload.get("translations", [])
    if not isinstance(translated, list):
        raise ValueError("Response did not contain a translations list.")
    return [str(item).strip() for item in translated]


def _translate_single(client: Any, segment: str, model: str, language: str) -> str:
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": (
                    f"You translate articles into Traditional Chinese ({language}). "
                    "Return only the translated text. "
                    "Write natural, fluent Mandarin as used in Taiwan. "
                    "Preserve facts, names, numbers, and dates exactly. "
                    "Do not summarize or add commentary."
                ),
            },
            {"role": "user", "content": segment},
        ],
    )
    text = (getattr(response, "output_text", "") or "").strip()
    if not text:
        raise SetupError("OpenAI returned empty translation for a segment.")
    return text


def _parse_json_object(text: str) -> Dict[str, Any]:
    stripped = text.strip()
    if not stripped:
        raise SetupError("OpenAI returned empty output.")
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        candidate = _extract_first_json_object(stripped)
        if candidate is None:
            raise
        payload = json.loads(candidate)
    if not isinstance(payload, dict):
        raise SetupError("OpenAI response was not a JSON object.")
    return payload


def _extract_first_json_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def _chunk_segments(segments: List[str], max_chars: int, max_items: int) -> List[List[str]]:
    batches: List[List[str]] = []
    current: List[str] = []
    current_chars = 0
    for segment in segments:
        size = len(segment)
        if current and (len(current) >= max_items or current_chars + size > max_chars):
            batches.append(current)
            current = []
            current_chars = 0
        current.append(segment)
        current_chars += size
    if current:
        batches.append(current)
    return batches


def _restore_order(original: List[str], cleaned_translations: List[str]) -> List[str]:
    result = []
    iterator = iter(cleaned_translations)
    for segment in original:
        if segment.strip():
            result.append(next(iterator, segment.strip()))
        else:
            result.append(segment)
    return result
