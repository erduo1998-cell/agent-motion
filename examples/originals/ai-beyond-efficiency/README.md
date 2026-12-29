# 《AI 提效》里的「AI 带来的不一定只有效率」

四种工作快切到一间审稿室，人物散成细粒，眼前的红色 AI 移到画面中央。「带来的」和「不一定只有效率」依次出现，停一会儿，再一起收小。这是《AI 提效》第 25 段正式交片。原片无声，方便放到自己的口播下面。

[![人物散开，红色 AI 移到画心，中文题字出现](preview.gif)](preview.mp4)

[看完整交片 · 21.73 秒](preview.mp4) · [单看题字 · 6.83 秒](title-window.mp4) · [打开改字文件](title.json) · [对照制作时使用的原镜头代码](source/SequenceReviewer.py.txt)

## 想换成自己的话

打开 [title.json](title.json)。把 `mark` 改成新的大字标，把 `brought_by` 和 `efficiency` 改成两行新文案。例如，把「不一定只有效率」改成「更好的作品」，前段的四种工作与审稿室仍按原剪辑播放，后面会重新排出新字。一行尽量写短，保留画面两侧的空间。

`hold_frames` 是整句停住的帧数，默认 75 帧，正好 2.5 秒。`shrink_frames` 是慢慢收小的帧数，默认 60 帧。`final_scale` 是收小后保留的大小，默认 0.77。每秒 30 帧。修改时长后，完整输出会随之变长或变短。

## 在 Mac 上重新出片

在这个案例文件夹里打开终端。需要 Apple Silicon Mac、Homebrew 和 Xcode Command Line Tools。引擎读取本机安装的字体。原作使用 American Typewriter 和华文黑体，可以在 `title.json` 的 `fonts` 里换成本机已有、适合自己作品的字体。三项依次是字体文件、字库编号和大小。

```sh
brew install python ffmpeg pkg-config rust
python3 -m venv .venv
source .venv/bin/activate
python -m pip install Pillow numpy opencv-python-headless
bash ../pdsa-cycle/构建运行时.sh 1440
FF_BACKEND=cpu python render.py --output exports/我的视频.mp4
```

默认导出完整第 25 段，尺寸 1440 × 1080。加上 `--size 4k`，会按原工程的方法放大到交片尺寸 3840 × 2880。也可以只拿题字，或换掉前段与转场背景。

```sh
FF_BACKEND=cpu python render.py --title-only --output exports/只要题字.mp4
FF_BACKEND=cpu python render.py --context 我的前段.mp4 --backdrop 我的背景.png --output exports/换底和前段.mp4
```

前段取开始的 12.9 秒。过渡背景可选静态图片或至少 49 帧的 30 fps 视频。背景上面的人物、风烟、粒子、字标和中文由工程逐层生成。完整仓库中两个案例共用同一个 1440 × 1080 原引擎。第一次编译会下载依赖。

## 每段能改什么

以下从第 0 帧起计数，按定稿的默认时长列出。

| 正式交片帧号 | 画面 | 工程里可以怎么改 |
| --- | --- | --- |
| 0–386 | 四职业快切、审稿室与人物 | [前段视频](素材/前段.mp4)由正式交片截取并等比缩小。可以整段替换。 |
| 387–435 | 人物从审稿室散开，红 AI 开始向中央靠拢 | [背景](素材/无字背景.mp4)由原场景屏蔽题字、人物粒子、风烟与转黑层后单独导出，保留前一镜的房间和旧说明的淡出。在它上面可独立更改[人物图层](素材/人物.png)、散粒运动、扫光字标和转黑。 |
| 436–591 | 红 AI 已到画心，两行题字出现，停留后一起收小 | 画面由本案例的可编辑图层完整渲染。第 439 帧开始显现「带来的」，第 446 帧开始显现下一行。第 456 帧整句落定。 |
| 592–651 | 最后一帧停留两秒 | 完整输出自动延长新题字的最后一帧。只导出题字时不加这两秒。 |

## 这里的工程从哪里来

- [原镜头类](source/SequenceReviewer.py.txt)逐字节取自第 25 段 v2.0.3 归档的 `render_reviewer_camera_revision.py` 第 422–492 行，保留原制作时的上下游调用，供对照。人物 PNG 与该归档内的「无脸人物-双肩完整透明层.png」字节相同。
- [scene.py](scene.py) 从同份原工程抽出 `SequenceReviewer.scene`、人物散粒、风烟和图层绘制。为了能单独运行，把前一镜房间接成可替换的背景，把人物和字标衔接处的位置保留为这一帧的固定摆位。题字、烟和人物粒子仍是分开的图层。
- [lettering.py](lettering.py) 收录这期制作实际用到的字形绘制、印墨颗粒与扫光程序。它从本机字体重新生成字形。系统字体文件由使用者自己的设备提供。
- [render.py](render.py) 是本次公开版新增的导出入口，负责接入上述图层、换片、拼接和检查输出。完整交片预览与题字预览都直接从批准的 4K 原片转码。导出新作品时没有读取这两份预览。

如手里已有归档，可以用 SHA-256 核对。原 4K 交片的校验值是 `796bd3601d8ffa1097c20ca69ea674303c36bbb32cf4a3eba9d62a38ce6423a8`，[原镜头类逐字节节选](source/SequenceReviewer.py.txt)的校验值是 `74de9e2cbfed92db354acdbda13a7e9331ba6b88cecde65a918249eefa767ba0`。

完整预览保留当期交片的前后文。想复用片尾效果，可以直接导出 6.83 秒的题字镜头，接在自己的画面后面。

[用 Studio 制作自己的视频](../../../Studio/README.md) · [把已获授权的设计存成模板](../../../01-拆片建库/README.md) · [返回放映室](../../gallery/README.md)
