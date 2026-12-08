import year from './reference-year.mjs';
  export function makeLetters(S,group, outlines, transform, color, thick){
    const T=S.THREE;
    const shapes=[];
    for(const [offset,cmds] of outlines){
      const path=new T.ShapePath();
      for(const [kind,...args] of cmds){
        const a=args.map((v,i)=>transform(v,i,offset));
        if(kind==='M')path.moveTo(...a);if(kind==='L')path.lineTo(...a);if(kind==='Q')path.quadraticCurveTo(...a);
        if(kind==='C')path.bezierCurveTo(...a);if(kind==='Z')path.currentPath.closePath();
      }
      shapes.push(...path.toShapes());
    }
    const m=new T.Mesh(new T.ExtrudeGeometry(shapes,{depth:thick,bevelEnabled:false,curveSegments:8}),[S.ink(color),S.ink('#7e8275')]);
    m.castShadow=m.receiveShadow=true;group.add(m);
  }
export function referenceYear(S,parent){
  const titleYear=S.group([0,.67,.040],parent);
  const scale=1.94/year.em;
  makeLetters(S,titleYear,year.glyphs,(v,i,o)=>i%2?v*scale:(v+o-year.width/2)*scale,'#303a36',.022);
  return titleYear;
}
