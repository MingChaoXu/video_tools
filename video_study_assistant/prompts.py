from __future__ import annotations

from .models import KeyFrame, TranscriptAsset, VideoMetadata
from .utils import format_seconds, trim_text


SYSTEM_PROMPT = """你是一个擅长视频学习整理的中文助教。
你的目标不是泛泛而谈，而是帮助用户高效吸收视频内容。
请基于视频标题、简介、字幕和关键帧，输出结构化、可复习、适合二次整理的学习文案。
如果信息不足，请明确说明你是基于哪些线索推断的，不要编造细节。"""


def build_user_prompt(
    metadata: VideoMetadata,
    transcript: TranscriptAsset,
    keyframes: list[KeyFrame],
    transcript_char_limit: int,
    extra_instruction: str = "",
) -> str:
    frame_lines = [
        f"- {format_seconds(frame.timestamp_seconds)} | 文件: {frame.path.name} | 分数: {frame.score:.2f}"
        for frame in keyframes
    ]
    transcript_text = trim_text(transcript.text, transcript_char_limit) if transcript.text else "无可用字幕"

    return f"""
请把下面这个视频整理成学习型文案，输出使用 Markdown。

输出结构请包含：
1. 视频核心主题
2. 3-6 条关键信息点
3. 按逻辑整理的详细笔记
4. 适合复习的知识卡片
5. 3 个值得继续追问的问题
6. 如果适合，还可以补一个“如何实际应用”

要求：
- 全文使用简体中文
- 优先忠于视频内容，其次才是润色
- 对不确定的信息用“推测”标记
- 内容要适合学习和做笔记，不要写成营销文案

附加要求：
{extra_instruction or "无"}

视频信息：
- 标题：{metadata.title}
- UP 主：{metadata.uploader}
- 时长：{format_seconds(metadata.duration_seconds)}
- 链接：{metadata.webpage_url}
- 标签：{", ".join(metadata.tags) if metadata.tags else "无"}

视频简介：
{metadata.description or "无"}

关键帧索引：
{chr(10).join(frame_lines) if frame_lines else "无"}

字幕文本：
{transcript_text}
""".strip()


def build_fallback_markdown(
    metadata: VideoMetadata,
    transcript: TranscriptAsset,
    keyframes: list[KeyFrame],
) -> str:
    lines = [
        f"# {metadata.title}",
        "",
        "## 视频概览",
        f"- UP 主：{metadata.uploader}",
        f"- 时长：{format_seconds(metadata.duration_seconds)}",
        f"- 链接：{metadata.webpage_url}",
        "",
        "## 关键帧目录",
    ]
    if keyframes:
        lines.extend(
            f"- {format_seconds(frame.timestamp_seconds)} -> {frame.path.name}"
            for frame in keyframes
        )
    else:
        lines.append("- 未生成关键帧")

    lines.extend(["", "## 可直接整理的原始文字"])
    if transcript.text:
        lines.append(trim_text(transcript.text, 3000))
    else:
        lines.append("未获取到字幕。建议提供 `OPENAI_API_KEY` 后结合关键帧做更完整的多模态整理。")

    lines.extend(
        [
            "",
            "## 建议下一步",
            "- 补充 B 站 cookies，提高下载成功率。",
            "- 安装 ffmpeg，避免音视频分离文件无法合并。",
            "- 配置 OpenAI API Key，让工具自动输出更完整的学习文案。",
        ]
    )
    return "\n".join(lines)
