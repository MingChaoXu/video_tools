from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import markdown
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from video_study_assistant.config import AppConfig
from video_study_assistant.pipeline import VideoStudyPipeline
from video_study_assistant.utils import format_seconds


BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
config = AppConfig()
config.ensure_output_root()

app = FastAPI(title="视频学习整理助手")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/outputs", StaticFiles(directory=str(config.output_root)), name="outputs")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
VIDEO_EXTENSIONS = (".mp4", ".mkv", ".webm", ".mov", ".flv")
SUBTITLE_EXTENSIONS = (".vtt", ".srt", ".ass", ".json3")


def _output_url(path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        relative_path = path.resolve().relative_to(config.output_root)
    except ValueError:
        return None
    return f"/outputs/{relative_path.as_posix()}"


def _markdown_to_html(markdown_text: str) -> str:
    return markdown.markdown(
        markdown_text,
        extensions=["fenced_code", "tables", "sane_lists", "nl2br"],
    )


def _default_form_data() -> dict[str, Any]:
    return {
        "video_url": "",
        "cookies_file": str(config.cookies_file) if config.cookies_file else "",
        "max_keyframes": config.max_keyframes,
        "sample_seconds": int(config.frame_sample_seconds),
        "extra_instruction": "请尽量整理成适合做知识卡片和复习的风格。",
    }


def _recent_sessions(limit: int = 4) -> list[dict[str, Any]]:
    sessions: list[dict[str, Any]] = []
    for run_dir in sorted(config.output_root.glob("*"), key=lambda item: item.stat().st_mtime, reverse=True):
        if not run_dir.is_dir():
            continue
        metadata_path = run_dir / "metadata.json"
        summary_path = run_dir / "study_notes.md"
        if not metadata_path.exists() or not summary_path.exists():
            continue

        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue

        preview_image = next(iter(sorted((run_dir / "keyframes").glob("*.jpg"))), None)
        sessions.append(
            {
                "name": run_dir.name,
                "title": metadata.get("title") or run_dir.name,
                "uploader": metadata.get("uploader") or "未知作者",
                "duration": format_seconds(float(metadata.get("duration_seconds") or 0)),
                "session_url": f"/sessions/{run_dir.name}",
                "preview_image_url": _output_url(preview_image),
            }
        )
        if len(sessions) >= limit:
            break
    return sessions


def _resolve_asset(run_dir: Path, stored_path: str | None, extensions: tuple[str, ...]) -> Path | None:
    candidates: list[Path] = []
    if stored_path:
        raw_path = Path(stored_path)
        if raw_path.exists():
            candidates.append(raw_path)
        candidates.append(run_dir / raw_path.name)

    for extension in extensions:
        candidates.extend(sorted(run_dir.glob(f"*{extension}")))

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _build_result_view(run_dir: Path) -> dict[str, Any]:
    metadata_path = run_dir / "metadata.json"
    summary_path = run_dir / "study_notes.md"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    summary_markdown = summary_path.read_text(encoding="utf-8")
    keyframes = []
    for image_path in sorted((run_dir / "keyframes").glob("*")):
        if image_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        raw_name = image_path.stem
        timestamp_hint = raw_name.split("_")[-1].replace("s", "")
        timestamp_text = format_seconds(float(timestamp_hint)) if timestamp_hint.isdigit() else raw_name
        keyframes.append(
            {
                "name": image_path.name,
                "url": _output_url(image_path),
                "timestamp": timestamp_text,
            }
        )

    tags = [tag for tag in metadata.get("tags", []) if isinstance(tag, str)]
    video_path = _resolve_asset(run_dir, metadata.get("video_path"), VIDEO_EXTENSIONS)
    transcript_path = _resolve_asset(run_dir, metadata.get("transcript_path"), SUBTITLE_EXTENSIONS)
    return {
        "run_name": run_dir.name,
        "title": metadata.get("title") or run_dir.name,
        "uploader": metadata.get("uploader") or "未知作者",
        "duration": format_seconds(float(metadata.get("duration_seconds") or 0)),
        "description": metadata.get("description") or "",
        "video_url": metadata.get("webpage_url") or "",
        "tags": tags,
        "video_path_url": _output_url(video_path),
        "transcript_available": transcript_path is not None,
        "transcript_url": _output_url(transcript_path),
        "summary_url": _output_url(summary_path),
        "summary_html": _markdown_to_html(summary_markdown),
        "output_dir": str(run_dir),
        "keyframes": keyframes,
    }


def _render_page(
    request: Request,
    *,
    form_data: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "form_data": form_data or _default_form_data(),
            "result": result,
            "error_message": error_message,
            "recent_sessions": _recent_sessions(),
        },
    )


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    return _render_page(request)


@app.get("/sessions/{run_name}", response_class=HTMLResponse)
def show_session(request: Request, run_name: str) -> HTMLResponse:
    run_dir = config.output_root / run_name
    if not run_dir.exists():
        return _render_page(request, error_message="没有找到这个分析记录。")
    try:
        return _render_page(request, result=_build_result_view(run_dir))
    except Exception as exc:
        return _render_page(request, error_message=f"读取分析记录失败：{exc}")


@app.post("/analyze", response_class=HTMLResponse)
def analyze(
    request: Request,
    video_url: str = Form(...),
    cookies_file: str = Form(""),
    max_keyframes: int = Form(...),
    sample_seconds: float = Form(...),
    extra_instruction: str = Form(""),
) -> HTMLResponse:
    form_data = {
        "video_url": video_url,
        "cookies_file": cookies_file,
        "max_keyframes": max_keyframes,
        "sample_seconds": int(sample_seconds),
        "extra_instruction": extra_instruction,
    }
    if not video_url.strip():
        return _render_page(request, form_data=form_data, error_message="请先输入一个有效的视频链接。")

    try:
        pipeline = VideoStudyPipeline(config)
        result = pipeline.run(
            video_url.strip(),
            cookies_file=Path(cookies_file).expanduser() if cookies_file.strip() else None,
            extra_instruction=extra_instruction.strip(),
            max_keyframes=max_keyframes,
            sample_seconds=sample_seconds,
        )
    except Exception as exc:
        return _render_page(request, form_data=form_data, error_message=str(exc))

    return _render_page(request, form_data=form_data, result=_build_result_view(result.run_dir))
