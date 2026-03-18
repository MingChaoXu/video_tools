from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(slots=True)
class AppConfig:
    output_root: Path = Path(os.getenv("VIDEO_STUDY_OUTPUT_DIR", "runs")).resolve()
    openai_api_key: str | None = os.getenv("ARK_API_KEY") or os.getenv("OPENAI_API_KEY")
    openai_base_url: str | None = os.getenv("ARK_BASE_URL") or os.getenv("OPENAI_BASE_URL")
    openai_model: str = os.getenv("ARK_MODEL") or os.getenv("OPENAI_MODEL", "kimi-k2.5")
    frame_sample_seconds: float = float(os.getenv("FRAME_SAMPLE_SECONDS", "6"))
    max_keyframes: int = int(os.getenv("MAX_KEYFRAMES", "8"))
    transcript_char_limit: int = int(os.getenv("TRANSCRIPT_CHAR_LIMIT", "12000"))
    cookies_file: Path | None = (
        Path(os.environ["BILIBILI_COOKIES_FILE"]).resolve()
        if os.getenv("BILIBILI_COOKIES_FILE")
        else None
    )

    def ensure_output_root(self) -> Path:
        self.output_root.mkdir(parents=True, exist_ok=True)
        return self.output_root
