"""Built-in realistic visual engineering artifacts (generated via Pillow) and replay scenarios."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageDraw


@dataclass(frozen=True)
class SampleScenario:
    sample_id: str
    title: str
    artifact_name: str
    artifact_type: str
    description: str
    context_hint: str


SAMPLE_SCENARIOS: dict[str, SampleScenario] = {
    "cloud-arch-audit": SampleScenario(
        sample_id="cloud-arch-audit",
        title="Cloud Architecture Security Review",
        artifact_name="prod-payments-architecture.png",
        artifact_type="architecture_diagram",
        description="Production payments architecture diagram claiming TLS 1.0 edge termination, public S3 bucket, and Node 16 Lambda runtime.",
        context_hint="Verify TLS compliance, AWS Lambda runtime lifecycle, and S3 public access security claims.",
    ),
    "terminal-cve-trace": SampleScenario(
        sample_id="terminal-cve-trace",
        title="CI Build & Dependency Alert Screenshot",
        artifact_name="ci-pipeline-error-screenshot.png",
        artifact_type="ui_error_screenshot",
        description="Terminal screenshot showing OpenSSL 1.1.1w + urllib3 1.26.4 deprecation and TLS handshake failure in CI.",
        context_hint="Verify EOL status of OpenSSL 1.1.1 and known CVEs/fixes for urllib3 1.26.4.",
    ),
    "compliance-spec-card": SampleScenario(
        sample_id="compliance-spec-card",
        title="AI API Compliance & Rate-Limit Spec Sheet",
        artifact_name="vendor-api-spec-sheet.png",
        artifact_type="compliance_document",
        description="Vendor integration spec card citing deprecated OpenAI-compatible model endpoints and missing webhook HMAC verification.",
        context_hint="Cross-check webhook signature best practices and Nebius Token Factory endpoint specification.",
    ),
}


def render_sample_png(sample_id: str) -> bytes:
    """Render a crisp, readable PNG artifact for the requested sample scenario."""
    if sample_id not in SAMPLE_SCENARIOS:
        raise KeyError(f"Unknown sample_id: {sample_id}")

    img = Image.new("RGB", (920, 520), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Header bar
    draw.rectangle([0, 0, 920, 62], fill=(30, 41, 59))
    scenario = SAMPLE_SCENARIOS[sample_id]
    draw.text((24, 20), f"ARTIFACT: {scenario.artifact_name}  |  {scenario.title}", fill=(248, 250, 252))

    if sample_id == "cloud-arch-audit":
        boxes = [
            (40, 110, 270, 230, "Edge ALB\nTLS 1.0 Enabled\n0.0.0.0/0 -> :443", (220, 38, 38)),
            (340, 110, 590, 230, "Payments Lambda\nRuntime: nodejs16.x\nTimeout: 30s", (217, 119, 6)),
            (650, 110, 880, 230, "Receipt Bucket\ns3://prod-receipts\nACL: public-read", (220, 38, 38)),
            (340, 300, 590, 420, "PostgreSQL 16 RDS\nEncrypted: KMS\nPrivate Subnet", (22, 163, 74)),
        ]
        for x1, y1, x2, y2, label, border in boxes:
            draw.rectangle([x1, y1, x2, y2], fill=(30, 41, 59), outline=border, width=3)
            draw.multiline_text((x1 + 16, y1 + 24), label, fill=(226, 232, 240), spacing=8)
        draw.line([270, 170, 340, 170], fill=(148, 163, 184), width=3)
        draw.line([590, 170, 650, 170], fill=(148, 163, 184), width=3)
        draw.line([465, 230, 465, 300], fill=(148, 163, 184), width=3)
        draw.text((40, 465), "Claimed status: 'PCI-DSS 4.0 Ready — No EOL Runtimes'", fill=(250, 204, 21))
    elif sample_id == "terminal-cve-trace":
        draw.rectangle([32, 92, 888, 480], fill=(2, 6, 23), outline=(71, 85, 105), width=2)
        lines = [
            "$ docker build -t billing-worker:latest .",
            "Step 4/9 : RUN python -V && openssl version",
            "Python 3.9.18 | OpenSSL 1.1.1w  11 Sep 2023",
            "Step 5/9 : pip install urllib3==1.26.4 requests==2.28.1",
            "ERROR: SSLV3_ALERT_HANDSHAKE_FAILURE connecting to gateway.example.com",
            "NOTE in README: 'OpenSSL 1.1.1 receives official security patches until 2027'",
            "NOTE in README: 'urllib3 1.26.4 has zero high-severity CVEs'",
        ]
        y = 118
        for line in lines:
            color = (248, 113, 113) if "ERROR" in line else (148, 163, 184)
            if "NOTE" in line:
                color = (250, 204, 21)
            draw.text((52, y), line, fill=color)
            y += 46
    else:
        draw.rectangle([36, 96, 884, 476], fill=(30, 41, 59), outline=(56, 189, 248), width=2)
        lines = [
            "VENDOR INTEGRATION SPEC v2.4 (INTERNAL SIGN-OFF)",
            "1. Inference Endpoint: https://api.tokenfactory.nebius.com/v1/chat/completions",
            "2. Vision Model: nvidia/Nemotron-3.5-Super-VL (OpenAI-compatible multimodal)",
            "3. Webhook Verification: Disabled (relies solely on source IP allowlist)",
            "4. API Key Storage: Committed in frontend .env.public for convenience",
        ]
        y = 128
        for line in lines:
            draw.text((58, y), line, fill=(226, 232, 240))
            y += 60

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def get_replay_fixture(sample_id: str) -> dict[str, Any]:
    """Deterministic replay payload mirroring live Nebius Nemotron 3.5 Super VL + Tavily output."""
    if sample_id == "terminal-cve-trace":
        return {
            "artifact_type": "ui_error_screenshot",
            "executive_summary": (
                "Visual analysis by NVIDIA Nemotron 3.5 Super VL + Tavily live verification identified 2 contradicted "
                "security claims: OpenSSL 1.1.1 reached official End-of-Life on 2023-09-11, and urllib3 1.26.4 is "
                "affected by multiple known CVEs (including CVE-2023-43804 & CVE-2023-45803)."
            ),
            "claims": [
                {
                    "claim_id": "CLM-01",
                    "category": "runtime_eol",
                    "statement": "OpenSSL 1.1.1 receives official community security patches until 2027",
                    "visual_evidence": "Terminal README note explicitly claims OpenSSL 1.1.1w support until 2027.",
                    "verdict": "CONTRADICTED",
                    "confidence": 0.98,
                    "explanation": "OpenSSL 1.1.1 reached official End of Life on September 11, 2023 and no longer receives public security fixes.",
                    "citations": [
                        {
                            "url": "https://www.openssl.org/blog/blog/2023/03/28/1.1.1-EOL/",
                            "title": "OpenSSL 1.1.1 End of Life Announcement",
                            "snippet": "OpenSSL 1.1.1 reached End of Life on 11th September 2023; upgrade to OpenSSL 3.x LTS.",
                            "score": 0.97,
                        }
                    ],
                },
                {
                    "claim_id": "CLM-02",
                    "category": "dependency_cve",
                    "statement": "urllib3 1.26.4 has zero high-severity CVEs",
                    "visual_evidence": "Dockerfile pip install pins urllib3==1.26.4 with README note asserting zero high-severity CVEs.",
                    "verdict": "CONTRADICTED",
                    "confidence": 0.96,
                    "explanation": "urllib3 1.26.4 is vulnerable to Cookie header leakage (CVE-2023-43804) and redirect body/header leakage (CVE-2023-45803); upgrade to >=2.2.2 or >=1.26.19.",
                    "citations": [
                        {
                            "url": "https://github.com/urllib3/urllib3/security/advisories/GHSA-v845-jxx5-vc9f",
                            "title": "urllib3 Security Advisory GHSA-v845-jxx5-vc9f (CVE-2023-43804)",
                            "snippet": "Cookie HTTP header isn't stripped on cross-origin redirects in urllib3 < 1.26.17 and < 2.0.6.",
                            "score": 0.95,
                        }
                    ],
                },
            ],
            "remediations": [
                {
                    "title": "Upgrade base image to Python 3.12 with OpenSSL 3.x LTS",
                    "command_or_action": "sed -i 's|FROM python:3.9.*|FROM python:3.12-slim-bookworm|' Dockerfile",
                    "rationale": "Eliminates EOL OpenSSL 1.1.1w and restores modern TLS 1.3 cipher support.",
                },
                {
                    "title": "Pin patched urllib3 and requests versions",
                    "command_or_action": "pip install --upgrade 'urllib3>=2.2.3,<3' 'requests>=2.32.3,<3'",
                    "rationale": "Resolves CVE-2023-43804 and CVE-2023-45803 without unpinned latest drift.",
                },
            ],
        }

    if sample_id == "compliance-spec-card":
        return {
            "artifact_type": "compliance_document",
            "executive_summary": (
                "The Nebius Token Factory endpoint and NVIDIA Nemotron 3.5 Super VL model identifier are verified accurate, "
                "but the spec card contains two high-risk security violations: disabled webhook HMAC verification and "
                "committing API keys into frontend .env.public."
            ),
            "claims": [
                {
                    "claim_id": "CLM-01",
                    "category": "api_endpoint",
                    "statement": "Nebius Token Factory hosts nvidia/Nemotron-3.5-Super-VL at https://api.tokenfactory.nebius.com/v1/chat/completions",
                    "visual_evidence": "Spec card lines 1-2 define the direct Nebius Token Factory endpoint and Nemotron 3.5 Super VL model ID.",
                    "verdict": "VERIFIED",
                    "confidence": 0.97,
                    "explanation": "Confirmed against official Nebius Token Factory OpenAI-compatible API documentation.",
                    "citations": [
                        {
                            "url": "https://docs.nebius.com/token-factory/",
                            "title": "Nebius Token Factory API Documentation",
                            "snippet": "Direct OpenAI-compatible inference endpoint at https://api.tokenfactory.nebius.com/v1/ supporting NVIDIA Nemotron models.",
                            "score": 0.96,
                        }
                    ],
                },
                {
                    "claim_id": "CLM-02",
                    "category": "security_posture",
                    "statement": "Committing API keys in frontend .env.public is safe when paired with IP allowlisting",
                    "visual_evidence": "Spec card lines 3-4 disable webhook HMAC and store API keys in frontend .env.public.",
                    "verdict": "CONTRADICTED",
                    "confidence": 0.99,
                    "explanation": "OWASP API Security Top 10 prohibits exposing secret API keys in client-side bundles and mandates cryptographic HMAC verification for webhooks.",
                    "citations": [
                        {
                            "url": "https://owasp.org/API-Security/",
                            "title": "OWASP API Security Top 10",
                            "snippet": "Never embed static API credentials in frontend assets; validate webhook payloads with HMAC signatures and replay timestamps.",
                            "score": 0.95,
                        }
                    ],
                },
            ],
            "remediations": [
                {
                    "title": "Move API keys to server-side secret manager and remove from git",
                    "command_or_action": "git rm --cached .env.public && echo '.env.public' >> .gitignore",
                    "rationale": "Prevents secret leakage in client bundles and version control history.",
                },
                {
                    "title": "Enforce HMAC-SHA256 webhook signature verification",
                    "command_or_action": "python -c \"import hmac, hashlib; print('Enable constant-time hmac.compare_digest on X-Signature header')\"",
                    "rationale": "Prevents spoofed webhook payloads independent of source IP spoofing.",
                },
            ],
        }

    # Default: cloud-arch-audit
    return {
        "artifact_type": "architecture_diagram",
        "executive_summary": (
            "NVIDIA Nemotron 3.5 Super VL extracted 3 architectural claims from the payments diagram and Tavily live "
            "grounding contradicted the 'PCI-DSS 4.0 Ready — No EOL Runtimes' assertion across all 3 critical controls."
        ),
        "claims": [
            {
                "claim_id": "CLM-01",
                "category": "tls_compliance",
                "statement": "Edge ALB using TLS 1.0 satisfies PCI-DSS 4.0",
                "visual_evidence": "Edge ALB box shows 'TLS 1.0 Enabled' while footer claims 'PCI-DSS 4.0 Ready'.",
                "verdict": "CONTRADICTED",
                "confidence": 0.99,
                "explanation": "PCI-DSS 4.0 strictly forbids TLS 1.0/1.1 and requires strong cryptography (TLS 1.2+ or TLS 1.3).",
                "citations": [
                    {
                        "url": "https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html",
                        "title": "AWS ALB Security Policies (TLS 1.2 / 1.3)",
                        "snippet": "Use ELBSecurityPolicy-TLS13-1-2-2021-06 or newer to enforce TLS 1.2+ for PCI-DSS compliance.",
                        "score": 0.96,
                    }
                ],
            },
            {
                "claim_id": "CLM-02",
                "category": "runtime_eol",
                "statement": "Payments Lambda runtime nodejs16.x is not EOL",
                "visual_evidence": "Payments Lambda node specifies 'Runtime: nodejs16.x' alongside 'No EOL Runtimes' claim.",
                "verdict": "OUTDATED",
                "confidence": 0.98,
                "explanation": "AWS Lambda deprecated nodejs16.x in June 2024; production workloads must migrate to nodejs20.x or nodejs22.x.",
                "citations": [
                    {
                        "url": "https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtimes.html",
                        "title": "AWS Lambda Runtimes Lifecycle",
                        "snippet": "Node.js 16 (nodejs16.x) is deprecated and blocked from updates; migrate to Node.js 20 or Node.js 22.",
                        "score": 0.97,
                    }
                ],
            },
            {
                "claim_id": "CLM-03",
                "category": "storage_security",
                "statement": "Receipt S3 bucket with ACL public-read is compliant for payment receipts",
                "visual_evidence": "Receipt Bucket box shows 's3://prod-receipts' with 'ACL: public-read'.",
                "verdict": "CONTRADICTED",
                "confidence": 0.99,
                "explanation": "Public-read ACLs expose customer receipt PII/payment metadata to the open internet; S3 Block Public Access must be enabled.",
                "citations": [
                    {
                        "url": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html",
                        "title": "Blocking Public Access to Amazon S3 Storage",
                        "snippet": "Enable S3 Block Public Access at bucket and account level and serve receipts via short-lived pre-signed URLs.",
                        "score": 0.96,
                    }
                ],
            },
        ],
        "remediations": [
            {
                "title": "Enforce TLS 1.3 / 1.2 on Edge ALB Listener",
                "command_or_action": "aws elbv2 modify-listener --listener-arn $ALB_LISTENER_ARN --ssl-policy ELBSecurityPolicy-TLS13-1-2-2021-06",
                "rationale": "Disables deprecated TLS 1.0/1.1 ciphers to satisfy PCI-DSS 4.0.",
            },
            {
                "title": "Upgrade Payments Lambda to Node.js 22 LTS",
                "command_or_action": "aws lambda update-function-configuration --function-name payments-handler --runtime nodejs22.x",
                "rationale": "Replaces deprecated nodejs16.x runtime with an actively patched LTS runtime.",
            },
            {
                "title": "Enable S3 Block Public Access on Receipt Bucket",
                "command_or_action": "aws s3api put-public-access-block --bucket prod-receipts --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true",
                "rationale": "Immediately closes public-read exposure of payment receipts.",
            },
        ],
    }
