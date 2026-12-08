// Coordinates along the paper are measured on the ground, independently of lens aim.
export function serpentine(board, basePose) {
  const {forward, sCurve} = board.travel;
  const n = Math.hypot(forward[0], forward[2]);
  const f = [forward[0]/n, forward[2]/n], side = [-f[1],f[0]];
  const {amplitude:a, wavelength:w, diveEnd} = sCurve ?? {};
  if (!(n > 0 && w > 0 && Math.abs(a)/w >= .045 && Math.abs(a)/w <= .15 &&
        diveEnd > 0 && diveEnd < board.durationSeconds))
    throw new Error('Give the forward S route a diveEnd, signed amplitude and wavelength (.045–.15 amplitude/wavelength).');
  const start = basePose(0).eye;
  const progress = eye => (eye[0]-start[0])*f[0]+(eye[2]-start[2])*f[1];
  if (progress(basePose(board.durationSeconds).eye)-progress(basePose(diveEnd).eye) < w)
    throw new Error('After descending, travel at least one full S wavelength.');
  return t => {
    const pose = basePose(t), eye = pose.eye;
    const d = progress(eye);
    const lateral = (eye[0]-start[0])*side[0]+(eye[2]-start[2])*side[1];
    const shift = a*Math.sin(2*Math.PI*d/w)-lateral;
    return {...pose,eye:[eye[0]+shift*side[0],eye[1],eye[2]+shift*side[1]]};
  };
}

export function readingPages(board) {
  return Object.entries(board.anchors).filter(([,a])=>Array.isArray(a.opening?.rise)).map(([id,a])=>{
    const [start,end] = a.opening.read ?? [];
    if (!(Number.isFinite(start) && Number.isFinite(end) && start >= a.opening.rise[1] && start < end &&
          end <= (a.opening.fall?.[0] ?? board.durationSeconds) && end <= board.durationSeconds &&
          start >= board.travel.sCurve.diveEnd && typeof a.context === 'string' && a.context.trim()))
      throw new Error('Declare the on-voice read window and spatial context for '+id);
    return {id,context:a.context,start,end,base:a.position};
  });
}

export function checkReadingSpeed(board, cameraAt, fps) {
  const flights = board.beats.filter(b=>b.flight).map(b=>b.flight.times);
  const forward=board.travel.forward, n=Math.hypot(forward[0],forward[2]);
  function speeds(start,end) {
    const count=Math.max(2, Math.ceil((end-start)*fps));
    const dt=(end-start)/count, result=[];
    let p=cameraAt(start).eye;
    for(let i=1;i<=count;i++){
      const q=cameraAt(start+i*dt).eye;
      result.push(((q[0]-p[0])*forward[0]+(q[2]-p[2])*forward[2])/(n*dt));
      p=q;
    }
    return result.sort((a,b)=>a-b);
  }
  for(const page of readingPages(board)){
    const neighbors=[flights.filter(f=>f[2]<=page.start+.0001).at(-1), flights.find(f=>f[0]>=page.end-.0001)].filter(Boolean);
    if (!neighbors.length || flights.some(f=>f[0]<page.end-.0001 && f[2]>page.start+.0001))
      throw new Error('Separate the reading window from the fast transfer at '+page.id);
    const fast=Math.min(...neighbors.map(f=>{const v=speeds(f[0],f[2]);return v[Math.floor(v.length*.5)];}));
    const read=speeds(page.start,page.end);
    if (!(fast>0 && read[0]>fast*.0005 && read[Math.floor(read.length*.8)]<fast*.4))
      throw new Error('Keep a moving, slower read between fast transfers at '+page.id);
  }
}

// A real sweep bends the base stock up into the background. Both faces receive
// the same lights. Extent follows the actual route and anchor locations.
export function makePaperSweep(T,scene,ink,board,cameraAt) {
  const tone=board.composition.paperTone;
  if (!/^#[0-9a-f]{6}$/i.test(tone ?? '')) throw new Error('Set one paperTone for the floor and surround.');
  const f=new T.Vector3(...board.travel.forward).normalize(), side=new T.Vector3(-f.z,0,f.x);
  const points=Object.values(board.anchors).map(a=>a.position);
  for(let t=0;t<=board.durationSeconds;t+=.25) points.push(cameraAt(t).eye);
  points.push(cameraAt(board.durationSeconds).eye);
  const project=(p,v)=>p[0]*v.x+p[2]*v.z;
  const depth=points.map(p=>project(p,f)), across=points.map(p=>Math.abs(project(p,side)));
  const front=Math.min(...depth)-50, back=Math.max(...depth)+12;
  const half=Math.max(90,back-front,...across.map(x=>x+65)), radius=Math.max(9,(back-front)*.13);
  const profile=[[front,-.012],[back,-.012]];
  for(let i=1;i<=40;i++){
    const a=i*Math.PI/80;
    profile.push([back+radius*Math.sin(a),-.012+radius*(1-Math.cos(a))]);
  }
  profile.push([back+radius,half]);
  const pos=[], uv=[], index=[];
  for(const [i,[d,y]] of profile.entries()){
    for(const x of [-half,half]) {pos.push(f.x*d+side.x*x,y,f.z*d+side.z*x);uv.push(x*.18,(d+y)*.18);}
    if(i) {const a=i*2-2;index.push(a,a+1,a+3,a,a+3,a+2);}
  }
  const geo=new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setIndex(index);geo.computeVertexNormals();
  const sweep=new T.Mesh(geo,ink(tone));sweep.name='continuous paper surround';sweep.receiveShadow=true;
  scene.background.set(tone); scene.add(sweep);
  return sweep;
}

// Compare the lit scene with and without the registered secondary ink or
// shadow caster. This sees real occlusion, transparent edges and projected light.
export function pageContexts(T,scene,camera,renderer,w,h,litFrame) {
  const width=Math.max(80,Math.round(180*w/Math.max(w,h)));
  const height=Math.max(80,Math.round(width*h/w));
  const target=new T.WebGLRenderTarget(width,height);
  const on=new Uint8Array(width*height*4), off=on.slice();
  const groups=new Map(), seen=new Set();
  let pages=[],measureBackdrop=false;
  function register(id,group){
    if(!group?.isObject3D || groups.has(id)) throw new Error('Register one world group for '+id);
    groups.set(id,group);return group;
  }
  function configure(board) {
    measureBackdrop=Boolean(board.composition?.measureBackdrop);
    pages=readingPages(board);
    for(const p of pages) if(!groups.has(p.context)) throw new Error('Missing raised context for '+p.id+': '+p.context);
  }
  function check(t) {
    for(const p of pages){
      if(t<p.start || t>p.end) continue;
      const bucket=p.id+':'+Math.min(2,Math.floor(3*(t-p.start)/(p.end-p.start)));
      if(seen.has(bucket)) continue;
      const group=groups.get(p.context);
      const wasVisible=group.visible, prior=renderer.getRenderTarget();
      const base=new T.Vector3(...p.base), eyeDistance=base.distanceTo(camera.position);
      const box=new T.Box3().setFromObject(group);
      if(!wasVisible || box.max.y < base.y+.055*eyeDistance)
        throw new Error('Spatial context stays on the floor at '+p.id+' '+t.toFixed(2)+'s');
      try{
        renderer.setRenderTarget(target);
        for(const [visible,pixels] of [[true,on],[false,off]]){
          group.visible=visible;
          if(measureBackdrop)litFrame(t,target);
          else renderer.render(scene,camera);
          renderer.readRenderTargetPixels(target,0,0,width,height,pixels);
        }
      } finally {group.visible=wasVisible;renderer.setRenderTarget(prior);}
      const floorY=(base.project(camera).y*.5+.5)*height;
      let changed=0, low=height, high=-1, ink=0;
      for(let y=Math.max(0,Math.ceil(floorY+.02*height));y<height;y++){
        for(let x=0;x<width;x++){
          const i=4*(y*width+x);
          const delta=Math.max(Math.abs(on[i]-off[i]),Math.abs(on[i+1]-off[i+1]),Math.abs(on[i+2]-off[i+2]));
          if(delta<3)continue;
          if(delta>=8)ink++;
          changed++;low=Math.min(low,y);high=Math.max(high,y);
        }
      }
      if(changed<width*height*.001 || high-low<height*.035)
        throw new Error('The low camera cannot see the raised ink/shadow above the fold at '+p.id+' '+t.toFixed(2)+'s');
      // The original's quietest reading still covers 11.4% above the floor.
      if(measureBackdrop && ink<width*height*.09)
        throw new Error('焦外经过景深与调色后过淡：'+p.id+' '+t.toFixed(2)+'s');
      seen.add(bucket);
    }
  }
  return {register,configure,check};
}
