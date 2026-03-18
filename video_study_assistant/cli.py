from __future__ import annotations

import argparse
from pathlib import Path

from .config import AppConfig
from .pipeline import VideoStudyPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="输入 B 站视频链接，自动整理学习文案。")
    parser.add_argument("url", help="B 站视频链接")
    parser.add_argument("--cookies-file", type=Path, default=None, help="可选，B 站 cookies.txt 路径")
    parser.add_argument("--extra-instruction", default="", help="给生成文案增加额外要求")
    parser.add_argument("--max-keyframes", type=int, default=None, help="最多保留多少张关键帧")
    parser.add_argument("--sample-seconds", type=float, default=None, help="关键帧采样间隔秒数")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    pipeline = VideoStudyPipeline(AppConfig())
    result = pipeline.run(
        args.url,
        cookies_file=args.cookies_file,
        extra_instruction=args.extra_instruction,
        max_keyframes=args.max_keyframes,
        sample_seconds=args.sample_seconds,
    )
    print(f"输出目录: {result.run_dir}")
    print(f"学习文案: {result.summary_path}")


if __name__ == "__main__":
    main()
