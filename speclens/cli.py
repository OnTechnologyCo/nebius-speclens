"""CLI entrypoint for SpecLens (analyze local image/sample or start web server)."""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from pathlib import Path

from .agent import SpecLensAgent
from .config import SpecLensConfig
from .samples import SAMPLE_SCENARIOS, render_sample_png


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="speclens",
        description="SpecLens — Multimodal Visual Artifact Verifier (Nebius Token Factory + Tavily)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="Analyze an image file or built-in sample")
    analyze.add_argument("image", nargs="?", help="Path to PNG/JPG/WEBP artifact image")
    analyze.add_argument("--sample", choices=list(SAMPLE_SCENARIOS.keys()), help="Use a built-in sample scenario")
    analyze.add_argument("--hint", default="", help="Optional verification context hint")
    analyze.add_argument("--mode", choices=["auto", "live", "replay"], default="auto")
    analyze.add_argument("--format", choices=["markdown", "json", "sarif"], default="markdown")
    analyze.add_argument("--out", help="Write report output to this file path")
    analyze.add_argument(
        "--fail-on",
        choices=["low", "medium", "high", "critical"],
        default=None,
        help="CI gate: return exit code 1 if overall_risk >= threshold",
    )

    batch = sub.add_parser("batch", help="Batch-audit a directory of images or all built-in samples")
    batch.add_argument("directory", nargs="?", help="Directory containing PNG/JPG/WEBP artifacts")
    batch.add_argument("--samples-all", action="store_true", help="Audit all built-in sample scenarios")
    batch.add_argument("--hint", default="", help="Optional verification context hint")
    batch.add_argument("--mode", choices=["auto", "live", "replay"], default="auto")
    batch.add_argument("--out-dir", required=True, help="Output directory for summary.md, per-artifact .md and .sarif")
    batch.add_argument(
        "--fail-on",
        choices=["low", "medium", "high", "critical"],
        default=None,
        help="CI gate: return exit code 1 if any artifact reaches threshold",
    )

    serve = sub.add_parser("serve", help="Start the SpecLens FastAPI web app")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    return parser


def _run_batch(args: argparse.Namespace) -> int:
    cfg = SpecLensConfig.from_env()
    agent = SpecLensAgent(cfg)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    items: list[tuple[str, bytes, str, str | None, str]] = []
    if args.samples_all:
        for sid, scenario in SAMPLE_SCENARIOS.items():
            items.append(
                (
                    scenario.artifact_name,
                    render_sample_png(sid),
                    "image/png",
                    sid,
                    args.hint or scenario.context_hint,
                )
            )
    elif args.directory:
        src_dir = Path(args.directory)
        if not src_dir.is_dir():
            print(f"Error: directory not found: {src_dir}", file=sys.stderr)
            return 2
        for path in sorted(src_dir.iterdir()):
            if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                mime = mimetypes.guess_type(path.name)[0] or "image/png"
                items.append((path.name, path.read_bytes(), mime, None, args.hint))
    else:
        print("Error: specify a directory or --samples-all", file=sys.stderr)
        return 2

    if not items:
        print("Error: no supported image artifacts found", file=sys.stderr)
        return 2

    summary_lines = [
        "# SpecLens Batch Verification Summary",
        "",
        "| Artifact | Mode | Overall Risk | Claims | Contradicted | Outdated | Safety Blocked |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    gate_failed = False

    for artifact_name, image_bytes, mime_type, sample_id, hint in items:
        report = agent.analyze(
            image_bytes=image_bytes,
            artifact_name=artifact_name,
            mime_type=mime_type,
            context_hint=hint,
            mode=args.mode,
            sample_id=sample_id,
        )
        stem = Path(artifact_name).stem
        (out_dir / f"{stem}.md").write_text(report.to_markdown(), encoding="utf-8")
        (out_dir / f"{stem}.sarif").write_text(
            json.dumps(report.to_sarif(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        contradicted = sum(1 for c in report.claims if c.verdict == "CONTRADICTED")
        outdated = sum(1 for c in report.claims if c.verdict == "OUTDATED")
        blocked = sum(1 for r in report.remediations if r.safety_status == "BLOCKED")
        summary_lines.append(
            f"| `{artifact_name}` | `{report.mode}` | **{report.overall_risk}** | "
            f"{len(report.claims)} | {contradicted} | {outdated} | {blocked} |"
        )
        if args.fail_on and report.meets_risk_threshold(args.fail_on):
            gate_failed = True

    (out_dir / "summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    return 1 if gate_failed else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "serve":
        import uvicorn

        uvicorn.run("speclens.server:app", host=args.host, port=args.port, reload=False)
        return 0

    if args.command == "batch":
        return _run_batch(args)

    if args.image:
        path = Path(args.image)
        if not path.is_file():
            print(f"Error: file not found: {path}", file=sys.stderr)
            return 2
        image_bytes = path.read_bytes()
        artifact_name = path.name
        mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
        sample_id = None
    elif args.sample:
        scenario = SAMPLE_SCENARIOS[args.sample]
        image_bytes = render_sample_png(args.sample)
        artifact_name = scenario.artifact_name
        mime_type = "image/png"
        sample_id = args.sample
    else:
        print("Error: specify either an image path or --sample <id>", file=sys.stderr)
        return 2

    cfg = SpecLensConfig.from_env()
    agent = SpecLensAgent(cfg)
    report = agent.analyze(
        image_bytes=image_bytes,
        artifact_name=artifact_name,
        mime_type=mime_type,
        context_hint=args.hint,
        mode=args.mode,
        sample_id=sample_id,
    )

    if args.format == "json":
        rendered = json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
    elif args.format == "sarif":
        rendered = json.dumps(report.to_sarif(), ensure_ascii=False, indent=2)
    else:
        rendered = report.to_markdown()

    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    else:
        print(rendered)

    if args.fail_on and report.meets_risk_threshold(args.fail_on):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
