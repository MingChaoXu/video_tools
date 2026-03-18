from __future__ import annotations

from pathlib import Path

from .config import AppConfig
from .downloader import VideoDownloader
from .keyframes import extract_keyframes
from .llm import StudyNotesGenerator
from .models import PipelineResult
from .prompts import SYSTEM_PROMPT, build_fallback_markdown, build_user_prompt
from .utils import slugify, timestamp_slug


class VideoStudyPipeline:
    def __init__(self, config: AppConfig | None = None) -> None:
        self.config = config or AppConfig()
        self.config.ensure_output_root()
        self.notes_generator = StudyNotesGenerator(
            api_key=self.config.openai_api_key,
            model=self.config.openai_model,
            base_url=self.config.openai_base_url,
        )

    def run(
        self,
        url: str,
        *,
        cookies_file: Path | None = None,
        extra_instruction: str = "",
        max_keyframes: int | None = None,
        sample_seconds: float | None = None,
    ) -> PipelineResult:
        run_dir = self._make_run_dir(url)
        downloader = VideoDownloader(run_dir=run_dir, cookies_file=cookies_file or self.config.cookies_file)
        metadata, video_path, transcript = downloader.download(url)

        keyframes = extract_keyframes(
            video_path=video_path,
            output_dir=run_dir / "keyframes",
            max_keyframes=max_keyframes or self.config.max_keyframes,
            sample_seconds=sample_seconds or self.config.frame_sample_seconds,
        )

        if self.notes_generator.is_available():
            prompt = build_user_prompt(
                metadata=metadata,
                transcript=transcript,
                keyframes=keyframes,
                transcript_char_limit=self.config.transcript_char_limit,
                extra_instruction=extra_instruction,
            )
            summary_markdown = self.notes_generator.generate(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=prompt,
                image_paths=[frame.path for frame in keyframes],
            )
        else:
            summary_markdown = build_fallback_markdown(metadata, transcript, keyframes)

        summary_path = run_dir / "study_notes.md"
        summary_path.write_text(summary_markdown, encoding="utf-8")

        return PipelineResult(
            run_dir=run_dir,
            metadata=metadata,
            video_path=video_path,
            transcript=transcript,
            keyframes=keyframes,
            summary_markdown=summary_markdown,
            summary_path=summary_path,
        )

    def _make_run_dir(self, url: str) -> Path:
        slug = slugify(url.split("/")[-1])
        run_dir = self.config.output_root / f"{timestamp_slug()}-{slug}"
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir
