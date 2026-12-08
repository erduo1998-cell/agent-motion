// Print the episode's overview into the actual stage paper. All elements share its perspective and light.
export function installOpeningPrint(S,set,station,aspect,hook,overview,images){
  const T=S.THREE, spread=Math.min(1,aspect/(16/9));
  const portrait=aspect<1;
  const width=26*spread, depth=18, x0=-width/2, z0=-7.5, density=128;
  function illustrationInk(image,asset){
    const scale=790/Math.max(image.width,image.height);
    return set.texture(Math.round(image.width*scale),Math.round(image.height*scale),(g,w,h)=>{
      g.drawImage(image,0,0,w,h);
      const frame=g.getImageData(0,0,w,h);
      let visible=0;
      for(let p=0;p<frame.data.length;p+=4){
        const light=(frame.data[p]*.21+frame.data[p+1]*.72+frame.data[p+2]*.07)/255;
        frame.data[p+3]*=Math.pow(Math.max(0,(.96-light)/.96),.65);
        if(frame.data[p+3]>22)visible++;
        frame.data[p]=52;frame.data[p+1]=65;frame.data[p+2]=60;
      }
      if(visible<.001*w*h)throw Error('Missing printed opening illustration: '+asset);
      g.putImageData(frame,0,0);
    }).image;
  }
  function archiveInk(image,caption){
    return set.texture(780,510,(g,w)=>{
      const pad=14, iw=w-2*pad, ih=440;
      const scale=Math.max(iw/image.width,ih/image.height);
      const left=Math.min(image.width-iw/scale,Math.max(0,image.width/2-iw/scale/2));
      const top=Math.min(image.height-ih/scale,Math.max(0,image.height*.55-ih/scale/2));
      g.drawImage(image,left,top,iw/scale,ih/scale,pad,pad,iw,ih);
      const frame=g.getImageData(0,0,w,pad+ih);
      for(let y=pad;y<pad+ih;y++)for(let x=pad;x<pad+iw;x++){
        const p=4*(y*w+x),a=frame.data;
        const light=(a[p]*.21+a[p+1]*.72+a[p+2]*.07)/255;
        const feather=Math.min(1,(x-pad)/24,(pad+iw-x)/24,(y-pad)/24,(pad+ih-y)/24);
        a[p]=67;a[p+1]=80;a[p+2]=74;
        a[p+3]=255*feather*(.06+(1-light)*.88);
      }
      g.putImageData(frame,0,0);
      g.fillStyle='#556159';g.font='500 30px "Songti SC",serif';
      g.fillText(caption,pad,490,iw);
    }).image;
  }
  const lead=illustrationInk(images.get(overview.lead.asset),overview.lead.asset);
  const details=overview.details.map(item=>item.photo ? archiveInk(images.get(item.asset),item.photo.caption)
    : illustrationInk(images.get(item.asset),item.asset));
  const atlas=set.texture(Math.round(width*density),depth*density,g=>{
    g.translate(-x0*density,-z0*density);
    g.scale(density,density);
    function print(image,x,z,w,maxDepth,alpha){
      const width=Math.min(w*spread,maxDepth*image.width/image.height);
      g.globalAlpha=alpha;
      g.drawImage(image,x*spread+(w*spread-width)/2,z,width,width*image.height/image.width);
    }
    function type(value,x,z,size,maxWidth,weight,color,align='left'){
      const font=size=>weight+' '+size+'px "Songti SC","Noto Serif CJK SC",Georgia,serif';
      const max=maxWidth*spread;
      g.font=font(size*spread);
      const measured=g.measureText(value).width;
      if(measured>max)g.font=font(size*spread*max/measured);
      g.textAlign=align;
      g.fillStyle=color;
      g.fillText(value,x*spread,z);
    }
    print(lead,-9.62,-.23,6.84,6.2,.45);
    if(details[0])print(details[0],-3.73,6.20,5.1,3.9,.33);
    if(details[1])print(details[1],3.01,6.30,4.6,3.9,.28);
    g.globalAlpha=.46;
    type(overview.title,0,-.68,3.48,20.6,600,'#38433e','center');
    g.fillStyle='#687269';g.fillRect(-8.6*spread,-.06,17.2*spread,.024);
    g.fillStyle='#8c5147';g.fillRect(-8.6*spread,-.08,1.95*spread,.058);
    if(overview.subtitle)type(overview.subtitle,-8.57,.98,.73,7.9,500,'#536157');
    g.globalAlpha=portrait ? .47 : .42;
    const clueStart=portrait ? -.37 : 1.57;
    const clueGap=portrait ? .77 : 1.63;
    for(const [i,{text}] of overview.keywords.entries()){
      const z=clueStart+i*clueGap;
      type(text,4.8,z,1.04,6.4,500,'#45534b');
      g.fillStyle='#839087';g.fillRect(4.82*spread,z+.25,4.4*spread,.026);
    }
    g.globalAlpha=.88;
    if(hook)type(hook,-.28,5.90,1.04,9.0,600,'#27332d','center');
  });
  atlas.anisotropy=8;
  const amount={value:1};
  const floor=S.ground();
  const material=S.kit.cloneMaterial(floor.material);
  const paperCompile=material.onBeforeCompile;
  material.customProgramCacheKey=()=> 'paperstage-world-paper-ink';
  material.onBeforeCompile=shader=>{
    paperCompile(shader);
    shader.uniforms.openingInk={value:atlas};
    shader.uniforms.openingInkArea={value:new T.Vector4(x0,z0,width,depth)};
    shader.uniforms.openingInkAmount=amount;
    shader.vertexShader='varying vec2 vPaperPrintXZ;\n'+shader.vertexShader.replace(
      '#include <worldpos_vertex>',
      '#include <worldpos_vertex>\nvPaperPrintXZ = (modelMatrix * vec4(transformed,1.0)).xz;');
    shader.fragmentShader=`varying vec2 vPaperPrintXZ;
uniform sampler2D openingInk;
uniform vec4 openingInkArea;
uniform float openingInkAmount;
`+shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
    vec2 paperUV=(vPaperPrintXZ-openingInkArea.xy)/openingInkArea.zw;
    if(all(greaterThanEqual(paperUV,vec2(0.0))) && all(lessThanEqual(paperUV,vec2(1.0)))) {
      vec4 impression=texture2D(openingInk,vec2(paperUV.x,1.0-paperUV.y));
      diffuseColor.rgb*=mix(vec3(1.0),impression.rgb,impression.a*openingInkAmount);
    }`);
  };
  floor.material=material;
  const span=station.arrive-station.enter;
  const fade=t=>1-S.ease(Math.max(.55,station.enter-.56),station.enter+.70*span,t);
  return {update(t){amount.value=fade(t);},fade};
}
