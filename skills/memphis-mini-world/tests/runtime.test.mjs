import test from 'node:test';import assert from 'node:assert/strict';import crypto from 'node:crypto';import vm from 'node:vm';
import {auditMotion,auditOpening,footprintGap}from'../scripts/motion-audit.mjs';
import {captureBatch,verifyLedger,localUrl}from'../scripts/export-frames.mjs';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const car=(x,y=0)=>({id:'car',type:'vehicle',x,y,angle:0,shape:{kind:'box',halfLength:2,halfWidth:1}});
const person=(x,y=0)=>({id:'person',type:'pedestrian',x,y,shape:{kind:'circle',radius:.5}});

test('oriented physical footprints, not only center distances',()=>{
 assert.equal(footprintGap(car(0),person(3)),.5);
 assert.equal(footprintGap({...car(0),angle:Math.PI/2},person(0,3)),.5);
 assert.equal(footprintGap(car(0),person(0)),-.5);
 assert.equal(footprintGap(car(0),{...car(5),id:'other'}),1);
 assert.equal(footprintGap(car(0),{...car(2),id:'other'}),0);
});
test('counterexample catches an opposing car crossing a pedestrian',()=>{
 const bad=auditMotion({frameCount:1200,actorsAt:i=>[car(i===294?0:-4),person(0)],forbiddenPairs:[['vehicle','pedestrian']],minimumClearance:.2});
 assert.equal(bad.passed,false);assert.equal(bad.violations[0].frame,294);assert.equal(bad.renderedImages,0);
 const good=auditMotion({frameCount:1200,actorsAt:()=>[car(-4),person(0)],forbiddenPairs:[['vehicle','pedestrian']],minimumClearance:.2});
 assert.equal(good.passed,true);assert.equal(good.trajectorySamples,1200);assert.equal(good.minGap,1.5);
});
test('both directions and the pedestrian clearance buffer are required',()=>{
 const options={frameCount:20,actorsAt:()=>[car(-4),person(0)],forbiddenPairs:[['vehicle','pedestrian']],minimumClearance:.2};
 const signal={id:'crossing',walkStartFrame:3,walkEndFrame:10,releaseFrame:12,clearanceFrames:2,directions:['west','east'],vehicleRedAt:()=>true};
 assert.equal(auditMotion({...options,signalChecks:[signal]}).passed,true);
 assert.equal(auditMotion({...options,signalChecks:[{...signal,vehicleRedAt:(i,d)=>d!=='east'}]}).passed,false);
 assert.equal(auditMotion({...options,signalChecks:[{...signal,releaseFrame:10}]}).passed,false);
});
test('intended contacts and real separate layers are not blanket forbidden',()=>{
 const actors=[{...car(0),layer:'bridge'},{...person(0),layer:'ground'}];
 assert.equal(auditMotion({frameCount:2,actorsAt:()=>actors,forbiddenPairs:[['vehicle','pedestrian']],minimumClearance:1}).passed,true);
 assert.throws(()=>auditMotion({frameCount:2,actorsAt:()=>[car(0),{...person(0),id:'car'}],forbiddenPairs:[['vehicle','pedestrian']],minimumClearance:1}),/Duplicate/);
 assert.throws(()=>footprintGap({...car(0),shape:null},person(0)),/footprint/);
});
test('opening requires actual center-growing mask samples, not a full poster',()=>{
 const samples=[{frame:0,reveal:0,visiblePixels:0},{frame:3,reveal:.15,visiblePixels:10,center:{x:50,y:40}},{frame:6,reveal:.5,visiblePixels:140},{frame:12,reveal:1,visiblePixels:800}].map(s=>({...s,source:'mask-alpha'}));
 const spec={samples,window:{x:30,y:30,width:40,height:20},introEndFrame:12};
 assert.equal(auditOpening(spec).passed,true);
 assert.equal(auditOpening({...spec,samples:samples.map(s=>({...s,source:'formula-only'}))}).passed,false);
 assert.equal(auditOpening({...spec,samples:samples.map((s,i)=>i===1?{...s,center:{x:80,y:70}}:s)}).passed,false);
 assert.equal(auditOpening({...spec,samples:samples.map(s=>({...s,reveal:1,visiblePixels:800}))}).passed,false);
});
test('URL selection never accepts a remote host, credentials or another path',()=>{
 assert.equal(localUrl('http://127.0.0.1:53111/'),'http://127.0.0.1:53111/');
 for(const value of ['http://localhost:53111/','https://127.0.0.1:53111/','http://user@127.0.0.1:53111/','http://127.0.0.1:53111/other','http://127.0.0.1:53111/?x=1'])assert.throws(()=>localUrl(value));
});
test('resume verifies source, producer changes, contiguous indices and PNG bytes',()=>{
 const input={visualRevision:'v',audioPlanRevision:'a',productionRevision:'p',format:{frameCount:3}},bytes=Buffer.from('synthetic saved PNG');
 const old={...input,exporterSha256:'old',frames:[{index:0,pixelSha256:'a'.repeat(64),pngSha256:sha(bytes)}]};
 assert.equal(verifyLedger(old,input,'old',()=>bytes),1);
 assert.throws(()=>verifyLedger(old,input,'new',()=>bytes),/repair/);
 assert.equal(verifyLedger(old,input,'new',()=>bytes,'lossless PNG export repair'),1);
 assert.throws(()=>verifyLedger(old,{...input,visualRevision:'changed'},'old',()=>bytes),/different/);
 assert.throws(()=>verifyLedger(old,input,'old',()=>Buffer.from('corrupt')),/changed/);
 assert.throws(()=>verifyLedger({...old,frames:[{...old.frames[0],index:1}]},input,'old',()=>bytes),/contiguous/);
});

// This is a synthetic DOM/transport protocol test, NOT a real Chrome/Canvas
// render. Real PNG decoding and HTTP guards are covered by the Python suite.
async function captureFixture({cancelAt=null,badHash=false,failResponse=false}={}){
 let frame=0,active=0,maxActive=0;const saved=[],lock={runId:'fixture',cancel:false},status={textContent:''};
 const pixel=()=>new Uint8ClampedArray([frame+1,3,9,255]);
 const canvas={width:1,height:1,getContext:()=>({getImageData:()=>({data:pixel()})}),toDataURL:()=>`data:image/png;base64,${Buffer.from('synthetic-png-'+frame).toString('base64')}`};
 const window={__memphisFullExport:lock,frame:i=>{frame=i;if(i===cancelAt)lock.cancel=true;}};
 const sandbox={window,document:{getElementById:id=>id==='scene'?canvas:status},crypto:crypto.webcrypto,performance:{now:()=>Date.now()},Uint8Array,Blob,atob,fetch:async(url,options)=>{
  active++;maxActive=Math.max(maxActive,active);await Promise.resolve();const index=Number(url.split('/').at(-1));const bytes=Buffer.from(await options.body.arrayBuffer());saved.push(index);active--;
  return{ok:!failResponse,json:async()=>({savedFrame:index,pixelSha256:options.headers['X-Pixel-SHA256'],pngSha256:sha(bytes),error:'fixture receiver failure'})};
 }};
 const options={runId:'fixture',format:{width:1,height:1,frameCount:3},indices:[0,1,2],expected:{0:badHash?'0'.repeat(64):sha(new Uint8Array([1,3,9,255]))},persist:true,token:'synthetic',visualRevision:'v',audioPlanRevision:'a'};
 const promise=vm.runInNewContext(`(${captureBatch.toString()})(${JSON.stringify(options)})`,sandbox);
 return{promise,saved,get maxActive(){return maxActive;}};
}
test('batch uses exact frame indices, sequential acknowledgements and source sample hash',async()=>{
 const f=await captureFixture();const rows=await f.promise;assert.deepEqual(f.saved,[0,1,2]);assert.equal(f.maxActive,1);assert.equal(rows.length,3);
});
test('sample mismatch fails before any write',async()=>{
 const f=await captureFixture({badHash:true});await assert.rejects(f.promise,/sample mismatch/);assert.deepEqual(f.saved,[]);
});
test('cancel stops further frames and receiver failure is not reported complete',async()=>{
 const f=await captureFixture({cancelAt:1});await assert.rejects(f.promise,/cancelled/);assert.deepEqual(f.saved,[0]);
 const g=await captureFixture({failResponse:true});await assert.rejects(g.promise,/receiver failure/);assert.deepEqual(g.saved,[0]);
});
