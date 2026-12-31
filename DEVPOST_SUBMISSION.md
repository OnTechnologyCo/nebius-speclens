# SpecLens — Nebius AI Builder Hackathon Submission Draft

- **Hackathon:** Nebius AI Builder Hackathon ($50,000 USD Cash + $5,000 Best Use of NVIDIA + $5,000 Tavily Credits)
- **Deadline:** 2027-03-12 05:00 KST
- **Manage URL:** https://devpost.com/submit-to/32197-nebius-ai-builder-hackathon/manage/submissions
- **Partner Tracks Targeted:** Grand Prize ($20K), Best Use of NVIDIA ($5K Cash), Best Use of Tavily ($5K Credits)

## 1. Elevator Pitch (<= 200 chars)
SpecLens turns architecture diagrams, CI screenshots, and compliance cards into live-verified, cited, SARIF 2.1.0 & safety-audited remediation reports via Nebius Nemotron 3.5 Super VL + Tavily.

## 2. Built With (Devpost Tags)
`nebius-token-factory`, `nvidia-nemotron`, `tavily`, `python`, `fastapi`, `sarif`, `devsecops`, `multimodal-ai`

## 3. Project Story

### Inspiration
Engineering and security reviews still rely on static visual artifacts—cloud architecture diagrams in RFCs, terminal CVE screenshots in PRs, and vendor compliance slides. Those visuals routinely hide stale or contradictory claims (*"PCI-DSS 4.0 Ready"* next to `TLS 1.0`, *"Zero High CVEs"* next to `urllib3==1.26.4`, or EOL `nodejs16.x` lambdas). Plain vision-chat wrappers cannot verify live advisories and sometimes suggest unsafe remediation commands (`curl | sh`, `chmod 777`).

### What it does
SpecLens is a 4-stage verifiable multimodal agent available as a dark-mode FastAPI Web UI, CLI, and CI/CD SARIF 2.1.0 gate:
1. **Vision Decomposition (`nvidia/Nemotron-3.5-Super-VL` on Nebius Token Factory):** Direct call to `https://api.tokenfactory.nebius.com/v1/chat/completions` (zero third-party routers) to extract structured visual claims and focused verification queries, with automatic JSON schema retry recovery.
2. **Live Web Grounding (`Tavily Search` + `Tavily Extract`):** Runs targeted `POST /search` queries and pulls authoritative full-page passages via `POST /extract` so every verdict is backed by real, clickable URLs.
3. **Multimodal Cross-Examination (`nvidia/Nemotron-3.5-Super-VL`):** Re-examines the original image alongside Tavily's extracted text to assign calibrated verdicts (`VERIFIED`, `CONTRADICTED`, `OUTDATED`, `UNVERIFIED`) and generate copy-pasteable remediation commands.
4. **Deterministic Safety Audit + Self-Recovery:** Computes SHA-256 artifact digests, validates citation URL integrity, statically blocks dangerous shell/secret patterns, and automatically triggers a Nemotron self-recovery turn if any remediation command is blocked. Outputs Markdown, JSON, and **SARIF 2.1.0** for GitHub Code Scanning plus `--fail-on` CI exit gates and `speclens batch` directory audits.

### How we built it
- **Inference:** Direct OpenAI-compatible client (`speclens/nebius_client.py`) targeting `https://api.tokenfactory.nebius.com/v1/chat/completions` with `nvidia/Nemotron-3.5-Super-VL`.
- **Web Grounding:** Dedicated `speclens/tavily_client.py` combining Tavily `/search` and `/extract`.
- **Verification & Safety:** Pure-Python deterministic guardrails (`speclens/verifiers.py`) + SARIF 2.1.0 exporter (`speclens/models.py`).
- **Interface & Automation:** FastAPI server + single-file dark-mode UI (`speclens/static/index.html`) + CLI (`analyze`, `batch`, `serve`) + full `pytest` suite with mocked Nebius/Tavily transports and deterministic replay fixtures.

## 4. 2m 45s YouTube Demo Script (Checklist)
- **0:00–0:25 — Problem:** Show an architecture diagram claiming "PCI-DSS 4.0 Ready" while running `TLS 1.0` & `nodejs16.x`. Explain why ungrounded VLM chat fails.
- **0:25–1:15 — Live Web UI Demo:** Run SpecLens on `cloud-arch-audit` and `terminal-cve-trace`. Point out the direct `https://api.tokenfactory.nebius.com/v1/chat/completions` (`nvidia/Nemotron-3.5-Super-VL`) trace, Tavily Search+Extract clickable citations, and SHA-256 audit hash.
- **1:15–1:55 — Deterministic Safety Audit & Self-Recovery:** Show how a dangerous command (`curl | sh`) is caught deterministically and automatically rewritten via a Nemotron self-recovery turn.
- **1:55–2:30 — Real DevSecOps Impact (CI Gate & SARIF 2.1.0):** Run `python -m speclens batch --samples-all --out-dir ./audit-out --fail-on high` and download SARIF 2.1.0 from the UI for GitHub Code Scanning.
- **2:30–2:45 — Wrap-up:** Open-source MIT repo, `pytest -v` green, ready for engineering teams today.

## 5. Remaining Pre-Submission Steps (Before 2027-03-12)
1. Claim free **$25 Nebius Token Factory + $25 AI Cloud + $25 Tavily** credits via Nebius Builder Program (takes up to 2 business days; requires user account signup).
2. Run 1 live end-to-end verification with real `NEBIUS_API_KEY` + `TAVILY_API_KEY` and capture live trace screenshots.
3. Push public MIT GitHub repository `OnTechnologyCo/nebius-speclens` and verify green GitHub Actions CI.
4. Record & upload <=3 min YouTube demo video, then submit on Devpost (`manage/submissions`).
