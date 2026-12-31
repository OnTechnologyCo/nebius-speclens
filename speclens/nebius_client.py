"""Direct Nebius Token Factory API client for NVIDIA Nemotron 3.5 Super VL."""

from __future__ import annotations

import base64
import json
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from .config import SpecLensConfig


@dataclass
class NebiusResponse:
    content: str
    parsed_json: dict[str, Any] | None
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    attempts: int


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract the first valid JSON object from raw model output (handles markdown fences)."""
    text = raw_text.strip()
    if text.startswith("```"):
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
        if fenced:
            return json.loads(fenced.group(1))
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("Model output did not contain a valid JSON object")


def image_bytes_to_data_uri(image_bytes: bytes, mime_type: str = "image/png") -> str:
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


class NebiusTokenFactoryClient:
    """Calls Nebius Token Factory directly (no third-party routers)."""

    def __init__(
        self,
        config: SpecLensConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        self._transport = transport

    @property
    def completions_url(self) -> str:
        return f"{self.config.nebius_base_url}/chat/completions"

    def chat_json(
        self,
        *,
        system_prompt: str,
        user_text: str,
        image_bytes: bytes | None = None,
        mime_type: str = "image/png",
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> NebiusResponse:
        if not self.config.nebius_api_key:
            raise RuntimeError("NEBIUS_API_KEY is required for live Nebius Token Factory inference")

        user_content: Any
        if image_bytes is not None:
            user_content = [
                {"type": "text", "text": user_text},
                {
                    "type": "image_url",
                    "image_url": {"url": image_bytes_to_data_uri(image_bytes, mime_type)},
                },
            ]
        else:
            user_content = user_text

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]

        headers = {
            "Authorization": f"Bearer {self.config.nebius_api_key}",
            "Content-Type": "application/json",
        }

        total_prompt_tokens = 0
        total_completion_tokens = 0
        t0 = time.perf_counter()
        last_error: Exception | None = None

        with httpx.Client(timeout=self.config.timeout_seconds, transport=self._transport) as client:
            for attempt in range(1, self.config.max_retries + 2):
                payload = {
                    "model": self.config.nebius_model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "response_format": {"type": "json_object"},
                }
                resp = client.post(self.completions_url, headers=headers, json=payload)
                resp.raise_for_status()
                body = resp.json()

                usage = body.get("usage") or {}
                total_prompt_tokens += int(usage.get("prompt_tokens") or 0)
                total_completion_tokens += int(usage.get("completion_tokens") or 0)

                choices = body.get("choices") or []
                content = (choices[0].get("message") or {}).get("content", "") if choices else ""
                try:
                    parsed = extract_json_object(content)
                    latency_ms = int((time.perf_counter() - t0) * 1000)
                    return NebiusResponse(
                        content=content,
                        parsed_json=parsed,
                        model=str(body.get("model") or self.config.nebius_model),
                        prompt_tokens=total_prompt_tokens,
                        completion_tokens=total_completion_tokens,
                        latency_ms=latency_ms,
                        attempts=attempt,
                    )
                except ValueError as exc:
                    last_error = exc
                    messages.append({"role": "assistant", "content": content})
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Your previous response was not valid JSON. "
                                "Return ONLY a single valid JSON object matching the requested schema."
                            ),
                        }
                    )

        raise RuntimeError(f"Nebius Token Factory failed to return valid JSON after retries: {last_error}")
