// Canvas coordinates: x and y are the top-left of the available rectangle.
// Measure actual ink (including accents and descenders), then scale both axes
// together. This also works inside the unit-sized canvas of a painted paper.
const serif='Georgia, "Songti SC", "Noto Serif CJK SC", serif';
const sans='"PingFang SC", "Helvetica Neue", "Noto Sans CJK SC", sans-serif';
const em=256;

export function fitInk(ctx,text,{x,y,width,height,color='#302c28',family=serif,weight=600,align='left'}){
  ctx.save();
  ctx.font=weight+' '+em+'px '+family;
  ctx.textAlign='left';
  ctx.textBaseline='alphabetic';
  const m=ctx.measureText(text);
  const inkWidth=m.actualBoundingBoxLeft+m.actualBoundingBoxRight;
  const inkHeight=m.actualBoundingBoxAscent+m.actualBoundingBoxDescent;
  if(!inkWidth || !inkHeight || width<=0 || height<=0){
    ctx.restore();
    return {x,y,width:0,height:0};
  }
  const scale=Math.min(width/inkWidth,height/inkHeight);
  const w=inkWidth*scale,h=inkHeight*scale;
  const left=x+(align==='center'?(width-w)/2:align==='right'?width-w:0);
  const top=y+(height-h)/2;
  ctx.translate(left,top);
  ctx.scale(scale,scale);
  ctx.fillStyle=color;
  ctx.fillText(text,m.actualBoundingBoxLeft,m.actualBoundingBoxAscent);
  ctx.restore();
  return {x:left,y:top,width:w,height:h};
}

// Short names stay on one line. Longer show names can keep a readable ink
// height by breaking on word or Han-script boundaries, with balanced lines.
function titleLines(ctx,title,width,height){
  ctx.font='700 '+em+'px '+serif;
  const advance=s=>ctx.measureText(s).width;
  const chars=Array.from(title);
  const lines=[title];
  if(chars.length<=10 || advance(title)<width*em/(height*.52))return lines;
  let best=Infinity;
  for(let i=1;i<chars.length;i++){
    const left=chars.slice(0,i).join('').trimEnd();
    const right=chars.slice(i).join('').trimStart();
    if(!left || !right || !(/\s/u.test(chars[i-1]+chars[i]) || /\p{Script=Han}/u.test(chars[i-1]) && /\p{Script=Han}/u.test(chars[i])))continue;
    if(/^[·，。！？；：、,.!?;:)]/u.test(right))continue;
    const longest=Math.max(advance(left),advance(right));
    if(longest<best){lines[0]=left;lines[1]=right;best=longest;}
  }
  return lines;
}

export function nameTexture(set,title,detail){
  return set.texture(1200,430,g=>{
    const padding=30, width=1200-2*padding;
    const text=String(title).trim();
    const hasDetail=Boolean(detail?.trim());
    const top=hasDetail?16:22;
    const height=hasDetail?268:386;
    const lines=titleLines(g,text,width,height);
    const gap=lines.length===1?0:14;
    const lineHeight=(height-gap)/lines.length;
    lines.forEach((line,i)=>fitInk(g,line,{x:padding,y:top+i*(lineHeight+gap),
      width,height:lineHeight,color:'#302b26',family:serif,weight:700}));
    if(hasDetail)fitInk(g,detail.trim(),{x:padding+2,y:326,width:width-4,height:78,
      color:'#544a41',family:sans,weight:550});
  });
}
