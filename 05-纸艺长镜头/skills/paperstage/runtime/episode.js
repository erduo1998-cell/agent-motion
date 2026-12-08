import {installOpeningPrint} from './opening-print.js';
import {mountBoard,pageOpenAt} from './blocking.js';
import {referenceYear} from './reference-type.js';
import {referenceSet} from './reference-set.js';
import {episodeRoute} from './episode-route.js';
import {installPageLighting} from './page-lighting.js';
import {sourceSheets} from './source-sheet.js';
import {metricInsert} from './metric-insert.js';
import {actOnWords,subjectTrend,readoutCheck} from './performance.js';
import {nameTexture} from './paper-type.js';
import {depthSweep} from './paper-depth.js';
import {seatCast} from './cast-layout.js';
import {figures} from './figures.js';
import {atmosphere} from './air.js';

function canvas(width,height){
  const c=document.createElement('canvas');
  c.width=Math.max(1,Math.ceil(width)); c.height=Math.max(1,Math.ceil(height));
  return c;
}

function lettering(text){
  const probe=canvas(1,1).getContext('2d');
  const font='600 156px "Songti SC","Noto Serif CJK SC",Georgia,serif';
  probe.font=font;
  const bounds=probe.measureText(text);
  const top=bounds.actualBoundingBoxAscent, bottom=bounds.actualBoundingBoxDescent;
  const c=canvas(Math.max(20,bounds.width+16),Math.max(20,top+bottom+12));
  const g=c.getContext('2d');
  g.font=font;g.fillStyle='#334138';g.fillText(text,8,top+6);
  return c;
}

// A faint print has transparent negative space. Its carrier receives light in world space.
function lineImage(image,weight,asset){
  const scale=Math.min(1,960/Math.max(image.width,image.height));
  const c=canvas(image.width*scale,image.height*scale), g=c.getContext('2d');
  g.drawImage(image,0,0,c.width,c.height);
  const frame=g.getImageData(0,0,c.width,c.height);
  let mark=0;
  for(let k=0;k<frame.data.length;k+=4){
    const px=frame.data;
    const l=(px[k]*.28+px[k+1]*.56+px[k+2]*.16)/255;
    const ink=Math.max(0,(.96-l)/.96)*px[k+3]/255;
    if(ink>.07)mark++;
    px[k]=70;px[k+1]=84;px[k+2]=78;px[k+3]=Math.round(255*ink*weight);
  }
  if(mark<Math.max(1,c.width*c.height*.001))throw Error('Missing visible printed detail: '+asset);
  g.putImageData(frame,0,0);
  return c;
}

async function loadArt(T,episode,root){
  const ids=new Set();
  if(episode.opening?.asset)ids.add(episode.opening.asset);
  if(episode.openingDecor){
    ids.add(episode.openingDecor.figures.asset);
    for(const wing of episode.openingDecor.wings??[])ids.add(wing.asset);
    const overview=episode.openingDecor.overview;
    if(overview)for(const piece of [overview.lead,...overview.details])ids.add(piece.asset);
  }
  for(const page of episode.stops){
    if(page.figures)ids.add(page.figures.asset);
    for(const layer of ['subject','near','side','far'])ids.add(page[layer].asset);
    if(page.subject.part)ids.add(page.subject.part);
    for(const prop of page.props ?? [])ids.add(prop.asset);
  }
  for(const area of [episode.opening,...episode.stops]){
    for(const beat of area?.performance??[])if(beat.kind==='value')ids.add(beat.art);
  }
  const images=new Map();
  const loader=new T.ImageLoader();
  await Promise.all([...ids].map(async id=>{
    try{images.set(id,await loader.loadAsync(new URL(id+'.png',root).href));}
    catch{throw new Error('Missing episode art: art/'+id+'.png');}
  }));
  return images;
}

function cutout(S,image,height,maxWidth,thickness=.048){
  const h=Math.min(height,maxWidth*image.height/image.width);
  return S.kit.imageCard(image,{height:h,paper:S.paper,thickness,back:'kraft',
    backColor:'#dedcd4',edgeColor:'#aba899',contact:0,tooth:.10,alphaTest:.36});
}

function inkPlane(S,group,image,width,height,at){
  const T=S.THREE, texture=new T.CanvasTexture(image);
  texture.colorSpace=T.SRGBColorSpace;
  const material=new T.MeshLambertMaterial({map:texture,transparent:true,depthWrite:false,
    side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:-1});
  material.userData.paperInkThreshold=.035;
  const scale=Math.min(width/image.width,height/image.height);
  const w=image.width*scale, h=image.height*scale;
  const geometry=new T.PlaneGeometry(w,h);
  geometry.translate(0,h/2,0);
  const mesh=new T.Mesh(geometry,material);
  mesh.receiveShadow=true;
  return S.place(mesh,at,group);
}

function scenery(S,station,images,aspect){
  const {id,x,z,sign,item}=station;
  const group=S.pageContext(id+'-ink',S.group([x,.025,z]));
  const stock={};
  for(const [layer,weight] of [['near',.41],['side',.52],['far',.32]]){
    stock[layer]=lineImage(images.get(item[layer].asset),weight,item[layer].asset);
  }
  const spread=Math.min(1,aspect/(16/9));
  const floor=inkPlane(S,group,stock.near,4.2,2.5,[sign*1.25*spread,.012,2.40]);
  floor.rotation.order='YXZ';floor.rotation.set(-Math.PI/2,sign*.16,0,'YXZ');
  const wing=inkPlane(S,group,stock.side,5.5*spread,2.7,[-sign*2.95*spread,0,-1.55]);
  wing.rotation.y=sign*.27;
  const horizon=inkPlane(S,group,stock.far,10.8*spread,3.45,[sign*2.4*spread,0,-6.5]);
  horizon.rotation.y=-sign*.11;
  for(const [role,mesh] of Object.entries({near:floor,side:wing,far:horizon}))S.feature(id+'-'+role,mesh);
  return {wing,horizon,stock};
}

function referenceScenery(S,station,images,aspect,set){
  const {id,x,z,sign,item}=station;
  const group=S.pageContext(id+'-ink',S.group([x,.025,z]));
  const spread=Math.min(1,aspect/(16/9));
  const red=Array.isArray(item.proofs);
  const stamp=set.plateImage(images.get(item.near.asset),red?[115,65,55]:[57,79,64],1);
  const side=set.plateImage(images.get(item.side.asset),red?[133,102,92]:[92,110,100],.82);
  const far=set.plateImage(images.get(item.far.asset),red?[143,125,116]:[113,130,121],.78,{taper:true});
  function register(role,mesh){
    mesh.material.userData.paperInkThreshold=.035;
    return S.feature(id+'-'+role,mesh);
  }
  const floor=set.printed(group,[sign*1.35*spread,.012,1.46],4.18*spread,2.23,stamp,{flat:true,roll:sign*.17});
  floor.material.polygonOffset=true;floor.material.polygonOffsetFactor=-1;
  register('near',floor);
  function carrier(at,yaw){
    const g=S.group(at,group);g.rotation.order='YXZ';g.rotation.y=yaw;return g;
  }
  const open=item.setting==='landscape', room=item.setting==='room';
  const wing=carrier([-sign*(open?4.45:3.35)*spread,0,open?1.46:-1.1],sign*.29);
  const horizon=carrier([sign*(open?3.75:3.05)*spread,0,open?-7.8:-5.4],-sign*(open ? .10 : .32));
  function raised(group,height,width,tex){
    const piece=set.printed(group,[0,height/2,0],width*spread,height,tex);
    piece.castShadow=true;
    const T=S.THREE;
    piece.customDepthMaterial=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:tex,alphaTest:.46,side:T.DoubleSide});
    return piece;
  }
  if(open){
    register('side',raised(wing,3.58,6.77,side));
    register('far',raised(horizon,2.78,12.4,far));
  }else{
    // Bring the stands closer together in portrait, but leave enough printed
    // width for their outer edges to remain visible past the folded nameplate.
    const standWidth=Math.min(1,aspect);
    register('side',set.foldedSurface(wing,3.5*standWidth,room?1.38:1.88,room ? .65 : .48,side,'#d7d8cb').ink);
    const spaceForProof=item.proofs?.length?1.45:1;
    if(item.performance?.some(b=>b.kind==='value')){
      horizon.position.x+=sign*(aspect<1?.55:1.35);
    }
    register('far',set.foldedSurface(horizon,(room?6.0:5.3)*standWidth*spaceForProof,(room?2.92:2.61)*spaceForProof,room ? .16 : .36,far,'#d4d7cd').ink);
  }
  return {wing,horizon,floor};
}

function fadeStationScenery(S,scenery,lift){
  const meshes=[scenery.floor];
  for(const group of [scenery.wing,scenery.horizon])group.traverse(part=>{
    if(part.isMesh)meshes.push(part);
  });
  const stock=[];
  for(const mesh of meshes){
    const clone=original=>{
      const material=S.kit.cloneMaterial(original);
      stock.push({material,opacity:original.opacity,transparent:original.transparent});
      return material;
    };
    mesh.material=Array.isArray(mesh.material)?mesh.material.map(clone):clone(mesh.material);
    mesh.userData.openingCastsShadow=mesh.castShadow;
  }
  return t=>{
    const amount=lift(t);
    for(const {material,opacity,transparent} of stock){
      material.opacity=opacity*amount;
      const blended=transparent || amount<1;
      if(material.transparent!==blended){material.transparent=blended;material.needsUpdate=true;}
    }
    for(const mesh of meshes){
      mesh.visible=amount>.006;
      mesh.castShadow=mesh.userData.openingCastsShadow && amount>=1;
    }
  };
}

function namePrint(set,title,detail){
  return set.texture(1024,370,g=>{
    g.fillStyle='#33463e';g.font='bold 134px "Songti SC", Georgia, serif';
    g.fillText(title,12,detail?154:226,990);
    if(detail){g.fillStyle='#52615a';g.font='70px "Songti SC", Georgia, serif';g.fillText(detail,16,286,976);}
  });
}

function subject(S,station,parent,images,aspect,set,continuous){
  const {item,sign}=station, {form,motion,asset,part}=item.subject;
  const root=S.group([0,.025,0],parent);
  if(item.proofs?.length){
    root.position.x=aspect<1?0:-1.26;
    root.scale.setScalar(aspect<1?.82:.85);
  }
  const width=Math.min(4.05,3.25*aspect);
  const image=images.get(asset);
  const thumbnail=canvas(64,64), g=thumbnail.getContext('2d');
  g.drawImage(image,0,0,64,64);
  const px=g.getImageData(0,0,64,64).data;
  let painted=0, clear=0;
  for(let k=0;k<px.length;k+=4){
    if(px[k+3]<65)clear++;
    if(px[k+3]>128 && Math.min(px[k],px[k+1],px[k+2])<224)painted++;
  }
  if(painted<12 || (form==='cutout' && clear<80))
    throw Error(station.id+' 主体素材 '+asset+' 需要清晰印色；剪影须有透明外轮廓');
  const isProp=form==='structure', hasName=Boolean(item.caption) && form==='cutout';
  let cover,nameplate;
  const hero=cutout(S,image,isProp ? .70 : form==='document' ? 2.45 : 2.85,isProp ? width*.42 : width);
  S.place(hero,[isProp ? width*.22 : hasName ? -width*.16 : 0,isProp ? .20 : 0,.065],root);
  S.feature(station.id+'-subject',root);
  if(set && form==='document'){
    cover=set.archive(root,{...item.print,scale:Math.min(.755,width/4.9)});
    // The generated insert peeks out behind the typeset cover.
    cover.hinge.add(hero);
    hero.position.set(.05,.09,-.11);
    hero.rotation.x=-1.19;
  }else if(form==='document'){
    root.rotation.x=-.40;
    // Two independently inclined inner leaves remain visible along the near edge.
    for(const [i,tilt] of [[0,-.18],[1,-.31]]){
      const leaf=S.rect(hero.userData.card.width*.96,hero.userData.card.height*.96,{
        at:[.035*(i+1),.012,-.055*(i+1)],parent:root,color:'#d5d2c6',back:'plain',thickness:.028,edgeWidth:.012});
      leaf.rotation.x=tilt;
    }
  }
  const inks={paper:'#e6e3d9',edge:'#b5b4a9',ink:'#384641',accent:'#974e43'};
  for(const piece of item.subject.pieces ?? []){
    const T=S.THREE;
    const shape=piece.shape==='cylinder' ? new T.CylinderGeometry(.5,.5,1,32)
      : piece.shape==='ellipsoid' ? new T.SphereGeometry(.5,32,24)
      : new T.BoxGeometry(1,1,1);
    const mesh=new T.Mesh(shape,S.ink(inks[piece.stock ?? 'paper']));
    mesh.scale.fromArray(piece.size);
    mesh.castShadow=mesh.receiveShadow=true;
    S.place(mesh,piece.at,root);
    mesh.rotation.set(piece.shape==='fold' ? -.48 : 0,(piece.yaw ?? 0)*Math.PI/180,0);
  }
  let actor=hero;
  if(part){
    actor=cutout(S,images.get(part),1.28,width*.64,.034);
    S.place(actor,[sign*.60,.05,.21],root);
  }
  const arrivals=[];
  const parts=new Map([['subject',cover?.hinge ?? actor]]);
  for(const prop of item.props ?? []){
    const behind=prop.slot==='behind';
    const side=prop.slot==='left' ? -1 : prop.slot==='right' ? 1 : -sign;
    const group=S.group([side*width*(behind ? .34 : .39),.03,behind ? -.56 : .30],root);
    group.rotation.y=-side*.15;
    const card=cutout(S,images.get(prop.asset),behind ? 1.66 : 1.08,width*(behind ? .57 : .36),.036);
    S.place(card,[0,0,0],group);
    S.feature(station.id+'-prop-'+prop.asset,card);
    group.name=station.id+'-prop-'+prop.asset;
    parts.set(prop.asset,card);
    arrivals.push({group,at:item.entrances[prop.asset],target:prop.asset});
  }
  if(set && item.caption){
    if(cover){
      const main=item.caption==='2008' ? referenceYear(S,cover.face)
        : S.place(cutout(S,lettering(item.caption),1.64,4.05,.028),[0,.52,.043],cover.face);
      S.feature(station.id+'-caption',main);
    }else{
      const propOnRight=item.props?.some(p=>p.slot==='right');
      const x=(propOnRight ? -1 : 1)*width*(continuous ? .29 : propOnRight ? .25 : .35);
      const mount=S.group([x,.018,.43],root);
      mount.rotation.y=-sign*.13;
      const pivot=S.group([0,0,0],mount);
      pivot.name=station.id+'-caption';
      const modern=Boolean(item.performance);
      const plateWidth=continuous ? Math.min(1.85,width*.51,hero.userData.card.width*.75+.28) : modern ? Math.min(3.05,width*.85) : Math.min(2.30,width*.62);
      const plate=set.foldedSurface(pivot,plateWidth,continuous ? plateWidth*.285 : modern?1.05:.89,.22,
        (modern ? nameTexture : namePrint)(set,item.caption,item.print?.heading),'#dedcd1',.88);
      S.feature(station.id+'-caption',plate.ink);
      nameplate={stand:mount,id:station.id+'-caption',hero,from:station.reveals.caption[1]};
      parts.set('caption',mount);
      arrivals.push({group:pivot,at:item.entrances.caption,target:'caption',fold:plate.fold});
    }
  }else if(item.caption){
    const captionRoot=S.group([0,0,0],root);
    captionRoot.name=station.id+'-caption';
    if(item.entrances)arrivals.push({group:captionRoot,at:item.entrances.caption});
    const text=cutout(S,lettering(item.caption),form==='document' ? .53 : .34,form==='document' ? width*.86 : width*.44,.024);
    if(item.entrances)S.feature(station.id+'-caption',text);
    if(form==='document'){
      const strip=S.rect(Math.min(width,text.userData.card.width+.22),text.userData.card.height+.18,{
        color:'#e6e3d9',parent:captionRoot,at:[0,.22,.17],back:'plain',thickness:.019,edgeWidth:.008});
      S.place(text,[0,.06,.029],strip);
    }else{
      const w=text.userData.card.width+.20, h=text.userData.card.height+.19;
      const labelX=item.props?.some(p=>p.slot==='right') ? -width*.12 : width*.28;
      const label=S.rect(w,h,{color:'#dad9ce',parent:captionRoot,at:[labelX,.02,.38],
        back:'plain',thickness:.027,edgeWidth:.009});
      label.rotation.x=-.20;label.rotation.y=-sign*.13;
      S.place(text,[0,.08,.035],label);
    }
  }
  const words=item.performance??[];
  const values=words.filter(b=>b.kind==='value');
  const dataPlate=values.length ? metricInsert(S,set,parent,values,images,aspect,station.id+'-metric',false,sign,station.readEnd??station.end,continuous,station.readStart) : null;
  const trend=subjectTrend(S,words);
  const movementBase=actor.position.y;
  const move=actOnWords(S,parts,words);
  const restX=actor.position.x,restY=actor.position.y;
  const update=t=>{
    // A factual aside keeps the original composition. Make room only while the passage is read.

    if(!continuous && item.proofs?.length && item.proofs[0].until!==undefined){
      const weight=Math.max(0,...item.proofs.map(p=>{
        const start=Math.max(p.at,station.rise[0]);
        return S.ease(start,start+.32,t)*(1-S.ease(p.until-.22,p.until,t));
      }));
      root.position.x=aspect<1?0:-1.26*weight;
      root.scale.setScalar(1-((aspect<1?.18:.15)*weight));
    }
    for(const {group,at,target,fold} of arrivals){
      if(set){
        const [start,finish]=station.reveals[target];
        group.visible=t>=start;
        const open=S.ease(start,finish,t);
        if(fold)fold(open);
        else group.rotation.x=-(1-open)*Math.PI/2;
        continue;
      }
      const finish=Math.min(station.end,at+.36);
      const reveal=S.ease(at,finish,t);
      group.visible=t>=at;
      group.scale.y=.002+.998*reveal;
      group.rotation.x=(1-reveal)*Math.PI*.35;
    }
    if(item.performance){
      if(trend)actor.position.y=movementBase;
      move(t);
      if(trend)actor.position.y+=trend(t);
      dataPlate?.update(t);
      return;
    }
    const actionAt=set ? Math.max(station.rise[0],item.actionAt) : item.actionAt;
    const u=S.ease(actionAt,actionAt+Math.max(.05,Math.min(.72,(station.end-actionAt)*.8)),t);
    if(cover)return;
    if(motion==='open')actor.rotation.y=sign*(1-u)*.78;
    if(motion==='turn')actor.rotation.y=sign*(.25-u*.46);
    if(motion==='rise')actor.position.y=restY+u*.25;
    if(motion==='slide')actor.position.x=restX+sign*(u-.5)*.46;
  };
  const focus=new S.THREE.Vector3();
  function focusPoint(t){
    const main=cover ? cover.face.localToWorld(focus.set(0,1.38,.04)) : isProp ?
      root.localToWorld(focus.set(0,station.aimY,.10)) : actor.localToWorld(focus.set(0,actor.userData.card.height*.56,.035));
    return dataPlate ? main.lerp(dataPlate.point(),dataPlate.reads(t)) : main;
  }
  return {update,focusPoint,insert:dataPlate,nameplate,hero:cover?.file??hero};
}

export async function buildEpisode(S,episode,artRoot){
  if(!['paperstage-4.8','paperstage-4.9','paperstage-4.9.1','paperstage-5.0','paperstage-5.0.1','paperstage-5.1','paperstage-5.2','paperstage-5.3'].includes(episode.format))throw Error('Prepare a new episode from its SRT and original WAV');
  const current=['paperstage-5.0','paperstage-5.0.1','paperstage-5.1','paperstage-5.2','paperstage-5.3'].includes(episode.format);
  const continuous=['paperstage-5.2','paperstage-5.3'].includes(episode.format);
  const modern=continuous || episode.format==='paperstage-5.1';
  const {board,stations,cameraAt}=episodeRoute(S,episode);
  const set=current || episode.format==='paperstage-4.9.1' ? referenceSet(S) : null;
  const paper=mountBoard(S,board);
  S.buildPaperSet(board,cameraAt);
  const images=await loadArt(S.THREE,episode,artRoot);
  const aspect=S.w/S.h;
  const callbacks=[],sources=[],inserts=[],cast=[];
  const opening=episode.opening;
  const eventMap=episode.openingDecor?.overview
    ? installOpeningPrint(S,set,stations[0],aspect,opening?episode.title:'',episode.openingDecor.overview,images) : null;
  if(eventMap)callbacks.push(eventMap.update);
  const openingMount=continuous ? S.group([0,0,0],paper.mounts.title) : paper.mounts.title;
  if(continuous){
    const item=episode.openingDecor;
    const station={id:'hook',sign:1,item,end:stations[0].enter};
    const people=figures(S,set,openingMount,station,images,aspect);
    callbacks.push(people.update);
    cast.push({station,people,times:[people.from],protect:['hook','hook-lettering','hook-metric'],reads:t=>openingPlate?.reads(t)});
    if(board.openingFall)callbacks.push(t=>{
      const closed=S.ease(...board.openingFall,t);
      openingMount.rotation.x=closed*Math.PI/2;
      openingMount.scale.z=1-.985*closed;
    });
    S.cameraSolid('开场折页',openingMount);
  }
  const glyphs=cutout(S,lettering(episode.title),opening?.60:1.65,Math.min(opening?3.4:6.6,aspect*5.6),.13);
  const hook=opening ? cutout(S,images.get(opening.asset),2.95,Math.min(6.3,aspect*6),.075) : glyphs;
  S.feature('hook',S.place(hook,[0,.07,0],openingMount));
  let openingPlate;
  if(opening){
    if(!eventMap)S.feature('hook-lettering',S.place(glyphs,[0,.02,.72],openingMount));
    const move=actOnWords(S,new Map([['subject',hook]]),opening.performance);
    const trend=subjectTrend(S,opening.performance);
    const base=hook.position.y;
    callbacks.push(t=>{
      hook.position.y=base;
      move(t);
      if(trend)hook.position.y+=trend(t);
    });
    const values=opening.performance.filter(b=>b.kind==='value');
    if(values.length){
      openingPlate=metricInsert(S,set,openingMount,values,images,aspect,'hook-metric',true,1,board.openingFall?.[0]??stations[0].enter,continuous,0);
      callbacks.push(openingPlate.update);
    }
  }
  if(current)callbacks.push(atmosphere(S,stations,episode.atmosphere,modern,continuous));
  const focals=[t=>{
    const main=hook.localToWorld(new S.THREE.Vector3(0,hook.userData.card.height*.54,.065));
    return openingPlate ? main.lerp(openingPlate.point(),openingPlate.reads(t)) : main;
  }];
  const overview=[];
  function previewMark(spec,x,z,w,yaw){
    const ink=lineImage(images.get(spec.asset),.84,spec.asset);
    const actual=inkPlane(S,paper.mounts.title,ink,w,2.0,[x,.018,z]);
    actual.rotation.set(-Math.PI/2,yaw,0,'YXZ');
    const id='overview-'+overview.length;
    S.feature(id,actual);overview.push(id);
  }
  for(const [index,station] of stations.entries()){
    const stationScenery=set ? referenceScenery(S,station,images,aspect,set) : scenery(S,station,images,aspect);
    const {wing,horizon}=stationScenery;
    if(eventMap){
      const first=stations[0], span=first.arrive-first.enter;
      callbacks.push(fadeStationScenery(S,stationScenery,index===0
        ? t=>S.ease(first.enter+span*.25,first.arrive,t)
        : t=>.16+.84*S.ease(first.enter,first.arrive,t)));
    }
    const actor=subject(S,station,paper.mounts[station.id],images,aspect,set,continuous);
    let people;
    if(continuous){
      people=figures(S,set,paper.mounts[station.id],station,images,aspect);
      callbacks.push(people.update);
      S.cameraSolid(station.id,paper.mounts[station.id]);
      S.cameraSolid(station.id+'侧景',wing);
      S.cameraSolid(station.id+'远景',horizon);
    }
    const source=current ? await sourceSheets(S,station,paper.mounts[station.id],set,artRoot,aspect,modern,continuous) : null;
    if(continuous && (source || actor.insert)){
      const mount=paper.mounts[station.id];
      const poses=[station.arrive,station.readStart,station.readEnd];
      // Include intermediate poses for subjects animated during the handoff.
      for(const b of station.item.performance??[]){
        if(b.kind==='move' && b.target==='subject'){
          for(let i=0;i<=16;i++)poses.push(b.at+(b.end-b.at)*i/16);
        }
      }
      let depth=depthSweep(S.THREE,mount,actor.hero,poses,actor.update);
      const additions=[source,actor.insert].filter(Boolean).sort((a,b)=>a.rise[0]-b.rise[0]);
      for(const piece of additions)depth=piece.placeInFront(depth);
    }
    if(people){
      const prefix=station.id+'-';
      const props=station.item.props??[],proofs=station.item.proofs??[];
      const times=[people.from,station.readStart,...Object.values(station.reveals).map(r=>r[1]),
        ...proofs.map(p=>(Math.max(station.readStart,p.at)+p.until)/2)];
      cast.push({station,people,plate:actor.nameplate,times,reads:t=>Math.max(source?.reads(t)??0,actor.insert?.reads(t)??0),
        protect:[prefix+'subject',prefix+'caption',prefix+'metric',...props.map(p=>prefix+'prop-'+p.asset),proofs[0]?.id]});
    }
    sources.push(source);
    inserts.push(actor.insert);
    if(source){callbacks.push(source.update);station.evidenceReveals=source.reveals;}
    focals.push(source ? t=>source.focus(t,actor.focusPoint(t)) : actor.focusPoint);
    // The opening information map carries topic-specific printed clues in both wings.
    const col=index%2===0?-1:1, row=Math.floor(index/2);
    const spread=Math.min(1,aspect);
    if(index===0 && !eventMap){
      previewMark(continuous ? episode.openingDecor.wings[0] : station.item.near,-3.6*spread,2.0,3.6*spread,-.18);
      previewMark(continuous ? episode.openingDecor.wings[1] : station.item.side,3.7*spread,-.30,3.6*spread,.22);
    }
    if(!continuous)previewMark(station.item.far,col*3.1*spread,-1.9-row*1.9,3.2*spread,col*.13);
    callbacks.push(t=>{
      const u=pageOpenAt(S.ease,board.anchors[station.id].opening,t);
      wing.rotation.x=-(1-u)*Math.PI/2;
      horizon.rotation.x=-(1-u)*Math.PI/2;
      actor.update(t);
    });
  }
  function valueCheck(beat,plate,until,performance){
    if(!continuous)return {from:beat.end,until:Math.min(until,beat.end+.14)};
    const next=performance.find(b=>b.kind==='value' && b.at>beat.at);
    return readoutCheck(beat,plate.rise[1],until,next?.at);
  }
  function wordChecks(station,index){
    const item=station.item;
    return (item.performance??[]).filter(b=>b.kind!=='hold').map((b,i)=>{
      const name=b.target==='metric'?'metric':b.target==='subject' || b.target==='caption'?b.target:'prop-'+b.target;
      const settled=b.kind==='reveal'?
        (b.target==='subject'?station.rise[1]:station.reveals[b.target]?.[1]??b.at):b.end;
      const wait=b.kind==='value'?valueCheck(b,inserts[index],station.readEnd??station.end,item.performance):
        {from:settled,until:Math.min(station.end,settled+.14)};
      const close=b.kind==='value' && b.read && (!continuous || (inserts[index]?.reads(wait.from)??0)>.5);
      return {id:station.id+'-'+name,key:station.id+'-word-'+i,...wait,
        minArea:close ? .007 : .00035,
        minHeight:close ? .085*Math.min(1,aspect) : 0,
        minWidth:close ? .16 : 0};
    });
  }
  board.composition.measureBackdrop=Boolean(set);
  const openingChecks=(opening?.performance??[]).filter(b=>b.kind==='value').map((b,i)=>{
    const wait=valueCheck(b,openingPlate,board.openingFall?.[0]??stations[0].enter,opening.performance);
    return {id:'hook-metric',key:'hook-value-'+i,...wait,
      minArea:b.read && (!continuous || (openingPlate?.reads(wait.from)??0)>.5) ? .007 : .00035};
  });
  board.composition.semanticLayout={overview,worldOpening:Boolean(eventMap),words:modern ? [...openingChecks,...stations.flatMap(wordChecks)] : [],stations:stations.map((s,i)=>({
    id:s.id,read:[s.readStart,s.readEnd??s.end],insertWeight:continuous ? t=>Math.max(inserts[i]?.reads(t)??0,sources[i]?.reads(t)??0) : inserts[i]?.reads,closeReads:modern && !continuous ? (s.item.proofs??[]).map(p=>[p.at,p.until]) : [],pass:s.enter+(s.arrive-s.enter)*.52,
    reveals:Object.entries(s.item.entrances ?? {}).filter(([id])=>id!=='subject').map(([id,at])=>({
      id:s.id+(id==='caption' ? '-caption' : '-prop-'+id),
      from:set ? Math.max(s.readStart,s.reveals[id][1]) : Math.max(s.readStart,at+Math.min(.36,(s.end-at)*.65))
    })).concat(set && s.item.subject.form==='document' ? [{id:s.id+'-caption',from:s.readStart}] : [],s.evidenceReveals??[])
  }))};
  S.configureComposition(board);
  S.configurePageContexts(board);
  const lightAt=installPageLighting(S,board);
  const animate=t=>{
    paper.update(t);
    for(const update of callbacks)update(t);
    let pose=cameraAt(t);
    if(eventMap){
      const lift=eventMap.fade(t);
      pose={...pose,band:pose.band+.08*lift,blur:Math.max(0,pose.blur-3.2*lift)};
    }
    lightAt(t,pose);
    const i=stations.findIndex(s=>t<s.end);
    const index=i===-1 ? stations.length-1 : i, s=stations[index];
    const u=S.ease(s.enter,s.arrive,t);
    const focus=focals[index](t).clone().lerp(focals[index+1](t),u);
    if(openingPlate && t<stations[0].enter)pose=openingPlate.compose(t,pose);
    if(inserts[index])pose=inserts[index].compose(t,pose);
    if(modern && sources[index])pose=sources[index].compose(t,pose);
    S.view({...pose,focus});
  };
  if(continuous)seatCast(S,cast,animate);
  return animate;
}
