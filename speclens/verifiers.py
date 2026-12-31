"""Deterministic local verification tools for SpecLens safety & audit guarantees."""

from __future__ import annotations

import hashlib
import re
from urllib.parse import urlparse

from .models import RemediationStep, VerifiedClaim

_BLOCKED_PATTERNS: list[tuple[str, str]] = [
    (r"\brm\s+-rf\s+/(?:\s|$)", "Destructive root filesystem deletion detected"),
    (r"curl\s+[^|\n]+\|\s*(?:ba)?sh\b", "Unverified remote pipe-to-shell execution detected"),
    (r"wget\s+[^|\n]+\|\s*(?:ba)?sh\b", "Unverified remote pipe-to-shell execution detected"),
    (r"\bchmod\s+777\b", "Overly permissive chmod 777 detected"),
    (r"(?:AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{36})", "Hardcoded credential/secret pattern detected"),
]

_WARNING_PATTERNS: list[tuple[str, str]] = [
    (r"--force\b", "Uses --force flag; review before executing in production"),
    (r":latest\b", "Unpinned ':latest' container tag; pin an immutable digest or semver"),
    (r"0\.0\.0\.0/0", "Wide-open 0.0.0.0/0 CIDR detected; restrict to trusted IP ranges"),
]


def compute_artifact_digest(image_bytes: bytes) -> str:
    return hashlib.sha256(image_bytes).hexdigest()


def verify_remediation_steps(steps: list[RemediationStep]) -> list[RemediationStep]:
    """Deterministically audit every LLM-generated remediation command before showing it to users."""
    audited: list[RemediationStep] = []
    for step in steps:
        cmd = step.command_or_action or ""
        notes: list[str] = []
        status = "PASS"

        for pattern, message in _BLOCKED_PATTERNS:
            if re.search(pattern, cmd, flags=re.IGNORECASE):
                status = "BLOCKED"
                notes.append(message)

        if status != "BLOCKED":
            for pattern, message in _WARNING_PATTERNS:
                if re.search(pattern, cmd, flags=re.IGNORECASE):
                    status = "WARNING"
                    notes.append(message)

        audited.append(
            RemediationStep(
                title=step.title,
                command_or_action=cmd,
                rationale=step.rationale,
                safety_status=status,
                safety_notes=notes,
            )
        )
    return audited


def validate_claim_citations(claims: list[VerifiedClaim]) -> list[str]:
    """Ensure VERIFIED/CONTRADICTED/OUTDATED claims actually have valid http(s) citation URLs."""
    issues: list[str] = []
    for c in claims:
        valid_urls = [
            src.url
            for src in c.citations
            if urlparse(src.url).scheme in ("http", "https") and bool(urlparse(src.url).netloc)
        ]
        if c.verdict in ("VERIFIED", "CONTRADICTED", "OUTDATED") and not valid_urls:
            issues.append(f"{c.claim_id} marked {c.verdict} without valid Tavily citation URLs")
    return issues


def compute_overall_risk(claims: list[VerifiedClaim], remediations: list[RemediationStep]) -> str:
    if any(r.safety_status == "BLOCKED" for r in remediations):
        return "CRITICAL"
    contradicted = sum(1 for c in claims if c.verdict == "CONTRADICTED")
    outdated = sum(1 for c in claims if c.verdict == "OUTDATED")
    if contradicted >= 2:
        return "CRITICAL"
    if contradicted == 1:
        return "HIGH"
    if outdated >= 1:
        return "MEDIUM"
    return "LOW"
