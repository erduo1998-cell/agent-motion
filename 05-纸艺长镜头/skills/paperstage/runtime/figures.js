// A separate generated silhouette supplies the people and their specific
// actions. Trim the outside air so the physical foot, not the PNG border, rests
// on the crease. The same station mount carries the people during page closure.
function trimFigures(image,id){
  if(!image)throw Error('缺少微缩人物原图 '+id);
  const w=image.naturalWidth||image.width,h=image.naturalHeight||image.height;
  const scale=Math.min(1,256/Math.max(w,h));
  const probe=document.createElement('canvas');
  probe.width=Math.max(1,Math.round(w*scale));
  probe.height=Math.max(1,Math.round(h*scale));
  const g=probe.getContext('2d');
  g.drawImage(image,0,0,probe.width,probe.height);
  const pixels=g.getImageData(0,0,probe.width,probe.height).data;
  let left=probe.width,top=probe.height,right=-1,bottom=-1,clear=0;
  for(let y=0;y<probe.height;y++)for(let x=0;x<probe.width;x++){
    if(pixels[(y*probe.width+x)*4+3]<64){clear++;continue;}
    left=Math.min(left,x);top=Math.min(top,y);right=Math.max(right,x);bottom=Math.max(bottom,y);
  }
  if(right<=left || bottom<=top || clear<.04*probe.width*probe.height){
    throw Error('微缩人物 '+id+' 需要单独的透明剪影及落脚边');
  }
  const x=Math.max(0,Math.floor((left-1)*w/probe.width));
  const y=Math.max(0,Math.floor((top-1)*h/probe.height));
  const out=document.createElement('canvas');
  const cw=Math.min(w,Math.ceil((right+2)*w/probe.width))-x;
  const ch=Math.min(h,Math.ceil((bottom+2)*h/probe.height))-y;
  const ratio=Math.min(1,512/Math.max(cw,ch));
  out.width=Math.max(1,Math.round(cw*ratio));
  out.height=Math.max(1,Math.round(ch*ratio));
  out.getContext('2d').drawImage(image,x,y,cw,ch,0,0,out.width,out.height);
  return out;
}

export function figures(S,set,parent,station,images,aspect){
  const item=station.item.figures;
  const start=Math.max(item.at,station.rise?.[0]??0);
  const closeAt=station.readEnd??station.end;
  if(!(start<closeAt))throw Error(station.id+' 人物动作须在本站开始合盖前起折');
  const finish=start+Math.min(.42,(closeAt-start)*.58);
  const image=trimFigures(images.get(item.asset),item.asset);
  const back=item.slot==='behind', portrait=aspect<1;
  const side=item.slot==='left'?-1:item.slot==='right'?1:-(station.sign??1);
  const height=Math.min(back?.82:.72,(portrait?.85:1.52)*image.height/image.width);
  const figure=S.kit.imageCard(image,{height,paper:S.paper,thickness:.018,back:'kraft',
    backColor:'#d4cfc2',edgeColor:'#aaa395',contact:0,tooth:.08,alphaTest:.36});
  // A rear group shows past the shoulder rather than directly behind the torso.
  const x=side*(back?(portrait?.82:1.65):(portrait?.69:2.02));
  const stand=S.group([x,.032,back?-.61:.63],parent);
  stand.rotation.y=0; // Shared cutout plane and eye line with the hero.
  const hinge=S.group([0,0,0],stand);
  S.place(figure,[0,0,0],hinge);
  S.feature(station.id+'-figures',figure);
  function update(t){
    hinge.visible=t>=start;
    const opening=S.ease(start,finish,t);
    const page=station.rise?S.ease(...station.rise,t):1;
    // The page already contributes (1 - page) quarter turns. Add only the
    // difference when a person stands later than the page.
    hinge.rotation.x=Math.max(0,page-opening)*Math.PI/2;
    const reaction=S.ease(finish,finish+.32,t)-S.ease(finish+.32,finish+.88,t);
    figure.rotation.z=-side*.064*reaction;
  }
  update(0);
  return {update,stand,id:station.id+'-figures',from:finish,side};
}
