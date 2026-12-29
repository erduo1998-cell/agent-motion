# 口播动效

[作品展厅](../README.md) · [看同类样片](../examples/gallery/README.md#口播动效) · [工具与安装](../docs/getting-started.md)

原视频或配音与同版 SRT → 指定时窗的有声镜段和可编辑工程。可独立在本地完成，无需购买生成服务。

打开仓库，把这句话发给 Agent，按需换成你的内容。

> 参考《绿化，看见品质》，只在我讲到布局时从真人切到立体示意图，按原声逐处展示，再切回真人，交这一段和可编辑工程。

给一段讲话配上文字、图解和动作，让画面跟到说话的那一拍。《绿化，看见品质》左边是原片，右边是同一时刻的成片。点动图看完整的 60 秒静音对比。

[![左边是讲解者，右边把她讲的园林布局画了出来](../examples/gallery/greening-compare.gif)](../examples/gallery/greening-compare.mp4)

## 定稿和原工程

下面两例取自作者在 YouTube 视频分析项目里的制作归档。看完定稿后，沿着同一列打开对应的工程文件和用法。

| 《AI 带来的不只是提效》 | 《PDSA 循环》 |
| --- | --- |
| [![《AI 带来的不只是提效》定稿画面](../examples/originals/ai-beyond-efficiency/preview.gif)](../examples/originals/ai-beyond-efficiency/preview.mp4) | [![《PDSA 循环》定稿画面](../examples/originals/pdsa-cycle/preview.gif)](../examples/originals/pdsa-cycle/preview.mp4) |
| [看定稿](../examples/originals/ai-beyond-efficiency/preview.mp4) · [工程文件和用法](../examples/originals/ai-beyond-efficiency/README.md) | [看定稿](../examples/originals/pdsa-cycle/preview.mp4) · [工程文件和用法](../examples/originals/pdsa-cycle/README.md) |

用自己的素材制作时，把口播和对应字幕（SRT）交给 Agent，指出要讲清的那句话。只有字幕时，可以先看画面方案。

## 开始制作

默认按这段话和你的画风现做。Agent 决定哪一拍留真人、哪一拍让图解接过来，做完对照原声检查、修正回切。你可以只交一句，也可以只要方案。

- **只找参考**　“查一下库里有哪些并排比较的做法，只给建议，沿用我的配色现做。”
- **指定模板**　“第一句用 pulse-card 1.1.0，标题换成‘下一站’，其他句不动。”
- **选择组合**　“前两句从库里挑合适的模板套用，第四句只规划补镜，其他句保留真人。”

[用同一份字幕试这些区别](../examples/series/README.md) · [按需使用模板](../01-拆片建库/README.md) · [补一段镜头](../03-AI镜头生成/README.md)

需要点名岗位可运行第一行。首次做真人抠像和视频导出时，直接运行第二行即可，它也会启用四个口播岗位。

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard:talk
```

先决定哪句话留真人、哪句话用图解，再做素材、排动作，按需要配声。一位 Agent 可以连贯做完整段，多人合作时沿用同一份原声和时间表。平面的字和图可用浏览器画布，立体场景可用 Three.js，最后用 FFmpeg 导出。[口播画面设计](skills/am-plan-talk/SKILL.md) · [动效素材制作](skills/am-build-motion-assets/SKILL.md) · [动效制作](skills/am-animate-talk/SKILL.md) · [动效配声](skills/am-sound-motion/SKILL.md)

[制作和预览工具](BACKENDS.md) · [Agent 分工说明](AGENTS.md)

### 可选组合示意

选了模板和补镜时可参考下图。单做口播直接从词点和构图开始。

![听原声、查搭法、选画面、接原声](../docs/flows/talk-motion.png)
