export function referenceSet(S){
  const T=S.THREE;
  function texture(w,h,draw){
    const c=document.createElement('canvas');c.width=w;c.height=h;
    draw(c.getContext('2d'),w,h);
    const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;
    return tex;
  }
  const geometry=(width,height,curve)=>{
    const geo=new T.PlaneGeometry(width,height,44,1),p=geo.attributes.position;
    for(let i=0;i<p.count;i++)p.setZ(i,curve*(2*p.getX(i)/width)**2);
    geo.computeVertexNormals();return geo;
  };
  function printed(parent,at,width,height,tex,{yaw=0,roll=0,curve=0,flat=false}={}){
    const material=new T.MeshLambertMaterial({map:tex,transparent:true,side:T.DoubleSide,alphaTest:.025,depthWrite:true});
    const face=new T.Mesh(geometry(width,height,curve),material);
    face.position.set(...at);face.rotation.order='YXZ';face.rotation.set(flat?-Math.PI/2:0,yaw,roll);
    face.receiveShadow=true;parent.add(face);return face;
  }
  // The source plates are independent AI-generated prints. Subtract the scan
  // white so the actual paper, its normal and the scene's lights stay visible.
  function plateImage(img,ink,opacity,{taper=false,keepAlpha=true}={}){
    return texture(img.width,img.height,(g,w,h)=>{
      g.drawImage(img,0,0);
      const image=g.getImageData(0,0,w,h), pixels=image.data;
      for(let y=0;y<h;y++)for(let x=0;x<w;x++){
        const k=4*(y*w+x),density=Math.min(1,Math.max(0,(244-pixels[k])/205));
        const edge=taper?Math.min(1,x/(w*.15),(w-x-1)/(w*.13)):1;
        for(let c=0;c<3;c++)pixels[k+c]=Math.round(196+(ink[c]-196)*density*opacity);
        pixels[k+3]=Math.min(1,density*1.65)*(keepAlpha ? pixels[k+3] : 255)*edge;
      }
      g.putImageData(image,0,0);
    });
  }
  function foldedSurface(parent,width,height,tilt,print,stock,inkMargin=.93){
    const face=S.group([0,.018,0],parent);face.rotation.x=-tilt;
    const sheet=S.box(width,height,.045,{parent:face,color:stock,edge:'#c3c3b6'});
    const topY=height*Math.cos(tilt),topZ=-height*Math.sin(tilt);
    const returnLength=topY/Math.cos(.36);
    const foot=S.group([0,0,topZ-topY*Math.tan(.36)],parent);foot.rotation.x=.36;
    S.box(width,returnLength,.039,{parent:foot,color:stock});
    const ink=printed(face,[0,height*.52,.034],width*inkMargin,height*.82,print);
    function fold(open){
      const angle=-(Math.PI/2+(tilt-Math.PI/2)*open);
      face.rotation.x=angle;
      const y=height*Math.cos(angle), z=height*Math.sin(angle);
      const backAngle=Math.acos(Math.max(0,Math.min(1,y/returnLength)));
      foot.rotation.x=backAngle;
      foot.position.z=z-returnLength*Math.sin(backAngle);
    }
    return {face,sheet,ink,fold};
  }
  function archive(parent,{heading,kicker='',footer='',scale=.755,lengthLimit=true}){
    const file=S.group([0,.029,0],parent);file.scale.setScalar(scale);
    const hinge=S.group([0,0,1.0],file);
    // A sheet lifted along its bottom crease; only the uppermost page is typeset.
    const contour=[[-2.45,0],[2.45,0],[2.45,2.68],[1.29,2.68],[1.16,2.87],[-2.45,2.87]];
    for(const [j,c] of ['#8c9290','#cbc9bd','#dedcd1'].entries()){
      const page=S.card(contour,{at:[-.035*j,.026*j,-.035*j],parent:hinge,color:c,thickness:.018,pxPerUnit:90,back:P=>P.fill(S.paperTone)});
      page.rotation.x=-1.45+j*.045;
    }
    const face=S.group([0,.12,.12],hinge);face.rotation.x=-.84;
    face.name='creditPrintedFace';
    S.card(contour,{parent:face,color:'#eeeae0',thickness:.033,pxPerUnit:180,back:P=>P.fill(S.paperTone),paint(P){
      P.draw(g=>{
        g.lineWidth=.009;g.strokeStyle='#85867f';g.beginPath();g.moveTo(-1.99,2.24);g.lineTo(1.98,2.24);g.stroke();
        g.lineWidth=.01;g.beginPath();g.moveTo(-2.01,.47);g.lineTo(1.99,.47);g.stroke();
        function label(text,x,y,font,color,maxWidth){
          g.save();g.translate(x,y);g.scale(1,-1);g.font=font;g.fillStyle=color;if(lengthLimit)g.fillText(text,0,0,maxWidth); else g.fillText(text,0,0);g.restore();
        }
        label(heading,-1.98,2.38,(lengthLimit ? '.24px' : '.16px')+' "Songti SC", serif','#484c48',3.04);
        label(kicker,1.23,2.4,'.105px Georgia','#777b76',.94);
        label(footer,-1.98,.22,'.105px Georgia','#71756e',3.0);
        // A single restrained spot color marks the fold, separate from the main type.
        g.fillStyle='#944e43';g.fillRect(1.49,.23,.48,.047);
      });
    }});
    return {file,face,hinge};
  }
  return {texture,printed,plateImage,foldedSurface,archive};
}
