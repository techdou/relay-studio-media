# Video Prompt Guide for Relay Studio / Seedance

Relay Studio currently exposes Seedance-style generation through its video Provider. The audited seed includes Seedance 1.5 Pro and Seedance 2.0.

Official Volcengine references current at this audit include dedicated prompt guides for Seedance 1.5 Pro and Doubao Seedance 2.0. This guide adapts those prompt-writing principles to Relay Studio's narrower public route.

## First principle: separate creative instructions from API controls

Prompt text should describe:

```text
subject + action + scene + camera + temporal progression + visual style + continuity constraints + reference mapping + audio intent
```

Keep these in API parameters instead:

```text
model, resolution, ratio, duration, generate_audio, reference_asset_ids, reference_videos, reference_audios
```

Do not duplicate conflicting duration/ratio/resolution inside prose.

## Text-to-video

A reliable prompt structure:

```text
[shot/camera] + [subject] + [primary action] + [environment motion] + [lighting/atmosphere] + [style] + [continuity] + [optional sound]
```

Example:

```text
中景低机位跟拍，一名穿黄色冲锋衣的徒步者沿山脊快速向前走，衣角被强风吹动，远处云层掠过山谷。镜头平稳向前跟随并轻微抬升，傍晚金色侧逆光，空气中有薄雾，写实电影摄影，动作连续自然，不切镜，不改变人物服装和身份。环境声为持续山风和轻微脚步声。
```

Weak prompts such as“一个人在城市里，很有电影感” do not specify movement, camera, or temporal behavior.

## Image-to-video: one first frame

The first frame already fixes much of the static appearance. Spend prompt budget on motion and preservation:

```text
保持首帧[身份/服装/背景/构图]一致。[主体动作]；[环境次级运动]；镜头[运镜]。动作自然连续，不新增主体，不改变关键外观。
```

Example:

```text
保持首帧人物身份、服装和咖啡馆背景一致。人物先低头看书，随后缓慢抬头看向窗外并轻轻微笑；窗外雨滴沿玻璃滑落，桌边蒸汽轻微上升；镜头缓慢向前推进。动作自然连续，不新增人物，不改变五官。
```

## First + last frame transition

Treat the two images as temporal endpoints. Describe the path between them:

```text
从首帧自然连续过渡到尾帧。[开始动作] -> [中间动作] -> [进入尾帧状态]。镜头[固定/运动]，保持[身份/场景/风格]一致，不切镜，避免瞬移、突然形变。
```

Example:

```text
从首帧站立姿态自然连续过渡到尾帧坐姿。人物先向椅子方向后退一步，身体转向椅子，再缓慢弯膝坐下，双手自然落在腿上，最终进入尾帧姿态。镜头固定，人物身份、服装、室内光线和背景保持一致，不切镜，不瞬移。
```

## Seedance 1.5 Pro: audio-aware prompts

Current Relay seed metadata marks Seedance 1.5 Pro as audio-capable and defaults audio generation on. Relay now exposes `generate_audio`.

When audio matters, specify concise sound intent in the prompt and make the API toggle explicit:

```text
人物用自然中文低声说：“我们到了。”，背景只有轻微海浪和海风，不要配乐。
```

CLI:

```bash
--generate-audio true
```

If the user wants silent output, use `--generate-audio false` instead of relying only on text like“无声音”.

## Seedance 2.0: multimodal prompt mapping

Relay now accepts up to three reference video URLs and three reference audio URLs for models that advertise those capabilities.

Do not merely attach references and say“参考这些素材”. State each reference modality's job.

A good structure:

```text
[核心生成目标]。
首帧/参考图片用于：[身份、产品、构图或场景约束]。
参考视频用于：[运镜、动作、节奏、物理运动或风格]。
参考音频用于：[动作节拍、口型/节奏、氛围或声音风格]。
生成过程要求：[时间顺序、镜头连续性、不可改变项]。
```

Example:

```text
生成一条高端运动鞋广告镜头。首帧图片锁定鞋款外观、配色和模特服装；参考视频只用于学习低机位环绕运镜与快速起跑的动作节奏，不复制其中人物；参考音频用于控制动作节拍，在重拍时完成起跑蹬地。场景保持夜间湿润城市街道，蓝色环境光与暖色霓虹形成冷暖对比，写实商业电影风格，产品外观全程一致。
```

### Reference hierarchy

When references could conflict, explicitly state priority:

```text
人物身份和服装以首帧为最高优先级；参考视频仅用于运镜和动作；参考音频仅用于节奏，不改变画面人物和场景。
```

This is especially useful when combining image + video + audio inputs.

## Reference video guidance

Use a reference video when the user wants:

- a camera move or shot rhythm;
- a particular physical action/motion trajectory;
- editing/motion cadence;
- a visual motion pattern difficult to describe precisely.

Prompt the intended transfer dimension and state what must **not** transfer.

Example:

```text
参考视频只用于相机从左向右半环绕的轨迹和速度，不复制参考视频的人物、服装、背景或色彩；主体身份和场景完全以首帧图片为准。
```

## Reference audio guidance

Use reference audio to guide:

- beat timing;
- speech/audio rhythm;
- dance/action synchronization;
- mood and acoustic style.

Example:

```text
参考音频用于动作节拍：每个明显重拍对应一次产品落地或镜头推进；不根据音频改变人物身份和场景。
```

Do not embed local paths in prompts. The API requires provider-reachable URLs for these media references.

## Duration planning under Relay

Current Relay route accepts `-1` or 4-12 seconds. `-1` asks the model to choose duration, subject to model behavior.

Practical prompt budget:

- 4-5 s: one primary action + one camera move;
- 6-8 s: start -> development -> end in one coherent shot/scene;
- 9-12 s: limited multi-beat action, still avoid a dense screenplay unless the model/reference design supports it;
- `-1`: avoid describing a timeline that requires an exact second count.

Broader upstream Seedance product limits can differ. Relay's route is the contract for this skill.

## Ratio and framing

The public route accepts several ratios including `adaptive`, but model capability metadata decides whether a selected model supports a given ratio.

If framing matters, align prompt composition with API ratio:

- 9:16: vertical full-body / mobile-first composition;
- 16:9 / 21:9: cinematic horizontal staging;
- 1:1: centered/social composition;
- `adaptive`: leave exact ratio choice to supported model behavior, so avoid hard contradictory framing language.

## Camera language

Useful phrases include:

- fixed/static camera
- slow push-in / pull-out
- pan / tilt
- lateral tracking / follow shot
- orbit / arc move
- overhead / low-angle / eye-level
- close-up / medium / wide shot
- shallow depth of field
- handheld documentary feel

Relay's provider has an internal `camerafixed` option, but public `/videos` does not expose it. “镜头固定” in the prompt is semantic guidance, not a hard API guarantee.

## Continuity constraints

For identity/product consistency, use explicit preservation language:

```text
人物五官、发型、服装颜色和配饰全程保持一致；产品 logo、形状和材质不发生变化；场景空间结构不跳变。
```

Use only constraints that matter; excessive negative lists can dilute the main action.

## Prompt repair checklist

Before submitting:

- Is the primary movement physically coherent?
- Is camera behavior explicit when it matters?
- For image-to-video, are preservation constraints clear?
- For first/last frames, is the transition path described?
- For multimodal input, is each reference modality assigned a specific role?
- Are reference priorities clear if inputs may conflict?
- Is the action budget realistic for the requested Relay duration?
- Is `generate_audio` explicitly set when sound/silence matters?
- Are ratio/resolution/duration kept in API fields?
- Does the selected model's `/models` capability metadata actually support the requested reference types and controls?

## Primary sources

- Volcengine, Seedance 1.5 Pro Prompt Guide: https://www.volcengine.com/docs/82379/2168087
- Volcengine, Doubao Seedance 2.0 Prompt Guide: https://www.volcengine.com/docs/82379/2222480
- Volcengine, Doubao Seedance 2.0 Tutorials: https://www.volcengine.com/docs/82379/2291680
- Volcengine, Video Generation API: https://www.volcengine.com/docs/82379/1520757
