// Geometry only. Pass the SAME actorsAt() used by the renderer; never maintain
// independent test-only paths. No Canvas frames or browser are created here.
const finite=x=>typeof x==='number'&&Number.isFinite(x);
function shape(actor){
  if(!actor||typeof actor.id!=='string'||!actor.id||typeof actor.type!=='string'||!actor.type||!finite(actor.x)||!finite(actor.y)||!finite(actor.angle??0))throw new Error('Invalid actor pose');
  const s=actor.shape;
  if(!s||!['circle','box'].includes(s.kind))throw new Error('Explicit physical footprint required');
  if(s.kind==='circle'&&(!finite(s.radius)||s.radius<=0))throw new Error('Positive circle radius required');
  if(s.kind==='box'&&(!finite(s.halfLength)||!finite(s.halfWidth)||s.halfLength<=0||s.halfWidth<=0))throw new Error('Positive box dimensions required');
  return s;
}
function corners(a){const s=shape(a),c=Math.cos(a.angle??0),v=Math.sin(a.angle??0);return[[-1,-1],[1,-1],[1,1],[-1,1]].map(([x,y])=>({x:a.x+x*s.halfLength*c-y*s.halfWidth*v,y:a.y+x*s.halfLength*v+y*s.halfWidth*c}));}
function pointSegment(p,a,b){const x=b.x-a.x,y=b.y-a.y,q=Math.max(0,Math.min(1,((p.x-a.x)*x+(p.y-a.y)*y)/(x*x+y*y)));return Math.hypot(p.x-a.x-q*x,p.y-a.y-q*y);}
export function footprintGap(a,b){
  const sa=shape(a),sb=shape(b);
  if(sa.kind==='circle'&&sb.kind==='circle')return Math.hypot(a.x-b.x,a.y-b.y)-sa.radius-sb.radius;
  if(sa.kind==='circle'&&sb.kind==='box')return footprintGap(b,a);
  if(sa.kind==='box'&&sb.kind==='circle'){
    const c=Math.cos(a.angle??0),s=Math.sin(a.angle??0),dx=b.x-a.x,dy=b.y-a.y;
    return Math.hypot(Math.max(Math.abs(dx*c+dy*s)-sa.halfLength,0),Math.max(Math.abs(-dx*s+dy*c)-sa.halfWidth,0))-sb.radius;
  }
  const aa=corners(a),bb=corners(b);let separated=false;
  for(const polygon of [aa,bb])for(let i=0;i<4;i++){
    const p=polygon[i],q=polygon[(i+1)%4],axis={x:q.y-p.y,y:p.x-q.x};
    const pa=aa.map(v=>v.x*axis.x+v.y*axis.y),pb=bb.map(v=>v.x*axis.x+v.y*axis.y);
    if(Math.max(...pa)<Math.min(...pb)||Math.max(...pb)<Math.min(...pa))separated=true;
  }
  if(!separated)return 0;
  let gap=Infinity;
  for(const [left,right]of[[aa,bb],[bb,aa]])for(const p of left)for(let i=0;i<4;i++)gap=Math.min(gap,pointSegment(p,right[i],right[(i+1)%4]));
  return gap;
}
export function auditMotion({frameCount,actorsAt,forbiddenPairs,minimumClearance,signalChecks=[]}){
  if(!Number.isInteger(frameCount)||frameCount<=0||typeof actorsAt!=='function'||!Array.isArray(forbiddenPairs)||!forbiddenPairs.length||!finite(minimumClearance)||minimumClearance<0)throw new Error('Scene-specific audit configuration required');
  const violations=[];let violationCount=0,minGap=Infinity;
  function fail(item){violationCount++;if(violations.length<8)violations.push(item);}
  for(const signal of signalChecks){
    if(![signal.walkStartFrame,signal.walkEndFrame,signal.releaseFrame,signal.clearanceFrames].every(Number.isInteger)||signal.clearanceFrames<0||!Array.isArray(signal.directions)||!signal.directions.length||typeof signal.vehicleRedAt!=='function')throw new Error('Shared signal function and timing required');
    if(!(0<=signal.walkStartFrame&&signal.walkStartFrame<=signal.walkEndFrame&&signal.walkEndFrame<=signal.releaseFrame&&signal.releaseFrame<frameCount)||signal.releaseFrame<signal.walkEndFrame+signal.clearanceFrames)fail({kind:'clearance-buffer',id:signal.id});
  }
  for(let frame=0;frame<frameCount;frame++){
    const actors=actorsAt(frame);if(!Array.isArray(actors))throw new Error('actorsAt must return actual actor poses');
    const ids=new Set();for(const actor of actors){shape(actor);if(ids.has(actor.id))throw new Error('Duplicate actor id');ids.add(actor.id);}
    for(let i=0;i<actors.length;i++)for(let j=i+1;j<actors.length;j++){
      const a=actors[i],b=actors[j];if((a.layer??'ground')!==(b.layer??'ground'))continue;
      const rule=forbiddenPairs.find(([x,y])=>(a.type===x&&b.type===y)||(a.type===y&&b.type===x));if(!rule)continue;
      const gap=footprintGap(a,b);minGap=Math.min(minGap,gap);
      if(gap<=0||gap<minimumClearance)fail({kind:'forbidden-contact',frame,a:a.id,b:b.id,gap});
    }
    for(const signal of signalChecks)if(frame>=signal.walkStartFrame&&frame<signal.releaseFrame)for(const direction of signal.directions)if(signal.vehicleRedAt(frame,direction)!==true)fail({kind:'unprotected-crossing',frame,direction,id:signal.id});
  }
  return{passed:violationCount===0,trajectorySamples:frameCount,minGap:Number.isFinite(minGap)?minGap:null,minimumClearance,violationCount,violations,renderedImages:0};
}
export function auditOpening({samples,window,introEndFrame}){
  if(!Array.isArray(samples)||samples.length<4||!finite(introEndFrame)||introEndFrame<=0)throw new Error('Actual opening mask samples required');
  const center={x:window.x+window.width/2,y:window.y+window.height/2};
  const first=samples[0],last=samples.at(-1),early=samples[1];
  const actual=samples.every(s=>s.source==='mask-alpha'&&Number.isInteger(s.frame)&&finite(s.visiblePixels)&&s.visiblePixels>=0&&finite(s.reveal));
  const ordered=samples.every((s,i)=>i===0||(s.frame>samples[i-1].frame&&s.visiblePixels>samples[i-1].visiblePixels&&s.reveal>samples[i-1].reveal));
  const centered=early.center&&Math.hypot(early.center.x-center.x,early.center.y-center.y)<=Math.max(2,Math.min(window.width,window.height)*.02);
  return{passed:Boolean(actual&&ordered&&centered&&first.frame===0&&first.visiblePixels===0&&first.reveal===0&&early.reveal>0&&early.reveal<.5&&last.frame===introEndFrame&&last.reveal===1&&last.visiblePixels>=window.width*window.height*.7),samples,method:'actual mask-alpha coverage; does not certify artistic appearance'};
}
