import {pageRiseAt} from './blocking.js';

// The local lamp projects a smooth elliptical falloff onto the page. A small
// bright core and a wider diffusion tail share their center and orientation.
function diffusionProfile(T, rotation) {
  const size=256;
  const pixels=new Uint16Array(size*size*4);
  const cos=Math.cos(rotation), sin=Math.sin(rotation);
  const opaque=T.DataUtils.toHalfFloat(1);
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){
    const px=2*(x+.5)/size-1, py=2*(y+.5)/size-1;
    const u=px*cos+py*sin, v=-px*sin+py*cos;
    const core=Math.exp(-.5*((u/.24)**2+(v/.19)**2));
    const tail=Math.exp(-.5*((u/.49)**2+(v/.41)**2));
    const value=T.DataUtils.toHalfFloat(.57*core+.43*tail);
    const i=4*(y*size+x);
    pixels[i]=pixels[i+1]=pixels[i+2]=value;
    pixels[i+3]=opaque;
  }
  const texture=new T.DataTexture(pixels,size,size,T.RGBAFormat,T.HalfFloatType);
  texture.magFilter=texture.minFilter=T.LinearFilter;
  texture.needsUpdate=true;
  return texture;
}

// Both offsets use world axes and are measured from the page crease.
export function installPageLighting(S,board) {
  const T=S.THREE;
  S.mood({key:'#f2f6ff',fill:'#e5efff',sky:'#d9e2ed',bounce:'#a3a8aa',
    keyPower:1.08,fillPower:1.55,skyPower:.155,leak:'#394046',exposure:.87,hazeAmount:.010});
  const {key,fill:rim}=S.lights;
  const up=new T.Vector3(0,1,0);
  const forward=new T.Vector3(...board.travel.forward).normalize();
  const right=new T.Vector3().crossVectors(forward,up);
  function aimSource(light,x,y,depth){
    light.position.copy(right).multiplyScalar(x).addScaledVector(up,y)
      .addScaledVector(forward,depth).normalize().multiplyScalar(60).add(light.target.position);
  }
  aimSource(key,-1,Math.SQRT2,-1);
  aimSource(rim,1.12,.40,.91);
  rim.castShadow=true;
  rim.shadow.camera.copy(key.shadow.camera);
  rim.shadow.mapSize.set(1024,1024);
  rim.shadow.bias=key.shadow.bias;
  rim.shadow.normalBias=key.shadow.normalBias;
  S.kit.PAPER_LIGHT.wrap.value=.18;

  const lamps=[];
  for(const [id,anchor] of Object.entries(board.anchors)){
    const {opening}=anchor;
    if(opening!=='title' && !opening?.rise) continue;
    const spec=anchor.light ?? {};
    // A board can specify the photographed face and footprint. Older boards use the focus mark.
    const focus=board.travel.focus.find(key=>key.anchor===id);
    const aim=new T.Vector3(...(spec.aim ?? focus?.point ?? [0,1,0]));
    if(!spec.aim && opening.yaw) aim.applyAxisAngle(up,opening.yaw);
    const size=spec.size ?? Math.max(.65,Math.min(2,Math.abs(aim.y)));
    const origin=spec.origin ? new T.Vector3(...spec.origin)
      : right.clone().multiplyScalar(-2.1*size).addScaledVector(forward,-3.2*size)
        .add(new T.Vector3(0,3.5*size,0)).add(aim);
    const reach=spec.reach ?? origin.distanceTo(aim)*2.6;
    const lamp=new T.SpotLight('#f3f7ff',0,reach,spec.angle ?? .58,1,2);
    const base=new T.Vector3(...anchor.position);
    lamp.name='page-light:'+id;
    lamp.position.copy(origin).add(base);
    lamp.target.position.copy(aim).add(base);
    lamp.map=diffusionProfile(T,spec.rotate ?? .25);
    lamp.castShadow=true;
    lamp.shadow.mapSize.set(1024,1024);
    lamp.shadow.intensity=.35;
    lamp.shadow.camera.near=Math.min(.35,reach*.025);
    lamp.shadow.camera.far=reach;
    lamp.shadow.bias=-.00045;
    lamp.shadow.normalBias=.013;
    S.scene.add(lamp,lamp.target);
    lamps.push({lamp,opening,power:spec.power ?? 80*size*size});
  }
  const direction=new T.Vector3(), eye=new T.Vector3(), offset=new T.Vector3();
  return (t,pose)=>{
    eye.fromArray(pose.eye);
    direction.fromArray(pose.look).sub(eye).normalize();
    for(const {lamp,opening,power} of lamps){
      const rise=opening==='title' ? S.ease(2/board.fps,13/board.fps,t)
                                   : pageRiseAt(S.ease,opening,t);
      lamp.intensity=power*rise;
      // The whole light volume behind the eye cannot illuminate a visible receiver.
      // Dormant and distant passed pages use no GPU shadow samplers; power never fades on exit.
      const depth=offset.copy(lamp.position).sub(eye).dot(direction);
      lamp.visible=rise>0 && depth+lamp.distance>=0;
    }
  };
}
