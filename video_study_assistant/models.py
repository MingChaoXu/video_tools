from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class VideoMetadata:
    video_id: str
    title: str
    uploader: str
    duration_seconds: float
    description: str
    webpage_url: str
    tags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TranscriptAsset:
    path: Path | None
    text: str
    language: str | None = None


@dataclass(slots=True)
class KeyFrame:
    timestamp_seconds: float
    score: float
    path: Path


@dataclass(slots=True)
class PipelineResult:
    run_dir: Path
    metadata: VideoMetadata
    video_path: Path
    transcript: TranscriptAsset
    keyframes: list[KeyFrame]
    summary_markdown: str
    summary_path: Path
