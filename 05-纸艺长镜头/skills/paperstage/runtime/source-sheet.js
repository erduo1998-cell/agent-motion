import {depthSweep,aheadOf} from './paper-depth.js';

// The legacy sheet keeps its original dimensions and timing for existing films.
export async function sourceSheets(S,station,parent,set,root,aspect,modern=false,continuous=false){
  const proofs=station.item.proofs??[];
  if(!proofs.length)return null;
  if(continuous)return stationSource(S,station,parent,set,root,aspect);
  if(modern)return foldoutSources(S,station,parent,set,root,aspect,continuous);
  const {THREE:T}=S;
  const loader=new T.ImageLoader();
  const portrait=aspect<1;
  const units=await Promise.all(proofs.map(async proof=>{
    const [rec,image]=await loadSource(loader,root,proof.id);
    const frame=S.group([portrait?.23:1.54,.034,portrait?-.87:.31],parent);
    frame.rotation.y=portrait?0:-.12;
    const hinge=S.group([0,0,0],frame);hinge.name=proof.id;
    const width=portrait?2.08:3.08;
    const ratio=Math.min(.89,image.height/image.width);
    const foot=portrait?1.68:0;
    const height=foot+width*ratio+.49;
    S.box(width+.12,height+.05,.045,{parent:hinge,color:'#eee9df'});
    // Preserve the original aspect and leave the source line physically separate.
    const iw=Math.min(width,width*ratio*image.width/image.height),ih=iw*image.height/image.width;
    const inset=S.group([0,foot+.24+ih/2,.032],hinge);
    const tex=set.texture(image.width,image.height,g=>g.drawImage(image,0,0));
    const ink=set.printed(inset,[0,0,0],iw,ih,tex);
    S.feature(proof.id,ink);
    const strip=set.texture(1100,70,g=>{
      g.fillStyle='#44403c';g.font='46px "Songti SC",Georgia,serif';
      const line=proof.publisher+'  ·  '+proof.date+(rec.capturedPage?'  ·  p.'+rec.capturedPage:'');
      g.fillText(line,8,53,1080);
    });
    set.printed(hinge,[0,foot+.13,.036],width,.16,strip);
    let last=-1;
    function mark(t,start){
      const progress=Math.min(1,Math.max(0,(t-start-.30)/.60));
      if(last===progress)return;
      last=progress;
      const g=tex.image.getContext('2d'),w=image.width,h=image.height;
      g.drawImage(image,0,0);
      g.save();g.globalCompositeOperation='multiply';g.fillStyle='rgba(255,218,39,.59)';
      rec.marks.forEach(([x,y,r,b],i)=>{
        const fill=Math.max(0,Math.min(1,progress*rec.marks.length-i));
        g.fillRect(x*w,y*h,r*w*fill,b*h);
      });
      g.restore();tex.needsUpdate=true;
    }
    return {proof,hinge,inset,mark,start:Math.max(proof.at,station.rise[0])};
  }));
  for(const [i,u] of units.entries()){
    const until=Math.min(u.proof.until??Infinity,units[i+1]?.start??station.end);
    if(until-u.start<.70)throw Error(u.proof.id+' 原文阅读时间不足；合并证据句、提前引入同一原文或调整分站');
  }
  return {
    reveals:units.map(u=>({id:u.proof.id,from:Math.max(station.readStart,u.start+.40),until:u.proof.until,minArea:portrait?.027:.018})),
    focus(t,point){
      const active=units.filter(u=>u.start<=t && t<(u.proof.until??Infinity)).at(-1);
      if(!active)return point;
      const release=active.proof.until===undefined?1:1-S.ease(active.proof.until-.28,active.proof.until,t);
      return point.lerp(active.inset.localToWorld(new T.Vector3()),release*S.ease(active.start+.16,active.start+.64,t));
    },
    update(t){
      units.forEach(({hinge,mark,start,proof},i)=>{
        hinge.visible=t>=start && t<(proof.until??Infinity) && (!units[i+1] || t<units[i+1].start);
        const closing=proof.until===undefined?0:S.ease(proof.until-.22,proof.until,t);
        hinge.rotation.x=-(1-S.ease(start,start+.32,t)*(1-closing))*Math.PI/2-.06;
        if(hinge.visible)mark(t,start);
      });
    }
  };
}

async function loadSource(loader,root,id){
  const base=new URL('../evidence/'+id+'/',root);
  return Promise.all([
    fetch(new URL('capture.json',base)).then(r=>{
      if(!r.ok)throw Error('缺原件 '+id);
      return r.json();
    }),
    loader.loadAsync(new URL('excerpt.png',base).href),
  ]);
}

// Coordinates remain in the untouched screenshot, including multi-line or RTL excerpts.
function readingCrop(image,marks){
  if(!marks?.length || !marks.every(rect=>Array.isArray(rect) && rect.length===4 &&
      rect.every(n=>Number.isFinite(n) && n>=0) && rect[2]>0 && rect[3]>0 &&
      rect[0]+rect[2]<=1.001 && rect[1]+rect[3]<=1.001))throw Error('无法取景：原件标注越界');
  const w=image.width,h=image.height;
  const full=marks.map(([x,y,dx,dy])=>[x*w,y*h,dx*w,dy*h]);
  const line=Math.max(...full.map(r=>r[3]));
  const x=Math.max(0,Math.floor(Math.min(...full.map(r=>r[0]))-.65*line));
  const y=Math.max(0,Math.floor(Math.min(...full.map(r=>r[1]))-.14*line));
  const right=Math.min(w,Math.ceil(Math.max(...full.map(r=>r[0]+r[2]))+.65*line));
  const bottom=Math.min(h,Math.ceil(Math.max(...full.map(r=>r[1]+r[3]))+.14*line));
  return {x,y,w:right-x,h:bottom-y,marks:full.map(([a,b,c,d])=>[a-x,b-y,c,d])};
}

// Interpolate directions on the viewing sphere, independent of unequal subject
// distances. Log lens power gives a steady optical move across focal lengths.
export function blendReadingPose(T,pose,world,readFov,weight){
  if(!weight)return pose;
  const eye=new T.Vector3().fromArray(pose.eye);
  const from=new T.Vector3().fromArray(pose.look).sub(eye),to=world.clone().sub(eye);
  const distance=T.MathUtils.lerp(from.length(),to.length(),weight);
  from.normalize();to.normalize();
  const arc=new T.Quaternion().setFromUnitVectors(from,to);
  const rotation=new T.Quaternion().slerp(arc,weight);
  const look=from.applyQuaternion(rotation).multiplyScalar(distance).add(eye).toArray();
  const tan=fov=>Math.tan(T.MathUtils.degToRad(fov*.5));
  const fov=T.MathUtils.radToDeg(2*Math.atan(tan(pose.fov)*(tan(readFov)/tan(pose.fov))**weight));
  return {...pose,look,fov};
}

function buildSourceLeaf(S,set,parent,station,proof,rec,image,portrait,continuous,pages){
  const T=S.THREE,crop=readingCrop(image,rec.marks);
  const width=portrait?2.85:4.08, margin=.055;
  const spans=(pages??[{crop}]).map(({crop:c})=>{
    const w=Math.min(width-margin*2,2.35*c.w/c.h);
    return [w,w*c.h/c.w];
  });
  const iw=Math.max(...spans.map(s=>s[0])),ih=Math.max(...spans.map(s=>s[1]));
  const paperWidth=Math.max(iw+2*margin,portrait?2.0:2.65);
  const footer=paperWidth*.071, height=ih+footer+.13;
  const mount=S.group([portrait?.10:1.68,.025,portrait?.63:.68],parent);
  const lift=portrait?1.75:.43;
  const brace=S.group([0,0,-.048],mount);
  S.box(.38,lift,.050,{parent:brace,color:'#d4c6a7',edge:'#ad9b80'});
  const frame=S.group([0,0,0],mount);
  frame.rotation.y=station.sign*(station.item.subject?.form==='document'?.36:.10);
  const sheet=S.group([0,0,0],frame);
  sheet.name=proof.id;
  const printW=pages?1280:crop.w, printH=pages?Math.max(1,Math.round(printW*ih/iw)):crop.h;
  const excerpt=set.texture(printW,printH,g=>{
    g.drawImage(image,crop.x,crop.y,crop.w,crop.h,0,0,crop.w,crop.h);
  });
  excerpt.anisotropy=4;
  function imprint(g,proof,rec){
    g.clearRect?.(0,0,1200,86);
    g.fillStyle='#654b40';g.fillRect(10,4,1180,3);
    g.fillStyle='#302b27';g.font='600 33px "Songti SC",Georgia,serif';
    g.fillText(proof.publisher,16,40,1168);
    g.fillStyle='#4e4941';g.font='30px system-ui,sans-serif';
    g.fillText(proof.date+(rec.capturedPage?'  ·  p.'+rec.capturedPage:''),16,77,1168);
  }
  const source=set.texture(1200,86,g=>imprint(g,proof,rec));
  // Gatefolds carry contiguous UVs. At rest the two outer panels fold over the
  // middle one. During the read the original pixels join along the real creases.
  const wings=[];
  const front=.038;
  for(const [a,b,side] of [[0,.25,-1],[.25,.75,0],[.75,1,1]]){
    const spine=side===0?0:side*paperWidth*.25;
    const leaf=S.group([spine,0,side===0?0:.004],sheet);
    if(side)wings.push([leaf,side]);
    const x0=(a-.5)*paperWidth,x1=(b-.5)*paperWidth;
    const stock=S.box(x1-x0,height,.046,{parent:leaf,at:[(x0+x1)/2-spine,0,0],
      color:'#f1e9d7',edge:'#ae9e83'});
    stock.castShadow=stock.receiveShadow=true;
    function panel(tex,printWidth,printHeight,midY){
      const left=Math.max(-printWidth/2,x0),right=Math.min(printWidth/2,x1);
      if(right<=left)return;
      const ink=set.printed(leaf,[(left+right)/2-spine,midY,front],right-left,printHeight,tex);
      if(continuous)ink.material.side=T.FrontSide;
      const uv=ink.geometry.attributes.uv;
      for(let i=0;i<uv.count;i++){
        uv.setX(i,.5+(left+(right-left)*uv.getX(i))/printWidth);
      }
      uv.needsUpdate=true;
    }
    panel(excerpt,iw,ih,footer+.067+ih/2);
    panel(source,paperWidth-2*margin,footer,footer/2+.045);
  }
  S.feature(proof.id,sheet);
  const focus=()=>sheet.localToWorld(new T.Vector3(0,footer+.067+ih/2,front));
  // Keep source and date inside the camera fit, even on a thin one-line excerpt.
  const corners=[-1,1].flatMap(sign=>[0,height].map(y=>new T.Vector3(sign*paperWidth/2,y,front)));
  const center=new T.Vector3(0,height/2,front),target=new T.Vector3(),eye=new T.Vector3();
  const forward=new T.Vector3(),right=new T.Vector3(),up=new T.Vector3(),delta=new T.Vector3();
  const worldUp=new T.Vector3(0,1,0);
  function compose(pose,weight,aspect){
    if(!weight)return pose;
    eye.fromArray(pose.eye);
    target.copy(center);
    // Slightly off-center, so a margin of the original subject remains beside the source.
    if(!portrait)target.x-=.075*paperWidth;
    sheet.localToWorld(target);
    forward.subVectors(target,eye).normalize();
    right.crossVectors(forward,worldUp).normalize();
    up.crossVectors(right,forward);
    let tangent=0;
    for(const corner of corners){
      sheet.localToWorld(delta.copy(corner)).sub(eye);
      const depth=delta.dot(forward);
      if(depth<=0)throw Error('原件穿过镜头，请检查本站纸件与阅读时窗：'+proof.id);
      tangent=Math.max(tangent,Math.abs(delta.dot(right))/(depth*aspect*(portrait?.83:.72)),
        Math.abs(delta.dot(up))/(depth*(portrait?.58:.65)));
    }
    const readFov=Math.max(12,2*Math.atan(tangent)*180/Math.PI);
    if(continuous)return blendReadingPose(T,pose,target,readFov,weight);
    const look=pose.look.map((v,i)=>v+(target.getComponent(i)-v)*weight);
    return {...pose,look,fov:pose.fov+(readFov-pose.fov)*weight};
  }
  let last=-1,lastPage=-1;
  function pose(open){
    brace.scale.y=.12+.88*open;
    frame.position.y=lift*brace.scale.y;
    sheet.rotation.x=-.97*(1-open)-.035;
    for(const [leaf,side] of wings)leaf.rotation.y=-side*2.99*(1-open);
    if(!continuous)sheet.scale.setScalar(.56+.44*open);
  }
  function update(open,highlight,page=0){
    pose(open);
    if(last===highlight && lastPage===page)return;
    const data=pages?.[page]??{proof,rec,image,crop};
    if(pages && lastPage!==page){
      imprint(source.image.getContext('2d'),data.proof,data.rec);
      source.needsUpdate=true;
    }
    last=highlight;lastPage=page;
    const c=data.crop,scale=Math.min(printW/c.w,printH/c.h);
    const x0=(printW-c.w*scale)/2,y0=(printH-c.h*scale)/2;
    const g=excerpt.image.getContext('2d');
    g.clearRect?.(0,0,printW,printH);
    g.drawImage(data.image,c.x,c.y,c.w,c.h,x0,y0,c.w*scale,c.h*scale);
    g.save();g.globalCompositeOperation='multiply';g.fillStyle='rgba(255,212,36,.55)';
    c.marks.forEach(([x,y,w,h],i)=>{
      g.fillRect(x0+x*scale,y0+y*scale,w*scale*Math.max(0,Math.min(1,highlight*c.marks.length-i)),h*scale);
    });
    g.restore();excerpt.needsUpdate=true;
  }
  return {mount,focus,compose,update,pose};
}

// One physical gatefold per station. Content changes affect only the ink.
async function stationSource(S,station,parent,set,root,aspect){
  const loader=new S.THREE.ImageLoader(), portrait=aspect<1;
  const pages=await Promise.all(station.item.proofs.map(async proof=>{
    const [rec,image]=await loadSource(loader,root,proof.id);
    const start=Math.max(station.rise[0],proof.at),end=Math.min(proof.until??station.end,station.readEnd??station.end);
    const inkAt=Math.max(start,proof.markAt??start);
    if(!(end>inkAt))throw Error(proof.id+' 缺少有效的原文声窗');
    return {proof,rec,image,crop:readingCrop(image,rec.marks),start,end,inkAt};
  }));
  const first=pages[0];
  const leaf=buildSourceLeaf(S,set,parent,station,first.proof,first.rec,first.image,portrait,true,pages);
  const prepare=Math.max(station.rise[0],Math.min(station.readStart,first.start),first.start-1.48);
  const openBy=Math.min(first.end,Math.max(prepare+.68,first.start-.12));
  function placeInFront(prior){
    const span=depthSweep(S.THREE,parent,leaf.mount,Array.from({length:25},(_,i)=>i/24),leaf.pose);
    const nudge=aheadOf(prior,span);
    leaf.mount.position.z+=nudge;
    leaf.pose(0);
    return {front:span.front+nudge};
  }
  // Consecutive quotations stay on one lens. A long spoken aside may move
  // attention away while the actual paper remains standing.
  const windows=[];
  for(let i=0;i<pages.length;i++){
    const page=pages[i],firstIndex=i;
    while(i+1<pages.length && pages[i+1].start-pages[i].end<=1)i++;
    const end=pages[i].end;
    const approach=Math.max(firstIndex?pages[firstIndex-1].end:prepare,page.inkAt-1.40);
    const arrive=approach+1.30,out=end-1.20;
    if(out>=Math.max(arrive+.44,page.inkAt+.48))windows.push({approach,arrive,out,end});
  }
  const reads=t=>{
    const w=windows.find(w=>t>=w.approach && t<w.end);
    return w?S.ease(w.approach,w.arrive,t)*(1-S.ease(w.out,w.end,t)):0;
  };
  const emphasis=t=>S.ease(prepare,openBy,t)*
    Math.max(...pages.map(p=>S.ease(p.inkAt-.24,p.inkAt+.24,t)*(1-S.ease(p.end-.22,p.end,t))));
  return {
    rise:[prepare,openBy],placeInFront,
    reveals:pages.map((p,i)=>({id:first.proof.id,key:p.proof.id+'-ink',from:Math.max(i?p.start:openBy,p.inkAt),until:p.end,
      minArea:.004})),
    reads,focus(t,point){const u=Math.max(reads(t),emphasis(t));return u?point.clone().lerp(leaf.focus(),u):point;},
    compose(t,pose){return leaf.compose(pose,reads(t),aspect);},
    update(t){
      leaf.mount.visible=t>=prepare;
      if(!leaf.mount.visible)return;
      const i=Math.max(0,pages.findLastIndex(p=>p.start<=t)),p=pages[i];
      leaf.update(S.ease(prepare,openBy,t),S.ease(p.inkAt,Math.min(p.end,p.inkAt+.68),t),i);
      // The station hinge carries the still-open gatefold down on departure.
    }
  };
}

async function foldoutSources(S,station,parent,set,root,aspect,continuous){
  const loader=new S.THREE.ImageLoader(),proofs=station.item.proofs,portrait=aspect<1;
  const units=await Promise.all(proofs.map(async (proof,i)=>{
    const start=Math.max(proof.at,station.rise[0]);
    const end=Math.min(proof.until??station.end,proofs[i+1]?.at??Infinity,station.end);
    const ready=Math.max(station.readStart,start);
    const span=end-ready;
    if(!continuous && span<.70)throw Error(proof.id+' 原文在主件立稳后阅读时间不足，请调整带读句或分站');
    if(continuous && end<=start)throw Error(proof.id+' 缺少有效的原文声窗');
    const inTime=Math.min(.42,span*.22),outTime=Math.min(.32,span*.20);
    const readAt=ready+inTime, releaseAt=end-outTime;
    const [rec,image]=await loadSource(loader,root,proof.id);
    const leaf=buildSourceLeaf(S,set,parent,station,proof,rec,image,portrait,continuous);
    const weight=t=>S.ease(ready,readAt,t)*(1-S.ease(releaseAt,end,t));
    return {proof,start,end,readAt,releaseAt,weight,leaf};
  }));
  const active=t=>units.find(u=>t>=u.start && t<u.end);
  return {
    reveals:units.map(u=>({id:u.proof.id,from:u.readAt,until:u.releaseAt,
      minArea:portrait?.05:.04})),
    reads:t=>active(t)?.weight(t)??0,
    focus(t,point){
      const u=active(t);
      return u?point.clone().lerp(u.leaf.focus(),u.weight(t)):point;
    },
    compose(t,pose){
      const u=active(t);
      return u?u.leaf.compose(pose,u.weight(t),aspect):pose;
    },
    update(t){
      for(const [i,u] of units.entries()){
        const foldedAt=i===0?station.rise[0]:Math.max(units[i-1].end,station.rise[0]);
        u.leaf.mount.visible=t>=foldedAt && t<u.end;
        if(!u.leaf.mount.visible)continue;
        const open=S.ease(u.start,u.readAt,t)*(1-S.ease(u.releaseAt,u.end,t));
        const highlight=S.ease(u.readAt,Math.min(u.readAt+.70,u.releaseAt),t);
        u.leaf.update(open,highlight);
      }
    }
  };
}
