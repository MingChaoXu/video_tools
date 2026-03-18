from __future__ import annotations

import re
from pathlib import Path

from yt_dlp import YoutubeDL

from .models import TranscriptAsset, VideoMetadata
from .utils import read_text_if_exists, write_json


SUBTITLE_EXTENSIONS = (".vtt", ".srt", ".ass", ".json3")
NON_AV1_FORMAT_SELECTOR = "bv*[vcodec!*=av01][vcodec!*=av1]+ba/b[vcodec!*=av01][vcodec!*=av1]/bv*+ba/b"


def _clean_subtitle_text(raw_text: str) -> str:
    text = raw_text.replace("\ufeff", "")
    text = re.sub(r"\d{2}:\d{2}:\d{2}\.\d{3}\s+-->\s+\d{2}:\d{2}:\d{2}\.\d{3}", "", text)
    text = re.sub(r"\d{2}:\d{2}:\d{2},\d{3}\s+-->\s+\d{2}:\d{2}:\d{2},\d{3}", "", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"WEBVTT|Kind: captions|Language: [^\n]+", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line and not line.isdigit())
    return cleaned.strip()


class VideoDownloader:
    def __init__(self, run_dir: Path, cookies_file: Path | None = None) -> None:
        self.run_dir = run_dir
        self.cookies_file = cookies_file

    def download(self, url: str) -> tuple[VideoMetadata, Path, TranscriptAsset]:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        ydl_opts = {
            "outtmpl": str(self.run_dir / "%(id)s.%(ext)s"),
            "format": NON_AV1_FORMAT_SELECTOR,
            "merge_output_format": "mp4",
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["zh-Hans", "zh-CN", "zh", "en"],
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
        }
        if self.cookies_file:
            ydl_opts["cookiefile"] = str(self.cookies_file)

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        video_path = self._locate_video_file(info["id"])
        metadata = VideoMetadata(
            video_id=info["id"],
            title=info.get("title") or info["id"],
            uploader=info.get("uploader") or info.get("channel") or "未知作者",
            duration_seconds=float(info.get("duration") or 0),
            description=info.get("description") or "",
            webpage_url=info.get("webpage_url") or url,
            tags=[tag for tag in (info.get("tags") or []) if isinstance(tag, str)],
        )
        transcript = self._load_transcript(info["id"])
        write_json(
            self.run_dir / "metadata.json",
            {
                "id": metadata.video_id,
                "title": metadata.title,
                "uploader": metadata.uploader,
                "duration_seconds": metadata.duration_seconds,
                "description": metadata.description,
                "webpage_url": metadata.webpage_url,
                "tags": metadata.tags,
                "video_path": str(video_path),
                "transcript_path": str(transcript.path) if transcript.path else None,
                "format_selector": NON_AV1_FORMAT_SELECTOR,
            },
        )
        return metadata, video_path, transcript

    def _locate_video_file(self, video_id: str) -> Path:
        candidates = sorted(
            path
            for path in self.run_dir.glob(f"{video_id}*")
            if path.is_file() and path.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".flv"}
        )
        if not candidates:
            raise FileNotFoundError("未找到下载后的视频文件，请确认 ffmpeg 是否已经安装且 yt-dlp 能正常合并音视频。")
        return candidates[0]

    def _load_transcript(self, video_id: str) -> TranscriptAsset:
        candidates = sorted(
            path
            for path in self.run_dir.glob(f"{video_id}*")
            if path.is_file() and path.suffix.lower() in SUBTITLE_EXTENSIONS
        )
        for path in candidates:
            cleaned = _clean_subtitle_text(read_text_if_exists(path))
            if cleaned:
                return TranscriptAsset(path=path, text=cleaned, language=path.suffix.lstrip("."))
        return TranscriptAsset(path=None, text="", language=None)
