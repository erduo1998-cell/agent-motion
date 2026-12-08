# 一环怎样交给下一环

导演先为本轮执行和独审各取一个未用过的子任务名称。运行下表阶段的 `start`，成功才创建同名的新执行子 Agent，把返回的整张工作单交给它。单上有本轮 ID、应加载的 Skill、前置回执以及各文件的路径和指纹。失败就停在报错的岗位。项目调度使用真实子任务的完整路径或 UUID，导演核对运行时返回的身份；执行者和审者各自在自己的任务中交件、签审。工具记录 Codex 或 Antigravity 运行环境给出的会话 ID，并核对导演、执行和审查确为不同会话；沿用同一个会话改名会被拦住。导演不能替两方填写结论。

工作单里的阶段、执行 Skill、独审 Skill、要看的文件和接手人，对照项目的[唯一流程表](../../AGENTS.md#一集由谁接手)。命令校验的前置阶段和交件键来自[岗位交件定义](stage_contracts.py)。旁白原稿 `script` 独审通过后，须先发创作者确认并在当集 `PRODUCTION.md` 写明 `### 旁白原稿创作者确认`（绑定本版 `script` 轮次或回执）后，`start voice` 才放行。分场与分镜收件时，导演依[内容判断方法](../../skills/am-direct-story/SKILL.md)核全篇，把当集制作记录中的意见定位随独审任务发出。

资产清单为 JSON，以 `items` 逐项列出 `id`、可编辑 `source`、试用图或视频 `preview`，关联文件列入 `files`。`look-dev`（材质与氛围）清单除上述项外，须填 `benchmark_ref`（指向 `assets/benchmarks/lookdev-standard-v1/README.md`）、`weather_moods`（逐段情绪对应的天气云层、主光与雾气氛围方案），且每个 SET 须交打包贴图的 `.blend` 以及 `preview`（建立景）、`closeup`（材质特写）、`atmosphere`（天空云层与远景雾气氛围）三类渲染图；`submit look-dev` 时由 `check_lookdev.py` 自动扫工程与试拍曝光，独立材质审者在审查 JSON 填齐 `lookdev_audit` 四项标杆对照结论。材质环通过后，总导演须亲眼查验材质特写与氛围图、在 `PRODUCTION.md` 写明 `### 材质与氛围定调核阅`，**并将每场 1–2 张 1080p 定帧放入 `episodes/<slug>/review/stills/` 发给创作者点击审看，经创作者确认（或开场明确免停授权）并写明 `### 场景与材质定帧创作者确认` 后，`start acting` 才放行**。`set-art`、`look-dev`、`acting`、`camera` 均支持以 `start STAGE --actor 统筹 --contributor 协作者A --contributor 协作者B --contributor-plan 集内计划路径` 开启多 Agent 集群并行执行（同一轮次的多个已登记 `--contributor` 可同时并发调用 `stage_handoff.py run`，互不锁死，同时仍保证所有运行结束前无法误提交或换版）。人物清单另给 `style`，沿用制作记录中的画法；纯物件集核授权并交空清单。资产审者按每个 SET 或角色分别在源文件和试用画面上定位。实演清单用 `files` 列全当版制作记录中的场内工程与固定预演。采用真人原声时，声音审者在独审 JSON 中以 `human_source` 登记 `speaker`、`provenance` 和集内原件的 `recording` 路径。摄影工作单的执行者对应制作记录的「运镜导演」，沿用中文署名时另填「运镜导演 Agent」的实际任务路径。

已审分镜标有「先试」时，导演把对应拍号、帧窗及成功时要看见的变化随相关资产和实演工作单发送。当轮作者在现有试用或预演中兑现并留下位置，做法见[场内实演记录](../../templates/production.md#场内实演交摄影)。场景先试通路和器物，人物先试必要姿态及接触，实演再把全过程串起来。

## 实际派工

以下以摄影为例，从项目根运行。先用未使用过的名字登记拟派子 Agent，得到工作单后才创建该子任务。运行时给出的名字须与工作单一致。并行执行时，为每位 `--contributor` 在本集的 JSON 计划中指定 `scope`（SET、拍号或全片帧窗）和 `outputs`（相对于本集的必交文件清单）。按轮次分目录，文件路径各自独占。统筹单独写合并工程或清单。协作者同样不能担任审者。

```sh
python3 tools/blender-capability/stage_handoff.py episodes/SLUG start camera --actor /root/camera_v1
```

例如 Antigravity 的 `camera/v1/contributors.json`：

```json
{
  "/agy/camera_s1": {"scope": "S1 与首接点 f1–420", "outputs": ["camera/v1/parts/s1.py"]},
  "/agy/camera_s2": {"scope": "S2 f421–840", "outputs": ["camera/v1/parts/s2.py"]}
}
```

```sh
python3 tools/blender-capability/stage_handoff.py episodes/SLUG start camera --actor /agy/camera_v1 --contributor /agy/camera_s1 --contributor /agy/camera_s2 --contributor-plan camera/v1/contributors.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor /agy/camera_s1 --attempt ATTEMPT --complete -- python3 src/build_camera_s1.py
```

协作者在自己的实际会话里，用 `run --complete` 执行产出或验收本份交件的最后一条命令。命令成功且必交文件齐全才登记文件指纹，之后再次运行须重新完成本份交件。统筹完成实际合并后用 `submit` 交件。阶段门禁会重核所有协作者完成状态和文件指纹。失败可由原会话重试；原会话无法恢复时，导演运行 `replace-contributor STAGE --actor 旧协作者 --replacement 新协作者 --attempt 当前轮次`，然后派发返回的同一份工作，其他已完成的份额继续沿用。已签的历史轮次可继续核验，旧式多协作者工作单仍在制作时须按新计划换轮次。

摄影作者先按已审路线搭主相机，生成全片 1× 静音预演。两份预演用同一机位、灯光、材质、快门和实声时钟。预演入口会自动以轻量非光追模式快速出 540×960 预演（保留 `master.blend` 原封不动的全光追设置供最终 1080p 合装）。局部返修时可传 `--reuse-preview camera/vPrev/preview.mp4 --changed-ranges "起帧-终帧,..."` 申请复用。同一份工程可直接复用。改主机位的位置或旋转关键帧时，从上轮原件生成新版，按下面的返修命令走。工程里的任意其他手改照常全渲。下面的 ATTEMPT、场景名、工程和字幕输入路径换为工作单与本集实际值。`run` 的工作目录是本集目录；任何下游命令严禁写入上游目录文件。实演提交时由 `check_acting_motion.py` 自动拦截可见 `CONSTANT` 阶梯跳变关键帧。

```sh
studio="$PWD"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor /root/camera_v1 --attempt ATTEMPT -- blender -b -P src/build_camera.py
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor /root/camera_v1 --attempt ATTEMPT -- blender -b camera/master.blend -S 主摄影 --python-exit-code 1 -P "$studio/tools/blender-capability/camera_exposure.py" -- --render-preview "$studio/episodes/SLUG/camera/preview.mp4"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor /root/camera_v1 --attempt ATTEMPT -- python3 "$studio/tools/blender-capability/bilingual_captions.py" --camera-preview --srt sound/alignment/narration.srt --alignment sound/alignment/alignment.json --beats captions/beats.json --video camera/preview.mp4 --output camera/preview-bilingual.mp4 --srt-out camera/display.srt --receipt camera/preview-burn.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG submit camera --actor /root/camera_v1 --attempt ATTEMPT --output blend=camera/master.blend --output preview=camera/preview.mp4 --output caption_preview=camera/preview-bilingual.mp4 --output captions=camera/display.srt --output burn=camera/preview-burn.json --output oner=camera/oner.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG review camera --actor /root/camera_review_v1 --attempt ATTEMPT
```

### 返修一个摄影关键帧

假设上一轮已保存于 `camera/v1/`，要修主机位在第 80 帧的横向位置，分量 0 表示 X 轴，值按 Blender 工程单位填写。先把示例场景、帧号和值换为本轮任务。命令会保留旧工程，并保存新的可编辑工程和全片预演。

```sh
studio="$PWD"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor /root/camera_v2 --attempt ATTEMPT -- blender -b --factory-startup --disable-autoexec camera/v1/master.blend -S 主摄影 --python-exit-code 1 -P "$studio/tools/blender-capability/camera_exposure.py" -- --render-preview camera/v2/preview.mp4 --reuse-preview camera/v1/preview.mp4 --changed-ranges 80 --repair-key location,0,80,3.0 --save-revision camera/v2/master.blend
```

使用已有的位置、欧拉旋转或四元数旋转关键帧，依次填写 `location`、`rotation_euler` 或 `rotation_quaternion`、分量序号、帧号、新值。工具比对改前改后的整条曲线，把相邻插值、变化的自动手柄和快门两侧都计入实际补渲段。旧预演、回执和基线工程要保存在本集里直到交付。工作单从新版工程重新测主相机、重新烧录双语预演。独审会重新解码新旧两片，核对所有沿用帧的画面指纹。共享动作、时序驱动、旧版回执或来源对不上时，全片重渲并登记原因。`src/build_camera*.py` 是各集作者创作的搭建脚本，只有已经交付这类脚本的集才运行相应示例，直接搭景的集打开现有摄影工程即可。

字幕需要句内拆拍时，预演和正式烧录传同一份 `--observations` 实声词窗。运行 `review` 成功后，独立摄影审者按[全片交接](../../templates/production.md#全片交接)用干净预演建立并封存全量动作表，再用双语预演核叠字效果。将以下示意值换成本版帧号和所见。示例假设全片 3600 帧。发现迷向、漏演、规模失真或字幕裁挡时以 `fail` 退回对应岗位；通过后才开放正式曝光。

```json
{
  "stage": "camera",
  "attempt": "工作单本轮 ID",
  "reviewer": "/root/camera_review_v1",
  "decision": "pass",
  "worker_host": "审查工作单上的 worker_host",
  "reviewer_host": "当前独审子任务的 CODEX_THREAD_ID",
  "submission_sha256": "审查工作单上的 submission_sha256",
  "preview_review": {
    "viewed_frames": [0, 3600],
    "route": "起幅到揭示，在哪些帧仍能跟住同一个方向参照",
    "action_visibility": "哪几帧清楚出现了原句所指的规模、主体或接触变化",
    "motion_and_transitions": "运行 check_acting_motion.py --scan-video 复核全片硬切雷达，在哪些帧验证了连续动作流畅度、灯光柔和渐变与折纸摊平折起转场（无生硬跳切或卡顿）",
    "caption_and_labels": "在哪些帧同时读完字幕和场内标注，看到了谁或什么"
  },
  "observations": [
    {"file": "camera/master.blend", "at": "场景或构图点及帧号", "observed": "实际打开工程所见"},
    {"file": "camera/preview.mp4", "at": "原速起止帧", "observed": "收起口播字幕后，看清的主体、路线与动作"},
    {"file": "camera/preview-bilingual.mp4", "at": "字幕与标注交会的帧窗", "observed": "带字行进时主读对象及明暗"},
    {"file": "camera/display.srt", "at": "对应句窗", "observed": "画面与当句双语的对应"},
    {"file": "camera/preview-burn.json", "at": "对应输入与输出", "observed": "本次排版版本和预演范围"},
    {"file": "camera/oner.json", "at": "对应机位和区间", "observed": "与主镜实际对照的结果"}
  ]
}
```

```sh
python3 tools/blender-capability/stage_handoff.py episodes/SLUG decide camera --actor /root/camera_review_v1 --attempt ATTEMPT --result pass --report review/camera-v1.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG start assembly --actor /root/assembly_v1
```

合装作者用自己的新 ATTEMPT 从已审工程[正式曝光与烧录](../../templates/production.md#摄影运动模糊和双语字幕)。交件键为 `blend`、`clean`（正式无字幕底片）、`video`、`captions`、`burn`。正式底片须由同一个已签审的 .blend 曝光，按帧段渲染时，每段都交该工程的曝光凭证，合起来覆盖整片。摄影工程换版后，先重新签审该版预演，再从这份新工程曝光正式全片。前文的跨版局部返修只用于摄影预演。最终独审连看实际交付文件，核渲染和合成引入的差异、失帧、错版、字幕及轨道。

合装审者在自己这轮的审查 JSON 里填各交件的 `observations` 和 `final_review`。后者用 `viewed_frames` 记实际连续看完的全片区间，如 `[0,3600]`；`picture_match` 写正式片与预演同帧的主体、动作或接点，`exposure` 写正式快门与光影的清晰程度，`captions` 写烧录字幕与场面同框时的所见。各给具体帧号。只要正式片仍有看不清或表意不成立处，此轮退件。

多人并行填同一版的审片表时，由负责签审的人按连续帧窗分工，接点两头归同一人。总导演只有在观察冲突、存在具体疑点或创作者要求第二意见时才请另一人重复看同一范围。整片路线始终有一人连贯看过。新版沿用工具判定可继承的实帧观察，在改动和相邻接点补具体结论。

制作命令跑完、生成空白审查表或口头报完成，都停在本环。复用历史资产时，由本轮执行者在开工后核原件、登记本次使用范围，另派审者看现版。不要给越级开工的历史工程倒填通过记录。直接打开 Blender 可用于诊断，正式派工、收件和交片核同版通过回执。

## 退回哪一步

用 `status` 看各环或指定阶段。退件后另派执行者修最早出错的岗位，再起一位新的独立审者。重开已有轮次用 `start STAGE --actor 新执行者 --replace --attempt 被替换轮次`。下游回执会随已审文件或前置回执变化失效。独立的另一资产分支仍可沿用。没有历史回执的旧片可只读诊断；要继续正式制作，先从缺少有效回执的前置环节交真实材料，不能凭现存下游工程补签。

退件时按[项目退回规则](../../AGENTS.md#交接与退回)选最早能修正问题的岗位，给该岗原句、拍号、所见和受影响的接点。
