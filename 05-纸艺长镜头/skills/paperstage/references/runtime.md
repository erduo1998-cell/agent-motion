# 编写可编辑的纸艺场景

本页供维护运行时、重放旧版手工工程使用。新片使用[建片与导出入口](../SKILL.md)和[场景清单](production-contract.md)。

底层运行时从 `scene.mjs` 读取秒数 `duration`（大于零、最大 60）和建模函数 `build(S)`。建模只运行一次，返回按绝对时间摆好全场景的 `t => { ... }`。标准入口见[建片模板](../templates/scene.mjs)。采样器会前后跳帧并在一帧内反复取样，所有动作从 `t` 求值。程序纹理、烟屑、路人若要随机，建场时用 `S.print.rng(seed)` 固定初始数据。

## 一张纸如何上镜

下面是独立 scene.mjs 的底层 API 示例。定稿旧工程中，父合页由 board 驱动；摄影岗在 stage/stage.mjs 导出 buildCamera，按交接文档返回机位，模板统一调用 S.view。

```js
export const duration = 30;
export function build(S) {
  S.ground();
  const face = S.card([[-1,0],[1,0],[.9,1.5],[-.7,1.8]], {
    color:'#50847c',
    paint(P) {
      P.layer(g => g.fillRect(-.58,.44,1.1,.28), '#e9c781');
    }
  });
  S.cuedFold(face,{at:[0,0,0],rise:[2.0,2.5],fall:[6.2,6.8]});
  // 此片只负责翻面；它前后的布景共用本期母图的世界坐标。
  // 由逐帧编排传入 eye、前方取景点 look、当前实物焦点 focus。
  return t => {
    const rig = cameraAt(t); // 本期根据实体位置编写的路线求值函数
    S.view(rig);
  };
}
```

场景为 Three.js 右手坐标：Y 向上，卡片在 XY 平面，正面朝 +Z，折线默认在本地 y=0。普通人可按 2–3 单位高来定整场比例。对竖屏，`fov` 仍是垂直视场角；某一深度的可见宽度约为 `2 × 距离 × tan(fov/2) × w/h`。搭长街、长桥等横向场面，要让沿途环境走进画面并检查手机裁框。最近物件相交、过近截断和途中的遮挡靠实际帧判断。

## 形状、纸材与印刷

- `S.card(points,{color,paint,at,parent,name,thickness,edgeWidth,holes,back,pxPerUnit,seed})` 创建一张真实有厚度的异形卡，自动加入 parent（默认场景）。轮廓以本地单位表示，holes 是内轮廓数组。`S.rect(w,h,opts)` 是底边居中的矩形卡。重复道具先生成一份细作卡，再用 `.clone()` 共用几何与印刷；自定义可动子件应分别取得引用。
- `paint(P)` 在基础色上印色。轮廓范围是 `P.box.{x0,y0,x1,y1,w,h}`。局部覆盖用 `P.layer(轮廓点数组,墨色)` 或 `P.layer(g=>{g.beginPath(); …; g.fill()},墨色)`，可产生叠层纸唇与轻影。细字、细线用 `P.draw(g=>{…})`，坐标 **Y 朝上**。画字时先 `g.translate(x,y);g.scale(1,-1)`，用本地单位设字号。重要标志贴在承载信息的实体上。大特写需要足够 `pxPerUnit`，可从 80–160 试起。印刷只在建模时执行。
- `S.cuedFold(object,{at,parent,yaw,flat,rest,rise:[起,立稳],fall:[回收,收平]})` 适合随口播翻起的活动页。每个曝光子帧按绝对秒计算折角，省略 fall 会在立稳后保持。用 flat 指定起始角度，可让书脊或屋顶半合露出；常驻地标用 `S.place` 安放。把随动部件装进同一局部 group 再接到折线，子件也可在 `t => …` 里独立运动。
- `S.fold(object,{at,parent,yaw,flat,rest,open})` 把物体本地原点接到折痕处，返回 `{group,pivot,set}`。角度用弧度，默认绕本地 X 轴从摊平转到直立。`set(u)` 可按声音给出开启、轻微回弹、落定和反向收折；保持每个 `t` 可重复求值。搭两端或多片关联的机关可组装多个真实折痕。折起物的本地坐标写在纸件内，把世界位置交给折痕的 `at`。
- `S.kit` 提供上游的 `crossCard`（需显式 `angle:90`）、`boxFold`、`prismFold`、`layeredCard`、`imageCard` 等，建造选项用 `paper:S.paper`，再用 `S.fold` 或 `S.place` 安放。上游结构在 `runtime/vendor/papercraft/paperkit-3d.js` 附注了函数参数与折片顺序。`S.print.shape` 提供可组合轮廓。地面由模板铺设并接收真实投影；每页的焦外纹样可用 S.card 的 paint(P) 印在侧后方的斜翼或弧形承印面；为印花单独生成载体时保持贴面、关闭其投影。
- `S.group(at?,parent?)` 建立坐标系。`S.place(object,at?,parent?)` 添加任意 Three 物件。`S.box(w,h,d,{color,edge,at,parent})` 是底面中心在原点的简易纸芯，用于厚底座、看得见截面的薄夹层或试搭体量。`S.ink('#rrggbb')` 为共享的纸纹哑光材料；单件要改色先复制材料（`S.kit.cloneMaterial`）。共享 `S.THREE, S.scene, S.paper, S.lights` 允许实体、孔洞、受光纹理自行编写。不要把同一张印刷正面旋到侧面承担一个需要厚度的结构。

## 摄影、环境和镜头取样

- `S.view({eye,look,focus,fov,roll,band,blur})` 编排同一台透视相机。eye、look、focus 可各用 xyz 数组、Vector3 或 Object3D；后者取当帧世界位置。移动中明确取景、视线目标与关键接触面，焦点很少等于一个道具的模型原点。移交可先把新实体摆进视野，再让两个实际世界点连续插值。roll 为绕光轴的弧度；band 控制清楚带宽度，blur 是按 1080 短边计的最大像素半径。新版默认 band=.20、blur=12，可按近拍纸件厚度与实际焦距调整。运行时按深度纹理与倾斜焦带计算焦外。调焦时用同机位实帧对照，跨深度同读可以扩大清晰区或减少焦外。
- `S.track([[秒数,数值或xyz],…])` 返回一条过关键点、转向处限制过冲的连续三次曲线。`S.ease(开始秒,结束秒,t)` 返回端点速度与加速度为零的进度。相机、目标、物件和调色允许各有时间表。曲线沿模型走时，在拐角、门洞和贴地段补设途中构图；要钉住一个实体，将焦点或构图目标绑定该物体上的局部锚点。设稳一段可重复相同值。自写曲线也应随原声绝对秒求值。
- `S.mood({key,fill,sky,bounce,background,leak,keyPower,fillPower,skyPower,haze,hazeAmount,exposure})` 是底层接口。当前模板已设置冷白主光、侧逆光与曝光。若剧情有天色变化，按绝对秒渐变环境天光或雾色，保住主物的纸白和每页既定的亮度曲线。
- 连续三维模板由引擎控制相机与渲染。实焦主体与承印面需要有可受光的材质、投影与接影；已有主物或底板即能承担。正面成图用 `S.kit.paperMaterial({map:ctx.textures[id],normalMap:S.paper.normalMap,normalScale:.18})` 得到随侧光变化的哑光纸面。优先在已有纸页的 `paint(P)` 中画线。真实的柔影可用画外遮片 `castShadow=true` 照到 `receiveShadow=true` 的承影面，二者留出距离，遮片须在主光的阴影范围内。
- v6 模板自动用 `composition.paperTone` 建立整块地面与后方弯纸。使用 `S.ground()` 取已建底纸；同色底材透过法线、细纹与灯光产生轻微层次。注册标题的 `S.feature` 仍按零帧实际笔画检查居中。
- 每个会翻起的锚点都给 `context` 以及 `opening.read:[开始,结束]`。在舞台创建实际承印面或影子所用遮片，用 `S.pageContext(id,group)` 完成绑定。在每页阅读的前三分之一、中段、后三分之一首次实际采到的时刻，导出器小幅重拍开关该组的受光画面，核对折线上方确实有可见差异；同时检查有物体离开地板。轮廓表达的含义、虚实、纸色层次由本岗对照包内样板自查。
- `serpentine(board,basePose)` 把摄影的纵深进度沿同一条 S 曲线变成实际机位。模板统一调用一次。每次换区检查实际近身路点、向前速度与视角，慢读时继续正向微移，阅读段与相邻快穿段比较速度。焦点仍从本次翻页的实体锚点求世界坐标。

- 画幅在 `S.w,S.h`。导出端以本地 HTTP 挂载场景与 runtime，进入 `/runtime/stage.html?scene=/film/scene.mjs&w=1080&h=1920`，等待 `window.paperStageReady`。单帧 `paperStage.render(t)`。运动曝光 `paperStage.renderExposure(t,fps,子帧数,曝光时长占帧比)`，例如 `(t,30,3,.5)`；渲染每个真实子帧的场内动作、相机与焦外，然后以线性光合成。曝光提高会增加拖迹，锐利停留画面自然回清。canvas 始终是最终编码读出的画面。`paperStage.inspect()` 可读取本帧中心的机位、四元数、视场、取景点与世界焦点。需要降低本地显示开销时，可在同一场景 URL 附加 `&quality=proof` 调整采样和阴影分辨率。

当前模板调用 `runtime/page-lighting.js` 安装冷白主光、侧逆光和各页的局部光。使用 `anchor.light` 调整这期的灯位和范围。翻页和灯共用 `pageRiseAt`，快门子帧与倒序跳时均从绝对秒求值。亮度达到峰值后保持；收页只改变折角，镜头离开只改变构图。

新版模板在画面最终输出时加一次屏幕网格。横竖画幅都按短边划分 24 格，格距和位置锁在最终画框，单帧与运动曝光共用一层。

## 按故障选工具

- 穿行看起来像横滑时，用 `python3 scripts/flight.py /film/film.camera.json 2-4.5` 查看指定时窗，秒数换成本片实际范围。它读取正式导出随附的相机记录，报告水平路程、视线前方 45° 锥内的行程占比及侧向路程。新模板另外按导出帧率核对整条曲线在导演指定纵轴上的前进、侧移和朝向。
- 某处闪白、疑似穿纸或应清楚的物件有拖影时，可用 `scripts/render.py` 的 `--stills` 取该时刻，必要时用 `--shutter 0` 区分曝光拖迹和焦外。相机或折角异常可从同一时段的场景代码、逐帧相机记录查起；怀疑音画偏移时，用 ffprobe 核对交付文件的音视频流时间。
