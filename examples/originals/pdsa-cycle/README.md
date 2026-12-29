# 《通用智能体项目制·实操》PDSA 戴明环

讲到“计划、执行、研究、处置”时，四张字母卡依次靠近镜头，再收成一个环。这是当期正式交付的第 12 段 B16。点动图看原镜头，或用下面的工程改字、重新出片。

[![从四张 P、D、S、A 字母卡推近，再展开成金色循环](preview.gif)](preview.mp4)

[播放正式成片节选 · 10.03 秒，含音效](preview.mp4) · [打开原镜头的动画源码](分包工程/B16/template/render.py) · [看原时间线](时间线.json)

## 改哪里

在动画源码里搜索 `PDSA_SPECS`。四项分别控制字母、英文、中文和出现时间。例如，把第一项的 `"zh": "计划"` 改成 `"zh": "试做"`，环上的第一个词就会改变。要改开场标题，搜索“日常实测调优的核心方法”，将同一标题的三处文字一起替换，让阴影、光晕和字面保持对齐。

字母的排位、弧线运镜、合环动作和素材绘制都在同一份源码里。[渲染入口](render.py)会读取镜头、生成每帧画面，再合入这一段原有的音效轨。由此可以直接改做自己的版本。

## 从字幕库套用

这个模板对准作者第 291–294 句。念到英文四步时画面依次推近四张卡，念中文时合成一个环。[获准分发的四句原话](source-cues.srt) · [话画搭配记录](manifest.json) · [实际改字重渲版](previews/replacement.mp4)

它适用于 PDSA 四步闭环、4:3 画面和约 10 秒的字幕窗。仅在 Apple Silicon 原生运行时已准备好时才给匹配命令传 `--runtime apple-silicon`。查询的 `content.framework` 填 `PDSA`，四个中文词对应 `stage_one` 到 `stage_four`。固定的英文词继续准确显示 PDSA。创建实例后，沿下面的方法在实例中构建和出片。

```sh
python3 01-拆片建库/tools/template.py instantiate pdsa-cycle 1.0.0 --bundled --out work/pdsa --set 'plan=试做'
```

上面一行在仓库根目录运行。实例 `render.py` 会从 `instance.json` 读取四个中文槽。直接打开原工程渲染时会沿用定稿配置。

## 在 Mac 上重新导出

在这个样例文件夹里打开终端。以下步骤适用于装有 Apple Silicon、Homebrew 和 Xcode Command Line Tools 的 Mac。Python 使用 ARM64 的 3.11 或更新版本。首次构建会下载 Rust 依赖。

```sh
brew install python ffmpeg pkg-config rust
python3 -m venv .venv
source .venv/bin/activate
python -m pip install Pillow numpy
bash 构建运行时.sh 1440
python render.py --output exports/pdsa.mp4
```

这会输出 1440 × 1080、每秒 30 帧的完整净镜头。改过第一个中文词后，可以只导出第 8 至第 9 秒，快速检查合环时的文字。

```sh
python render.py --sample --output exports/pdsa-edited-sample.mp4
```

按原交付分辨率导出 2880 × 2160 时，构建 4K 渲染器并指定它。每次导出请取一个新文件名。

```sh
bash 构建运行时.sh 4k
python render.py --renderer 运行时/evelyn-motion-4k --output exports/pdsa-4k.mp4
```

默认从 macOS 读取宋体和 SF Mono，工程自带 IBM Plex Mono Light。希望使用制作时选用的 Noto Serif SC，可分别将环境变量 `MEMBER_SERIF_BOLD`、`MEMBER_SERIF_SEMIBOLD`、`MEMBER_SERIF_BLACK` 指向本机相应的字体文件。字体选择会影响字形和宽度。需要在 CPU 上渲染时，在运行导出命令前执行 `export FF_BACKEND=cpu`。

## 和正式交付怎样对应

- 正式 4K 文件带前后各 60 帧的剪辑余量，总共 421 帧。这里的 MP4 是从正式成片第 60 至 360 帧连续截取、等比缩至 960 × 720 的有声预览。公开工程默认重新生成完全相同的 301 帧时间窗。
- 镜头代码取自当期已冻结的 B16 归档。和制作电脑上的原文件比，归档改成了相对路径，并移除制作电脑专用的审片图和启动入口，画面与动作类保留原样。此单镜工程只带本镜头需要的共享函数。构建脚本、引擎源码、适配补丁和锁定版本均附在工程内。[引擎版本记录](引擎/upstream.lock.json)
- 音效使用当期 B16 的混音轨，相关音色均有 CC0 登记。[pbimal](https://freesound.org/people/pbimal/sounds/534094/) · [gristi](https://freesound.org/people/gristi/sounds/562196/) · [AudioPapkin](https://freesound.org/people/AudioPapkin/sounds/511874/) · [Troube](https://freesound.org/people/Troube/sounds/686542/)
- 项目自有材料适用仓库许可。IBM Plex Mono Light 使用 OFL 1.1，ff-tracking 随附的后端使用 MIT 许可，Rust 与 FFmpeg 相关依赖各自适用其许可。编译得到的运行时保存在本机。[字体许可](字体/IBMPlexMono-OFL.txt) · [ff-tracking 许可](引擎/ff-tracking/LICENSE) · [项目许可](../../../LICENSE)

[用 Studio 制作自己的视频](../../../Studio/README.md) · [把已获授权的设计存成模板](../../../01-拆片建库/README.md) · [返回放映室](../../gallery/README.md)
