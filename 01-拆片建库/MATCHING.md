# 记录一句话为什么配这个画面

拆片、入库和口播画面设计共用 [表达任务词表](match-tasks.json)。选择观众必须看懂的主要任务。并列的清单是列举，有先后依赖才是流程。比较要写清共同维度，涉及数字要保留单位和数值条件。提到数字的引语仍可能是引用。

## 拆片记录

在使用者自己的工作区，为每个完整设计存一条 `pairing-analysis.jsonl`。填写以下字段，保留可回查的原片入口。

| 字段 | 填什么 |
| --- | --- |
| `status` | `ready` 或 `missing`。缺可核的口播时写“搭配分析缺失，不能被自动匹配”，说明原因。 |
| `source` | 源片和同版原声、字幕或听写的版本与指纹、真实原话、字幕号、原片绝对毫秒、起止帧及前后句。出帧不包含。没有字幕号时给核实的音频区间。 |
| `speech` | 主任务和辅助任务、对象及数量、关系、原样数值、单位和条件。 |
| `picture` | 手法、时间线、画面表达的证据或变化、事件列表及入场、停留、回切。每个事件写触发原词和可见事件、可查的画面帧。词点只有句级证据时留在原句窗，禁止均分成词级时间。 |
| `why`、`conditions`、`avoid_when` | 为什么这个动作能让观众看懂关系。适用和失效的对象数、文字长度、单位、语气、画幅、读字时长及前后接缝。 |

有字幕或能听到原话时，回看画面并把原话与事件逐项对读。仅有原声时可沿用本机 `whisper-cli` 和已有多语权重，选择原片语种，转写后回听校正。已有独立稿可再做词级对齐。[既有本机识别说明](../04-故事短片/BACKENDS.md)

用作者实际定稿制作的模板要用同版口播和画面核证。新写的公开练习单独注明。第三方参考视频、原话、截图、逐帧记录和复刻工程留在私有侧。公用模板只能指向已获准分发的证据。

## 入库字段

完整例子见 [圆环清单](examples/pulse-card/manifest.json)、[对照清单](examples/split-compare/manifest.json) 和 [数字清单](examples/number-card/manifest.json)。

- `match.schema_version` 当前为 `1`。`evidence` 指明 `kind`（`authored_demo`、`author_final` 或私有的 `reference`）、`visibility`、可定位的 `reference`、`source_version`、`cue_ids`、`spoken_text`、`start_ms/end_ms` 及 `observed_structure`。结构含 `object_count`、词表中的 `relation` 和 `values`，每项的 `text`、`unit` 保留原写法。无单位用空字符串。未找到原字幕号可用空列表，仍须有核实过的原话和窗。
- `profiles` 内每条有稳定 `id`、一个 `task`、`method`、`why`、`events`、`conditions`、`slot_mapping`、`capabilities` 和 `avoid_when`。词点中的 `cue_phrase` 必须确实在 `spoken_text`，并与可见 `event` 相连。`evidence_precision` 为 `cue_window` 时没有词级偏移。标 `audio` 或 `word_alignment` 时填本证据窗内的 `offset_ms`。
- `conditions` 的 `objects`、`value_count`、`duration_ms` 是 [最小, 最大] 闭区间。`preferred_duration_ms` 在范围内。`relation`、`tones` 和 `capabilities` 用词表。`unit` 可选 `none`、`required`、`either`。`aspects` 用约分后的宽高比。`slot_max_chars` 对应每个映射槽位的可见字符串长度，按 NFC 计数，换材后还要查字宽。`slot_mapping` 从实际槽名映射到查询里的内容角色，比如 `title: focus_text`。已知工程有不能替换的文字或语义时，用 `fixed_content` 按角色声明必要值，例如 `{"framework":"PDSA"}`。
- 默认运行条件为 `portable`。受限工程可以在 profile 的 `runtime` 声明已核对的环境。调用方可明确传 `--runtime apple-silicon` 或 `--runtime private-external`。匹配过程不执行这些工程，也不自动安装它们。已公开的外部工程可用 `project_layout: root` 按既有相对目录登记。清单逐个列出仅为该工程所需的文件。
- 新 `add` 必须通过 `match` 校验。旧库中已存在的无匹配记录版本仍可列出和手动使用。自动匹配报告 `missing_match`。补分析后用新版本登记。

## 让口播 Agent 查库

先读完整 SRT 和前后句。每段给出主任务、对象数、关系、量值和单位、时长、画幅、语气、必须满足的画面能力和真正要上屏的文字。用 `match --query FILE` 检索单段，用 `plan --srt FILE --aspect 16:9 --annotations FILE` 批量规划。只启用口播岗位就能运行仓内工具。`match` 要选择来源，`plan` 可完全不查库。

| 本次委托 | 给 `plan` 的附加参数 | 结果 |
| --- | --- | --- |
| 独立口播 | 无 | `make`，自行设计或留真人 |
| 只查参考 | `--bundled` 或 `--library DIR`，两者可并用 | `matches` 只列候选，仍在口播内做 |
| 选用合适的模板 | 来源参数加 `--use-templates` | 选可用版本，再核风格与接点 |
| 指定一个版本 | 来源参数加 `--template pulse-card@1.1.0 --cue 1` | 只核这一段这一版。缺失或不符给 `review`，不换版 |
| 同意规划补镜 | `--plan-inserts`，可与自动套用组合 | 可演且条件相符时才给 `planning_only`，不发单 |

参数作用于整次查询。只给某句授权就用 `--cue` 或单独的标注文件限定时窗。`--template` 可用一组连续句标注替代单句。老库缺匹配记录时可用 `list` 核对后按指定版本手动 `instantiate`。只有明确委托制作才开实例。

单条查询示例。

```json
{
  "text": "请记住「下一站」。",
  "task": "emphasis",
  "relation": "single",
  "object_count": 1,
  "values": [],
  "aspect": "16:9",
  "duration_ms": 2200,
  "tone": "neutral",
  "content": {"focus_text": "下一站"},
  "requires": ["editable_text"]
}
```

批量的 `--annotations` 形如 `{"srt_sha256":"…","segments":[…]}`。每项沿用上面除 `text/aspect/duration_ms` 外的字段，再填真实 `cue_ids`。工具从 SRT 重取原句、画幅参数和时窗。每组编号按原片顺序排列，可选连续多句。局部返修可以只传受影响的组。允许规划补镜时，`scene` 可以写 `subject/action/result` 作为交给生成规划的正面证据。需要现做的明确理由写 `maker_reason`。只有演示和少量表达清楚的句子才适合直接用 `--srt` 的本地规则。遇到 `needs_context` 由宿主 Agent 读前后句补标，禁止猜单位、出处、时长或画幅。

结果给 `matches`（版本、匹配的原因、替换值）、`rejected`（逐项拒绝理由）和 `catalog_errors`。先查库是否可读。再按任务、关系、数量、单位、槽位、画幅、时长、语气和可编辑性筛选。同 ID 留满足条件的最新版，再按离理想时长的距离、时窗宽度、可用画幅及语气数量、稳定 ID 排序。最终核对语义和前后接景。获准采用后将 `id/version` 和 `slots` 交给 `am-use-template`，按结果的 `origin` 从该库建独立实例。

旧命令 `route` 保留原有组合预演和字段，标明 `suggestions_only`。它的 `template` 和 `generate` 是候选做法，不能据此换材或发单。新口播用 `plan` 单独表达范围。选择 H3 时用 4–15 秒时窗，保留精确数字、出处或严格词点的画面在本期做。[五句对照练习](../examples/series/README.md)
