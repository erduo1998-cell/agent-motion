// A station faces +Z. Reserve a separating plane in that space for the
// whole unfolding arc, using the mesh bounds rather than the card's pivot.
export function depthSweep(T,station,piece,poses,pose){
  station.updateWorldMatrix(true,false);
  const inverse=station.matrixWorld.clone().invert(), transform=new T.Matrix4();
  let back=Infinity,front=-Infinity;
  const meshes=[];
  piece.traverse(node=>{
    if(!node.isMesh)return;
    const geometry=node.geometry;
    if(!geometry.boundingBox)geometry.computeBoundingBox();
    meshes.push(node);
  });
  for(const time of poses){
    pose(time);
    piece.updateWorldMatrix(true,true);
    for(const mesh of meshes){
      const {min,max}=mesh.geometry.boundingBox;
      const m=transform.multiplyMatrices(inverse,mesh.matrixWorld).elements;
      const ax=m[2],ay=m[6],az=m[10],z=m[14];
      back=Math.min(back,z+ax*(ax<0?max.x:min.x)+ay*(ay<0?max.y:min.y)+az*(az<0?max.z:min.z));
      front=Math.max(front,z+ax*(ax<0?min.x:max.x)+ay*(ay<0?min.y:max.y)+az*(az<0?min.z:max.z));
    }
  }
  return {back,front};
}

export function aheadOf(earlier,later,gap=.16){
  return Math.max(0,earlier.front+gap-later.back);
}
