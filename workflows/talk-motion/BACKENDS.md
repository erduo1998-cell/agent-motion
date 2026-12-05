# 把画面做出来

画面需要文字、线条或图解时，可以直接用浏览器的画布。需要相机绕过物体、物体彼此遮挡时，可以沿用仓内的 Three.js 工具。两种做法都按原声时间画每一帧。把同一秒画两遍，文字和人物应落在同一位置，这样才方便改一句、重算那几秒。

## 打开两套可编辑工程

- [《AI 提效》纸张交接](../../examples/creator/ai-efficiency/README.md)让几份初稿向右交给审稿人。
- [《通用智能体项目制·实操》四层抽屉](../../examples/creator/project-practice/README.md)让抽屉随说话顺序逐个打开。

两个例子都能双击各自的 `index.html` 在浏览器本地播放。拖动进度可查看某一拍。选择“换材”可看同一工程换过文字的效果。在 `content.js` 修改两个版本的文字和关键时间，再刷新。通过仓库自带服务器打开时会加载随仓字体，直接双击时也可使用本机中文字库。时间点由小到大，落在总时长内。

## 导出

使用项目的浏览器和 FFmpeg 环境，运行以下命令。已经有受支持的 Chromium 与 FFmpeg 时，安装仓库锁定的 Node 依赖后也能沿用它们。浏览器可以通过 `BROWSER_EXECUTABLE` 指定，FFmpeg 可以通过 `FFMPEG_PATH` 指定。从仓库根目录运行，输出填一个新的文件名。

```sh
node workflows/talk-motion/tools/render.mjs examples/creator/ai-efficiency/index.html work/draft.mp4
node workflows/talk-motion/tools/render.mjs examples/creator/project-practice/index.html work/drawers.mp4 replacement
```

这个导出器按每秒 24 帧生成上面两个画布工程的静音 H.264 视频。它读取页面上的第一块画布，等待 `film.ready`，按照 `duration`、`setVariant(name)` 与 `renderAt(seconds)` 逐帧绘制。内容较长时注意临时无损帧会占用磁盘空间。一般 Three.js 项目按原工程的渲染器、相机与导出设置交付，检查参与遮挡的物体、透明层和彩色贴图，再把已确认的画面和原声交给声音岗位。

若镜头需要真人，先保留原声、原视频时间轴、人物蒙版与同帧彩色层，确认回切点后再替换对应时窗。样例展示其中一段画面的制作方法。它们可以单独交回剪辑，也可以进入完整口播片的时间线。
