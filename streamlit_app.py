from __future__ import annotations

from pathlib import Path

import streamlit as st

from video_study_assistant.config import AppConfig
from video_study_assistant.pipeline import VideoStudyPipeline
from video_study_assistant.utils import format_seconds


st.set_page_config(page_title="B 站视频学习整理助手", page_icon="🎬", layout="wide")

st.title("B 站视频学习整理助手")
st.caption("输入视频链接，自动下载、抽关键帧，并生成适合学习复盘的文案。")

with st.sidebar:
    st.subheader("参数")
    cookies_input = st.text_input("Cookies 文件路径", value="")
    max_keyframes = st.slider("关键帧数量", min_value=3, max_value=12, value=8)
    sample_seconds = st.slider("采样间隔（秒）", min_value=2, max_value=20, value=6)
    extra_instruction = st.text_area(
        "附加要求",
        value="请尽量整理成适合做知识卡片和复习的风格。",
        height=120,
    )

video_url = st.text_input("B 站视频链接", placeholder="https://www.bilibili.com/video/BV...")

if st.button("开始分析", type="primary", use_container_width=True):
    if not video_url.strip():
        st.error("请先输入一个 B 站视频链接。")
    else:
        with st.spinner("正在下载视频、提取关键帧并生成学习文案，这一步可能需要 1-3 分钟。"):
            try:
                pipeline = VideoStudyPipeline(AppConfig())
                result = pipeline.run(
                    video_url.strip(),
                    cookies_file=Path(cookies_input).expanduser() if cookies_input.strip() else None,
                    extra_instruction=extra_instruction.strip(),
                    max_keyframes=max_keyframes,
                    sample_seconds=float(sample_seconds),
                )
            except Exception as exc:
                st.exception(exc)
            else:
                st.success("处理完成。")
                st.markdown(result.summary_markdown)

                st.subheader("视频信息")
                st.write(
                    {
                        "标题": result.metadata.title,
                        "UP主": result.metadata.uploader,
                        "时长": format_seconds(result.metadata.duration_seconds),
                        "输出目录": str(result.run_dir),
                    }
                )

                st.subheader("关键帧")
                columns = st.columns(min(4, max(1, len(result.keyframes))))
                for index, frame in enumerate(result.keyframes):
                    with columns[index % len(columns)]:
                        st.image(str(frame.path), caption=format_seconds(frame.timestamp_seconds), use_container_width=True)

                st.subheader("输出文件")
                st.code(str(result.summary_path))
