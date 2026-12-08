---
name: am-style-sets
description: 接已审 Blender 布景，按旁白段落调贴图、实际光源、天气和远景，产出创作者可审的定帧。
---

# 材质与氛围

统筹统一质感、天气与光线变化，按场分派独立文件。沿原布景保留尺寸、集合名、折缝、人物通路与道具控制。主体应能看出底色、粗糙、凹凸或磨损随材质变化。把有权使用的外部贴图打包进 .blend。选用物理光照及适宜的色彩管理，室内照明有场内来处，室外用远近地形、空气透视和天气区分层次。时代标注用符合题材的材质与文字。

在清单记录 `benchmark_ref`、逐场 `weather_moods`（set、mood、weather、lighting）及 items。每场交完整源、建立景 preview、材质 closeup、远景 atmosphere；同场天气变化交其余试拍。运行材质检查，独立审者逐场和基准同屏比较，填写材质、天气、背景与标杆所见。导演亲眼查特写与氛围，将每场 1–2 张定帧放入 `review/stills/` 交创作者确认，结合人物回执放行实演。[质感基准](../../assets/benchmarks/lookdev-standard-v1/README.md) · [材质检查](../../tools/blender-capability/check_lookdev.py)

搭好布景后，按本页制作情绪天气、材质特写和远景，并在独审时逐项打开证据。[制作细则](references/guide.md)
