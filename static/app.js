const form = document.getElementById("analysis-form");
const overlay = document.getElementById("processing-overlay");
const stageTitle = document.getElementById("processing-stage-title");
const stageText = document.getElementById("processing-stage-text");
const stageHint = document.getElementById("processing-stage-hint");
const steps = Array.from(document.querySelectorAll(".processing-step"));

const processingStages = [
  {
    title: "正在获取视频信息",
    text: "先确认链接可用，并读取标题、简介、标签等基础信息。",
    hint: "如果链接本身不可访问，会在这个阶段较快返回错误。",
  },
  {
    title: "正在下载视频与字幕",
    text: "系统正在优先选择更稳定的非 AV1 视频流，并尝试抓取字幕。",
    hint: "这一步会受到视频大小、网络状态和 cookies 可用性的影响。",
  },
  {
    title: "正在提取关键帧",
    text: "系统会先尝试 OpenCV 解码；如果不稳定，会自动切换到 ffmpeg 兜底抽帧。",
    hint: "长视频通常会在这里停留更久一些。",
  },
  {
    title: "正在生成学习文案",
    text: "系统正在根据标题、字幕和关键帧整理摘要、笔记和复习问题。",
    hint: "如果配置了模型 API，这一步会调用模型生成最终内容。",
  },
];

let stageTimer = null;
let stageIndex = 0;

function renderStage(index) {
  const safeIndex = Math.min(index, processingStages.length - 1);
  const stage = processingStages[safeIndex];
  stageIndex = safeIndex;

  if (stageTitle) {
    stageTitle.textContent = stage.title;
  }
  if (stageText) {
    stageText.textContent = stage.text;
  }
  if (stageHint) {
    stageHint.textContent = stage.hint;
  }

  steps.forEach((step, stepIndex) => {
    step.classList.toggle("is-active", stepIndex === safeIndex);
    step.classList.toggle("is-complete", stepIndex < safeIndex);
  });
}

function startProcessingOverlay() {
  if (!overlay) {
    return;
  }

  overlay.classList.add("is-visible");
  overlay.setAttribute("aria-hidden", "false");
  renderStage(0);

  const schedule = [
    { delay: 1400, index: 1 },
    { delay: 5200, index: 2 },
    { delay: 11000, index: 3 },
  ];

  const startAt = Date.now();
  stageTimer = window.setInterval(() => {
    const elapsed = Date.now() - startAt;
    let nextIndex = 0;
    for (const item of schedule) {
      if (elapsed >= item.delay) {
        nextIndex = item.index;
      }
    }
    if (nextIndex !== stageIndex) {
      renderStage(nextIndex);
    }
  }, 300);
}

if (form) {
  form.addEventListener("submit", () => {
    form.classList.add("is-loading");
    startProcessingOverlay();
  });
}

window.addEventListener("pageshow", () => {
  if (stageTimer) {
    window.clearInterval(stageTimer);
    stageTimer = null;
  }
});
