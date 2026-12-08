# 开场纸面排版

![认可的开场全貌](examples/opening-layout-approved.png)

先通读完整 SRT，在 `hook.overview.summary` 写清这段讲的是哪件事、事情怎么发展。由这个总结写一条短标题，最多另配一条副题。挑 1–3 条对理解整件事有帮助的线索，记下每条对应的全文字幕序号。由整段内容选择超大印图和可选照片。上图提供版式、比例和墨色，图上的人名、文案和照片属于当期。

| 位置 | 排版与信息 |
| --- | --- |
| 上方横跨纸面 | 整期总标题，常用短标题应约占板面宽的三分之二。给长标题等比收字，保持宋体结构。下方压一根很细的线，朱红只占短短一段。 |
| 中央 | 立体口播钩子维持最强的明暗对比，原句紧靠其落位。总标题与钩子各自有阅读位置。 |
| 左侧 | 超大号图，占板宽约四分之一。人物、物件或符号依据全文选，用大轮廓、淡墨和纸纤维。 |
| 右侧 | 1–3 条短线索，行间留空，墨色次于中央口播钩子。 |
| 靠画面下边 | 有合适的资料时放一两幅淡印，照片加简短图说；选用题材线稿时保持余白。 |

从约 45° 看同一张三维纸。超大标题、题材图、关键词与资料照都印在这张纸的实际材质上，接收同一盏灯、纸纤维和透视。景深保留钩子的清晰度，淡印轮廓仍能辨认。镜头下潜到第一站时，总览的墨层逐步退淡，近地、侧后和远处的现场印花按同一段推进渐显。开场两侧保留呼吸感，避免把照片或线索填满纸面。

## 资料照片交件

资料照是事件背景线索。若本段口播要带读一份证据的具体原话，另按[原文带读](source-display.md)安排阅读机位。

在 `story.sources` 登记所查的图说或档案页，在 `hook.overview.details[].photo` 填 `source`（对应 ID）、`file`（照片直链或片根下的 `input/...` 原件）、`caption`（实际地点、年代等简短图说）、`credit`（作者或机构）、`rights`（许可或授权）。从素材原件登记，可按版面先用 `--crop X Y W H` 取合适区域。

```sh
python3 scripts/accept_art.py --episode /project/runs/本期 --asset 照片ID --tool source-photo --source /path/photo.jpg --result '照片直链或 input/原件'
```

定稿示例的两张资料照分别来自国会山与 CES 2025。 [国会山照片及许可](https://commons.wikimedia.org/wiki/File:United_States_Capitol,_Washington_DC1.jpg) · [CES 照片及许可](https://commons.wikimedia.org/wiki/File:Jensen_Huang_-_Nvidia_Keynote_-_CES_2025_Las_Vegas_(1).jpg)
