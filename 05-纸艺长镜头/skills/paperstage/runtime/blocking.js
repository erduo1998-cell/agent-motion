// Paperstage scenes use world Y for height. An upright paper face looks along +Z.
function validWindow(pair, duration) {
  return Array.isArray(pair) && pair.length === 2 && pair.every(Number.isFinite)
    && pair[0] > 0 && pair[0] < pair[1] && pair[1] <= duration;
}

// The rising half of the hinge is also the light envelope. Only the paper folds back.
export function pageRiseAt(ease,opening,t) {
  return ease(opening.rise[0],opening.rise[1],t);
}

export function pageOpenAt(ease,opening,t){
  return pageRiseAt(ease,opening,t)-(opening.fall ? ease(...opening.fall,t) : 0);
}

export function mountBoard(S, board) {
  const mounts = Object.create(null);
  const folds = [];
  let titles = 0;
  for (const [id, anchor] of Object.entries(board.anchors)) {
    const {position, opening} = anchor;
    if (!Array.isArray(position) || position.length !== 3 || !position.every(Number.isFinite)) {
      throw new Error('Invalid paper hinge position: ' + id);
    }
    const base = S.group(position);
    base.name = id;
    if (opening === 'title' || opening === 'ground') {
      if (opening === 'title') titles++;
      mounts[id] = base;
      continue;
    }
    if (!validWindow(opening?.rise, board.durationSeconds)
        || (opening.fall && (!validWindow(opening.fall, board.durationSeconds) || opening.fall[0] < opening.rise[1]))
        || !Number.isFinite(opening.yaw ?? 0)) {
      throw new Error('Declare opening pose or a real voice-timed rise for ' + id);
    }
    base.rotation.y = opening.yaw ?? 0;
    const hinge = S.group([0,0,0], base);
    mounts[id] = S.group([0,0,0], hinge);
    folds.push(t => {
      const u = pageOpenAt(S.ease,opening,t);
      hinge.rotation.x = (1-u) * Math.PI / 2; // printed front against the board
      hinge.scale.z = 0.015 + 0.985*u; // nested pieces pack into the thickness of the closed leaf
    });
  }
  if (titles !== 1 || !folds.length) throw new Error('The opening needs one title and later cue-driven paper pieces');
  return {mounts, update(t) { for (const fold of folds) fold(t); }};
}

export function checkFlights(board, cameraAt) {
  if (typeof cameraAt !== 'function' || !Array.isArray(board.beats)) throw new Error('Expected beats and an absolute-time camera');
  let previousSpace, previousPass = -1;
  for (const beat of board.beats) {
    if (!Object.hasOwn(board.anchors, beat.space)) throw new Error('Name the physical space for each beat');
    const changedSpace = previousSpace !== undefined && previousSpace !== beat.space;
    previousSpace = beat.space;
    if (!beat.flight) {
      if (changedSpace) throw new Error('Missing fly-through into ' + beat.space);
      continue;
    }
    const {via, times, radius, height} = beat.flight;
    const anchor = board.anchors[via];
    if (!anchor || !Array.isArray(times) || times.length !== 3 || !times.every(Number.isFinite)
        || !(0 <= times[0] && times[0] < times[1] && previousPass < times[1] && times[1] < times[2]
             && times[2] >= beat.start && times[2] <= beat.end && times[2] <= board.durationSeconds)
        || !Number.isFinite(radius) || radius <= 0 || !Number.isFinite(height) || height <= 0) {
      throw new Error('Invalid fly-through interval or scenery dimensions: ' + via);
    }
    const [entry, pass, exit] = times.map(t => cameraAt(t));
    for (const pose of [entry, pass, exit]) {
      if (![pose?.eye, pose?.look].every(v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite))) {
        throw new Error('Expected world-coordinate eye and look in buildCamera: ' + via);
      }
    }
    const [x, y, z] = anchor.position;
    const dx = exit.eye[0]-entry.eye[0], dz = exit.eye[2]-entry.eye[2];
    const length = Math.hypot(dx, dz);
    const along = (a,b) => (a*dx + b*dz)/length;
    const before = along(x-entry.eye[0], z-entry.eye[2]);
    const after = along(exit.eye[0]-x, exit.eye[2]-z);
    const offset = Math.hypot(pass.eye[0]-x, pass.eye[2]-z);
    const vx = pass.look[0]-pass.eye[0], vz = pass.look[2]-pass.eye[2];
    const heading = Math.hypot(vx,vz);
    if (!length || !heading || before < radius || after < radius || offset > radius
        || pass.eye[1] <= y || pass.eye[1]-y > height || along(vx,vz) < heading*Math.SQRT1_2) {
      throw new Error('Fly-through must approach, skim beside the named piece at paper height, and travel beyond it looking ahead: ' + via);
    }
    if (board.schema >= 3) {
      // Apparent parallax depends on distance to the prop and the lens. In a
      // fast pass the direction to this near edge sweeps through at least one
      // vertical field of view per second. Slow reading beats have no test here.
      const dt = Math.min(.25, times[1]-times[0], times[2]-times[1]);
      const left = cameraAt(times[1]-dt).eye, right = cameraAt(times[1]+dt).eye;
      const ax = x-left[0], az = z-left[2], bx = x-right[0], bz = z-right[2];
      const sweep = Math.atan2(Math.abs(ax*bz-az*bx), ax*bx+az*bz);
      const field = pass.fov ?? 39;
      if (!(field > 0 && field < 180) || sweep < 2*dt*field*Math.PI/180) {
        throw new Error('Insufficient near-prop parallax during the fly-through of ' + via + ' at ' + times[1] + 's');
      }
    }
    previousPass = times[1];
  }
  if (previousPass < 0) throw new Error('Declare a physical fly-through on the board');
}

function finitePoint(v) {
  return Array.isArray(v) && v.length === 3 && v.every(Number.isFinite);
}

// Schema 3. Forward is a world-space direction along the photographed set.
// Keep this check independent from the authored pass markers: a valid instant
// at one marker says nothing about the return trip between two markers.
export function checkTravel(board, cameraAt, fps = board.fps) {
  const axis = board.travel?.forward;
  if (!finitePoint(axis) || axis[1] !== 0 || !Math.hypot(axis[0], axis[2])) {
    throw new Error('travel.forward must be a nonzero horizontal world vector');
  }
  if (!Number.isInteger(fps) || fps <= 0 || fps > 120 || !(board.durationSeconds > 0 && board.durationSeconds <= 60)) {
    throw new Error('Expected the export frame rate and the voice duration');
  }
  const norm = Math.hypot(axis[0], axis[2]);
  const fx = axis[0]/norm, fz = axis[2]/norm;
  const forward = (x,z) => x*fx + z*fz;
  const count = Math.ceil(board.durationSeconds*fps);
  const samples = [];
  const pace = [];
  let lateralWalk = 0;
  for (let frame = 0; frame <= count; frame++) {
    const t = Math.min(frame/fps, board.durationSeconds);
    const {eye, look, band = board.schema >= 5 ? .20 : undefined, blur = board.schema >= 5 ? 12 : undefined, fov = 39} = cameraAt(t);
    if (!finitePoint(eye) || !finitePoint(look) || !(Number.isFinite(band) && band > 0 && Number.isFinite(blur) && blur > 0)) {
      throw new Error('Camera needs finite eye, look, positive focus band and blur at ' + t.toFixed(3) + 's');
    }
    const vx = look[0]-eye[0], vz = look[2]-eye[2];
    const heading = Math.hypot(vx,vz);
    // An offset landing may frame a subject to one side. Keep the forward
    // vanishing direction in the shot rather than staring across the route.
    if (!heading || forward(vx,vz) < 0.5*heading) {
      throw new Error('Camera looks across or back along the set at ' + t.toFixed(3) + 's');
    }
    if (frame) lateralWalk += Math.abs((eye[0]-samples[frame-1].x)*fz - (eye[2]-samples[frame-1].z)*fx);
    if (board.schema >= 4 && frame) {
      const interval = t - samples[frame-1].t;
      const beat = board.beats.find(b => t < b.end) ?? board.beats.at(-1);
      const anchor = board.anchors[beat.space].position;
      const distance = Math.hypot(...anchor.map((v,i) => v-eye[i]));
      const field = fov;
      if (!(field > 0 && field < 180)) throw new Error('Invalid field of view at ' + t);
      const fieldHeight = Math.max(.00001,2 * distance * Math.tan(field*Math.PI/360));
      const advance = forward(eye[0]-samples[frame-1].x,eye[2]-samples[frame-1].z);
      pace.push(advance/(interval*fieldHeight));
    }
    samples.push({t,x:eye[0],z:eye[2],depth:forward(eye[0],eye[2]),lateralWalk});
  }
  const travel = samples.at(-1).depth - samples[0].depth;
  if (travel <= 0) throw new Error('The camera must finish deeper inside the set than it started');
  const epsilon = travel*1e-6;
  let deepest = samples[0].depth;
  // One-second sliding windows allow a small lateral framing correction and
  // slow reading, but reject a sustained sideways slide or a locked tripod.
  const window = Math.min(fps,count);
  for (let frame = 1; frame <= count; frame++) {
    const sample = samples[frame];
    if (sample.depth < deepest-epsilon) throw new Error('Camera retreats along the set at ' + sample.t.toFixed(3) + 's');
    deepest = Math.max(deepest, sample.depth);
    if (frame < window) continue;
    const start = samples[frame-window];
    const advance = sample.depth-start.depth;
    if (advance <= epsilon || sample.lateralWalk-start.lateralWalk > advance+epsilon) {
      throw new Error('Camera stalls or travels mainly sideways from ' + start.t.toFixed(3) + 's to ' + sample.t.toFixed(3) + 's');
    }
  }
  if (board.schema >= 4) {
    // Test most of the move, independent of the single instant at the near prop.
    const flights = board.beats.filter(b => b.flight).map(b => b.flight.times);
    for (const [entry,,exit] of flights) {
      const speeds = pace.slice(Math.floor(entry*fps),Math.ceil(exit*fps)).sort((a,b)=>a-b);
      if (!speeds.length || speeds[Math.floor(.35*speeds.length)] < .32)
        throw new Error('Sustain fast forward travel through the transfer from ' + entry + 's to ' + exit + 's');
    }
    if (board.schema >= 6) return; // Reading cadence is measured against its adjacent transfers.
    const start = Math.floor(flights[0][0]*fps);
    // Between transfers a reading beat can ease, while its environment keeps moving.
    const window = 2*fps;
    let sum = 0;
    for (let i=start; i<pace.length; i++) {
      sum += pace[i];
      if (i-start >= window) sum -= pace[i-window];
      if (i-start+1 >= window && sum/window < .075)
        throw new Error('Forward travel dwindles to a crawl near ' + ((i+1)/fps).toFixed(2) + 's');
    }
  }
}

// Resolve a named point on the actually folded assembly at exposure time.
// Repeated anchor keys create holds; different anchors rack focus between
// moving endpoints without tying the lens to the composition/gaze target.
export function buildFocus(S, board, mounts) {
  const keys = board.travel?.focus;
  if (!Array.isArray(keys) || !keys.length || keys[0].at !== 0) {
    throw new Error('travel.focus must start with a named point at 0s');
  }
  for (const [i,key] of keys.entries()) {
    if (!Number.isFinite(key.at) || (i && key.at <= keys[i-1].at) || key.at > board.durationSeconds
        || !Object.hasOwn(mounts,key.anchor) || !mounts[key.anchor].children.length || !finitePoint(key.point)) {
      throw new Error('Invalid rack-focus key or empty paper mount: ' + key.anchor + ' at ' + key.at + 's');
    }
  }
  const current = new S.THREE.Vector3(), next = new S.THREE.Vector3();
  function resolve(key, target) {
    return mounts[key.anchor].localToWorld(target.fromArray(key.point));
  }
  return t => {
    let i = 0;
    while (i+1 < keys.length && keys[i+1].at <= t) i++;
    const key = keys[i];
    resolve(key,current);
    if (i+1 < keys.length) {
      const end = keys[i+1];
      current.lerp(resolve(end,next), S.ease(key.at,end.at,t));
    }
    return current;
  };
}
