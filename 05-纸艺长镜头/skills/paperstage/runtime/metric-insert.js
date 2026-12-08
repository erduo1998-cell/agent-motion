// Both versions use the director's print. 5.2 fixes the entire image to one folding leaf.
import {readoutRise} from './performance.js';
import {depthSweep,aheadOf} from './paper-depth.js';
import {blendReadingPose} from './source-sheet.js';
const plotHeight=.42;
const connectedGap=1;

function precedingLevel(before,b){
  return before && (['fall','rise'].includes(b.metric.mode) ||
    (b.read===true && before.read===true && b.at-before.end<=connectedGap)) && before.metric.unit===b.metric.unit &&
    before.metric.domain===b.metric.domain && (b.metric.fromValue===undefined || b.metric.fromValue===before.metric.value);
}

function readingWindows(values,cutoff){
  const windows=[];
  for(let i=0;i<values.length;i++){
    if(values[i].read!==true)continue;
    const first=i;
    while(values[i+1]?.read===true && values[i+1].at-values[i].end<=connectedGap)i++;
    const beat=values[first],last=values[i],result=last.end;
    const start=beat.at;
    const stop=Math.min(result+.90,values[i+1]?.at??Infinity,cutoff);
    if(stop<=start)continue;
    const out=Math.max(start+(stop-start)*.25,stop-Math.max(.07,Math.min(.29,(stop-result)*.55)));
    const waitForNumber=beat.end>start && !precedingLevel(values[first-1],beat);
    const push=waitForNumber?Math.max(start,beat.end-.44):start;
    const arrive=Math.min(out,waitForNumber?beat.end+.07:start+.40);
    windows.push({start,push,arrive,out,stop});
  }
  return windows;
}

// Leave enough time to arrive, read the result and rejoin the moving master.
// A short, spoken figure still has its physical paper performance in the master.
function sustainedReads(values,cutoff,availableFrom,opening){
  const windows=[];
  for(let i=0;i<values.length;i++){
    if(values[i].read!==true)continue;
    const first=i;
    while(values[i+1]?.read===true && values[i+1].at-values[i].end<=connectedGap)i++;
    const b=values[first],last=values[i];
    if(last.end-b.at<(opening?1.65:1.0))continue;
    const start=Math.max(availableFrom,values[first-1]?.end??0,b.at-.85);
    const arrive=start+1.30;
    const stop=Math.min(cutoff,values[i+1]?.at??Infinity,last.end+1.93);
    const out=stop-1.14;
    if(out<Math.max(arrive+.52,last.end+.24))continue;
    windows.push({start,arrive,out,stop});
  }
  return windows;
}

function printedReadout(S,set,ink,foot,values,images,width,height,opening,rise){
  const T=S.THREE;
  S.box(width+.07,.054,height+.07,{parent:foot,at:[0,-.008,-height/2],color:'#e4decf',edge:'#bab4a5'});
  const hinge=S.group([0,.004,0],ink);
  S.box(width+.014,height+.014,.016,{parent:hinge,color:'#e8e1d2',edge:'#b9b1a1'});
  const prints=values.map(b=>{
    const img=images.get(b.art),w=Math.min(width,height*img.width/img.height),h=w*img.height/img.width;
    const texture=new T.Texture(img);
    texture.colorSpace=T.SRGBColorSpace;texture.needsUpdate=true;texture.anisotropy=4;
    const print=set.printed(hinge,[0,height/2,.010],w,h,texture);
    print.material.side=T.FrontSide;
    return print;
  });
  const [start,finish]=rise;
  return t=>{
    const index=values.findLastIndex(b=>b.at<=t);
    hinge.visible=index>=0;
    hinge.rotation.x=-Math.PI/2+(Math.PI/2-(opening?.32:.10))*S.ease(start,finish,t);
    prints.forEach((print,i)=>{print.visible=i===index;});
  };
}

// A single source picture supplies both the folded heading and the lower trend.
// Source coordinates are bottom-up UVs. The settled panels exactly reconstruct the print.
function makePrint(S,set,parent,image,width,height){
  const T=S.THREE;
  const stock=new T.Texture(image);
  stock.colorSpace=T.SRGBColorSpace;stock.needsUpdate=true;
  const w=Math.min(width,height*image.width/image.height),h=w*image.height/image.width;
  const bottom=(height-h)/2,plot=h*plotHeight,head=h-plot;
  const heading=S.group([0,bottom+plot,.028],parent);
  S.box(w,head,.014,{parent:heading,color:'#dedbd0',edge:'#c4bdad'});
  const printed=(mount,at,partHeight,y0,y1)=>{
    const ink=set.printed(mount,at,w,partHeight,stock);
    ink.material.side=T.FrontSide;
    const uv=ink.geometry.getAttribute('uv'),xs=[];
    for(let i=0;i<uv.count;i++){
      xs.push(uv.getX(i));
      uv.setY(i,y0+(y1-y0)*uv.getY(i));
    }
    uv.needsUpdate=true;
    return {ink,uv,xs};
  };
  const title=printed(heading,[0,head/2,.011],head,plotHeight,1).ink;
  const flat=printed(parent,[0,bottom+plot/2,.033],plot,0,plotHeight);
  const turn=S.group([-w/2,bottom+plot/2,.033],parent);
  const lip=printed(turn,[0,0,0],plot,0,plotHeight);
  let last=-1;
  function strip(part,start,span,offset){
    const {ink,uv,xs}=part;
    ink.visible=span>.00001;
    if(!ink.visible)return;
    ink.scale.x=span;
    ink.position.x=offset+w*span/2;
    for(let i=0;i<uv.count;i++)uv.setX(i,start+span*xs[i]);
    uv.needsUpdate=true;
  }
  function reveal(amount){
    if(last===amount)return;
    last=amount;
    strip(flat,0,amount,-w/2);
    turn.position.x=w*(amount-.5);
    const edge=Math.min(.072,1-amount);
    turn.rotation.y=-1.08*Math.min(1,(1-amount)/.075);
    strip(lip,amount,edge,0);
  }
  return {heading,title,flat:flat.ink,turn,reveal};
}

export function metricInsert(S,set,parent,beats,images,aspect,feature,opening=false,side=1,cutoff=Infinity,continuous=false,availableFrom=0){
  const values=beats.filter(b=>b.kind==='value');
  if(!values.length)return null;
  for(const b of values){
    if(!Number.isFinite(b.at)||!Number.isFinite(b.end)||b.end<b.at)
      throw Error(feature+' 缺少真实行情起点或落点');
    const img=images.get(b.art);
    if(!img?.width||!img.height)throw Error(feature+' 缺少完整行情折牌原图 '+b.art);
  }
  const T=S.THREE,portrait=aspect<1;
  const actorWidth=opening?Math.min(6.3,aspect*6):Math.min(4.05,3.25*aspect);
  const width=actorWidth*(portrait?.39:.35);
  const height=Math.max(...values.map(b=>{
    const img=images.get(b.art);
    return Math.min(width*.98,width*img.height/img.width);
  }));
  const sign=side<0?-1:1;
  const foot=S.group([sign*actorWidth*(portrait?.39:.43),.035,opening?.93:portrait?.69:.78],parent);
  foot.rotation.y=-sign*(portrait?.08:.12);
  const face=S.group([0,.014,0],foot);
  const plotSupport=height*plotHeight;
  if(!continuous)S.box(width+.036,plotSupport+.012,.042,{parent:face,color:'#e6e2d7',edge:'#b8b4a6'});
  // The same front crease and returning support bear every phase of the spoken comparison.
  const brace=S.group([0,0,0],foot),braceLength=plotSupport*1.10;
  if(!continuous)S.box(width*.68,braceLength,.024,{parent:brace,color:'#c8c7b9'});
  const ink=S.group([0,.012,0],face);
  S.feature(feature,ink);
  const prints=continuous?[]:values.map(b=>makePrint(S,set,ink,images.get(b.art),width,height));
  const rise=continuous?readoutRise(values):null;
  const updatePad=continuous?printedReadout(S,set,ink,foot,values,images,width,height,opening,rise):null;
  function placeInFront(prior){
    const times=Array.from({length:25},(_,i)=>rise[0]+(rise[1]-rise[0])*i/24);
    const space=depthSweep(T,parent,foot,times,updatePad);
    const nudge=aheadOf(prior,space);
    foot.position.z+=nudge;
    updatePad(0);
    return {front:space.front+nudge};
  }
  const windows=continuous?sustainedReads(values,cutoff,availableFrom,opening):readingWindows(values,cutoff);
  function reads(t){
    const w=windows.find(w=>t>w.start && t<w.stop);
    if(!w)return 0;
    if(continuous)return S.ease(w.start,w.arrive,t)*(1-S.ease(w.out,w.stop,t));
    const follow=w.arrive>w.start?S.ease(w.start,w.arrive,t):1;
    const zoom=w.arrive>w.push?S.ease(w.push,w.arrive,t):follow;
    const enter=.12*follow+.88*zoom;
    return enter*(1-S.ease(w.out,w.stop,t));
  }
  let aimY=height*.54;
  function update(t){
    if(updatePad){updatePad(t);return;}
    const index=values.findLastIndex(b=>b.at<=t);
    const first=values[0].at;
    const open=S.ease(first,first+.31,t);
    face.rotation.x=-Math.PI/2+(Math.PI/2-(opening?.32:.10))*open;
    const topY=plotSupport*Math.cos(face.rotation.x);
    brace.rotation.x=Math.acos(Math.min(1,topY/braceLength));
    brace.position.z=plotSupport*Math.sin(face.rotation.x)-braceLength*Math.sin(brace.rotation.x);
    for(const print of prints){
      print.flat.visible=print.turn.visible=print.heading.visible=false;
    }
    aimY=height*.54;
    if(index<0)return;
    const b=values[index],current=prints[index],hasTravel=b.end>b.at;
    const progress=hasTravel?S.ease(b.at,b.end,t):1;
    current.flat.visible=current.turn.visible=true;
    current.reveal(.14+.86*progress);
    // A starting level can remain on the same stand during its fall/rise. The
    // generated result is never shown above the plot before the result word.
    const before=values[index-1],keepsStart=precedingLevel(before,b);
    const startTurn=Math.max(b.at,b.end-.19);
    const unroll=S.ease(startTurn,b.end+.09,t);
    current.heading.visible=true;
    current.title.visible=t>=b.end;
    current.heading.rotation.x=-(hasTravel?2.30:.60)*(1-unroll);
    if(hasTravel && !keepsStart)aimY=height*(.54-.31*S.ease(b.at,b.at+.26,t)*(1-unroll));
    if(t<b.end && keepsStart){
      const previous=prints[index-1];
      previous.heading.visible=previous.title.visible=true;
      previous.heading.rotation.x=-Math.PI*.48*S.ease(startTurn,b.end,t);
    }
  }
  const point=()=>face.localToWorld(new T.Vector3(0,aimY,.039));
  const corners=[-1,1].flatMap(sign=>[0,height].map(y=>new T.Vector3(sign*width/2,y,.039)));
  const eye=new T.Vector3(),axis=new T.Vector3(),right=new T.Vector3(),up=new T.Vector3(),v=new T.Vector3();
  const worldUp=new T.Vector3(0,1,0), filmHeight=36/Math.max(1,aspect);
  function compose(t,pose){
    const amount=reads(t);
    if(amount===0)return pose;
    const target=point();
    eye.fromArray(pose.eye);
    axis.subVectors(target,eye).normalize();right.crossVectors(axis,worldUp).normalize();up.crossVectors(right,axis);
    // 85 mm on a 36 mm gate; back off only to keep the whole physical print inside the frame.
    let tangent=filmHeight/(2*85);
    for(const corner of corners){
      face.localToWorld(v.copy(corner)).sub(eye);
      const depth=v.dot(axis);
      if(depth<=0)throw Error(feature+' 行情阅读时纸牌越过机位');
      tangent=Math.max(tangent,Math.abs(v.dot(right))/(depth*aspect*.87),Math.abs(v.dot(up))/(depth*.87));
    }
    const wideMM=filmHeight/(2*Math.tan(T.MathUtils.degToRad(pose.fov/2)));
    if(continuous)return blendReadingPose(T,pose,target,T.MathUtils.radToDeg(2*Math.atan(tangent)),amount);
    const closeMM=filmHeight/(2*tangent),mm=wideMM*Math.pow(closeMM/wideMM,amount);
    const look=pose.look.map((n,i)=>n+(target.getComponent(i)-n)*amount);
    return {...pose,look,fov:T.MathUtils.radToDeg(2*Math.atan(filmHeight/(2*mm)))};
  }
  update(0);
  return {update,point,compose,reads,rise,placeInFront};
}
