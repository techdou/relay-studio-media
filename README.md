# relay-studio-media

<!-- techdou-show:begin -->

![Relay Studio Media Skill — 按模型能力生成图片和视频](.github/readme/techdou-show.webp)

先查询 Relay Studio 部署的模型能力，再按支持的输入生成或编辑图片，或提交视频生成任务。

[查看图像和视频调用示例](references/examples.md)

**可以这样问**

> 先查 Relay Studio 哪些模型支持首尾帧，再用这两张图做一段过渡视频。

<!-- techdou-show:end -->


一个 Agent Skill，通过 [relay-studio](https://github.com/techdou/relay-studio) 反向代理的公开 API 调用 AI 图像与视频生成——覆盖模型能力发现、Seedream 生图/改图、Seedance 文生视频/图生视频/首尾帧/多模态参考、任务轮询与资产下载，并附带 Seedream/Seedance 提示词写作指南。

## 为什么需要这个 skill

Relay Studio 有自己经过验证的 API 契约和部署相关的模型能力配置，直接照搬 OpenAI / Coze / 火山引擎的请求字段很容易猜错。这个 skill 基于对 relay-studio 源码的逐路由审计，让 Agent：

- 先查 `/models` 能力元数据（类型、分辨率、比例、时长、参考模态），再选模型，不硬编码假设；
- 用确定性封装脚本 `scripts/relay_media.py` 发请求（纯 Python 标准库，无第三方依赖）；
- 知道当前公开路由的真实约束与已知坑（见 `references/known-gaps.md`），比如 edit mask 只作参考、本地视频/音频暂无可用上传转 URL 路径；
- 按 Seedream / Seedance 官方 prompt 指南写提示词（图像与视频分开成册）。

## 安装

把整个 `relay-studio-media` 目录放入你的 Agent Skills 目录（**不要只拷 SKILL.md**，本 skill 依赖 `scripts/` 与 `references/` 的渐进披露结构）：

```bash
# Claude Code
~/.claude/skills/relay-studio-media/

# 通用跨 agent 目录（Codex / ZCode 等）
~/.agents/skills/relay-studio-media/
```

或直接克隆：

```bash
git clone https://github.com/techdou/relay-studio-media.git ~/.agents/skills/relay-studio-media
```

## 配置

把 `assets/.env.example` 复制为 skill 根目录 `~/.agents/skills/relay-studio-media/.env` 并填入真实值（已 gitignore，封装脚本启动时自动加载）。如需临时覆盖，可通过当前会话环境变量注入（进程环境变量优先于 `.env`）：

```powershell
# Windows PowerShell
$env:RELAY_STUDIO_BASE_URL="https://your-relay-host/api/v1"
$env:RELAY_STUDIO_API_KEY="irs_live_..."
# 或使用 Web/Supabase 会话：
# $env:RELAY_STUDIO_SESSION_TOKEN="..."
```
```bash
# POSIX / Git Bash
export RELAY_STUDIO_BASE_URL="https://your-relay-host/api/v1"
export RELAY_STUDIO_API_KEY="irs_live_..."
# 或使用 Web/Supabase 会话：
# export RELAY_STUDIO_SESSION_TOKEN="..."
```

## 快速开始

```bash
# 列出视频模型及能力（分辨率/比例/时长/参考支持）
python scripts/relay_media.py models --type video

# 文生图（Seedream 5.0）
python scripts/relay_media.py image-generate \
  --model image-pro \
  --prompt "一只橘猫坐在雨夜咖啡馆窗边，暖色室内灯与蓝色雨夜形成冷暖对比，电影感写实摄影" \
  --size 2K

# 本地图编辑（保身份改服装）
python scripts/relay_media.py image-edit \
  --model image-pro \
  --image ./source.png \
  --prompt "保留人物身份、姿态和构图，只把服装改为深蓝色羊毛大衣，保持真实摄影质感"

# 文生视频（Seedance 1.5 Pro，含环境声控制）
python scripts/relay_media.py video-text \
  --model video-seedance-1.5-pro \
  --prompt "中景跟拍，一只金毛犬沿海边木栈道小跑，海风吹动毛发，夕阳逆光，电影写实风格；环境声为海浪和海风" \
  --resolution 720p --ratio 16:9 --duration 5 --generate-audio true

# 首尾帧过渡（Seedance 2.0）
python scripts/relay_media.py video-transition \
  --model video-seedance-2.0 \
  --first-frame ./start.png --last-frame ./end.png \
  --prompt "从首帧自然连续过渡到尾帧，人物向前走两步后坐下，保持身份、服装和场景一致，不切镜" \
  --duration 5

# 查询异步任务
python scripts/relay_media.py task <task-id>
```

完整命令集（`image-generate / image-edit / upload-reference / video-text / video-image / video-transition / video-assets / video-multimodal / task / models`）见 `SKILL.md`。

视频任务使用 `--output` 时，下载成功才返回成功，且不能与 `--no-wait` 并用。任务成功但下载失败时，保留 `task_id`，重新查询产物，不要重新提交付费生成请求。

## 不花钱的验证方式

```bash
python -m unittest discover -s tests -v          # 离线单测
python scripts/relay_media.py --dry-run models --type video
python scripts/relay_media.py --dry-run video-text \
  --model video-seedance-1.5-pro --prompt "测试视频" --generate-audio false
```

## 目录结构

```
relay-studio-media/
├── SKILL.md            # 触发规则、Agent 工作流与公开路由约束（skill 入口）
├── README.md           # 本文件
├── CHANGELOG.md        # 版本变更记录
├── manifest.txt        # 包文件清单
├── LICENSE             # MIT
├── scripts/
│   └── relay_media.py  # 确定性 API 封装（纯标准库，支持 --dry-run）
├── references/         # 按需加载的功能文档
│   ├── api-contract.md     # API 字段、鉴权、响应、scope
│   ├── agent-routing.md    # Agent 操作/模型选择路由
│   ├── prompt-image.md     # Seedream 图像提示词指南
│   ├── prompt-video.md     # Seedance 视频提示词指南
│   ├── known-gaps.md       # 上游已知不匹配与调用风险
│   ├── examples.md         # curl / API 示例
│   ├── source-map.md       # 上游源码审计地图（供重新审计）
│   └── quality-review.md   # skill 质量标准
├── assets/
│   └── .env.example    # 环境变量模板（占位符）
└── tests/
    └── test_relay_media.py
```

## 上游与文档

- 上游服务：[techdou/relay-studio](https://github.com/techdou/relay-studio)（本 skill 的 API 契约来源）
- 审计方法与上游差异：`references/source-map.md`；当前调用风险：`references/known-gaps.md`
- 版本历史：[CHANGELOG.md](CHANGELOG.md)
