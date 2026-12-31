# SpecLens

**Multimodal Visual Engineering & Compliance Verifier powered by NVIDIA Nemotron 3.5 Super VL on Nebius Token Factory + Tavily Search & Extract**

SpecLens turns visual engineering artifacts—cloud architecture diagrams, CI/terminal error screenshots, dependency manifests, and vendor compliance cards—into **live-verified, cited, SARIF 2.1.0 & safety-audited remediation reports**.

## Why SpecLens?

Teams constantly review diagrams, screenshots, and spec cards that contain stale or false claims (e.g., *"PCI-DSS 4.0 Ready"* next to `TLS 1.0`, *"No EOL Runtimes"* next to `nodejs16.x`, or *"Zero High CVEs"* next to `urllib3==1.26.4`). Standard vision chat wrappers hallucinate fixes and cannot check current advisories.

```mermaid
flowchart LR
    A["Visual Artifact\n(PNG / JPG / WEBP)"] --> B["Stage 1: Vision Extraction\nNebius Token Factory\nnvidia/Nemotron-3.5-Super-VL"]
    B --> C["Stage 2: Live Web Grounding\nTavily Search + Extract"]
    C --> D["Stage 3: Multimodal Cross-Exam\nnvidia/Nemotron-3.5-Super-VL"]
    D --> E["Stage 4: Deterministic Safety Audit\nSHA-256 + Dangerous Cmd Guard\n+ Self-Recovery Turn"]
    E --> F["Outputs\nWeb UI / Markdown / JSON\nSARIF 2.1.0 / CI Gate (--fail-on)"]
```

SpecLens runs a **4-stage verifiable agent pipeline**:
1. **Vision Decomposition (`nvidia/Nemotron-3.5-Super-VL` via Nebius Token Factory):** Calls `https://api.tokenfactory.nebius.com/v1/chat/completions` directly (no third-party router) with multimodal image input to extract structured claims, visual evidence, and focused verification queries. Includes automatic JSON schema retry recovery.
2. **Live Web Grounding (`Tavily Search` + `Tavily Extract`):** Queries `https://api.tavily.com/search` and extracts full authoritative passages via `https://api.tavily.com/extract` so every verdict is backed by live, clickable URLs.
3. **Multimodal Cross-Examination (`nvidia/Nemotron-3.5-Super-VL`):** Re-examines the original image alongside Tavily's extracted passages to classify each claim (`VERIFIED`, `CONTRADICTED`, `OUTDATED`, `UNVERIFIED`) and draft remediation commands.
4. **Deterministic Local Safety Audit + Self-Recovery:** Hashes the input artifact (SHA-256), verifies citation URL integrity, and statically blocks dangerous commands (`curl | sh`, `chmod 777`, `rm -rf /`, hardcoded secrets). If a guard triggers, SpecLens automatically runs a Nemotron self-recovery turn.

## Nebius & Partner Technologies Used

| Component | Exact Model / Endpoint | Role in SpecLens |
|---|---|---|
| **Nebius Token Factory** | `https://api.tokenfactory.nebius.com/v1/chat/completions` | Direct OpenAI-compatible inference host (no third-party router) |
| **NVIDIA Nemotron 3.5 Super VL** | `nvidia/Nemotron-3.5-Super-VL` | Vision-language extraction, multimodal cross-examination, and self-recovery |
| **Tavily API** | `POST /search` & `POST /extract` | Real-time web verification and full-page authoritative citation extraction |

## Quickstart

```bash
pip install -r requirements.txt

# Configure live keys (Nebius Builder Program + Tavily)
export NEBIUS_API_KEY="your-nebius-token-factory-key"
export TAVILY_API_KEY="your-tavily-api-key"

# 1) Launch the interactive web app (Markdown + SARIF 2.1.0 + 1-click Copy)
python -m speclens serve --port 8765
# Open http://127.0.0.1:8765

# 2) Run from the CLI on any screenshot / diagram with CI risk gate
python -m speclens analyze path/to/architecture.png --format sarif --fail-on high --out report.sarif

# 3) Batch-audit an entire docs/ folder (or all built-in samples in replay mode)
python -m speclens batch --samples-all --mode replay --out-dir ./audit-out
```

## Running Tests

```bash
pytest -v
```

## License

MIT License — see [LICENSE](./LICENSE).
