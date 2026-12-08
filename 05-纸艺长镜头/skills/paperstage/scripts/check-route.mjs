import {readFileSync} from 'node:fs';
import {episodeRoute} from '../runtime/episode-route.js';
import {track} from '../runtime/motion.js';

try{
  const episode=JSON.parse(readFileSync(0,'utf8'));
  const {stations,board,cameraAt}=episodeRoute({track},episode);
  const degrees=x=>Math.round(x*180/Math.PI);
  function view(at,foot,yaw,lookHeight){
    const {eye,fov}=cameraAt(at),dx=eye[0]-foot[0],dz=eye[2]-foot[2];
    return {time:+at.toFixed(2),pitchDown:degrees(Math.atan2(eye[1]-foot[1]-lookHeight,Math.hypot(dx,dz))),
      viewFromRight:degrees(Math.atan2(dx,dz)-yaw),verticalFov:Math.round(fov)};
  }
  const overviewTime=Math.min(stations[0].enter,episode.openingDecor?.figures.at??0);
  const angles=[view(overviewTime,board.anchors.title.position,0,1.4)];
  for(const s of stations){
    const anchor=board.anchors[s.id];
    angles.push(view(s.readStart,anchor.position,anchor.opening.yaw,s.aimY));
  }
  console.log(JSON.stringify(angles));
}catch(error){
  console.error(error.message);
  process.exitCode=1;
}
