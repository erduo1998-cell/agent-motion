// The sweep encloses the eye and all four corners of the production near plane.
// Run after composition, including any close-up camera adjustments.
export function createCameraClearance(T,camera){
  const roots=new Map(), prior=new Map(), alphaCache=new WeakMap(), boxes=new WeakMap();
  let meshes=null, lastTime=null, checked=0;
  const projection=new T.Vector3(), eye=new T.Vector3(), localEye=new T.Vector3();
  const from=new T.Vector3(),delta=new T.Vector3(),inverse=new T.Matrix4();
  const sweep=new T.Box3(),bounds=new T.Box3(),triangle=new T.Triangle();
  const ray=new T.Ray(),hit=new T.Vector3(),edgeHit=new T.Vector3(),bary=new T.Vector3();
  const uv=new T.Vector2(),uvPoint=new T.Vector2();
  const vertices=[triangle.a,triangle.b,triangle.c];
  const indices=[0,0,0];

  function register(name,root){
    if(!root?.isObject3D || !name)throw Error('摄影净空需要已建好的实体根和名字');
    roots.set(root,name);meshes=null;
    return root;
  }
  function alphaAt(texture,coord,channel){
    if(!texture)return 1;
    let info=alphaCache.get(texture);
    if(!info || info.version!==texture.version){
      const image=texture.image;
      if(!image?.width || !image?.height)return 1;
      let data=image.data;
      if(!data && typeof document!=='undefined'){
        const canvas=document.createElement('canvas');
        canvas.width=image.width; canvas.height=image.height;
        const context=canvas.getContext('2d',{willReadFrequently:true});
        context.drawImage(image,0,0);
        data=context.getImageData(0,0,canvas.width,canvas.height).data;
      }
      if(!data || data.length!==image.width*image.height*4)return 1;
      info={data,width:image.width,height:image.height,version:texture.version};
      alphaCache.set(texture,info);
    }
    uvPoint.copy(coord);texture.updateMatrix();texture.transformUv(uvPoint);
    const x=T.MathUtils.clamp(Math.floor(uvPoint.x*info.width),0,info.width-1);
    const y=T.MathUtils.clamp(Math.floor(uvPoint.y*info.height),0,info.height-1);
    return info.data[4*(y*info.width+x)+channel]/255;
  }
  function visibleInk(mesh,material,point){
    const threshold=Math.max(material.alphaTest||0,material.transparent ?
      (material.userData.paperInkThreshold??.035) : 0);
    if(!threshold || (!material.map && !material.alphaMap))return true;
    const attr=mesh.geometry.attributes.uv;
    if(!attr || !triangle.getBarycoord(point,bary))return true;
    uv.set(0,0);
    for(let k=0;k<3;k++){
      const w=bary.getComponent(k);
      uv.x+=attr.getX(indices[k])*w;uv.y+=attr.getY(indices[k])*w;
    }
    return material.opacity*alphaAt(material.map,uv,3)*alphaAt(material.alphaMap,uv,1)>=threshold;
  }
  function touchesFace(mesh,material,length,radius2){
    // A segment and a triangle have their nearest points at an intersection,
    // at a segment endpoint, or on a triangle edge. Work in actual world units.
    if(length && ray.intersectTriangle(...vertices,false,hit)
        && hit.distanceToSquared(from)<=length*length && visibleInk(mesh,material,hit))return true;
    for(const centre of [from,eye]){
      triangle.closestPointToPoint(centre,hit);
      if(hit.distanceToSquared(centre)<=radius2 && visibleInk(mesh,material,hit))return true;
    }
    if(length)for(let k=0;k<3;k++){
      const d=ray.distanceSqToSegment(vertices[k],vertices[(k+1)%3],hit,edgeHit);
      if(d<=radius2 && hit.distanceToSquared(from)<=length*length && visibleInk(mesh,material,edgeHit))return true;
    }
    return false;
  }
  function visible(object){
    for(let p=object;p;p=p.parent)if(!p.visible)return false;
    return true;
  }
  function check(t){
    camera.updateWorldMatrix(true,false);
    camera.getWorldPosition(eye);
    const near=camera.near;
    const rim=.035; // A small stand-off keeps paper away from the lens lip.
    let radius=0;
    for(const x of [-1,1])for(const y of [-1,1]){
      projection.set(x,y,-1).unproject(camera);
      radius=Math.max(radius,projection.distanceTo(eye));
    }
    camera.getWorldDirection(projection);
    eye.addScaledVector(projection,near*.5);
    radius=Math.sqrt(Math.max(0,radius*radius-.75*near*near))+rim;
    if(!meshes){
      meshes=new Map();
      for(const [root,name] of roots)root.traverse(o=>{if(o.isMesh)meshes.set(o,name);});
    }
    if(!meshes.size)throw Error('摄影净空未登记任何实际网格');
    // Keep pose changes between samples in the mesh's own frame, including
    // moving paper. Arbitrary backwards seeks begin a fresh instantaneous test.
    const continuous=lastTime!==null && t>=lastTime;
    for(const root of roots.keys())root.updateWorldMatrix(true,true);
    for(const [mesh,name] of meshes){
      const geometry=mesh.geometry;
      if(!visible(mesh) || !geometry.attributes.position){prior.delete(mesh);continue;}
      inverse.copy(mesh.matrixWorld).invert();
      localEye.copy(eye).applyMatrix4(inverse);
      const previous=prior.get(mesh);
      if(continuous && previous)from.copy(previous).applyMatrix4(mesh.matrixWorld);
      else from.copy(eye);
      if(previous)previous.copy(localEye);
      else prior.set(mesh,localEye.clone());
      const pos=geometry.attributes.position;
      if(boxes.get(geometry)!==pos.version){
        geometry.computeBoundingBox();boxes.set(geometry,pos.version);
      }
      sweep.makeEmpty().expandByPoint(from).expandByPoint(eye).expandByScalar(radius);
      bounds.copy(geometry.boundingBox).applyMatrix4(mesh.matrixWorld);
      if(!sweep.intersectsBox(bounds))continue;
      const report=()=>{throw Error('摄影净空：'+name+' 在 '+t.toFixed(3)+' 秒进入相机近裁面或机位通道');};
      const material=mesh.material;
      const active=m=>m?.visible && m.colorWrite!==false && m.opacity>0 &&
        m.opacity>=Math.max(m.alphaTest||0,m.transparent ? (m.userData.paperInkThreshold??.035) : 0);
      if(geometry.type==='BoxGeometry' && geometry.boundingBox.containsPoint(localEye)){
        const solid=m=>active(m) && !m.transparent && !m.alphaTest;
        if(Array.isArray(material) ? geometry.groups.length===6 && geometry.groups.every(g=>solid(material[g.materialIndex])) :
           solid(material))report();
      }
      delta.subVectors(eye,from);
      const length=delta.length();
      if(length)ray.set(from,delta.multiplyScalar(1/length));
      const index=geometry.index, count=index?.count??pos.count;
      const groups=Array.isArray(material)?geometry.groups:[{start:0,count,materialIndex:0}];
      for(const group of groups){
        const mat=Array.isArray(material)?material[group.materialIndex]:material;
        if(!active(mat))continue;
        const start=Math.max(group.start,geometry.drawRange.start);
        const end=Math.min(count,group.start+group.count,geometry.drawRange.start+geometry.drawRange.count);
        for(let i=start;i+2<end;i+=3){
          for(let k=0;k<3;k++){
            indices[k]=index?index.getX(i+k):i+k;
            mesh.getVertexPosition(indices[k],vertices[k]).applyMatrix4(mesh.matrixWorld);
          }
          if(touchesFace(mesh,mat,length,radius*radius))report();
        }
      }
    }
    lastTime=t;checked++;
  }
  function scan(duration,fps,apply){
    if(!(duration>0 && fps>0))throw Error('摄影净空需要时长及输出帧率');
    if(!roots.size)throw Error('摄影净空缺少本期实际几何');
    lastTime=null;prior.clear();checked=0;
    try{
      const steps=Math.ceil(duration*fps*2);
      for(let i=0;i<=steps;i++){
        const t=Math.min(duration,i/(fps*2));
        apply(t);check(t);
      }
      return {samples:checked,meshes:meshes.size,duration};
    }finally{lastTime=null;prior.clear();apply(0);}
  }
  return {register,check,scan};
}
