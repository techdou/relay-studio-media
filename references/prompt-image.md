# Image Prompt Guide for Relay Studio / Seedream

Current repository seed maps `image-pro` to a Seedream 5.0-family external model ID and `image-standard` to Seedream 4.5. A deployed Relay instance may override those mappings, so query `/models` first when model identity matters.

The current official Seedream 4.0-5.0 prompt guide emphasizes clear natural language, especially **subject + behavior + environment**, with optional style/color/light/composition details. This skill follows that convention.

## General structure

Prefer coherent natural language over disconnected tags:

```text
purpose/type + subject + action/state + environment + composition/viewpoint + lighting + color + style/material + critical constraints
```

Template:

```text
[用途/画面类型]。主体是[人物/物体及关键特征]，[动作或状态]，位于[环境/背景]。
采用[构图与视角]，[光线]，[色彩关系]，[风格/媒介/材质]。
必须保留/出现[关键约束]；如有画面文字，写为“准确文字”。
```

Keep output size/count/format in API parameters instead of prose unless composition itself depends on orientation.

## Text-to-image

Example:

```text
电商产品主视觉。主体是一台磨砂银色便携咖啡机，45度侧前方视角，放在浅灰色石材台面上，背景为极简现代厨房。左侧柔和窗光形成自然高光和细腻阴影，整体中性低饱和配色，真实商业产品摄影，材质细节清晰，画面干净，不出现多余文字或品牌标识。
```

## Image-to-image / editing

Use a clear **preserve / change / final state** structure:

```text
保留：人物身份、五官、发型、姿态、镜头角度和背景布局。
修改：只把人物的白色T恤替换为深蓝色羊毛大衣，并让材质呈现真实细密的羊毛纹理。
最终效果：仍为原始室内自然光摄影，人物比例和构图不变，不增加其他配饰或文字。
```

For multiple refs, assign roles:

```text
以图1的人物身份、姿态和构图为主；使用图2的服装版型和材质；参考图3的暖色电影光影。不要改变图1人物的脸部特征和背景空间结构。
```

Avoid“参考这些图优化一下”这种没有角色映射的指令。

## Style transfer

State what remains structurally stable and what is allowed to change:

```text
保持原图建筑的透视、轮廓、窗户数量和街道布局，只将整体视觉转为20世纪中期旅行海报插画风格：大色块、丝网印刷质感、有限色盘、略带纸张颗粒。不要改变建筑结构，不新增文字。
```

## Product / UI / educational visual

State the use case early, e.g. “课程示意图”“产品主视觉”“信息图”“logo”. This clarifies visual hierarchy.

If visible text is required, quote the exact short string and separately verify the generated result; image text can still be imperfect.

## Multi-image output

Relay's provider supports sequential generation internally, but public `n>1` works only when the selected model config enables sequential generation.

For a coherent set, describe the series relationship:

```text
生成一组四张连续分镜，保持同一人物服装、发型和写实电影风格一致。依次表现：1. 进入实验室；2. 戴上护目镜；3. 操作设备；4. 观察实验结果。四张图保持统一人物身份、色彩和镜头语言。
```

## Edit mask caveat

Relay's `/images/edits` accepts a `mask`, but the downstream adapter currently passes it as another generic image reference. Write edit prompts so they remain meaningful even without strict alpha-mask semantics.

## Prompt repair checklist

- Is the main subject unambiguous?
- Are style words mutually consistent?
- Are reference-image roles explicit?
- Does the edit clearly distinguish preserve vs change?
- Are hard constraints concise and relevant?
- Are API controls kept out of conflicting prompt text?
- Is required visible text quoted exactly?

## Primary sources

- Volcengine, Seedream 4.0-5.0 Prompt Guide: https://www.volcengine.com/docs/82379/1829186
- Volcengine, Ark Image Generation API documentation
