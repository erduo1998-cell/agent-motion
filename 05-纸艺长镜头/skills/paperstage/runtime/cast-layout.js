// Choose one physical blocking for the whole shot. Measure ink in the actual
// camera, including the later arrival of documents, people and auxiliary props.
export function seatCast(S,cast,animate){
  for(const c of cast){
    const {station,people,plate}=c;
    const readEnd=station.readEnd??station.end;
    const times=c.times.filter(t=>t<readEnd).concat(readEnd-.04);
    function fit(piece,positions,start){
      const poses=[...new Set(times.map(t=>Math.max(t,start)))].filter(t=>t<readEnd);
      if(!poses.length)return;
      const ids=[piece.id,...c.protect.filter(id=>id!==piece.id)];
      let best=positions[0], score=-Infinity;
      for(const position of positions){
        piece.stand.position.x=position[0];piece.stand.position.z=position[1];
        let worst=1,sum=0;
        for(const t of poses){
          animate(t);
          const all=S.castInk(ids),solo=S.castInk([piece.id],true)[0];
          const own=all[0],n=own?.n??0,box=S.projectedInk(piece.id);
          const edge=box?Math.min(box.l,1-box.r,box.b,1-box.t):-1;
          // At a dedicated close-up the supporting cast may leave the frame.
          if(piece!==plate && (c.reads?.(t)??0)>.60 && (solo?.n??0)<18)continue;
          const clear=Math.min(1,n/Math.max(solo?.n??0,16));
          let gap=1;
          if(own)for(const other of all.slice(1)){
            if(!other)continue;
            const overlap=Math.max(0,Math.min(own.r,other.r)-Math.max(own.l,other.l))*
              Math.max(0,Math.min(own.t,other.t)-Math.max(own.b,other.b));
            gap=Math.min(gap,1-overlap/Math.max(.00001,(own.r-own.l)*(own.t-own.b)));
          }
          const margin=Math.min(1,Math.max(0,(edge+.025)/.055));
          const measure=.59*clear+.15*gap+.26*margin;
          worst=Math.min(worst,measure);sum+=measure;
        }
        const value=worst+.16*sum/poses.length;
        if(value>score+.001){score=value;best=position;}
      }
      piece.stand.position.x=best[0];piece.stand.position.z=best[1];
    }
    if(plate){
      const heroX=plate.hero.position.x;
      fit(plate,[[heroX+.62,.95],[heroX+.98,1.15],[heroX+1.28,1.13],[heroX-.60,.95],[heroX,.86],[heroX-1.0,1.05]],plate.from);
    }
    const side=people.side,spread=S.w/S.h<1?.72:1;
    const positions=[];
    for(const sign of [side,-side])for(const [x,z] of [[2.1,-.38],[2.75,-.84],[2.85,.52],[1.55,-1.28]]){
      positions.push([sign*x*spread,z]);
    }
    fit(people,positions,people.from);
    if(plate){
      // Reserve the actual printed face after everyone, including later props,
      // is on stage. A dedicated reading insert can intentionally exclude it.
      for(const t of new Set([plate.from,...times.filter(t=>t>=plate.from)])){
        if(t>=readEnd || (c.reads?.(t)??0)>.60)continue;
        animate(t);
        const [seen]=S.castInk([plate.id]),[alone]=S.castInk([plate.id],true);
        const box=S.projectedInk(plate.id);
        if(!box || box.l<0 || box.r>1 || box.b<0 || box.t>1 ||
           (seen?.n??0)<Math.max(4,(alone?.n??0)*.80)){
          throw Error(plate.id+' 在 '+t.toFixed(2)+' 秒的姓名折牌被裁切或遮住，请调整本站配角、证据页和主体留白');
        }
      }
    }
  }
  animate(0);
}
