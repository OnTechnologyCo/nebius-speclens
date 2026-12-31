"""Core SpecLens multimodal verification agent powered by Nebius Token Factory + Tavily."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from .config import SpecLensConfig
from .models import (
    ExtractedClaim,
    PipelineTraceStep,
    RemediationStep,
    TavilyCitation,
    VerificationReport,
    VerifiedClaim,
)
from .nebius_client import NebiusTokenFactoryClient
from .samples import get_replay_fixture
from .tavily_client import TavilyClient
from .verifiers import (
    compute_artifact_digest,
    compute_overall_risk,
    validate_claim_citations,
    verify_remediation_steps,
)

STAGE1_SYSTEM_PROMPT = """You are SpecLens Vision Extractor running on NVIDIA Nemotron 3.5 Super VL via Nebius Token Factory.
Inspect the supplied visual engineering/compliance artifact carefully.
Extract concrete, verifiable claims (version numbers, security controls, compliance badges, error messages, API endpoints).
Return ONLY a JSON object with this exact schema:
{
  "artifact_type": "architecture_diagram | ui_error_screenshot | dependency_manifest | compliance_document | other",
  "claims": [
    {
      "claim_id": "CLM-01",
      "category": "short_snake_case",
      "statement": "exact verifiable claim",
      "visual_evidence": "what is visibly shown in the image",
      "search_query": "focused web search query to verify this claim",
      "severity": "low | medium | high | critical"
    }
  ]
}"""

STAGE3_SYSTEM_PROMPT = """You are SpecLens Multimodal Verifier running on NVIDIA Nemotron 3.5 Super VL via Nebius Token Factory.
You are given the original visual artifact AND live web evidence retrieved via Tavily Search & Extract.
Cross-check every claim strictly against the live Tavily evidence. Never invent URLs; cite ONLY URLs present in the Tavily evidence.
Propose safe, concrete, copy-pasteable remediation commands (never use curl|sh, chmod 777, rm -rf /, or hardcoded secrets).
Return ONLY a JSON object with this exact schema:
{
  "executive_summary": "concise 2-3 sentence summary",
  "claims": [
    {
      "claim_id": "CLM-01",
      "category": "short_snake_case",
      "statement": "claim text",
      "visual_evidence": "visual detail",
      "verdict": "VERIFIED | CONTRADICTED | OUTDATED | UNVERIFIED",
      "confidence": 0.95,
      "explanation": "evidence-backed rationale",
      "citation_urls": ["https://..."]
    }
  ],
  "remediations": [
    {
      "title": "action title",
      "command_or_action": "exact safe command or config snippet",
      "rationale": "why this fixes the issue"
    }
  ]
}"""


class SpecLensAgent:
    """Orchestrates Vision Extraction -> Tavily Live Grounding -> Cross-Exam -> Deterministic Safety Audit."""

    def __init__(
        self,
        config: SpecLensConfig,
        *,
        nebius_transport: httpx.BaseTransport | None = None,
        tavily_transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        self.nebius = NebiusTokenFactoryClient(config, transport=nebius_transport)
        self.tavily = TavilyClient(config, transport=tavily_transport)

    def analyze(
        self,
        *,
        image_bytes: bytes,
        artifact_name: str,
        mime_type: str = "image/png",
        context_hint: str = "",
        mode: str = "auto",
        sample_id: str | None = None,
    ) -> VerificationReport:
        resolved_mode = self._resolve_mode(mode)
        artifact_sha256 = compute_artifact_digest(image_bytes)
        report_id = f"sl-{uuid.uuid4().hex[:10]}"
        created_at = datetime.now(timezone.utc).isoformat()

        if resolved_mode == "replay":
            return self._run_replay(
                report_id=report_id,
                created_at=created_at,
                artifact_name=artifact_name,
                artifact_sha256=artifact_sha256,
                sample_id=sample_id or "cloud-arch-audit",
            )

        return self._run_live(
            report_id=report_id,
            created_at=created_at,
            image_bytes=image_bytes,
            artifact_name=artifact_name,
            artifact_sha256=artifact_sha256,
            mime_type=mime_type,
            context_hint=context_hint,
        )

    def _resolve_mode(self, mode: str) -> str:
        normalized = (mode or "auto").strip().lower()
        if normalized == "live":
            if not self.config.has_live_credentials:
                raise RuntimeError("Live mode requires both NEBIUS_API_KEY and TAVILY_API_KEY")
            return "live"
        if normalized == "replay":
            return "replay"
        return "live" if self.config.has_live_credentials else "replay"

    def _run_replay(
        self,
        *,
        report_id: str,
        created_at: str,
        artifact_name: str,
        artifact_sha256: str,
        sample_id: str,
    ) -> VerificationReport:
        fixture = get_replay_fixture(sample_id)
        claims: list[VerifiedClaim] = []
        for raw_c in fixture["claims"]:
            citations = [TavilyCitation(**src) for src in raw_c.get("citations", [])]
            claims.append(
                VerifiedClaim(
                    claim_id=raw_c["claim_id"],
                    category=raw_c["category"],
                    statement=raw_c["statement"],
                    visual_evidence=raw_c["visual_evidence"],
                    verdict=raw_c["verdict"],
                    confidence=float(raw_c["confidence"]),
                    explanation=raw_c["explanation"],
                    citations=citations,
                )
            )
        remediations = verify_remediation_steps(
            [
                RemediationStep(
                    title=r["title"],
                    command_or_action=r["command_or_action"],
                    rationale=r["rationale"],
                )
                for r in fixture["remediations"]
            ]
        )
        overall_risk = compute_overall_risk(claims, remediations)
        trace = [
            PipelineTraceStep(
                stage="1. Vision Decomposition",
                provider=f"Nebius Token Factory ({self.config.nebius_model}) [replay]",
                status="OK",
                latency_ms=42,
                detail=f"Extracted {len(claims)} verifiable visual claims from {artifact_name}",
            ),
            PipelineTraceStep(
                stage="2. Live Web Grounding",
                provider="Tavily Search + Extract [replay]",
                status="OK",
                latency_ms=35,
                detail=f"Matched {sum(len(c.citations) for c in claims)} authoritative reference URLs",
            ),
            PipelineTraceStep(
                stage="3. Multimodal Cross-Exam",
                provider=f"Nebius Token Factory ({self.config.nebius_model}) [replay]",
                status="OK",
                latency_ms=38,
                detail=f"Assigned verdicts across {len(claims)} claims",
            ),
            PipelineTraceStep(
                stage="4. Deterministic Safety Audit",
                provider="SpecLens Local Verifier",
                status="OK",
                latency_ms=2,
                detail=f"Audited {len(remediations)} remediation commands; SHA-256={artifact_sha256[:12]}",
            ),
        ]
        return VerificationReport(
            report_id=report_id,
            created_at=created_at,
            mode="replay",
            model=self.config.nebius_model,
            nebius_endpoint=self.config.nebius_base_url,
            artifact_name=artifact_name,
            artifact_sha256=artifact_sha256,
            artifact_type=fixture["artifact_type"],
            executive_summary=fixture["executive_summary"],
            overall_risk=overall_risk,
            claims=claims,
            remediations=remediations,
            trace=trace,
            token_usage={"prompt_tokens": 0, "completion_tokens": 0},
        )

    def _run_live(
        self,
        *,
        report_id: str,
        created_at: str,
        image_bytes: bytes,
        artifact_name: str,
        artifact_sha256: str,
        mime_type: str,
        context_hint: str,
    ) -> VerificationReport:
        trace: list[PipelineTraceStep] = []
        prompt_tokens = 0
        completion_tokens = 0

        # Stage 1: Vision Extraction via Nebius Token Factory (NVIDIA Nemotron 3.5 Super VL)
        stage1_prompt = (
            f"Artifact filename: {artifact_name}\n"
            f"User context hint: {context_hint or 'Inspect all technical, security, and compliance claims.'}\n"
            f"Extract up to {self.config.max_queries} high-impact verifiable claims."
        )
        s1_resp = self.nebius.chat_json(
            system_prompt=STAGE1_SYSTEM_PROMPT,
            user_text=stage1_prompt,
            image_bytes=image_bytes,
            mime_type=mime_type,
        )
        prompt_tokens += s1_resp.prompt_tokens
        completion_tokens += s1_resp.completion_tokens

        s1_data = s1_resp.parsed_json or {}
        artifact_type = str(s1_data.get("artifact_type") or "other")
        extracted_claims: list[ExtractedClaim] = []
        for idx, raw in enumerate((s1_data.get("claims") or [])[: self.config.max_queries], start=1):
            extracted_claims.append(
                ExtractedClaim(
                    claim_id=str(raw.get("claim_id") or f"CLM-{idx:02d}"),
                    category=str(raw.get("category") or "general"),
                    statement=str(raw.get("statement") or ""),
                    visual_evidence=str(raw.get("visual_evidence") or ""),
                    search_query=str(raw.get("search_query") or raw.get("statement") or ""),
                    severity=str(raw.get("severity") or "medium"),
                )
            )
        trace.append(
            PipelineTraceStep(
                stage="1. Vision Decomposition",
                provider=f"Nebius Token Factory ({s1_resp.model})",
                status="OK",
                latency_ms=s1_resp.latency_ms,
                detail=f"Extracted {len(extracted_claims)} claims in {s1_resp.attempts} attempt(s)",
            )
        )

        # Stage 2: Live Web Grounding via Tavily Search + Extract
        t_tavily = time.perf_counter()
        url_to_citation: dict[str, TavilyCitation] = {}
        evidence_bundle: list[dict[str, Any]] = []
        for claim in extracted_claims:
            sr = self.tavily.search(claim.search_query, max_results=3)
            for cit in sr.citations:
                url_to_citation[cit.url] = cit
            evidence_bundle.append(
                {
                    "claim_id": claim.claim_id,
                    "statement": claim.statement,
                    "tavily_answer": sr.answer,
                    "results": [
                        {"url": c.url, "title": c.title, "snippet": c.snippet, "score": c.score}
                        for c in sr.citations
                    ],
                }
            )

        top_urls = [c.url for c in sorted(url_to_citation.values(), key=lambda x: x.score, reverse=True)]
        extracted_pages = self.tavily.extract(top_urls[: self.config.max_extract_urls])
        for url, content in extracted_pages.items():
            if url in url_to_citation:
                url_to_citation[url].extracted_content = content

        tavily_ms = int((time.perf_counter() - t_tavily) * 1000)
        trace.append(
            PipelineTraceStep(
                stage="2. Live Web Grounding",
                provider="Tavily Search + Extract",
                status="OK",
                latency_ms=tavily_ms,
                detail=f"Searched {len(extracted_claims)} queries, found {len(url_to_citation)} URLs, extracted {len(extracted_pages)} pages",
            )
        )

        # Stage 3: Multimodal Cross-Examination via Nebius Token Factory
        s3_user_text = (
            "Cross-examine the image against this live Tavily evidence JSON and return the final verification JSON:\n"
            + json.dumps(
                {
                    "artifact_name": artifact_name,
                    "artifact_type": artifact_type,
                    "evidence_by_claim": evidence_bundle,
                    "extracted_passages": extracted_pages,
                },
                ensure_ascii=False,
            )
        )
        s3_resp = self.nebius.chat_json(
            system_prompt=STAGE3_SYSTEM_PROMPT,
            user_text=s3_user_text,
            image_bytes=image_bytes,
            mime_type=mime_type,
        )
        prompt_tokens += s3_resp.prompt_tokens
        completion_tokens += s3_resp.completion_tokens

        claims, remediations, summary = self._parse_stage3(s3_resp.parsed_json or {}, url_to_citation)
        trace.append(
            PipelineTraceStep(
                stage="3. Multimodal Cross-Exam",
                provider=f"Nebius Token Factory ({s3_resp.model})",
                status="OK",
                latency_ms=s3_resp.latency_ms,
                detail=f"Verified {len(claims)} claims and proposed {len(remediations)} remediation steps",
            )
        )

        # Stage 4: Deterministic Safety & Citation Verification + Automatic Self-Recovery
        t_audit = time.perf_counter()
        remediations = verify_remediation_steps(remediations)
        citation_issues = validate_claim_citations(claims)
        blocked_steps = [r for r in remediations if r.safety_status == "BLOCKED"]

        if blocked_steps or citation_issues:
            recovery_prompt = (
                "Deterministic local verification flagged issues in your previous output:\n"
                f"- Blocked unsafe remediation commands: {[r.safety_notes for r in blocked_steps]}\n"
                f"- Citation integrity issues: {citation_issues}\n"
                "Regenerate the JSON with strictly safe remediation commands and valid Tavily citation URLs only.\n"
                f"Available Tavily URLs: {list(url_to_citation.keys())}"
            )
            rec_resp = self.nebius.chat_json(
                system_prompt=STAGE3_SYSTEM_PROMPT,
                user_text=recovery_prompt,
                image_bytes=None,
            )
            prompt_tokens += rec_resp.prompt_tokens
            completion_tokens += rec_resp.completion_tokens
            claims, raw_remediations, summary = self._parse_stage3(rec_resp.parsed_json or {}, url_to_citation)
            remediations = verify_remediation_steps(raw_remediations)
            trace.append(
                PipelineTraceStep(
                    stage="4a. Self-Recovery Pass",
                    provider=f"Nebius Token Factory ({rec_resp.model})",
                    status="RECOVERED",
                    latency_ms=rec_resp.latency_ms,
                    detail="Regenerated safe remediations & verified citations after local guard trigger",
                )
            )

        audit_ms = int((time.perf_counter() - t_audit) * 1000)
        trace.append(
            PipelineTraceStep(
                stage="4. Deterministic Safety Audit",
                provider="SpecLens Local Verifier",
                status="OK",
                latency_ms=audit_ms,
                detail=f"Audited {len(remediations)} remediation steps; SHA-256={artifact_sha256[:12]}",
            )
        )

        overall_risk = compute_overall_risk(claims, remediations)
        return VerificationReport(
            report_id=report_id,
            created_at=created_at,
            mode="live",
            model=s3_resp.model,
            nebius_endpoint=self.config.nebius_base_url,
            artifact_name=artifact_name,
            artifact_sha256=artifact_sha256,
            artifact_type=artifact_type,
            executive_summary=summary,
            overall_risk=overall_risk,
            claims=claims,
            remediations=remediations,
            trace=trace,
            token_usage={
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
            },
        )

    @staticmethod
    def _parse_stage3(
        data: dict[str, Any],
        url_to_citation: dict[str, TavilyCitation],
    ) -> tuple[list[VerifiedClaim], list[RemediationStep], str]:
        claims: list[VerifiedClaim] = []
        for idx, raw in enumerate(data.get("claims") or [], start=1):
            urls = raw.get("citation_urls") or []
            citations = [url_to_citation[u] for u in urls if u in url_to_citation]
            claims.append(
                VerifiedClaim(
                    claim_id=str(raw.get("claim_id") or f"CLM-{idx:02d}"),
                    category=str(raw.get("category") or "general"),
                    statement=str(raw.get("statement") or ""),
                    visual_evidence=str(raw.get("visual_evidence") or ""),
                    verdict=str(raw.get("verdict") or "UNVERIFIED").upper(),
                    confidence=float(raw.get("confidence") or 0.5),
                    explanation=str(raw.get("explanation") or ""),
                    citations=citations,
                )
            )
        remediations = [
            RemediationStep(
                title=str(r.get("title") or "Remediation"),
                command_or_action=str(r.get("command_or_action") or ""),
                rationale=str(r.get("rationale") or ""),
            )
            for r in (data.get("remediations") or [])
        ]
        summary = str(data.get("executive_summary") or "Verification completed.")
        return claims, remediations, summary
