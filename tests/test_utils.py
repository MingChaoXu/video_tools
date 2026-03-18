from __future__ import annotations

import unittest

from video_study_assistant.utils import format_seconds, slugify, trim_text


class UtilsTestCase(unittest.TestCase):
    def test_slugify_falls_back_when_text_is_empty(self) -> None:
        self.assertEqual(slugify("https://www.bilibili.com/video/BV1测试"), "httpswwwbilibilicomvideobv1")
        self.assertEqual(slugify("%%%%"), "video")

    def test_format_seconds_supports_hour_and_minute_formats(self) -> None:
        self.assertEqual(format_seconds(65), "01:05")
        self.assertEqual(format_seconds(3661), "01:01:01")

    def test_trim_text_keeps_head_and_tail(self) -> None:
        text = "a" * 200
        trimmed = trim_text(text, 100)
        self.assertIn("...[内容已截断]...", trimmed)
        self.assertTrue(trimmed.startswith("a"))
        self.assertTrue(trimmed.endswith("a"))


if __name__ == "__main__":
    unittest.main()
