# 从字幕交给摄影棚

由导演提供 UTF-8 JSON。可直接打开[三站字段示例](content-example.json)参照输入结构。本期输入使用创作者提供的同版声字。

| 字段 | 用法 |
| --- | --- |
| `story` | `genre` 选 news、history、explainer 或 fiction，`subject` 写全片意思。新闻与历史按[取材说明](asset-direction.md)登记 `sources`。 |
| `hook` | `cues:[1,末条]` 与 `text`。文字取开场 SRT 的原词。可配 asset、performance 在全景中演出开头。 |
| `stops[]` | 按顺序覆盖全部后续字幕。每站 `cues:[起,止]` 按文件内的字幕顺序从 1 计；首站可以与钩子共用一句。 |
| `meaning`、`action` | 写清这句话传达的关系或变化，以及观众能看到的动作。 |
| `actionCue`、`sideOfRoute`、`caption` | 可选。局部动作从本段哪条字幕开始，默认第一条。主物在道路 left 或 right，默认交替。必要的短字须来自本站原句，贴在场内纸件上。 |
| `subject` | 必填 asset、motif、form、motion。可独立裁切的主体用 cutout；有内页的文书用 document。动作选 open、turn、rise 或 slide。所有具象外观来自真实生图。 |
| `setting`、`print` | 每站选 landscape（两道离地景片）、desk（桌上折架）或 room（室内侧衬和后墙）。档案必填 print.heading 交代事件，caption 放主数字或短字；kicker 与 footer 按实际资料补栏目和页脚。source 填 srt、user 或已查来源 ID。人物名牌可用 heading 放有出处的职业或专名。 |
| `evidence` | 新闻及历史每站必填。use 选 event（同一事件）、context（只借真实形貌）或 illustration（示意），用 sources 列来源 ID，visual 说明据此具体设计了什么。 |
| `story.structure` | 分场前对整份 SRT 的语义分组。每项给 cues、purpose、sourceUse，按序覆盖全文。scene 为场面，context 为背景，statement 为正在具体转述或解读可归属的回应。statement 给真实 reading，或在 sourceGap 写清没能核实的措辞与查过的来源。原件只展示能支持的那句话。仅实质解读同一份材料的段落加 reading，给 cues、source、quote、purpose，PDF 可加 page。普通场景省略 reading。[判断方法](source-display.md)。 |
| `atmosphere` | 整期选 mist 或 particles，默认 particles。 |
| `props` | 本站独立的辅助物件。每件有 asset、motif、slot（left、right 或 behind），摄影机位决定尺寸、朝向和景深。 |
| `entrances` | 按先后列 {target,cue,offset}。subject 标记本站最早的口播揭示点，相机按该词点倒推行程并到站同步起折；文书的 caption 随封面一起读。独立名牌的 caption 与各个 props 的素材 ID 分别对应后续出场，offset 以该条字幕开始后的秒数计，可在同一句里错开。 |
| `performance` | 按整段主动作填写主体与起落点，一段变化可跨多条字幕。起止、读数与承印方式见[词点与动作字段](spoken-beats.md)。 |
| `identity` | 每站主物的实际造型名称。跨站只使用一次，开场若有主体也给 identity、asset、motif。 |
| `figures` | 开场和每一站独立的 AI 无脸人物组。有 asset、motif（人物的角色与动作）、slot（left/right/behind）、cue、word、offset（人物响应时刻）。放在主体侧后或脚旁。 |
| `hook.overview` | `summary` 写整段 SRT 的事件及关系，`title` 写可印的主题短标题，可配 `subtitle`。 `keywords` 选 1–3 条，每条有 `text` 与全文字幕 `cue`。 `lead` 写超大题材淡印的 `asset`、`motif`。 `details` 可选 0–2 条，每条有独立 `asset`、`motif`，真实照片另填 `photo`。画面分区、比例与资料照片字段见[开场排版](opening-layout.md)。全片各素材只用一次。 |
| `near`、`side`、`far` | 每项均有 `motif` 与 `asset`。画面角色分别为近处地面印记、侧后离地印花、远处剪影或线稿。四层在同一站各用独立 ID。命名用英文字母、数字、下划线或连字符，每个 ID 对应 `art/<id>.png`。 |
| `size`、`fps` | 可选，默认 1920×1080、30 fps。竖版可填 `[1080,1920]`。 |

## 已固化的空间关系

档案沿用定稿的斜置封面、层叠内页、页签和字面。人物姓名印在有前后两片的桌牌上，下边贴地，前片围绕底边翻起、后片展开支撑。每站都要有近处地印、错开主体的侧后层、离地远层。室外用有轮廓的景片，桌面用折架承印，室内用不同深度的棚壁和侧衬。以完成景深和打光后的实际机位判断印色；阅读时仍须看得出相应的树影、街区、图表或设备轮廓。

镜头、纸材、网格与灯沿用同一套运行时。前一站读完开始合盖，同一时刻摄影机向下一站侧移前穿，抵达下一处阅读机位并听到对应词时，主体和局部柔光才同步启动。阅读时继续向前微移。姓名、节目名及辅助物件依其字幕词点，按导演写下的实际词点起折。局部光保持至片尾。成片随包快门为 3 次采样、0.6 帧曝光。

## 文件归属

`prepare.py` 生成片根的 `scene.mjs`、`direction/content.json`、`direction/board.json` 与 `input/` 中的同版声字。美术按 direction/art-brief.json 的 ID 生成并登记来源，排字负责 SRT 原词及有出处的页内信息。登记脚本写入 `art/`，每件资产只有一位负责人。影片读取逐件资产，主物真实受光，焦外线稿分别落在不同深度。右上角等屏幕位置没有额外文案入口。源文涉及推测时由导演向创作者说明事实问题。

`render.py --production` 要求已建片的正式入口。导出前复算原声和字幕的摘要并核对冻结入口；正式画幅、帧率和快门从清单及母版读取。合成检查复用实际导出的画框。基于实体能见度的检查能指出缺层与遮挡，题材匹配和审美由岗位自查及创作者观看判断。

同站接力阅读时，把先展开的主体纸件留在后面，数据牌、证据页按出现顺序留各自更靠近机位的空间。模板用实体与翻折扫过的范围隔开纸件，画面上允许边缘轻遮，原文到实质词再接手焦点。
