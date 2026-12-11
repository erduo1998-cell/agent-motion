# 口播动效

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

一堆模板摆在面前，最难的还是决定一句话该配什么。拆片建库时，已经把原话、画面做了什么和为什么有效一起存进库。给 Agent 一段口播和字幕，它会先看每段是要对比、报数字、讲步骤，还是要观众看到一个具体动作。

能套的会自动选好工程，换成你的内容，再接回同一条原声。库里没有、但适合把动作演出来的，交给 AI 镜头规划。需要读清确切数字、来源，或你的句子需要独特布局时，就在本期做。你可以直接看每段选了什么和为什么。[试五句示例](../examples/series/README.md)

在仓库根目录运行第一行启用本流程。首次做真人抠像和视频导出时，运行第二行准备工具。

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

用 Agent 打开项目并告诉它，例如“讲到检查结果时，把我提到的这一步标出来。保留我的原声，先给我看这一段。”

先决定哪句话留真人、哪句话用图解，再做素材、排动作，按需要配声。一位 Agent 可以连贯做完整段，多人合作时沿用同一份原声和时间表。平面的字和图可用浏览器画布，立体场景可用 Three.js，最后用 FFmpeg 导出。[口播画面设计](skills/am-plan-talk/SKILL.md) · [动效素材制作](skills/am-build-motion-assets/SKILL.md) · [动效制作](skills/am-animate-talk/SKILL.md) · [动效配声](skills/am-sound-motion/SKILL.md)

[制作和预览工具](BACKENDS.md) · [Agent 分工说明](AGENTS.md)

![听原声、查搭法、选画面、接原声](../docs/flows/talk-motion.png)
