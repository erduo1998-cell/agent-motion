# 先找事件的画面，再交给各机位

导演先读全段 SRT。若这段话的意思取决于真实人物在某时某地做了什么，按 news 或 history 处理。用当事人、事件、日期和地点查原始节目、公司公告、现场报道和通讯社图说。打开原页核对人、时间、地点、动作和照片所拍场合。通用肖像可参考脸形，另一年的新闻照片可参考相机、话筒或记者的肩线。只有同一现场的资料才能支持该场面的具体关系。图源、日期、发布者、页面和可用细节写入 story.sources。只有在旁白展开解读通告的措辞、报告结论或数据口径时，才交场景岗在指定时窗展示原文。背景事实与人物地点的核验只进来源记录。美术岗可依据另列的形貌参考生成人物与物件。

例如口播提到某人在国会山参加闭门问询，可以用报道证实的门外场面，给记者、摄像机和走廊安排独立构件。室内细节缺少依据时，保留门外等候的动作。遇到口播与可靠资料有出入，记录差异，能核实的部分继续，用中性构图处理缺少依据的细节。

## 按空间出图

导演读清该句后先排人物与物件间的关系，再给每件独立 ID。选择需要共同出镜的要素：谁是主体、哪件道具推动动作、哪个环境细节让观众认出地点。保持固定的四层；确有叙事作用的辅助物可另设 props。用 entrances 写各组件出场的字幕和句内偏移。节目访谈的例子见[三站清单](content-example.json)。

建片后每个 ID 都有 direction/art-brief.json 中的工作说明，带本期含义、遮挡、承印面、入镜方向和相邻物。美术为主体、配件、近地印、侧后景和远景分件 AI 生图。同批图集要让每件占据独立的裁切区域。

### 美术岗每批出图

- **固定。** 实际打开[风格参考图](paperstage-style.png)，在每次生图调用中将本地原图作为图像参考输入。按风格原图取朱红磨损漆的明暗、细小掉漆、骨白层纸、暖白基底、纸纤维和柔和接触影。用定稿影片对照冷白主光、纸面拍摄角度和视线。独立道具交透明轮廓，让三维灯光给它落地投影。
- **每期判断。** 美术根据字幕要讲清的一件事，决定本期哪个物件或哪段结构承担朱红，哪些留骨白、炭灰、自然肤色或原有识别色。实际提示词说明物件在做什么，镜头看见哪一面，旁边给谁留位置。近地、侧后和远处的印花各依主题设计，保留可辨轮廓，给主体留出焦点。真实原文的颜色、文字与版式保留在证据纸上。
- **可选。** 需要讲清尺度或人与物的关系时，可安排小比例人物配大物件。已认可的本期组件可作为附加参考，帮助新生成件统一表面和色彩。艺术参考中的字母、工人、绳梯与构图都由本期内容重新决定。

同一批各件并排看一次，核对用色、表面颗粒、厚薄和最近机位的字、读数及边缘。三种接收方式统一登记素材 ID、来源和原件，归档原件并校对其摘要，最终 PNG 交由场景读取。生成来源由执行人按实登记，导出离线核对文件，不要求各宿主提供签名回执。

<a id="宿主有内置生图时默认使用"></a>

### 优先使用已授权且在预算内的内置生图

用内置工具实传包内风格图，将本次原图保存在本项目可访问的位置。任何内置工具都可以通过 `native-return` 交件。Codex 的本机原件和 AGY 的内置生图仍可使用原来的 `image_gen` 和 `generate_image` 专用路径。

```sh
python3 -X utf8 scripts/accept_art.py --episode /project/runs/episode --asset mic \
  --tool native-return --provider '实际生图工具名' --source /project/downloads/mic.png \
  --result mic.png --prompt-file /project/runs/episode/mic.txt \
  --style-reference references/paperstage-style.png
```

### 浏览器可以生成并下载时

美术岗通过 computer use 使用已授权的生图网站，给每个构件提交对应提示词与风格图，下载真实结果，保留页面网址与原文件名。AGY 实测走 [Google Flow](https://flow.google.com/) 的项目页，其他网站填写 `--provider` 和可定位的 HTTPS 页面。账号、额度与浏览器由当前执行环境提供。每个素材接收一次，可加 `--crop X Y W H` 取图集中的独立构件，或用 `--key FF00FF` 去纯色底。

```sh
python3 -X utf8 scripts/accept_art.py --episode /project/runs/episode --asset mic \
  --tool browser-download --page-url 'https://flow.google.com/project/实际项目ID' \
  --source '/project/downloads/原始文件.png' --result '原始文件.png' \
  --prompt-file /project/runs/episode/mic.txt --style-reference references/paperstage-style.png
```

### 由用户生图并回交原件

建片成功后，从本期 art-brief 导出未交件的生成清单。把 `art-request/` 作为一个目录交给用户，其中有逐件提示词、风格参考、素材 ID 和推荐回传文件名。需要特定主体视角或字面时，提示词会包含机位与读数牌原文。用户用自己有权使用的工具生图，原件按素材 ID 放入同一目录，支持 PNG、JPEG 和 WebP。

```sh
python3 -X utf8 scripts/art_handoff.py --episode /project/runs/episode
python3 -X utf8 scripts/art_handoff.py --episode /project/runs/episode --import /project/回交原图
```

脚本接收本次回传的构件并列出缺件，多次回交可以接着做。需要裁切或去纯色底的原件，也可以用 `accept_art.py --tool user-supplied`，指向该件的提示词、原件和参考图，附上 `--crop` 或 `--key`。回执记载发给用户的生成要求、原件与摘要。真实资料照片仍从真实原件登记，按[开场排版](opening-layout.md)操作。每个构件齐全之后使用正常的正式导出入口。

开场按[导演的整期版图](opening-layout.md)分件出图。左侧题材大图与可选线稿使用透明底、正视、低对比线描。三维摄影棚给出纸面的灯光、视角及浅墨强度。资料照片使用真实原件，照说明登记来源与裁切。


## 精修已登记的贴图

完成原件登记后，可以用熟悉的抠图或修图工具去紫边、收边或调整透明度，保存为原素材 ID 的 `art/<id>.png`，随后用原命令正式导出。把原图留在归档目录，保持本期的素材 ID 和摆放关系。初次登记可用 `--crop` 与 `--key` 快速处理，后续精修直接保存 PNG 即可。修边后从实际阅读机位看一眼轮廓、纸面文字和底边。
