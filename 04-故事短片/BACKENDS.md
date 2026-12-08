# 用自己的工作目录制作

作者在 Mac 上用 AGY（Antigravity）完成了这套流程。整集约 10–12 小时，一次实际消耗约为 Gemini Ultra 5x 周额度的 50%。工作单使用 POSIX 文件锁。导演、各岗位作者和每轮独审须能在同一工作区使用各自的真实会话。Claude Code、WorkBuddy 等宿主的接入步骤见[宿主接入说明](HOSTS.md)。Linux 上由使用者的编程 Agent 适配依赖、检查独立会话和工作目录。Windows 上也由编程 Agent 负责，可在 WSL 的 Linux 文件系统运行工具。下方的安装命令用于 macOS。

## 准备与先试

安装 Python 3.11 或更新版本、Blender、FFmpeg（含 ffprobe）、fontconfig 和 whisper.cpp。双语烧录会检查合法安装的苹方-简常规体（PingFang SC Regular）。其他 POSIX 系统若沿用这一版烧录工具，也须有该字体并可由 fontconfig 找到。首次实声识别需要使用者自行准备 whisper.cpp 兼容中文的多语言模型。模型路径通过参数传入。以下命令从总仓根运行，先列岗位和检查工具，再决定是否开一集。

```sh
node scripts/workflows.mjs show story-film
node scripts/workflows.mjs enable story-film
cd 04-故事短片
brew install python ffmpeg fontconfig whisper-cpp icu4c
brew install --cask blender
python3 -m venv .venv
source .venv/bin/activate
python -m pip install Pillow numpy scipy
export PATH="/Applications/Blender.app/Contents/MacOS:$PATH"
python tools/blender-capability/stage_handoff.py --help
python tools/blender-capability/render_voice.py --list-voices
```

在本流程目录、已启用上面的 Python 环境后，可用随仓的小工程验证派工、分场返修和独审交片。它只在临时目录制造测试素材。把 Blender 加入 PATH 或将 `AGENT_MOTION_BLENDER` 指向可执行文件，并确认 FFmpeg、ffprobe、fontconfig 和所需字体可用。缺少 Blender 时，测试结果会标出跳过的真实渲染项。

```sh
python -B -m unittest discover -s tools/blender-capability/tests -v
```

把下面的新集名替换成自己选的名字。第二次继续同一集时直接查看状态，保留原制作记录和回执。模板用于填写本期的实际内容。

```sh
python tools/blender-capability/init_episode.py episodes/my-story
python tools/blender-capability/stage_handoff.py episodes/my-story status
```

## 从一个真实子任务开始

总导演先向创作者说明整轮时间和额度。确认开工后，导演先开独立的简报作者会话。让作者从本流程根目录运行 `python3 tools/blender-capability/story_host.py whoami`，把实际返回的 actor 值交给导演登记。`$WRITER` 代表简报作者返回的 actor 值，`$ATTEMPT` 取自导演运行 `start` 得到的工作单。将阶段、岗位和工作单交给同一位作者。执行者进入自己的会话，用 `run` 执行该环命令，命令的当前目录是这集的文件夹。影片、声音和模型接口只在获得对应委托后启动。独立审者用另一真实会话开文件、逐项给结论。

```sh
python tools/blender-capability/stage_handoff.py episodes/my-story start brief --actor "$WRITER"
```

执行者写 `writing/v1/brief.md`（首行为 `<!-- story-brief-v2 -->`）和 `writing/v1/evidence.md`。首份简报的工作单由作者在自己的会话里交件。

```sh
python tools/blender-capability/stage_handoff.py episodes/my-story submit brief --actor "$WRITER" --attempt "$ATTEMPT" --output brief=writing/v1/brief.md --output evidence=writing/v1/evidence.md
```

分场合作时，由导演用 `packet` 取出各作者所领场段的分镜、字幕和接点。独审退回后，导演可以给符合条件的原会话开新轮次，重审另开会话。[范围填写与续修命令](tools/blender-capability/production-handoff.md)

随后由导演用 `review` 将已交文件和摘要派给另一个真实会话；该审者按 `observations` 记录每份文件的位置与所见，填实际轮次、阶段、审者和决定，用 `decide` 签审。简报通过，项目内写稿者在同目录交 `script.md`、`sources.md`、`handoff.md`。请保留输入和定稿版号。稿件独审后交创作者确认，在 `PRODUCTION.md` 的「旁白原稿创作者确认」记下实际答复与本版回执。[各工序交件键](tools/blender-capability/stage_contracts.py) · [工作单、多人分场和审查报告示例](tools/blender-capability/production-handoff.md)

## 录音、字幕和镜头

- **声音**可以用获准的真人录音。选择合成时，由使用者在本机配置 `MINIMAX_API_KEY`，实际合成按服务账户计费。入口采用 MiniMax Speech `speech-2.8-hd`，每集锁定同一音色并支持分段情绪与局部复用。获取机器上可用的参数用 `python tools/blender-capability/render_voice.py --help`。
- **字幕**用 `align.py` 将冻结原稿对齐真实整轨，第一次传入 `--model`，保留这一版的音轨、识别依据与对齐记录。仅换同版的双语排版时可复用这些词窗。
- **画面**在 Blender 里实际搭建、排戏、接摄影机。制作岗位按本集分镜写本集的建景、表演与相机文件。仓内工具负责核对和运行它们。新集按场段保存源工程，跨场接点分别链接前后场用于换景的几何集合。所有段共享主相机。摄影预演和正式底片分开保存原始帧，改动后可按实际依赖分别复用。[建分场工程与正式出片](tools/blender-capability/production-handoff.md#分场工程与局部重渲)
- **最终合装**由 `camera_exposure.py` 绑定摄影源与正式干净底片，用 `bilingual_captions.py` 烧入双语字幕并合上原声。全片独审通过后，用 `deliver_reviewed_cut.py` 交付真实 MP4 和版本回执。[完整渲染与交付命令](templates/production.md#摄影运动模糊和双语字幕)

声音与对齐各自在对应岗位的有效工作单下运行。以下命令在本包根目录执行，请把 `$VOICE_AUTHOR`、`$ALIGN_AUTHOR` 设为两位作者实际返回的 actor 值。`$ATTEMPT` 分别取对应环节的工作单号，`$WHISPER_MODEL` 指向本机已有的多语言识别模型。

```sh
studio="$PWD"
tool="$studio/tools/blender-capability"
python "$tool/stage_handoff.py" episodes/my-story run voice --actor "$VOICE_AUTHOR" --attempt "$ATTEMPT" -- python "$tool/render_voice.py" --script writing/v1/script.md --out sound/voice-v1
python "$tool/stage_handoff.py" episodes/my-story run alignment --actor "$ALIGN_AUTHOR" --attempt "$ATTEMPT" -- python "$tool/align.py" --script writing/v1/script.md --audio sound/voice-v1/voice.wav --model "$WHISPER_MODEL" --observations sound/voice-v1/token-observations.json --out sound/alignment-v1
```

按需在各岗位的工作单下调用渲染工具。交接中使用的临时令牌和会话身份由宿主与派工器提供。只查看现有阶段用 `status`，它会列出阻止当前环节继续的前置条件。[制作规则与岗位入口](AGENTS.md)
