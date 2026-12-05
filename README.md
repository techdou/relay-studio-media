# relay-studio-media

<!-- techdou-show:begin -->

[English](README.en.md)

![Relay Studio Media Skill 项目配图](.github/readme/techdou-show.webp)

<!-- techdou-show:end -->

通过自有的 [Relay Studio](https://github.com/techdou/relay-studio) 部署查询可用模型，再用 Seedream 生成或编辑图片，或用 Seedance 提交视频任务并取回产物。

## 安装

需要 Python 3.9 或更新版本。脚本只使用 Python 标准库，通过网络访问 Relay Studio。把整个目录放入 Agent 的技能目录，保留 [SKILL.md](SKILL.md)、[scripts/](scripts/) 和 [references/](references/)。Claude Code 可用 `~/.claude/skills/relay-studio-media/`。支持通用技能目录的客户端可用 `~/.agents/skills/relay-studio-media/`。

~~~bash
git clone https://github.com/techdou/relay-studio-media.git ~/.agents/skills/relay-studio-media
~~~

## 配置

将 [assets/.env.example](assets/.env.example) 复制到技能根目录并命名为 `.env`。填写 API 地址和凭证，可选 API Key 或 Web/Supabase 会话。脚本启动时加载本地文件，当前进程环境变量优先。下面的配置值都是占位符。凭证留在本地。

~~~powershell
$env:RELAY_STUDIO_BASE_URL="https://your-relay-host/api/v1"
$env:RELAY_STUDIO_API_KEY="YOUR_RELAY_API_KEY"
# $env:RELAY_STUDIO_SESSION_TOKEN="YOUR_SESSION_TOKEN"
~~~

~~~bash
export RELAY_STUDIO_BASE_URL="https://your-relay-host/api/v1"
export RELAY_STUDIO_API_KEY="YOUR_RELAY_API_KEY"
# export RELAY_STUDIO_SESSION_TOKEN="YOUR_SESSION_TOKEN"
~~~

按操作分配权限。查询模型需要 `models:read`。图片和视频读写使用对应的 `images:read`、`images:write`、`videos:read` 和 `videos:write`，查询任务需要 `tasks:read`。上传本地首尾帧走图片上传路由，即便只生成视频也需要 `images:write`。详见 [API 契约](references/api-contract.md#1-base-url-and-authentication)。

## 快速开始

先查部署返回的模型类型、分辨率、比例、时长和参考素材支持，再选模型。下列模型代码是仓库种子配置的示例。使用 API Key 看到的模型列表中缺少首尾帧能力字段，这项能力需要结合服务端配置或实际响应确认。

除本地干跑外，下列命令会访问 Relay Studio。生成、编辑和上传会向服务发送提示词或素材，生成任务可能计费。

~~~bash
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
~~~

完整命令见 [SKILL.md](SKILL.md#quick-commands)，包含 `upload-reference`、`video-image`、`video-assets` 和 `video-multimodal`。

## 调用限制与产物

- 图片编辑的蒙版只作为参考。模型支持的格式和参数可能比公共接口允许的范围更窄。
- 视频模式由参考图数量决定。无图时生成文本视频，一张图作首帧，两张依次作首帧和尾帧。参考视频和音频使用服务商可访问的 HTTP(S) URL。目前公共接口的本地上传路径只接收图片。
- 视频是异步任务。`--output` 要求成功下载产物，且不能与 `--no-wait` 一起用。任务成功但下载失败时，保留 `task_id` 并重新查询产物，避免重复提交生成任务。
- 配置和模型信息可能与实际路由校验不一致，向服务端确认后再重试。字段和已知差异见[调用限制](references/known-gaps.md)。

## 离线验证

~~~bash
python -m unittest discover -s tests -v          # 离线单测
python scripts/relay_media.py --dry-run models --type video
python scripts/relay_media.py --dry-run video-text \
  --model video-seedance-1.5-pro --prompt "测试视频" --generate-audio false
~~~

## 上游与文档

- [上游 Relay Studio](https://github.com/techdou/relay-studio) 提供实际路由和部署模型。[源码审计地图](references/source-map.md)记录审计范围，实际调用以部署能力及路由契约为准。
- [Agent 路由](references/agent-routing.md) · [图像提示词](references/prompt-image.md) · [视频提示词](references/prompt-video.md) · [API 示例](references/examples.md)
- [质量审查](references/quality-review.md) · [包文件清单](manifest.txt) · [变更记录](CHANGELOG.md)

## 许可证

[MIT](LICENSE)。
