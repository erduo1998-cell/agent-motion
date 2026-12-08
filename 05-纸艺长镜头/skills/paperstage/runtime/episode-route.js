import {buildCamera as referenceCamera} from './reference-camera.js';
import {readoutRise} from './performance.js';
import {ease} from './motion.js';

// Distances, lens and timing are in the approved 16 s set's world units.
const INITIAL_Z=13.85;
const lateral=z => -2.55*Math.sin(2*Math.PI*(INITIAL_Z-z)/24);
const lerp=(a,b,u)=>a+(b-a)*u;
const flightLength=i=>i===0 ? 1.68 : i%2 ? 1.84 : 1.99;

// Give reads and short flights their normal time when possible. In a tight
// interval, shorten both together without moving any spoken event.
function fitHandoff(windows,deadline,minFlight,preferredFlight,where){
  let scale=1, earliest=-Infinity, limiting;
  for(const [label,min,preferred] of windows){
    if(!Number.isFinite(min) || !Number.isFinite(preferred)){
      throw Error(where+' 的 '+label+' 缺少有效时间');
    }
    const first=min+minFlight;
    if(first>earliest){earliest=first;limiting=label;}
    const allowance=preferred-min+preferredFlight-minFlight;
    if(allowance>0)scale=Math.min(scale,(deadline-first)/allowance);
  }
  if(!Number.isFinite(deadline) || deadline+1e-9<earliest){
    throw Error(where+' 与 '+limiting+' 的展示或飞行窗口重叠，最早为 '+earliest.toFixed(3)+
      ' 秒（现为 '+deadline+' 秒）。请按真实词点调整归属、合站或重排。');
  }
  scale=Math.max(0,scale);
  const ready=Math.max(...windows.map(([,min,preferred])=>lerp(min,preferred,scale)));
  return {ready,scale};
}

// Called by both preparation and rendering, with the compiled voice clock.
export function voiceTimings({stops,durationSeconds,opening,openingDecor,fps,format}){
  if(!(Number.isFinite(fps) && fps>0))throw Error('口播路线需要有效输出帧率');
  if(!stops.length)throw Error('口播路线至少需要一处主体');
  // Two rendered frames establish a change; three show a flight between its endpoints.
  const twoFrames=2/fps, threeFrames=3/fps;
  const closing=['paperstage-5.2','paperstage-5.3'].includes(format);
  const closeMin=closing ? Math.max(.42,8/fps) : 0;
  const closeIdeal=closing ? Math.max(.70,closeMin) : 0;
  const transferMin=closing ? Math.max(.78,12/fps) : threeFrames;
  const conflicts=[];
  // Accumulate all short seams in 5.2 so a director can regroup the passage once.
  function allocate(windows,deadline,min,ideal,where){
    if(!closing)return fitHandoff(windows,deadline,min,ideal,where);
    try{return fitHandoff(windows,deadline,min,ideal,where);}
    catch(e){
      conflicts.push(e.message);
      return {ready:deadline-min,scale:0};
    }
  }
  const wordHold=Math.max(.50,twoFrames), flight=Math.max(.55,threeFrames);
  const performanceWindows=beats=>{
    const values=closing?beats.filter(b=>b.kind==='value'):[];
    const settled=values.length?readoutRise(values)[1]:0;
    return beats.map(beat=>{
      const spoken=beat.end??beat.at;
      const t=values.includes(beat)?Math.max(spoken,settled):spoken;
      return beat.kind==='hold' ? [beat.target+' hold',t,t] :
        [beat.target+' '+beat.kind+' 落点',t+twoFrames,t+wordHold];
    });
  };
  const first=stops[0].begin;
  const overview=Math.max(.25,twoFrames);
  const windows=[['开场全景',twoFrames,overview],...performanceWindows(opening?.performance??[])];
  // Read the onset before the carrier closes. Decorative follow-through can
  // finish during closure; figures.js limits its opening to this read window.
  const figureWindow=group=>['人物起折',group.at+threeFrames,group.at+Math.max(.42,threeFrames)];
  if(closing && openingDecor?.figures)windows.push(figureWindow(openingDecor.figures));
  const hookClose=closeMin, hookIdeal=closeIdeal;
  const preferredFlight=Math.max(flight,transferMin);
  const start=allocate(windows,first,Math.max(transferMin,hookClose),Math.max(preferredFlight,hookIdeal),'首站主体词点');
  const firstFlight=lerp(transferMin,preferredFlight,start.scale);
  const hookDuration=lerp(hookClose,hookIdeal,start.scale);
  const intro=.25+(1.35-.25)*(first-.80)/(3.03-.80);
  let enter=Math.max(start.ready,first-flightLength(0),Math.min(first-firstFlight,1.35,intro));
  const hookFall=hookDuration>0 ? [enter,enter+hookDuration] : null;
  const timings=stops.map((item,i)=>{
    const arrive=item.begin, next=stops[i+1];
    const secondary=Object.entries(item.entrances??{}).filter(([name])=>name!=='subject');
    const windows=[['主体折起',arrive+twoFrames*2,arrive+Math.max(.28,twoFrames)+wordHold],
      ...performanceWindows(item.performance??[])];
    if(closing && item.figures)windows.push(figureWindow(item.figures));
    if(!item.performance){
      const t=item.actionAt??arrive;
      windows.push(['主动作',t+twoFrames,t+wordHold]);
    }
    for(const [name,at] of secondary){
      if(at<arrive)throw Error('第 '+(i+1)+' 站 '+name+' 入场早于本站词点，请调整归属');
      windows.push([name+' 入场',at+twoFrames*2,at+Math.max(.16,twoFrames)+wordHold]);
    }
    for(const [p,proof] of (item.proofs??[]).entries()){
      // The source inset animates its highlight; its reader needs .70 s.
      const start=Math.max(proof.at,arrive);
      const cutoff=Math.min(proof.until??Infinity,Math.max(arrive,item.proofs[p+1]?.at??Infinity));
      if(cutoff-start<.70)throw Error('第 '+(i+1)+' 站原文阅读窗口不足 0.70 秒，请合并证据句或重排');
      windows.push(['原文阅读',Math.max(start+.70,proof.until??0),Math.max(start+1.1,proof.until??0)]);
    }
    const boundary=next ? '第 '+(i+2)+' 站词点' : '片尾';
    const {ready,scale}=allocate(windows,next?.begin??durationSeconds,Math.max(closeMin,next?transferMin:0),
      Math.max(closeIdeal,next?preferredFlight:0),boundary);
    const closeLength=lerp(closeMin,closeIdeal,scale);
    const end=next ? Math.max(ready,next.begin-flightLength(i+1)) : durationSeconds;
    const readEnd=next ? end : end-closeLength;
    const hold=lerp(twoFrames,wordHold,scale);
    const firstValue=item.performance?.find(b=>b.kind==='value');
    const valueDeadline=firstValue ? Math.max(arrive+twoFrames,firstValue.end??firstValue.at) : Infinity;
    const riseEnd=Math.min(arrive+.85,readEnd-hold,valueDeadline);
    const reveals=Object.fromEntries(secondary.map(([name,at])=>[
      name,[at,Math.min(at+.44,readEnd-hold)]
    ]));
    const timing={enter,arrive,end,rise:[arrive,riseEnd],readStart:riseEnd,reveals};
    if(closing){
      timing.readEnd=readEnd;
      timing.fall=[readEnd,readEnd+closeLength];
      if(i===0 && hookFall)timing.hookFall=hookFall;
    }
    enter=end;
    return timing;
  });
  if(conflicts.length)throw Error('以下接点需要把动作留在同一站，或把可调整的读窗前置，给合盖与飞行留出时间：\n'+conflicts.join('\n'));
  return timings;
}

function legacyTimings(stops,durationSeconds,calibrated){
  const entries=stops.map(item=>item.begin);
  if(calibrated){
    for(let i=1;i<stops.length;i++){
      const prev=stops[i-1], cue=stops[i].begin;
      const lastWord=Math.max(prev.actionAt,...Object.values(prev.entrances),...(prev.proofs??[]).map(p=>p.at+1.1));
      // Let the previous page unfold and leave its title readable before the
      // next approach. A tight narration window may compress this allowance.
      const standAt=Math.max(prev.begin,entries[i-1]+flightLength(i-1));
      const endOfReading=Math.max(0,...(prev.proofs??[]).map(p=>p.until??0));
      entries[i]=Math.min(cue,Math.max(cue-flightLength(i),standAt+.85+1,lastWord+.90,endOfReading));
    }
  }
  return stops.map((item,i)=>{
    const end=entries[i+1] ?? durationSeconds;
    const enter=i===0 ? Math.max(.00001,Math.min(Math.max(.1,item.begin-.01),end*.38))
                      : entries[i];
    // The voice can hold a station for much longer. Extend its slow read, not its transfer.
    const transfer=flightLength(i);
    const arrive=enter+Math.min(transfer,(end-enter)*.62);
    const riseStart=calibrated ? Math.max(item.begin,arrive) : Math.max(.000001,item.begin);
    const riseEnd=calibrated ? riseStart+Math.min(0.85,(end-riseStart)*.40) : Math.min(end,Math.max(riseStart+.001, Math.min(riseStart+1.24,arrive-.04)));
    const readStart=Math.min(end-.000001,Math.max(arrive,riseEnd));
    const reveals={};
    if(calibrated){
      // Preserve spoken order even when a short cue must wait for the camera.
      const secondary=Object.entries(item.entrances).filter(([name])=>name!=='subject');
      let ready=riseEnd;
      secondary.forEach(([name,cue],j)=>{
        const remaining=secondary.length-j;
        const at=Math.max(cue,ready);
        const finish=at+Math.min(.44,(end-at)/(remaining+1));
        reveals[name]=[at,finish];
        ready=finish;
      });
    }
    return {enter,arrive,end,readStart,rise:[riseStart,riseEnd],reveals};
  });
}

export function episodeRoute(S,episode){
  const {stops,durationSeconds}=episode;
  const title=[0,.025,4.7];
  const reference=referenceCamera(S);
  const closing=['paperstage-5.2','paperstage-5.3'].includes(episode.format);
  const voiced=closing || episode.format==='paperstage-5.1';
  const moving=voiced || ['paperstage-5.0','paperstage-5.0.1'].includes(episode.format);
  const times=voiced ? voiceTimings(episode)
                    : legacyTimings(stops,durationSeconds,moving || episode.format==='paperstage-4.9.1');
  let lastZ=-5.8;
  const stations=stops.map((item,i)=>{
    const {end,arrive}=times[i];
    const sign=item.sideOfRoute==='left' ? -1 : 1;
    if(i){
      const spacing=closing ? Math.min(1,(arrive-times[i].enter)/flightLength(i)) : 1;
      lastZ-=(i%2 ? 14 : 18.2)*spacing;
    }
    const readSeconds=Math.max(0,end-arrive);
    const drift=moving ? Math.min(5.2,.44*readSeconds) : Math.min(1.65,.15*readSeconds);
    const readZ=lastZ+(i===0 ? 5.86 : 6.45)+(moving ? drift*.65 : 0);
    const x=lateral(readZ)+sign*.65;
    const readY=item.subject.form==='document' ? 3.1 : 1.70;
    const aimY=item.subject.form==='document' ? 1.06 : 1.45;
    return {item,id:'station'+(i+1),sign,...times[i],z:lastZ,x,readZ,readY,aimY,drift};
  });
  const intro=stations[0].enter;
  const phases=[[1.35,3.03,5.47],[5.47,7.31,11.5],[11.5,13.49,16]];
  for(const [i,station] of stations.entries()){
    station.phase=phases[i===0 ? 0 : (i%2 ? 1 : 2)];
    station.startRef=reference(station.phase[0]);
    station.endRef=reference(station.phase[1]);
    station.readEndRef=reference(station.phase[2]);
  }
  function view(z,y,look,fov){
    return {eye:[lateral(z),y,z],look,fov,band:.18,blur:9};
  }
  function cameraAt(t){
    if(t<intro){
      // Finish the initial overhead move on the reference clock even for a long hook.
      const referenceTime=intro<=1.35 ? 1.35*t/intro : Math.min(1.35,t);
      const p=reference(referenceTime);
      const extra=Math.max(0,t-1.35);
      const z=p.eye[2]-.16*extra, y=p.eye[1]-.33*Math.min(8,extra);
      return view(z,y,p.look,p.fov);
    }
    let i=0;
    while(i+1<stations.length && t>=stations[i].end)i++;
    const s=stations[i], previous=stations[i-1], [a,b,c]=s.phase;
    const lookEnd=[s.x,s.aimY,s.z+.12];
    if(t<s.arrive){
      const u=(t-s.enter)/(s.arrive-s.enter);
      const r=reference(lerp(a,b,u)), from=s.startRef,to=s.endRef;
      const travel=(r.eye[2]-from.eye[2])/(to.eye[2]-from.eye[2]);
      const z0=previous ? previous.readZ-previous.drift : from.eye[2]-.16*Math.max(0,intro-1.35);
      const y0=previous ? previous.readY-.10 : from.eye[1]-.33*Math.min(8,Math.max(0,intro-1.35));
      const look0=previous ? [previous.x,previous.aimY,previous.z] : from.look;
      const gaze=(r.look[2]-from.look[2])/(to.look[2]-from.look[2]);
      const look=r.look.map((v,k)=>v+lerp(look0[k]-from.look[k],lookEnd[k]-to.look[k],gaze));
      const pose=view(lerp(z0,s.readZ,travel),r.eye[1]+lerp(y0-from.eye[1],s.readY-to.eye[1],travel),
        look,r.fov+lerp((previous ? 39 : from.fov)-from.fov,39-to.fov,travel));
      if(closing){
        // Swing outside the departing prop before crossing its hinge. Its open
        // footprint can include a readout or return support on the same side.
        const [cx,,cz]=previous ? [previous.x,0,previous.z] : title;
        const z=pose.eye[2], side=Math.sign(lateral(cz)-cx)||1;
        const lane=cx+side*(previous?2.8:4.05);
        const influence=ease(0,1,Math.min((z0-z)/Math.max(.01,z0-cz),
          (z-s.readZ)/Math.max(.01,cz-s.readZ)));
        if(side*(lane-pose.eye[0])>0)pose.eye[0]+=influence*(lane-pose.eye[0]);
        pose.eye[1]=Math.max(.88,pose.eye[1]);
      }
      return pose;
    }
    const u=Math.min(1,(t-s.arrive)/(s.end-s.arrive));
    const r=reference(lerp(b,c,u));
    const mapped=(r.eye[2]-s.endRef.eye[2])/(s.readEndRef.eye[2]-s.endRef.eye[2]);
    const progress=moving ? .8*u+.2*mapped : mapped;
    const pose=view(s.readZ-s.drift*progress,s.readY-.10*progress,
      [s.x,s.aimY,s.z+.12*(1-progress)],39);
    if(moving && s.end-s.arrive>6){
      const dt=t-s.arrive;
      const edge=Math.min(1,Math.max(0,dt/1.5),Math.max(0,(s.end-t)/1.5));
      const arc=.38*edge*edge*(3-2*edge)*Math.sin(dt*.72);
      pose.eye[0]+=arc;
      pose.eye[1]+=.24*arc;
    }
    return pose;
  }
  const titleLight={aim:[0,.66,.02],origin:[-1.6,4.9,3.5],angle:.84,rotate:.12,power:100,reach:14};
  const anchors={title:{position:title,opening:'title',light:titleLight}};
  const beats=[{space:'title',start:0,end:intro}];
  for(const s of stations){
    const doc=s.item.subject.form==='document';
    anchors[s.id]={position:[s.x,.025,s.z],context:s.id+'-ink',opening:{rise:s.rise,read:[s.readStart,s.readEnd??s.end],...(s.fall&&{fall:s.fall}),yaw:-s.sign*(doc ? .46 : .16)},
      light:doc ? {aim:[-.07,.83,.12],origin:[-2.2,4.3,3],angle:.58,rotate:.34,power:85,reach:14}
                : {aim:[-.32,1.65,.09],origin:[-2.3,4.2,3.8],angle:.51,rotate:-.32,power:58,reach:14}};
    beats.push({space:s.id,start:s.enter,end:s.end});
  }
  // A late first cue can follow the completed opening camera move.
  const board={schema:6,durationSeconds,fps:episode.fps,anchors,beats,
    composition:{paperTone:'#dedcd4',title:'hook',overview:episode.title},
    travel:{forward:[0,0,-1],focus:[],sCurve:{amplitude:-2.55,wavelength:24,diveEnd:intro}}};
  if(stations[0].hookFall)board.openingFall=stations[0].hookFall;
  return {board,stations,cameraAt};
}
