// Sample the production camera in a small depth-tested ID buffer. The color
// pass is never composited into the film. ID zero includes all other occluders.
export function createComposition(T, scene, camera, renderer, width, height) {
  const scale = 256 / Math.max(width, height);
  const w = Math.max(2, Math.round(width * scale)), h = Math.max(2, Math.round(height * scale));
  const target = new T.WebGLRenderTarget(w, h, {generateMipmaps:false});
  const pixels = new Uint8Array(w*h*4);
  const byRoot = new Map(), byName = new Map(), materials = new Map();
  const checkedLayout=new Set(),rootsById=new Map();
  let plan, beats, openingOnly, lastBucket = -1;

  function feature(name, root) {
    if (typeof name !== 'string' || !name || !root?.isObject3D || byName.has(name) || byRoot.has(root))
      throw new Error('Give each composition feature its own name and paper object: ' + name);
    const id = byName.size + 1;
    byName.set(name, id);
    byRoot.set(root, id);rootsById.set(id,root);
    return root;
  }
  function configure(board) {
    plan = board.composition;
    beats = board.beats;
    openingOnly = board.schema >= 5;
    if (!Array.isArray(beats) || !beats.length || beats[0].start !== 0 || beats.at(-1).end !== board.durationSeconds)
      throw new Error('Composition beats must cover the complete voice.');
    for (const [i,beat] of beats.entries()) {
      if (!(Number.isFinite(beat.end) && beat.end > beat.start) || (i && beat.start !== beats[i-1].end))
        throw new Error('Composition beats need contiguous voice times at ' + beat.space);
    }
    if (openingOnly) {
      if (!byName.has(plan?.title) || typeof plan.overview !== 'string' || !plan.overview.trim())
        throw new Error('Describe the opening panel and register its actual title strokes.');
      return;
    }
    if (!plan || !byName.has(plan.title) || !Array.isArray(plan.overview) || new Set(plan.overview).size < 3)
      throw new Error('The opening needs registered title strokes and at least three distinct overview clues.');
    const clue = name => name !== plan.title && byName.has(name) && typeof plan.details?.[name] === 'string' && plan.details[name].trim();
    if (!plan.overview.every(clue)) throw new Error('Register and describe each overview clue.');
    for (const beat of beats) {
      const sides = plan.flanks?.[beat.space];
      for (const side of ['left','right'])
        if (!Array.isArray(sides?.[side]) || !sides[side].length || !sides[side].every(clue))
          throw new Error('Name the physical ' + side + ' context at ' + beat.space);
      if (sides.left.some(name => sides.right.includes(name)))
        throw new Error('Use separate paper objects for the two flanks at ' + beat.space);
    }
  }

  function mask(original, id) {
    let variants = materials.get(original);
    if (!variants) materials.set(original, variants = new Map());
    let mat = variants.get(id);
    if (!mat) {
      mat = new T.MeshBasicMaterial({toneMapped:false, fog:false});
      mat.color.setRGB((id & 255)/255, ((id >> 8) & 255)/255, ((id >> 16) & 255)/255);
      // Keep the cutout texture's alpha, then emit an exact, unlit object ID.
      mat.onBeforeCompile = shader => {
        shader.fragmentShader = shader.fragmentShader.replace('#include <dithering_fragment>', 'gl_FragColor = vec4(diffuse, 1.0);');
      };
      variants.set(id, mat);
    }
    mat.map = original.map ?? null;
    mat.alphaMap = original.alphaMap ?? null;
    mat.opacity = original.opacity ?? 1;
    mat.alphaTest = Math.max(original.alphaTest ?? 0, original.transparent ? (original.userData.paperInkThreshold ?? .35) : 0);
    mat.side = original.side;
    mat.visible = original.visible && original.colorWrite !== false;
    mat.polygonOffset = original.polygonOffset;
    mat.polygonOffsetFactor = original.polygonOffsetFactor;
    mat.polygonOffsetUnits = original.polygonOffsetUnits;
    return mat;
  }

  function visiblePixels(only) {
    const saved = [], hidden = [];
    const previousTarget = renderer.getRenderTarget(), background = scene.background;
    const shadows = renderer.shadowMap.autoUpdate, autoClear = renderer.autoClear;
    try {
      scene.traverseVisible(obj => {
        if(obj.userData.paperAir){hidden.push(obj);return;}
        if (!obj.isMesh) {
          if (obj.isLine || obj.isSprite || obj.isPoints) hidden.push(obj);
          return;
        }
        let root = obj;
        while (root && !byRoot.has(root)) root = root.parent;
        const id = byRoot.get(root) ?? 0, original = obj.material;
        if(only && !only.has(id)){hidden.push(obj);return;}
        saved.push([obj,original]);
        obj.material = Array.isArray(original) ? original.map(m => mask(m,id)) : mask(original,id);
      });
      for (const obj of hidden) obj.visible = false;
      renderer.autoClear = true;
      renderer.shadowMap.autoUpdate = false;
      scene.background = new T.Color(0);
      renderer.setRenderTarget(target);
      renderer.render(scene, camera);
      renderer.readRenderTargetPixels(target,0,0,w,h,pixels);
    } finally {
      for (const [obj,original] of saved) obj.material = original;
      for (const obj of hidden) obj.visible = true;
      scene.background = background;
      renderer.shadowMap.autoUpdate = shadows;
      renderer.autoClear = autoClear;
      renderer.setRenderTarget(previousTarget);
    }
    const stats = new Map();
    for (let i=0; i<w*h; i++) {
      const p=i*4, id=pixels[p] + pixels[p+1]*256 + pixels[p+2]*65536;
      if (!id) continue;
      let s = stats.get(id);
      if (!s) stats.set(id, s = {n:0,x:0,y:0,l:1,r:0,b:1,t:0,left:0,right:0});
      const x=(i%w+.5)/w, y=(Math.floor(i/w)+.5)/h;
      s.n++; s.x+=x; s.y+=y;
      s.l=Math.min(s.l,x); s.r=Math.max(s.r,x); s.b=Math.min(s.b,y); s.t=Math.max(s.t,y);
      if (x < 1/3) s.left++;
      if (x > 2/3) s.right++;
    }
    return stats;
  }

  function check(time) {
    if (!plan) throw new Error('Configure the photographed composition in the scene template.');
    // Ink printed directly into a page and light falling on it have no object IDs.
    // The printed world map has no separate geometry to identify in the pixel pass.
    if (plan.semanticLayout) {
      const {overview,stations}=plan.semanticLayout;
      const station=stations.find(s=>s.read[0]<=time && time<=s.read[1]);
      const pass=stations.find(s=>Math.abs(time-s.pass)<.065);
      const close=Boolean(station && ((station.insertWeight?.(time)??0)>.03 ||
        station.closeReads?.some(([a,b])=>time>=a && time<b)));
      const key=time===0 ? 'overview' : station ? station.id+(close?':close:':':')+Math.min(2,Math.floor(3*(time-station.read[0])/(station.read[1]-station.read[0])))
        : pass ? pass.id+':pass' : null;
      const words=(plan.semanticLayout.words??[]).filter(r=>time>=r.from && time<r.until && !checkedLayout.has(r.key));
      const reveals=(station?.reveals ?? []).filter(r=>time>=r.from && time<(r.until??Infinity) && !checkedLayout.has(r.key??r.id));
      if((key && !checkedLayout.has(key)) || reveals.length || words.length){
        const stats=visiblePixels(), area=w*h;
        const count=name=>stats.get(byName.get(name))?.n ?? 0;
        for(const r of [...reveals,...words]){
          const box=stats.get(byName.get(r.id));
          if((r.minHeight && (!box || box.t-box.b<r.minHeight || box.r-box.l<r.minWidth)) ||
             count(r.id)<Math.max(3,area*(r.minArea??.0002)))throw Error(r.id+' 入场后没有足够的有效像素进入本机位 '+time.toFixed(2)+' 秒');
          checkedLayout.add(r.key??r.id);
        }
        if(time===0){
          const clues=overview.map(name=>stats.get(byName.get(name))).filter(s=>s && s.n>=Math.max(3,area*.00025));
          if(!plan.semanticLayout.worldOpening && (!clues.some(s=>s.x/s.n<.45) || !clues.some(s=>s.x/s.n>.55)))
            throw Error('开场须在中央钩子两侧各看见本期的题材印迹');
        }else if(station){
          // At an intentional source close-up the wings may be outside the lens.
          // The cited original is checked by its own projected-area reveal above.
          const layers=close ? {} : {subject:.008,near:.00012,side:.00012,far:.00012};
          for(const [role,min] of Object.entries(layers)){
            if(count(station.id+'-'+role)<Math.max(2,area*min))
              throw Error(station.id+' '+role+' 在 '+time.toFixed(2)+' 秒的阅读画面缺失或受遮挡');
          }
        }else{
          // A single old hero or the opening title must not cover the fly-through.
          for(const name of ['hook',...stations.map(s=>s.id+'-subject')]){
            if(count(name)>area*.68)throw Error(name+' 挡住穿行机位 '+time.toFixed(2)+' 秒');
          }
        }
        checkedLayout.add(key);
      }
    }
    if (openingOnly && time !== 0) return;
    const bucket = Math.floor(time*2);
    if (bucket === lastBucket) return;
    const stats = visiblePixels();
    const read = name => stats.get(byName.get(name));
    const area = w*h;
    const fail = message => { throw new Error(message + ' at ' + time.toFixed(2) + 's'); };
    if (time === 0) {
      const s = read(plan.title);
      if (!s || s.n < .003*area || s.r-s.l < .14 || s.t-s.b < .035 ||
          Math.abs((s.l+s.r)/2-.5) > .08 || Math.abs((s.t+s.b)/2-.5) > .08)
        fail('Opening hook strokes must be readable in the visual center of the frame');
      if (openingOnly) { lastBucket = bucket; return; }
      const clues = [...new Set(plan.overview)].map(read).filter(v => v && v.n >= .0025*area);
      const ys = clues.map(v => v.y/v.n);
      if (clues.length < 3 || !clues.some(v => v.x/v.n < .36) || !clues.some(v => v.x/v.n > .64) ||
          Math.max(...ys) < .57 || Math.min(...ys) > .5 || Math.max(...ys)-Math.min(...ys) < .18)
        fail('Spread visible story clues across the opening panel on both sides and at different heights');
    }
    const index = beats.findIndex(b => time < b.end);
    const current = beats[index < 0 ? beats.length-1 : index];
    const spaces = new Set([current.space]);
    for (const [i,b] of beats.entries()) {
      if (i && b.flight && time >= b.flight.times[0] && time <= b.flight.times[2]) {
        spaces.add(beats[i-1].space); spaces.add(b.space);
      }
    }
    for (const side of ['left','right']) {
      const names = [...spaces].flatMap(space => plan.flanks[space][side]);
      if (!names.some(name => (read(name)?.[side] ?? 0) >= area*.003))
        fail('Missing visible ' + side + ' story scenery at ' + current.space);
    }
    lastBucket = bucket;
  }
  function castInk(names,isolated=false){
    const ids=names.map(name=>byName.get(name));
    const stats=visiblePixels(isolated?new Set(ids):null);
    return ids.map(id=>stats.get(id));
  }
  function projectedInk(name){
    const id=byName.get(name);
    const root=rootsById.get(id);
    if(!root)return null;
    camera.updateMatrixWorld();root.updateWorldMatrix(true,true);
    const v=new T.Vector3(),bounds={l:Infinity,r:-Infinity,b:Infinity,t:-Infinity};
    root.traverseVisible(o=>{
      if(!o.isMesh)return;
      const g=o.geometry;
      if(!g.boundingBox)g.computeBoundingBox();
      const box=g.boundingBox;
      for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z]){
        v.set(x,y,z).applyMatrix4(o.matrixWorld).project(camera);
        bounds.l=Math.min(bounds.l,(1+v.x)/2);bounds.r=Math.max(bounds.r,(1+v.x)/2);
        bounds.b=Math.min(bounds.b,(1+v.y)/2);bounds.t=Math.max(bounds.t,(1+v.y)/2);
      }
    });
    return bounds.r>bounds.l ? bounds : null;
  }
  return {feature,configure,check,castInk,projectedInk};
}
