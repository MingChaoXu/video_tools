from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

import cv2

from .models import KeyFrame


def _histogram_similarity(frame_a, frame_b) -> float:
    hist_a = cv2.calcHist([frame_a], [0], None, [64], [0, 256])
    hist_b = cv2.calcHist([frame_b], [0], None, [64], [0, 256])
    cv2.normalize(hist_a, hist_a)
    cv2.normalize(hist_b, hist_b)
    return float(cv2.compareHist(hist_a, hist_b, cv2.HISTCMP_CORREL))


def _score_frame(gray_frame, previous_gray_frame) -> float:
    sharpness = float(cv2.Laplacian(gray_frame, cv2.CV_64F).var())
    if previous_gray_frame is None:
        return sharpness
    scene_delta = 1.0 - _histogram_similarity(previous_gray_frame, gray_frame)
    return sharpness + (scene_delta * 1200.0)


def _make_candidate(timestamp: float, score: float, frame: Any, gray_frame: Any, *, source_path: Path | None = None) -> dict[str, Any]:
    return {
        "timestamp": timestamp,
        "score": score,
        "frame": frame,
        "gray_frame": gray_frame,
        "source_path": source_path,
    }


def _save_candidate_image(candidate: dict[str, Any], output_path: Path) -> None:
    source_path = candidate.get("source_path")
    if isinstance(source_path, Path) and source_path.exists():
        shutil.copy2(source_path, output_path)
        return

    frame = candidate.get("frame")
    if frame is None:
        raise RuntimeError("关键帧候选图像不存在，无法保存。")
    if not cv2.imwrite(str(output_path), frame):
        raise RuntimeError(f"无法写入关键帧文件: {output_path}")


def _select_keyframes_from_candidates(candidates: list[dict[str, Any]], output_dir: Path, max_keyframes: int) -> list[KeyFrame]:
    if not candidates:
        raise RuntimeError("没有可用的关键帧候选。")

    bucket_count = max(1, min(max_keyframes, len(candidates)))
    buckets: list[list[dict[str, Any]]] = [[] for _ in range(bucket_count)]
    total_candidates = len(candidates)
    for index, candidate in enumerate(candidates):
        bucket_idx = min(int((index / max(total_candidates, 1)) * bucket_count), bucket_count - 1)
        buckets[bucket_idx].append(candidate)

    selected: list[KeyFrame] = []
    previous_saved_gray = None
    for bucket in buckets:
        if not bucket:
            continue
        candidate = max(bucket, key=lambda item: float(item["score"]))
        gray_frame = candidate["gray_frame"]
        if previous_saved_gray is not None and _histogram_similarity(previous_saved_gray, gray_frame) > 0.97:
            continue
        timestamp = float(candidate["timestamp"])
        output_path = output_dir / f"frame_{len(selected) + 1:02d}_{int(timestamp):05d}s.jpg"
        _save_candidate_image(candidate, output_path)
        selected.append(KeyFrame(timestamp_seconds=timestamp, score=float(candidate["score"]), path=output_path))
        previous_saved_gray = gray_frame

    if selected:
        return selected[:max_keyframes]

    candidate = max(candidates, key=lambda item: float(item["score"]))
    timestamp = float(candidate["timestamp"])
    output_path = output_dir / "frame_01_fallback.jpg"
    _save_candidate_image(candidate, output_path)
    return [KeyFrame(timestamp_seconds=timestamp, score=float(candidate["score"]), path=output_path)]


def _clear_generated_keyframes(output_dir: Path) -> None:
    for path in output_dir.glob("frame_*.jpg"):
        path.unlink(missing_ok=True)


def _extract_keyframes_opencv(
    video_path: Path,
    output_dir: Path,
    max_keyframes: int,
    sample_seconds: float,
) -> list[KeyFrame]:
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError("OpenCV 无法读取该视频文件，请确认本机已安装可用的视频解码器。")

    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0) or 25.0
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total_frames <= 0:
            raise RuntimeError("无法读取视频帧数，暂时不能进行关键帧提取。")

        sample_step = max(1, int(fps * max(sample_seconds, 1.0)))
        candidates: list[dict[str, Any]] = []
        previous_gray_frame = None
        frame_index = 0
        while frame_index < total_frames:
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = capture.read()
            if not ok:
                frame_index += sample_step
                continue
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            score = _score_frame(gray_frame, previous_gray_frame)
            candidates.append(
                _make_candidate(
                    timestamp=frame_index / fps,
                    score=score,
                    frame=frame,
                    gray_frame=gray_frame,
                )
            )
            previous_gray_frame = gray_frame
            frame_index += sample_step
    finally:
        capture.release()

    if not candidates:
        raise RuntimeError("OpenCV 未能解码任何采样帧。")
    return _select_keyframes_from_candidates(candidates, output_dir, max_keyframes)


def _extract_keyframes_ffmpeg(
    video_path: Path,
    output_dir: Path,
    max_keyframes: int,
    sample_seconds: float,
) -> list[KeyFrame]:
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise RuntimeError("系统中未找到 ffmpeg，无法启用关键帧兜底提取。")

    sample_dir = output_dir / ".ffmpeg_samples"
    shutil.rmtree(sample_dir, ignore_errors=True)
    sample_dir.mkdir(parents=True, exist_ok=True)
    effective_sample_seconds = max(sample_seconds, 1.0)

    command = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_path),
        "-vf",
        f"fps=1/{effective_sample_seconds}",
        "-q:v",
        "2",
        str(sample_dir / "sample_%06d.jpg"),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        stderr = result.stderr.strip() or "未知 ffmpeg 错误"
        raise RuntimeError(f"ffmpeg 抽帧失败：{stderr}")

    sample_paths = sorted(sample_dir.glob("sample_*.jpg"))
    if not sample_paths:
        raise RuntimeError("ffmpeg 没有抽取到任何采样帧。")

    candidates: list[dict[str, Any]] = []
    previous_gray_frame = None
    for index, image_path in enumerate(sample_paths):
        frame = cv2.imread(str(image_path))
        if frame is None:
            continue
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        score = _score_frame(gray_frame, previous_gray_frame)
        candidates.append(
            _make_candidate(
                timestamp=index * effective_sample_seconds,
                score=score,
                frame=frame,
                gray_frame=gray_frame,
                source_path=image_path,
            )
        )
        previous_gray_frame = gray_frame

    shutil.rmtree(sample_dir, ignore_errors=True)

    if not candidates:
        raise RuntimeError("ffmpeg 已抽帧，但生成的图片无法被 OpenCV 读取。")
    return _select_keyframes_from_candidates(candidates, output_dir, max_keyframes)


def extract_keyframes(
    video_path: Path,
    output_dir: Path,
    max_keyframes: int = 8,
    sample_seconds: float = 6.0,
) -> list[KeyFrame]:
    output_dir.mkdir(parents=True, exist_ok=True)
    effective_max_keyframes = max(1, max_keyframes)
    effective_sample_seconds = max(sample_seconds, 1.0)

    try:
        return _extract_keyframes_opencv(
            video_path=video_path,
            output_dir=output_dir,
            max_keyframes=effective_max_keyframes,
            sample_seconds=effective_sample_seconds,
        )
    except Exception as opencv_error:
        _clear_generated_keyframes(output_dir)
        try:
            return _extract_keyframes_ffmpeg(
                video_path=video_path,
                output_dir=output_dir,
                max_keyframes=effective_max_keyframes,
                sample_seconds=effective_sample_seconds,
            )
        except Exception as ffmpeg_error:
            raise RuntimeError(
                "关键帧提取失败。OpenCV 解码失败后，ffmpeg 兜底抽帧也没有成功。"
                f" OpenCV 错误：{opencv_error}；ffmpeg 错误：{ffmpeg_error}"
            ) from ffmpeg_error
