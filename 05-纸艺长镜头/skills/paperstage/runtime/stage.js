import {createCameraClearance} from './camera-clearance.js';
import * as THREE from 'three';
import * as kit from './vendor/papercraft/paperkit-3d.js';
import * as print from './vendor/papercraft/paperkit-2d.js';
import { ease, track } from './motion.js';
import { createComposition } from './composition.js';
import {makePaperSweep,pageContexts} from './paper-space.js';
import { exposure } from './exposure.js';
import { screenGrid } from './screen-grid.js';

function copyPoint(target, point) {
  if (point?.isObject3D) return point.getWorldPosition(target);
  if (point?.isVector3) return target.copy(point);
  return target.fromArray(point);
}

function dimensions(params, key, fallback) {
  const n = Number(params.get(key) ?? fallback);
  if (!Number.isInteger(n) || n < 2 || n > 8192) throw new Error('Invalid output dimension: '+key);
  return n;
}

export async function start(params) {
  if (!params.get('scene')) throw new Error('Supply ?scene=/film/scene.mjs');
  const source = new URL(params.get('scene'),location.href);
  if (source.origin !== location.origin) throw new Error('Scene module must share the runtime origin');
  const film = await import(source.href);
  const spatial = film.worldVersion === 6;
  const focusLed = spatial || film.worldVersion === 5;
  const continuousWorld = [3,4,5,6].includes(film.worldVersion);
  if (['3','4','5','6'].includes(params.get('world')) && Number(params.get('world')) !== film.worldVersion) throw new Error('Use the matching continuous-world scene template.');
  const duration = film.duration;
  if (!(Number.isFinite(duration) && duration > 0 && duration <= 60)) throw new Error('Scene duration must be >0 and <=60 seconds');
  const w = dimensions(params,'w',1080), h = dimensions(params,'h',1920);
  const scene = new THREE.Scene();
  const renderer = new THREE.WebGLRenderer({antialias:false,alpha:false,preserveDrawingBuffer:true,powerPreference:'high-performance'});
  renderer.setSize(w,h);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  document.body.append(renderer.domElement);
  scene.background = new THREE.Color(focusLed ? '#c3c2bc' : '#d8ccad');
  const camera = new THREE.PerspectiveCamera(39,w/h,.04,300);
  const quality = params.get('quality') === 'proof' ? 'proof' : 'film';
  const paper = kit.paperTextures(renderer,{size:256,seed:47,color:'#f6f1e7',unitsPerTile:4.5,
    ...(focusLed && {color:'#f6f5f1',fibres:.5,mottle:.014,grain:.015,tooth:.022,inclusions:.15,printTooth:.10,normalStrength:1.2})});
  const lights = kit.paperLights(scene,{mapSize:quality==='proof'?512:(spatial?2048:1024),shadowExtent:17,
    key:'#fff0da',keyIntensity:2.0,fill:'#e8e6df',fillIntensity:.65,sky:'#fff0db',skyIntensity:.7,
    ...(focusLed && {key:'#fff8ed',keyDir:[-.8,.85,.55],fill:'#e4e9ed',ground:'#a49f97',sky:'#edf0ee',fillIntensity:.38,skyIntensity:.52})});
  if (focusLed) {
    kit.PAPER_LIGHT.leak.value.set('#77736e');
    kit.PAPER_LIGHT.transTint.value.set('#eee4d5');
    const soft = kit.enableSoftShadows(lights.key,{softness:.24,sheet:.06,blockerSamples:8,filterSamples:16,
      ...(spatial && quality==='film' && {softness:.15,maxPenumbra:.52,blockerSamples:20,filterSamples:40})});
    if (soft) renderer.shadowMap.type = THREE.BasicShadowMap;
  }
  const post = new kit.PaperPost(renderer,scene,camera,{
    samples:0,taps:quality==='proof'?7:12, focusBand:.28, ramp:.39, depthWeight:.92, maxBlur:9, minDepthScale:1,
    exposure:.92, contrast:1.02, saturation:.97, tint:[1.01,1,.99], greenDesat:.02,grain:.003,
    vignette:.04, chroma:.04, ao:.72, aoRadius:.62, aoBias:.04, falloff:.05, edgeLine:.12, sharpen:.12,
    hazeAmount:.04, hazeStart:20, hazeEnd:65,
    ...(focusLed && {tint:[1,1,1],ao:.48,aoTint:'#706e68',shadowTint:'#484849',falloffTint:.015,
      haze:'#d3d3d0',vignetteColor:'#353535',grain:.0015,sharpen:.055,edgeLine:.06,
      ramp:.28,minDepthScale:1.3,highlightBoost:.10}),
  });
  // The grade already takes depth samples at silhouettes. Frame-scale temporal
  // exposure and the offline resolve handle edge aliasing on moving cards.
  post.rtScene.samples = quality === 'proof' ? 0 : 2;
  if (continuousWorld) post.grade.defines = {...post.grade.defines, PAPERSTAGE_SKY: 1};
  const target = new THREE.Vector3();
  const stock = new Map();
  function ink(color) {
    if (!stock.has(color)) stock.set(color,kit.paperMaterial({color,map:paper.map,normalMap:paper.normalMap,normalScale:focusLed ? .18 : .32,side:THREE.DoubleSide}));
    return stock.get(color);
  }
  function place(object, at=[0,0,0], parent=scene) {
    copyPoint(object.position,at);
    parent.add(object);
    return object;
  }
  function group(at, parent) { return place(new THREE.Group(),at,parent); }
  function card(points,options={}) {
    const {color=focusLed ? '#eae6da' : '#efdbc0',paint,at=[0,0,0],parent=scene,name='',...more} = options;
    const mesh = kit.makeCard(points,{paper,thickness:.034,edgeWidth:.026,back:'mirror',pxPerUnit:56,
      ...(focusLed && {edgeWidth:.008,contact:false,tone:.012}),
      ...more,paint:P=>{P.fill(color); if(paint) paint(P);}});
    mesh.name = name;
    return place(mesh,at,parent);
  }
  function rect(width,height,options) { return card(print.shape.rect(width,height),options); }
  function box(width,height,depth,options={}) {
    const {color=focusLed ? '#ddd9ce' : '#dac7a7',edge,at=[0,0,0],parent=scene} = options;
    const geometry = new THREE.BoxGeometry(width,height,depth);
    geometry.translate(0,height/2,0);
    const mat = edge ? [ink(edge),ink(edge),ink(edge),ink(edge),ink(color),ink(color)] : ink(color);
    const mesh = new THREE.Mesh(geometry,mat);
    mesh.castShadow = mesh.receiveShadow = true;
    return place(mesh,at,parent);
  }
  let sweep, paperTone;
  function ground({color=focusLed ? '#dbd8cf' : '#d7c8a5',width=120,depth=120,at=[0,0,0],parent=scene}={}) {
    if (spatial) {
      if (!sweep || (arguments[0]?.color && !new THREE.Color(color).equals(new THREE.Color(paperTone))))
        throw new Error('Use the shared paperTone and the continuous floor installed by the template.');
      return sweep;
    }
    const geometry=new THREE.PlaneGeometry(width,depth);
    const uv=geometry.attributes.uv;
    for (let i=0;i<uv.count;i++) uv.setXY(i,uv.getX(i)*width,uv.getY(i)*depth);
    geometry.rotateX(-Math.PI/2);
    const base = new THREE.Mesh(geometry,ink(color));
    base.receiveShadow=true;
    return place(base,at,parent);
  }
  function fold(object,{at=[0,0,0],parent=scene,yaw=0,flat=-Math.PI/2+.008,rest=0,open=1}={}) {
    // Child coordinates are local to its crease; the positioned group owns the crease location.
    const handle = kit.hinge(object,{at:copyPoint(new THREE.Vector3(),at),yaw,flat,rest,open});
    parent.add(handle.group);
    const set = progress => {
      handle.pivot.rotation.x=THREE.MathUtils.lerp(flat,rest,progress);
      object.userData.follow?.(progress);
    };
    set(open);
    return {group:handle.group,pivot:handle.pivot,set};
  }
  const foldCues = [];
  function cuedFold(object,{rise,fall,...placement}) {
    const valid = interval => Array.isArray(interval) && interval.length===2 &&
      interval.every(Number.isFinite) && interval[0]<interval[1];
    if (!valid(rise) || (fall!==undefined && (!valid(fall) || fall[0]<rise[1]))) {
      throw new Error('cuedFold requires rise [start,end] and an optional later fall [start,end]');
    }
    const hinge=fold(object,{...placement,open:0});
    foldCues.push(t => hinge.set(ease(rise[0],rise[1],t) -
      (fall===undefined ? 0 : ease(fall[0],fall[1],t))));
    return hinge;
  }
  function view({eye,look,focus=look,fov=39,roll=0,band=focusLed ? .20 : .28,blur=focusLed ? 12 : 9}) {
    copyPoint(camera.position,eye);
    copyPoint(target,look);
    copyPoint(post.focus,focus);
    camera.lookAt(target);
    if (roll) camera.rotateZ(roll);
    if (camera.fov!==fov) {camera.fov=fov;camera.updateProjectionMatrix();}
    post.o.focusBand=band;
    post.o.maxBlur=blur;
    kit.fitShadow(lights,target);
  }
  function mood({key,fill,sky,bounce,background,keyPower,fillPower,skyPower,leak,haze,hazeAmount,exposure:ev}={}) {
    if (key!==undefined) lights.key.color.set(key);
    if (fill!==undefined) lights.fill.color.set(fill);
    if (sky!==undefined) lights.sky.color.set(sky);
    if (bounce!==undefined) lights.sky.groundColor.set(bounce);
    if (spatial && background!==undefined && !new THREE.Color(background).equals(new THREE.Color(paperTone)))
      throw new Error('Unify the background and base paperTone; animate illumination with the lamps.');
    if (background!==undefined) scene.background.set(background);
    if (keyPower!==undefined) lights.key.intensity=keyPower;
    if (fillPower!==undefined) lights.fill.intensity=fillPower;
    if (skyPower!==undefined) lights.sky.intensity=skyPower;
    if (leak!==undefined) kit.PAPER_LIGHT.leak.value.set(leak);
    if (haze!==undefined || hazeAmount!==undefined || ev!==undefined) {
      if (haze!==undefined) post.o.haze=haze;
      if (hazeAmount!==undefined) post.o.hazeAmount=hazeAmount;
      if (ev!==undefined) post.o.exposure=ev;
      post.apply();
    }
  }
  const blend = (a,b,u) => new THREE.Color(a).lerp(new THREE.Color(b),THREE.MathUtils.clamp(u,0,1)).getStyle();
  view({eye:[6,8,13],look:[0,1,0]});
  const layers = new Map();
  function scenery(layer, object) {
    if (!['near','middle','far'].includes(layer) || !object?.isObject3D || (layers.has(object) && layers.get(object) !== layer)) {
      throw new Error('Assign an actual scenery group to one depth layer.');
    }
    layers.set(object, layer);
    return object;
  }
  function checkScenery() {
    const depths = new Set();
    let casts = false, receives = false;
    scene.traverseVisible(piece => {
      if (!piece.isMesh) return;
      const materials = Array.isArray(piece.material) ? piece.material : [piece.material];
      if (!materials.some(m => m?.visible && (m.isMeshStandardMaterial || m.isMeshLambertMaterial || m.isMeshPhongMaterial || m.lights))) return;
      if (!focusLed) {
        let registered = false;
        for (let parent=piece; parent; parent=parent.parent) {
          if (!layers.has(parent)) continue;
          depths.add(layers.get(parent));
          registered = true;
        }
        if (!registered) return;
      }
      casts ||= piece.castShadow;
      receives ||= piece.receiveShadow;
    });
    if (!focusLed && depths.size !== 3) throw new Error('Build lit near, middle and far scenery in the world.');
    if (!casts || !receives) throw new Error('Give the lit paper set a caster and a receiving surface.');
  }
  const stage = {THREE,kit,print,scene,lights,paper,ink,place,group,card,rect,box,ground,fold,cuedFold,view,mood,blend,ease,track,w,h,duration,scenery};
  const composition = (film.worldVersion === 4 || focusLed) ? createComposition(THREE,scene,camera,renderer,w,h) : null;
  if (composition) Object.assign(stage,{feature:composition.feature,castInk:composition.castInk,projectedInk:composition.projectedInk, configureComposition:composition.configure});
  const contexts=spatial ? pageContexts(THREE,scene,camera,renderer,w,h,(t,target)=>post.render(t,target)) : null;
  if (spatial) Object.assign(stage,{pageContext:contexts.register,configurePageContexts:contexts.configure,buildPaperSet(board,cameraAt){
    paperTone=board.composition.paperTone;
    sweep=makePaperSweep(THREE,scene,ink,board,cameraAt);
    stage.paperTone=paperTone;
    return sweep;
  }});
  if (params.has('fps')) stage.fps = Number(params.get('fps'));
  // Older editable projects used the raw postprocessor. New productions only
  // contribute world geometry, lights and poses to one engine-owned render.
  if (!continuousWorld) Object.assign(stage, {renderer,camera,post});
  let clearance;
  stage.cameraSolid=(id,root)=>{
    clearance??=createCameraClearance(THREE,camera);
    return clearance.register(id,root);
  };
  const animate = await film.build(stage);
  if (typeof animate!=='function') throw new Error('build(S) must return a function of absolute seconds');
  const apply = t => {
    if (!Number.isFinite(t)) throw new Error('Time must be a finite number of seconds');
    const time=THREE.MathUtils.clamp(t,0,duration);
    for (const updateFold of foldCues) updateFold(time);
    animate(time);
    return time;
  };
  if(clearance)clearance.scan(duration,stage.fps??30,apply);
  const draw = (t,rt=null) => {
    const time = apply(t);
    if (continuousWorld && scene.background?.isTexture) throw new Error('Build the setting in world space. A background image has no parallax.');
    composition?.check(time);
    contexts?.check(time);
    post.render(time,rt);
  };
  const overlay = spatial ? screenGrid(renderer,w,h) : null;
  function render(t) {
    draw(t);
    overlay?.();
  }
  let integrate;
  function renderExposure(t,fps=30,samples=3,shutter=.5) {
    integrate ??= exposure(renderer,w,h);
    integrate(t,fps,samples,shutter,draw);
    if (samples>1 && shutter>0) apply(t);
    overlay?.();
  }
  function inspect() {
    return {position:camera.position.toArray(),quaternion:camera.quaternion.toArray(),fov:camera.fov,
      target:target.toArray(),focus:post.focus.toArray(),focusBand:post.o.focusBand,maxBlur:post.o.maxBlur};
  }
  render(0);
  if (continuousWorld) checkScenery();
  return {duration,width:w,height:h,render,renderExposure,inspect};
}
