# 一环怎样交给下一环

导演先开独立的岗位会话。作者、协作者和每轮独审分别在自己的会话里运行 `python3 tools/blender-capability/story_host.py whoami`，把返回的 actor 值报给导演。导演在自己的会话登记岗位，派发阶段、轮次、交件位置和上游材料；作者在自己的会话交件，审者在自己的会话签审。同一岗位被退回后可按[退回哪一步](#退回哪一步)续修。各宿主如何开独立会话、如何检验身份，见[宿主接入](../../HOSTS.md)。

工作单里的阶段、执行 Skill、独审 Skill、要看的文件和接手人，对照项目的[唯一流程表](../../AGENTS.md#一集由谁接手)。命令校验的前置阶段和交件键来自[岗位交件定义](stage_contracts.py)。旁白原稿 `script` 独审通过后，须先发创作者确认并在当集 `PRODUCTION.md` 写明 `### 旁白原稿创作者确认`（绑定本版 `script` 轮次或回执）后，`start voice` 才放行。分场与分镜收件时，导演依[内容判断方法](../../skills/am-direct-story/SKILL.md)核全篇，把当集制作记录中的意见定位随独审任务发出。

资产清单为 JSON，以 `items` 逐项列出 `id`、可编辑 `source`、试用图或视频 `preview`，关联文件列入 `files`。`look-dev`（材质与氛围）清单除上述项外，须填 `benchmark_ref`（指向 `assets/benchmarks/lookdev-standard-v1/README.md`）、`weather_moods`（逐段情绪对应的天气云层、主光与雾气氛围方案），且每个 SET 须交打包贴图的 `.blend` 以及 `preview`（建立景）、`closeup`（材质特写）、`atmosphere`（天空云层与远景雾气氛围）三类渲染图；`submit look-dev` 时由 `check_lookdev.py` 自动扫工程与试拍曝光，独立材质审者在审查 JSON 填齐 `lookdev_audit` 四项标杆对照结论。材质环通过后，总导演须亲眼查验材质特写与氛围图、在 `PRODUCTION.md` 写明 `### 材质与氛围定调核阅`，**并将每场 1–2 张 1080p 定帧放入 `episodes/<slug>/review/stills/` 发给创作者点击审看，经创作者确认（或开场明确免停授权）并写明 `### 场景与材质定帧创作者确认` 后，`start acting` 才放行**。`set-art`、`look-dev`、`acting`、`camera` 均支持以 `start STAGE --actor 统筹 --contributor 协作者A --contributor 协作者B --contributor-plan 集内计划路径` 开启多 Agent 集群并行执行（同一轮次的多个已登记 `--contributor` 可同时并发调用 `stage_handoff.py run`，互不锁死，同时仍保证所有运行结束前无法误提交或换版）。人物清单另给 `style`，沿用制作记录中的画法；纯物件集核授权并交空清单。资产审者按每个 SET 或角色分别在源文件和试用画面上定位。实演清单用 `files` 列全当版制作记录中的场内工程与固定预演。采用真人原声时，声音审者在独审 JSON 中以 `human_source` 登记 `speaker`、`provenance` 和集内原件的 `recording` 路径。摄影工作单的执行者对应制作记录的「运镜导演」，沿用中文署名时另填「运镜导演 Agent」的实际任务路径。

已审分镜标有「先试」时，导演把对应拍号、帧窗及成功时要看见的变化随相关资产和实演工作单发送。当轮作者在现有试用或预演中兑现并留下位置，做法见[场内实演记录](../../templates/production.md#场内实演交摄影)。场景先试通路和器物，人物先试必要姿态及接触，实演再把全过程串起来。

## 实际派工

以下命令从本流程根目录运行。把 `SLUG` 换成本集目录名。`$CAMERA`、`$S1_AUTHOR` 和 `$S2_AUTHOR` 分别取摄影统筹和两位场段作者实际返回的 actor 值，`$ATTEMPT` 取 `start` 输出的本环轮次。每位场段作者只负责本场和分给自己的接点。统筹负责合并和全片衔接。

导演先在集内保存 `camera/v1/contributors.json`。下例的两个键分别换成两位作者的实际 actor 值。`scope` 写人能读懂的分工，`sets` 填分镜已有的场号，`outputs` 列此人独自负责的集内交件。按时间派工可填 `"frames": [420, 840]`，第一个数从 0 起算，最后一个数不含在内。场号与时间同时填写时只取两者的交集。示例中的输出路径换成本集真实制作文件。

```json
{
  "第一位作者的实际 actor 值": {"scope": "第一场和接点", "sets": ["S1"], "outputs": ["camera/v1/shots/S1.blend", "camera/v1/shots/S1-S2.blend"]},
  "第二位作者的实际 actor 值": {"scope": "第二场内的机位", "sets": ["S2"], "outputs": ["camera/v1/shots/S2.blend"]}
}
```

```sh
python3 tools/blender-capability/stage_handoff.py episodes/SLUG start camera --actor "$CAMERA" --contributor "$S1_AUTHOR" --contributor "$S2_AUTHOR" --contributor-plan camera/v1/contributors.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG packet camera --actor "$S2_AUTHOR" --attempt "$ATTEMPT"
```

导演用 `packet` 把对应岗位的开工包发给本人。场段作者能看见命中范围的分镜、实声字幕、相关接点及交件路径；实演和摄影还会收到本场已有的构图、动作、实演资料。需要查原件时按包内路径打开。独审收到本轮候选文件与必要的上游来源。`run` 在本集目录运行命令，给子进程的 `XVIDEO_STAGE_PACKET` 指向本人工作包；绑定后本人也可用 `packet` 读取。下面的搭建脚本由本集摄影作者提供，文件名换成本集已有脚本。

```sh
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor "$S1_AUTHOR" --attempt "$ATTEMPT" --complete -- python3 src/build_camera_s1.py
```

协作者在自己的实际会话里，用 `run --complete` 执行产出或验收本份交件的最后一条命令。命令成功且必交文件齐全才登记文件指纹，之后再次运行须重新完成本份交件。统筹完成实际合并后用 `submit` 交件。阶段门禁会重核所有协作者完成状态和文件指纹。失败可由原会话重试；原会话无法恢复时，导演运行 `replace-contributor STAGE --actor 旧协作者 --replacement 新协作者 --attempt 当前轮次`，然后派发返回的同一份工作，其他已完成的份额继续沿用。已签的历史轮次可继续核验，旧式多协作者工作单仍在制作时须按新计划换轮次。

## 分场工程与局部重渲

新集把每场和连接两场的过渡，各存成一个可编辑的 `.blend`。所有段链接同一个主相机对象；某段需要单独运镜时，对链接相机建立 Blender 库覆盖，在该段编辑动画。主工程用 Blender 的剪辑轨按原速直拼，淡变、变速、快门和接点动作都留在段内。各段用全片的帧号，`frame_start` 和 `frame_end` 包含两端，前后接紧，帧率和画幅一致。

给接点指定两个集合名。`join.left` 是前场交出的集合，`join.right` 是后场接入的集合。换景工程挂载两者，前场和后场也各自挂载与它同源的对应集合。集合可来自独立的 Blender 库，通过子集合或集合实例挂载。名称在每个使用它的场景内须唯一。折缝、交换的几何、材质和动作放进集合。灯光、探针、主相机、扬声器留在各场自身。检查也会进入嵌套集合实例。已有 `"join": true` 的主工程继续按前后两场完整源文件的链接校验。

外部素材放在本集内或打进工程。`camera/v1/segments.json` 按成片顺序写源文件和场景名，文件路径相对于这张清单。下例中 `shots/` 位于 `camera/v1/` 里面。

```json
[
  {"blend": "shots/S1.blend", "scene": "S1"},
  {"blend": "shots/S1-S2.blend", "scene": "Fold", "join": {"left": "S1_FoldOut", "right": "S2_FoldIn"}},
  {"blend": "shots/S2.blend", "scene": "S2"}
]
```

摄影作者在本轮工作单中组装主工程，输出全片静音预演。

```sh
studio="$PWD"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor "$CAMERA" --attempt "$ATTEMPT" -- blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$studio/tools/blender-capability/segment_timeline.py" -- camera/v1/segments.json camera/v1/master.blend
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor "$CAMERA" --attempt "$ATTEMPT" -- blender -b --factory-startup --disable-autoexec camera/v1/master.blend -S XVIDEO_MAIN --python-exit-code 1 -P "$studio/tools/blender-capability/camera_exposure.py" -- --render-preview camera/v1/preview.mp4
```

摄影独审通过后，合装作者用本人的 `$ASSEMBLY` 和合装轮次 `$ASSEMBLY_ATTEMPT`，从原样签审的主工程出正式无字幕底片。

```sh
studio="$PWD"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run assembly --actor "$ASSEMBLY" --attempt "$ASSEMBLY_ATTEMPT" -- blender -b --factory-startup --disable-autoexec camera/v1/master.blend -S XVIDEO_MAIN --python-exit-code 1 -P "$studio/tools/blender-capability/camera_exposure.py" -- --render-clean assembly/v1/clean.mp4
```

返修时将改过的源文件和新主工程另存到本轮目录，保留旧版本。工具从本集同岗位已签审或已退件的工作单找原始 PNG，预演与正式底片各用各的规格。每一段分别打开源工程，记录嵌套库、外链贴图和主相机等输入，重新打开核验，编码后再核输入和每一帧。工具按源文件和实际依赖文件的指纹校验。把接点集合另存成独立库，本场灯光另存，本场单独改灯时就能保住接点的缓存。如果灯光和共用几何仍在同一个库，改这个库会使引用它的场和接点都重画。丢了某段缓存，也会重画这一段。摄影另交同一时钟的双语预演、字幕与回执。下方单体示例列有相同的交件键。

| 场里用了什么 | 本轮怎样处理 |
| --- | --- |
| 常规几何节点、本地生成的体积雾、已经内嵌并保存了烘焙结果的节点、静态毛发、无动力粒子、具有有效内嵌烘焙的粒子 | 其他输入和渲染环境一致，原始帧核对通过后可沿用。 |
| 没有有效内嵌烘焙的粒子动力学 | 这段重新计算并出片。在控制台和场段回执的 `reuse_blockers` 可查原因。 |
| 外部磁盘模拟缓存、节点声明了烘焙但工程里缺实际数据、未封存的外部序列 | 先把所需结果烘焙并实际封存到工程，或改成已封存的普通素材，再交件。 |

### 已有预演的集怎样升级

分场预演已通过独审、尚待正式曝光时，先用原来的工具完成本集交付，下一集再升级。已经中途升级的集，请用新工具从摄影环重新出预演并独审，通过后再合装。渲染脚本的文件指纹属于渲染环境，升级后的首次预演和首次正式曝光都要分别重建原始帧缓存。

### 已有单体工程

摄影作者先按已审路线搭主相机，生成全片 1× 静音预演。两份预演用同一机位、灯光、材质、快门和实声时钟。预演入口会自动以轻量非光追模式快速出 540×960 预演（保留 `master.blend` 原封不动的全光追设置供最终 1080p 合装）。局部返修时可传 `--reuse-preview camera/vPrev/preview.mp4 --changed-ranges "起帧-终帧,..."` 申请复用。同一份工程可直接复用。改主机位的位置或旋转关键帧时，从上轮原件生成新版，按下面的返修命令走。工程里的任意其他手改照常全渲。下面的 `$ATTEMPT` 取本轮工作单号。`$CAMERA_REVIEWER` 取本轮新开独审会话的实际 actor 值。场景名、工程和字幕路径换成本集实际值。`run` 的工作目录是本集目录；任何下游命令严禁写入上游目录文件。实演提交时由 `check_acting_motion.py` 自动拦截可见 `CONSTANT` 阶梯跳变关键帧。

```sh
studio="$PWD"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor "$CAMERA" --attempt "$ATTEMPT" -- blender -b -P src/build_camera.py
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor "$CAMERA" --attempt "$ATTEMPT" -- blender -b camera/master.blend -S 主摄影 --python-exit-code 1 -P "$studio/tools/blender-capability/camera_exposure.py" -- --render-preview "$studio/episodes/SLUG/camera/preview.mp4"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor "$CAMERA" --attempt "$ATTEMPT" -- python3 "$studio/tools/blender-capability/bilingual_captions.py" --camera-preview --srt sound/alignment/narration.srt --alignment sound/alignment/alignment.json --beats captions/beats.json --video camera/preview.mp4 --output camera/preview-bilingual.mp4 --srt-out camera/display.srt --receipt camera/preview-burn.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG submit camera --actor "$CAMERA" --attempt "$ATTEMPT" --output blend=camera/master.blend --output preview=camera/preview.mp4 --output caption_preview=camera/preview-bilingual.mp4 --output captions=camera/display.srt --output burn=camera/preview-burn.json --output oner=camera/oner.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG review camera --actor "$CAMERA_REVIEWER" --attempt "$ATTEMPT"
```

### 返修一个摄影关键帧

`$CAMERA_REPAIR` 为本轮返修作者的实际 actor 值。假设上一轮已保存于 `camera/v1/`，要修主机位在第 80 帧的横向位置，分量 0 表示 X 轴，值按 Blender 工程单位填写。先把示例场景、帧号和值换为本轮任务。命令会保留旧工程，并保存新的可编辑工程和全片预演。

```sh
studio="$PWD"
python3 tools/blender-capability/stage_handoff.py episodes/SLUG run camera --actor "$CAMERA_REPAIR" --attempt "$ATTEMPT" -- blender -b --factory-startup --disable-autoexec camera/v1/master.blend -S 主摄影 --python-exit-code 1 -P "$studio/tools/blender-capability/camera_exposure.py" -- --render-preview camera/v2/preview.mp4 --reuse-preview camera/v1/preview.mp4 --changed-ranges 80 --repair-key location,0,80,3.0 --save-revision camera/v2/master.blend
```

使用已有的位置、欧拉旋转或四元数旋转关键帧，依次填写 `location`、`rotation_euler` 或 `rotation_quaternion`、分量序号、帧号、新值。工具比对改前改后的整条曲线，把相邻插值、变化的自动手柄和快门两侧都计入实际补渲段。旧预演、回执和基线工程要保存在本集里直到交付。工作单从新版工程重新测主相机、重新烧录双语预演。独审会重新解码新旧两片，核对所有沿用帧的画面指纹。共享动作、时序驱动、旧版回执或来源对不上时，全片重渲并登记原因。`src/build_camera*.py` 是各集作者创作的搭建脚本，只有已经交付这类脚本的集才运行相应示例，直接搭景的集打开现有摄影工程即可。

字幕需要句内拆拍时，预演和正式烧录传同一份 `--observations` 实声词窗。运行 `review` 成功后，独立摄影审者按[全片交接](../../templates/production.md#全片交接)用干净预演建立并封存全量动作表，再用双语预演核叠字效果。将以下示意值换成本版帧号和所见。示例假设全片 3600 帧。发现迷向、漏演、规模失真或字幕裁挡时以 `fail` 退回对应岗位；通过后才开放正式曝光。

```json
{
  "stage": "camera",
  "attempt": "工作单本轮 ID",
  "reviewer": "本轮摄影独审的实际 actor 值",
  "decision": "pass",
  "worker_host": "审查工作单上的 worker_host",
  "reviewer_host": "独审本人首次通过 run 绑定后工作包中的 reviewer_host",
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
python3 tools/blender-capability/stage_handoff.py episodes/SLUG decide camera --actor "$CAMERA_REVIEWER" --attempt "$ATTEMPT" --result pass --report review/camera-v1.json
python3 tools/blender-capability/stage_handoff.py episodes/SLUG start assembly --actor "$ASSEMBLY"
```

合装作者用自己的新 ATTEMPT 从已审工程[正式曝光与烧录](../../templates/production.md#摄影运动模糊和双语字幕)。交件键为 `blend`、`clean`（正式无字幕底片）、`video`、`captions`、`burn`。正式底片须由同一个已签审的 .blend 曝光，按帧段渲染时，每段都交该工程的曝光凭证，合起来覆盖整片。摄影工程换版后，先重新签审该版预演，再从这份新工程曝光正式全片。分场工程的预演和正式底片各自检查可沿用的帧。已有单体工程的关键帧返修入口用于摄影预演，正式曝光用 `--render-exposed` 与 `--pack-exposed`。最终独审连看实际交付文件，核渲染和合成引入的差异、失帧、错版、字幕及轨道。

合装审者在自己这轮的审查 JSON 里填各交件的 `observations` 和 `final_review`。后者用 `viewed_frames` 记实际连续看完的全片区间，如 `[0,3600]`；`picture_match` 写正式片与预演同帧的主体、动作或接点，`exposure` 写正式快门与光影的清晰程度，`captions` 写烧录字幕与场面同框时的所见。各给具体帧号。只要正式片仍有看不清或表意不成立处，此轮退件。

多人并行填同一版的审片表时，由负责签审的人按连续帧窗分工，接点两头归同一人。总导演只有在观察冲突、存在具体疑点或创作者要求第二意见时才请另一人重复看同一范围。整片路线始终有一人连贯看过。新版沿用工具判定可继承的实帧观察，在改动和相邻接点补具体结论。

制作命令跑完、生成空白审查表或口头报完成，都停在本环。复用历史资产时，由本轮执行者在开工后核原件、登记本次使用范围，另派审者看现版。不要给越级开工的历史工程倒填通过记录。直接打开 Blender 可用于诊断，正式派工、收件和交片核同版通过回执。

## 退回哪一步

用 `status` 查看各环及对应轮次。找到最早能修好问题的岗位。

**本岗位被独审退回。** 原作者继续同一份工作、前置签审未变且导演判断原会话仍适合续修，导演可用 `start STAGE --actor 原作者 --resume-repair 本岗位退件轮次` 开新轮次。多人工作单照常列出 `--contributor` 和 `--contributor-plan`。每位续用的协作者保持原会话、同一职责和场段范围。每轮重审都开新会话。

**后面的独审发现前面漏做了。** 例如摄影独审看见第二场的手没有落到闸槽，复核固定机位也缺这个动作，就退回镜内实演。独审在本轮退件报告的 `observations` 中记录实际打开的文件、所见、要退回的岗位以及影响范围。以下是其中一条观察，示例帧窗从 0 起算，包含 54 和 55。

```json
{"file":"camera/v1/preview.mp4","at":"S2 第 55 帧","observed":"手仍停在闸槽上方，固定机位也没有演到接触。","return_to":"acting","sets":["S2"],"frames":[54,56]}
```

导演核对退件发生时实际使用的已审实演版本。在下面两种做法中选一种。`$ACTING_APPROVED` 是那版实演的已审轮次，`$CAMERA_FAILED` 是摄影独审退件轮次。`$ACTING_AUTHOR` 与 `$NEW_AUTHOR` 分别取原实演作者与新作者在各自会话检测出的 actor 值。示例演示统筹的参数，需要分场派工时把本轮协作者和计划一起列入命令。

```sh
# 原实演作者继续修，给原会话发新工作单
python3 tools/blender-capability/stage_handoff.py episodes/SLUG start acting --actor "$ACTING_AUTHOR" --replace --attempt "$ACTING_APPROVED" --resume-repair "$CAMERA_FAILED"

# 改派新作者，将同一条退件定位交给新会话
python3 tools/blender-capability/stage_handoff.py episodes/SLUG start acting --actor "$NEW_AUTHOR" --replace --attempt "$ACTING_APPROVED" --return-from "$CAMERA_FAILED"
```

工具核对真实退件报告、作者身份及下游实际采用的上游签审版本。旧报告若没填 `return_to`，导演可在 `start` 里选实际涉及的上游岗位。`packet` 会按场号、帧窗或原工作单的文件分工转交意见。未标范围的旧观察作为共有意见保留，整片预演上的观察同样可以送达。上游签审或交件换版后，受影响的下游重新走签审。独立的另一资产分支可继续沿用。没有历史回执的旧片可先只读诊断，正式续作从缺少有效回执的前置环节交真实材料。

退件时按[项目退回规则](../../AGENTS.md#交接与退回)选最早能修正问题的岗位，给该岗原句、拍号、所见和受影响的接点。
