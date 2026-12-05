# 口播动效

给一段讲话配上文字、图解和动作，让画面跟到说话的那一拍。《绿化，看见品质》左边是原片，右边是同一时刻的成片。点动图看完整的 60 秒静音对比。

[![左边是讲解者，右边把她讲的园林布局画了出来](../examples/gallery/greening-compare.gif)](../examples/gallery/greening-compare.mp4)

## 两个能自己改的工程

| 《AI 提效》· 纸张交接 | 《通用智能体项目制·实操》· 四层抽屉 |
| --- | --- |
| [![纸张依次交给审稿人](../examples/gallery/paper-handoff.gif)](../examples/creator/ai-efficiency/preview.mp4) | [![说到哪一层，哪一层抽屉就推出](../examples/gallery/drawers.gif)](../examples/creator/project-practice/preview.mp4) |
| [打开纸张工程](../examples/creator/ai-efficiency/README.md) | [打开抽屉工程](../examples/creator/project-practice/README.md) |

下载仓库后，双击任一工程里的 `index.html`，点击“换材”看另一版。给 Agent 自己的口播原片和对应字幕（SRT），指出想讲清的那句话，就能拿到跟原声对齐的镜段和可以继续改的工程。只有字幕时，也可以先看画面方案。

## 开始制作

在仓库根目录运行第一行启用本流程。首次做真人抠像和视频导出时，运行第二行准备工具。

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

用 Agent 打开项目并告诉它，例如“讲到审稿时，把三张纸依次递过去。保留我的原声，先给我看这一段。”

先决定哪句话留真人、哪句话用图解，再做素材、排动作，按需要配声。一位 Agent 可以连贯做完整段，多人合作时沿用同一份原声和时间表。平面的字和图可用浏览器画布，立体场景可用 Three.js，最后用 FFmpeg 导出。[口播画面设计](skills/am-plan-talk/SKILL.md) · [动效素材制作](skills/am-build-motion-assets/SKILL.md) · [动效制作](skills/am-animate-talk/SKILL.md) · [动效配声](skills/am-sound-motion/SKILL.md)

[导出视频的命令](BACKENDS.md) · [Agent 分工说明](AGENTS.md)

![从口播和字幕开始，到交回动画和可改工程](../docs/flows/talk-motion.png)
