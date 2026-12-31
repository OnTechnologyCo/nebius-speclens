"""FastAPI web server for SpecLens interactive visual verification."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response

from .agent import SpecLensAgent
from .config import SpecLensConfig
from .samples import SAMPLE_SCENARIOS, render_sample_png

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="SpecLens — Multimodal Visual Verifier",
    description="Powered by NVIDIA Nemotron 3.5 Super VL on Nebius Token Factory + Tavily Search & Extract",
    version="0.2.0",
)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    cfg = SpecLensConfig.from_env()
    return {
        "status": "ok",
        "model": cfg.nebius_model,
        "nebius_endpoint": cfg.nebius_base_url,
        "live_credentials_configured": cfg.has_live_credentials,
    }


@app.get("/api/samples")
def list_samples() -> dict[str, Any]:
    return {"samples": [asdict(s) for s in SAMPLE_SCENARIOS.values()]}


@app.get("/api/samples/{sample_id}/image")
def sample_image(sample_id: str) -> Response:
    if sample_id not in SAMPLE_SCENARIOS:
        raise HTTPException(status_code=404, detail="Unknown sample_id")
    png_bytes = render_sample_png(sample_id)
    return Response(content=png_bytes, media_type="image/png")


@app.post("/api/analyze")
async def analyze_artifact(
    file: UploadFile | None = File(default=None),
    sample_id: str | None = Form(default=None),
    context_hint: str = Form(default=""),
    mode: str = Form(default="auto"),
    x_nebius_api_key: str | None = Header(default=None),
    x_tavily_api_key: str | None = Header(default=None),
) -> JSONResponse:
    if file is not None:
        image_bytes = await file.read()
        if not image_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        artifact_name = file.filename or "uploaded-artifact.png"
        mime_type = file.content_type or "image/png"
    elif sample_id and sample_id in SAMPLE_SCENARIOS:
        scenario = SAMPLE_SCENARIOS[sample_id]
        image_bytes = render_sample_png(sample_id)
        artifact_name = scenario.artifact_name
        mime_type = "image/png"
        if not context_hint:
            context_hint = scenario.context_hint
    else:
        raise HTTPException(status_code=400, detail="Provide either an image file or a valid sample_id")

    cfg = SpecLensConfig.from_env(
        nebius_api_key=x_nebius_api_key if x_nebius_api_key else None,
        tavily_api_key=x_tavily_api_key if x_tavily_api_key else None,
    )
    agent = SpecLensAgent(cfg)
    try:
        report = agent.analyze(
            image_bytes=image_bytes,
            artifact_name=artifact_name,
            mime_type=mime_type,
            context_hint=context_hint,
            mode=mode,
            sample_id=sample_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    payload = report.to_dict()
    payload["markdown"] = report.to_markdown()
    payload["sarif"] = report.to_sarif()
    return JSONResponse(payload)
