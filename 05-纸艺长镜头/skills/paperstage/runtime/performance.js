// Recompute from the word clock on every shutter sample, including seeks backwards.
export function actOnWords(S,objects,beats){
  const motions=beats.filter(b=>b.kind==='move');
  const rests=new Map();
  for(const b of motions){
    const obj=objects.get(b.target);
    if(!obj)throw Error('缺少表演实体 '+b.target);
    if(!rests.has(obj))rests.set(obj,{p:obj.position.clone(),r:obj.rotation.clone()});
  }
  return t=>{
    for(const [obj,rest] of rests){obj.position.copy(rest.p);obj.rotation.copy(rest.r);}
    for(const b of motions){
      const u=S.ease(b.at,b.end,t),o=objects.get(b.target);
      if(b.motion==='lift')o.position.y+=.50*u;
      if(b.motion==='lower')o.position.y-=.30*u;
      if(b.motion==='left')o.position.x-=.57*u;
      if(b.motion==='right')o.position.x+=.57*u;
      if(b.motion==='tilt')o.rotation.z+=.25*u;
      if(b.motion==='open')o.rotation.y-=.62*u;
    }
  };
}


// An entire spoken change moves the same subject continuously from one state to the next.
export function subjectTrend(S,beats){
  const steps=beats.filter(b=>b.kind==='value' && !b.read && b.metric.mode!=='level');
  if(!steps.length)return null;
  const delta=b=>{
    const m=b.metric;
    const sign=['fall','below'].includes(m.mode)?-1:['rise','above'].includes(m.mode)?1:Math.sign(m.value);
    const ratio=m.fromValue ? Math.abs((m.value-m.fromValue)/m.fromValue) :
      m.mode==='change' && m.unit==='%' ? Math.abs(m.value)/100 : .35;
    return sign*Math.min(1,.40+ratio);
  };
  const origin=delta(steps[0])<0?.85:.12;
  return t=>{
    let y=origin;
    for(const b of steps){
      const next=Math.min(1.25,Math.max(.02,y+delta(b)));
      y+=(next-y)*S.ease(b.at,b.end,t);
    }
    return y;
  };
}


// Both the physical hinge and the readability schedule use this opening window.
export function readoutRise(values){
  const start=values[0].at;
  return [start,Math.min(start+.42,values[1]?.at??Infinity)];
}

export function readoutCheck(beat,settled,cutoff,next=Infinity){
  const end=Math.min(cutoff,next);
  const interval=.14;
  // If another print replaces this one on its last word, check the visible
  // print during the final part of its own interval.
  const event=beat.end<end ? beat.end : end-interval;
  const from=Math.max(beat.at,settled,event);
  return {from,until:Math.min(end,from+interval)};
}
