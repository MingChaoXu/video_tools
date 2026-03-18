# B 站视频学习整理助手

给一个 B 站视频链接，这个工具会尽量完成下面几件事：

1. 下载视频和可用字幕
2. 自动提取关键帧
3. 结合标题、简介、字幕和关键帧，生成适合学习复盘的文案
4. 把结果保存到本地目录，方便继续整理

## 适合的使用场景

- 快速理解教程、公开课、知识分享视频
- 把长视频整理成笔记
- 从视频里抽出适合复习的知识卡片
- 为后续写总结、写心得、做二次创作打底

## 当前方案说明

这个版本主要依赖：

- `yt-dlp`：下载 B 站视频与字幕
- `OpenCV`：抽取关键帧
- `火山方舟兼容接口`：把视频素材整理成学习型文案
- `FastAPI + Jinja2`：提供自定义网页界面

如果视频没有字幕，工具也可以先基于标题、简介和关键帧生成一个初步整理版本，但完整度会下降。

为了提高兼容性，下载阶段会优先避开 AV1 视频流；如果 OpenCV 解码关键帧失败，会自动回退到 `ffmpeg` 抽帧。

## 环境要求

- Python 3.13+
- 建议安装 `ffmpeg`

Windows 下可以先确认：

```powershell
python --version
ffmpeg -version
```

如果 `ffmpeg` 没装，`yt-dlp` 在某些视频上可能无法把音视频合并成最终文件。

## 安装

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

然后在 `.env` 里至少配置：

```env
ARK_API_KEY=你的密钥
ARK_BASE_URL=https://ark.cn-beijing.volces.com/api/coding/v3
ARK_MODEL=kimi-k2.5
```

如果有些 B 站视频下载失败，可以额外配置：

```env
BILIBILI_COOKIES_FILE=D:\path\to\cookies.txt
```

## 运行方式

### 1. 网页界面

```bash
uvicorn webapp:app --reload --host 0.0.0.0 --port 8501
```

打开页面后访问：

```text
http://localhost:8501
```

WSL 内运行时，也是在 Windows 浏览器里打开这个地址。

### 2. 命令行

```bash
python -m video_study_assistant.cli "https://www.bilibili.com/video/BVxxxx"
```

可选参数：

```bash
python -m video_study_assistant.cli "https://www.bilibili.com/video/BVxxxx" \
  --cookies-file "/mnt/d/cookies.txt" \
  --extra-instruction "请重点整理视频里的方法论和案例" \
  --max-keyframes 10 \
  --sample-seconds 5
```

## 输出结果

每次运行会在 `runs/` 下生成一个独立目录，通常包含：

- `metadata.json`：视频元信息
- 原始下载的视频文件
- `keyframes/`：关键帧图片
- `study_notes.md`：整理后的学习文案

## 项目结构

```text
video_tools/
├─ webapp.py
├─ requirements.txt
├─ README.md
├─ .env.example
├─ static/
│  ├─ app.js
│  └─ styles.css
├─ templates/
│  └─ index.html
└─ video_study_assistant/
   ├─ cli.py
   ├─ config.py
   ├─ downloader.py
   ├─ keyframes.py
   ├─ llm.py
   ├─ models.py
   ├─ pipeline.py
   ├─ prompts.py
   └─ utils.py
```

## 已知限制

- B 站部分视频需要 cookies 才能下载
- 没有字幕时，目前还没有接入额外的语音转写流程
- 关键帧提取目前是轻量规则版，适合 MVP，但还可以继续升级成更智能的镜头切分方案
- 文案质量会受字幕完整度、关键帧质量和模型能力影响

## 下一步可继续升级

- 接入 Whisper 或其他 ASR，把无字幕视频也完整转成文本
- 增加知识点时间轴
- 支持一键导出飞书/Notion/Markdown 笔记
- 支持批量分析多个视频链接
