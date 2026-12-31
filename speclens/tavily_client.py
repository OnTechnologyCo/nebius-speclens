"""Direct Tavily API client (Search + Extract) for live web grounding."""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from .config import SpecLensConfig
from .models import TavilyCitation


@dataclass
class TavilySearchResult:
    query: str
    answer: str
    citations: list[TavilyCitation]
    latency_ms: int


class TavilyClient:
    """Calls Tavily /search and /extract endpoints directly."""

    def __init__(
        self,
        config: SpecLensConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        self._transport = transport

    def search(
        self,
        query: str,
        *,
        max_results: int = 3,
        search_depth: str = "advanced",
        include_answer: bool = True,
    ) -> TavilySearchResult:
        if not self.config.tavily_api_key:
            raise RuntimeError("TAVILY_API_KEY is required for live Tavily web verification")

        t0 = time.perf_counter()
        payload = {
            "api_key": self.config.tavily_api_key,
            "query": query,
            "search_depth": search_depth,
            "max_results": max_results,
            "include_answer": include_answer,
        }
        with httpx.Client(timeout=self.config.timeout_seconds, transport=self._transport) as client:
            resp = client.post(f"{self.config.tavily_base_url}/search", json=payload)
            resp.raise_for_status()
            body = resp.json()

        citations: list[TavilyCitation] = []
        seen_urls: set[str] = set()
        for item in body.get("results") or []:
            url = str(item.get("url") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            citations.append(
                TavilyCitation(
                    url=url,
                    title=str(item.get("title") or url),
                    snippet=str(item.get("content") or "")[:500],
                    score=float(item.get("score") or 0.0),
                )
            )

        latency_ms = int((time.perf_counter() - t0) * 1000)
        return TavilySearchResult(
            query=query,
            answer=str(body.get("answer") or ""),
            citations=citations,
            latency_ms=latency_ms,
        )

    def extract(self, urls: list[str]) -> dict[str, str]:
        """Extract clean full-page passages from authoritative URLs via Tavily /extract."""
        if not self.config.tavily_api_key or not urls:
            return {}

        deduped = list(dict.fromkeys(u.strip() for u in urls if u.strip()))[: self.config.max_extract_urls]
        if not deduped:
            return {}

        payload = {
            "api_key": self.config.tavily_api_key,
            "urls": deduped,
        }
        with httpx.Client(timeout=self.config.timeout_seconds, transport=self._transport) as client:
            resp = client.post(f"{self.config.tavily_base_url}/extract", json=payload)
            resp.raise_for_status()
            body = resp.json()

        extracted: dict[str, str] = {}
        for item in body.get("results") or []:
            url = str(item.get("url") or "").strip()
            raw_content = str(item.get("raw_content") or item.get("content") or "").strip()
            if url and raw_content:
                extracted[url] = raw_content[:2000]
        return extracted
