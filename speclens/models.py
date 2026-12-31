"""Typed data models for SpecLens verification pipelines and audit reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ExtractedClaim:
    claim_id: str
    category: str
    statement: str
    visual_evidence: str
    search_query: str
    severity: str = "medium"


@dataclass
class TavilyCitation:
    url: str
    title: str
    snippet: str
    score: float = 0.0
    extracted_content: str = ""


@dataclass
class VerifiedClaim:
    claim_id: str
    category: str
    statement: str
    visual_evidence: str
    verdict: str  # VERIFIED | CONTRADICTED | OUTDATED | UNVERIFIED
    confidence: float
    explanation: str
    citations: list[TavilyCitation] = field(default_factory=list)


@dataclass
class RemediationStep:
    title: str
    command_or_action: str
    rationale: str
    safety_status: str = "PASS"  # PASS | WARNING | BLOCKED
    safety_notes: list[str] = field(default_factory=list)


@dataclass
class PipelineTraceStep:
    stage: str
    provider: str
    status: str
    latency_ms: int
    detail: str


@dataclass
class VerificationReport:
    report_id: str
    created_at: str
    mode: str  # live | replay
    model: str
    nebius_endpoint: str
    artifact_name: str
    artifact_sha256: str
    artifact_type: str
    executive_summary: str
    overall_risk: str  # LOW | MEDIUM | HIGH | CRITICAL
    claims: list[VerifiedClaim]
    remediations: list[RemediationStep]
    trace: list[PipelineTraceStep]
    token_usage: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def meets_risk_threshold(self, threshold: str) -> bool:
        order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
        current = order.get((self.overall_risk or "LOW").upper(), 0)
        target = order.get((threshold or "CRITICAL").upper(), 3)
        return current >= target

    def to_sarif(self) -> dict[str, Any]:
        """Export findings in SARIF 2.1.0 format for GitHub Code Scanning & CI gates."""
        verdict_to_level = {
            "CONTRADICTED": "error",
            "OUTDATED": "warning",
            "UNVERIFIED": "note",
        }
        rules_map: dict[str, dict[str, Any]] = {}
        results: list[dict[str, Any]] = []

        for c in self.claims:
            level = verdict_to_level.get(c.verdict)
            if not level:
                continue
            rule_id = f"speclens/{c.category}"
            if rule_id not in rules_map:
                rules_map[rule_id] = {
                    "id": rule_id,
                    "name": c.category,
                    "shortDescription": {"text": f"SpecLens visual verification check ({c.category})"},
                    "helpUri": c.citations[0].url if c.citations else "https://nebiusaibuilderhackathon.devpost.com/",
                }
            citation_urls = [src.url for src in c.citations]
            msg = f"[{c.verdict}] {c.statement} — {c.explanation}"
            if citation_urls:
                msg += f" (Sources: {', '.join(citation_urls)})"
            results.append(
                {
                    "ruleId": rule_id,
                    "level": level,
                    "message": {"text": msg},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": self.artifact_name},
                            }
                        }
                    ],
                    "properties": {
                        "claim_id": c.claim_id,
                        "confidence": c.confidence,
                        "visual_evidence": c.visual_evidence,
                        "citations": citation_urls,
                    },
                }
            )

        for idx, rem in enumerate(self.remediations, start=1):
            if rem.safety_status not in ("BLOCKED", "WARNING"):
                continue
            rule_id = f"speclens/remediation-{rem.safety_status.lower()}"
            if rule_id not in rules_map:
                rules_map[rule_id] = {
                    "id": rule_id,
                    "name": f"RemediationSafety{rem.safety_status.title()}",
                    "shortDescription": {"text": f"Deterministic remediation safety guard ({rem.safety_status})"},
                }
            results.append(
                {
                    "ruleId": rule_id,
                    "level": "error" if rem.safety_status == "BLOCKED" else "warning",
                    "message": {
                        "text": f"Remediation #{idx} ({rem.title}) flagged {rem.safety_status}: {'; '.join(rem.safety_notes)}"
                    },
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": self.artifact_name},
                            }
                        }
                    ],
                }
            )

        return {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "SpecLens",
                            "version": "0.2.0",
                            "informationUri": "https://github.com/OnTechnologyCo/nebius-speclens",
                            "rules": list(rules_map.values()),
                        }
                    },
                    "invocations": [
                        {
                            "executionSuccessful": True,
                            "properties": {
                                "report_id": self.report_id,
                                "mode": self.mode,
                                "model": self.model,
                                "nebius_endpoint": self.nebius_endpoint,
                                "artifact_sha256": self.artifact_sha256,
                                "overall_risk": self.overall_risk,
                            },
                        }
                    ],
                    "results": results,
                }
            ],
        }

    def to_markdown(self) -> str:
        lines = [
            f"# SpecLens Verification Report — {self.artifact_name}",
            "",
            f"- **Report ID:** `{self.report_id}`",
            f"- **Timestamp:** `{self.created_at}`",
            f"- **Mode:** `{self.mode}`",
            f"- **Vision-Language Model:** `{self.model}` via `{self.nebius_endpoint}`",
            f"- **Artifact Type:** `{self.artifact_type}`",
            f"- **Artifact SHA-256:** `{self.artifact_sha256}`",
            f"- **Overall Risk:** **{self.overall_risk}**",
            "",
            "## Executive Summary",
            self.executive_summary,
            "",
            "## Claim-by-Claim Verification (Tavily Live Grounding)",
        ]
        for c in self.claims:
            lines.extend([
                f"### [{c.verdict}] {c.claim_id}: {c.statement}",
                f"- **Category:** `{c.category}` | **Confidence:** `{c.confidence:.0%}`",
                f"- **Visual Evidence:** {c.visual_evidence}",
                f"- **Verification Analysis:** {c.explanation}",
            ])
            if c.citations:
                lines.append("- **Sources:**")
                for src in c.citations:
                    lines.append(f"  - [{src.title}]({src.url}) (relevance: {src.score:.2f})")
            lines.append("")

        lines.append("## Safety-Checked Remediation Plan")
        for idx, rem in enumerate(self.remediations, start=1):
            lines.extend([
                f"### {idx}. {rem.title} (`{rem.safety_status}`)",
                f"- **Rationale:** {rem.rationale}",
                "```bash",
                rem.command_or_action,
                "```",
            ])
            if rem.safety_notes:
                lines.append(f"- **Safety Validator Notes:** {'; '.join(rem.safety_notes)}")
            lines.append("")

        lines.append("## Execution Trace")
        lines.append("| Stage | Provider | Status | Latency (ms) | Detail |")
        lines.append("|---|---|---|---:|---|")
        for step in self.trace:
            lines.append(
                f"| {step.stage} | {step.provider} | {step.status} | {step.latency_ms} | {step.detail} |"
            )
        lines.append("")
        return "\n".join(lines)
