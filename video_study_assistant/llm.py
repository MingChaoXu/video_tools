from __future__ import annotations

import base64
from pathlib import Path

from openai import OpenAI


class StudyNotesGenerator:
    def __init__(self, api_key: str | None, model: str, base_url: str | None = None) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url

    def is_available(self) -> bool:
        return bool(self.api_key)

    def generate(self, system_prompt: str, user_prompt: str, image_paths: list[Path]) -> str:
        if not self.api_key:
            raise RuntimeError("未配置模型 API Key，无法调用文案生成模型。")

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        content: list[dict] = [{"type": "text", "text": user_prompt}]
        for image_path in image_paths:
            base64_image = base64.b64encode(image_path.read_bytes()).decode("utf-8")
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"},
                }
            )

        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
            temperature=0.3,
        )
        message = response.choices[0].message.content
        if isinstance(message, str):
            return message
        if isinstance(message, list):
            return "\n".join(
                item.text for item in message if getattr(item, "type", "") == "text" and getattr(item, "text", "")
            )
        raise RuntimeError("模型返回了无法解析的内容。")
