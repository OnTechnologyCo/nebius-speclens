"""Configuration for Nebius Token Factory (NVIDIA Nemotron 3.5 Super VL) and Tavily."""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_NEBIUS_BASE_URL = "https://api.tokenfactory.nebius.com/v1"
DEFAULT_NEBIUS_MODEL = "nvidia/Nemotron-3.5-Super-VL"
DEFAULT_TAVILY_BASE_URL = "https://api.tavily.com"


@dataclass(frozen=True)
class SpecLensConfig:
    nebius_api_key: str = ""
    nebius_base_url: str = DEFAULT_NEBIUS_BASE_URL
    nebius_model: str = DEFAULT_NEBIUS_MODEL
    tavily_api_key: str = ""
    tavily_base_url: str = DEFAULT_TAVILY_BASE_URL
    timeout_seconds: float = 60.0
    max_retries: int = 2
    max_queries: int = 4
    max_extract_urls: int = 3

    @classmethod
    def from_env(
        cls,
        *,
        nebius_api_key: str | None = None,
        tavily_api_key: str | None = None,
        nebius_model: str | None = None,
    ) -> "SpecLensConfig":
        return cls(
            nebius_api_key=(nebius_api_key if nebius_api_key is not None else os.getenv("NEBIUS_API_KEY", "")).strip(),
            nebius_base_url=os.getenv("NEBIUS_BASE_URL", DEFAULT_NEBIUS_BASE_URL).rstrip("/"),
            nebius_model=(nebius_model or os.getenv("NEBIUS_MODEL", DEFAULT_NEBIUS_MODEL)).strip(),
            tavily_api_key=(tavily_api_key if tavily_api_key is not None else os.getenv("TAVILY_API_KEY", "")).strip(),
            tavily_base_url=os.getenv("TAVILY_BASE_URL", DEFAULT_TAVILY_BASE_URL).rstrip("/"),
        )

    @property
    def has_live_credentials(self) -> bool:
        return bool(self.nebius_api_key and self.tavily_api_key)
