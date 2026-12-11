import fs from 'node:fs';import path from 'node:path';import os from 'node:os';
import crypto from 'node:crypto';import {spawnSync} from 'node:child_process';import {fileURLToPath} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
export function localUrl(text){const u=new URL(text);if(u.protocol!=='http:'||u.hostname!=='127.0.0.1'||!u.port||u.username||u.password||u.search||u.hash||u.pathname!=='/')throw new Error('Exact loopback preview root URL required');return u.href;}
export function verifyLedger(old,current,producer,readFile,repairReason=''){
  if(old.visualRevision!==current.visualRevision||old.audioPlanRevision!==current.audioPlanRevision||old.productionRevision!==current.productionRevision)throw new Error('Checkpoint belongs to different inputs/plan/production settings');
  if(old.exporterSha256!==producer&&!repairReason.trim())throw new Error('Exporter repair requires an explicit reason and unchanged input hashes');
  if(!Array.isArray(old.frames)||old.frames.length>current.format.frameCount)throw new Error('Invalid checkpoint frame count');
  for(let i=0;i<old.frames.length;i++){
    const f=old.frames[i];if(f.index!==i||!/^[0-9a-f]{64}$/.test(f.pixelSha256??'')||sha(readFile(i))!==f.pngSha256)throw new Error('Checkpoint is not contiguous or a saved PNG changed');
  }
  return old.frames.length;
}
// Serialized into the existing page. Contains no dependency on prior frames,
// RAF, timers, private project paths or a particular scene/landmark.
export async function captureBatch(options){
  const lock=window.__memphisFullExport;if(!lock||lock.runId!==options.runId)throw new Error('Export lock lost');
  const canvas=document.getElementById('scene'),ctx=canvas.getContext('2d'),records=[];
  for(const index of options.indices){
    if(lock.cancel)throw new Error('Export cancelled');
    const start=performance.now();window.frame(index);
    if(canvas.width!==options.format.width||canvas.height!==options.format.height)throw new Error('Canvas format changed');
    const pixelSha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',ctx.getImageData(0,0,canvas.width,canvas.height).data))).map(x=>x.toString(16).padStart(2,'0')).join('');
    if(options.expected[index]&&options.expected[index]!==pixelSha256)throw new Error('Approved sample mismatch at '+index);
    if(lock.cancel)throw new Error('Export cancelled');
    const data=canvas.toDataURL('image/png');if(!data.startsWith('data:image/png;base64,'))throw new Error('Canvas PNG encoding failed');
    const binary=atob(data.split(',')[1]),bytes=new Uint8Array(binary.length);for(let k=0;k<bytes.length;k++)bytes[k]=binary.charCodeAt(k);
    if(options.persist){
      const response=await fetch('/api/frame/'+index,{method:'POST',headers:{'Content-Type':'image/png','X-Memphis-Token':options.token,'X-Visual-Revision':options.visualRevision,'X-Audio-Plan-Revision':options.audioPlanRevision,'X-Pixel-SHA256':pixelSha256,'X-Export-Mode':'full'},body:new Blob([bytes],{type:'image/png'})});
      const saved=await response.json();if(!response.ok)throw new Error('Frame '+index+': '+saved.error);
      if(saved.savedFrame!==index||saved.pixelSha256!==pixelSha256)throw new Error('Receiver returned a different frame/digest');
      records.push({index,pixelSha256,pngSha256:saved.pngSha256,pngBytes:bytes.length,elapsedMs:performance.now()-start});
    }else records.push({index,pixelSha256,pngBytes:bytes.length,elapsedMs:performance.now()-start});
    document.getElementById('memphis-export-status').textContent=options.persist?`原始帧 ${index+1}/${options.format.frameCount}；尚未编码或交付成片。`:'少量样帧吞吐测试；未导出全片。';
  }
  return records;
}
async function connectExisting(metadata,url){
  const lines=fs.readFileSync(metadata,'utf8').trim().split('\n');
  if(!/^\d+$/.test(lines[0])||!/^\/devtools\/browser\/[\w-]+$/.test(lines[1]??''))throw new Error('Existing browser metadata required');
  const ws=new WebSocket(`ws://127.0.0.1:${lines[0]}${lines[1]}`),pending=new Map();let id=0,session;
  ws.addEventListener('message',event=>{const m=JSON.parse(event.data),p=pending.get(m.id);if(p){pending.delete(m.id);clearTimeout(p.timer);m.error?p.reject(new Error(JSON.stringify(m.error))):p.resolve(m.result);}});
  ws.addEventListener('close',()=>{for(const p of pending.values()){clearTimeout(p.timer);p.reject(new Error('Existing Chrome closed/navigated; checkpoint retained'));}pending.clear();});
  const send=(method,params={},scoped=true)=>new Promise((resolve,reject)=>{if(ws.readyState!==WebSocket.OPEN){reject(new Error('Existing browser connection is not open'));return;}const n=++id;const timer=setTimeout(()=>{pending.delete(n);reject(new Error('CDP operation deadline'));},60000);pending.set(n,{resolve,reject,timer});ws.send(JSON.stringify({id:n,method,params,...(scoped&&session?{sessionId:session}:{})}));});
  try{
    await new Promise((resolve,reject)=>{const t=setTimeout(()=>{ws.close();reject(new Error('Cannot attach to existing Chrome; do not launch a replacement'));},10000);ws.addEventListener('open',()=>{clearTimeout(t);resolve();},{once:true});ws.addEventListener('error',()=>{clearTimeout(t);reject(new Error('Existing browser connection failed'));},{once:true});});
    const matches=(await send('Target.getTargets',{},false)).targetInfos.filter(t=>t.type==='page'&&t.url===url);
    if(matches.length!==1)throw new Error('Exactly one existing preview tab required; no new target/profile/browser is created');
    session=(await send('Target.attachToTarget',{targetId:matches[0].targetId,flatten:true},false)).sessionId;
    return{async evaluate(expression){const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw new Error(JSON.stringify(r.exceptionDetails));return r.result.value;},async close(){try{await send('Target.detachFromTarget',{sessionId:session},false);}finally{ws.close();}}};
  }catch(error){ws.close();throw error;}
}
function parseArgs(argv){const result={};for(let i=0;i<argv.length;i++){if(argv[i]==='--probe')result.probe=true;else if(argv[i].startsWith('--')&&argv[i+1]&&!argv[i+1].startsWith('--'))result[argv[i].slice(2)]=argv[++i];else throw new Error('Usage: --project DIR --work-dir DIR --url http://127.0.0.1:PORT/ [--cdp-file FILE] [--probe] [--exporter-fix-reason TEXT]');}return result;}
export async function main(argv=process.argv.slice(2)){
  const args=parseArgs(argv);if(!args.project||!args['work-dir']||!args.url)throw new Error('--project, --work-dir and --url are required');
  const project=fs.realpathSync(path.resolve(args.project)),work=path.resolve(args['work-dir']),url=localUrl(args.url);
  const preflight=spawnSync(args.python??'python3',[path.join(here,'project_contract.py'),'--project',project,'--require-approved'],{encoding:'utf8',env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}});
  if(preflight.status!==0)throw new Error(preflight.stderr||'Current approval preflight failed');
  const input=JSON.parse(preflight.stdout),review=JSON.parse(fs.readFileSync(path.join(project,'review.json'),'utf8')),cfg=JSON.parse(fs.readFileSync(path.join(project,'scene.json'),'utf8'));
  const batch=cfg.production.batchSize;if(!Number.isInteger(batch)||batch<1||batch>60)throw new Error('batchSize must be 1–60');
  async function state(){const response=await fetch(url+'api/state',{signal:AbortSignal.timeout(10000)});const s=await response.json();if(!response.ok||!s.approved||['visualRevision','audioPlanRevision','productionRevision'].some(k=>s[k]!==input[k])||path.resolve(s.projectDirectory??'')!==project||path.resolve(s.framesDirectory)!==path.join(work,'frames',input.visualRevision))throw new Error('Receiver/project/input/approval mismatch');return s;}
  const initial=await state();fs.mkdirSync(work,{recursive:true});
  const lockFile=path.join(work,'export.lock.json');let lockOwned=false,checkpointOwned=false,client,ledger;
  const runId=crypto.randomUUID(),producer=sha(fs.readFileSync(fileURLToPath(import.meta.url))),frames=path.join(work,'frames',input.visualRevision),ledgerFile=path.join(work,'export-'+input.visualRevision+'.json');
  const save=()=>{const tmp=ledgerFile+'.'+runId+'.tmp';fs.writeFileSync(tmp,JSON.stringify(ledger,null,2)+'\n',{flag:'wx'});fs.renameSync(tmp,ledgerFile);};
  try{
    if(fs.existsSync(lockFile)){const previous=JSON.parse(fs.readFileSync(lockFile,'utf8'));try{process.kill(previous.pid,0);throw new Error('Another exporter is running; no process will be killed');}catch(e){if(e.code!=='ESRCH')throw e;}fs.unlinkSync(lockFile);}
    fs.writeFileSync(lockFile,JSON.stringify({pid:process.pid,runId,project}),{flag:'wx'});lockOwned=true;
    ledger={status:'running',stage:'frames-only',visualRevision:input.visualRevision,audioPlanRevision:input.audioPlanRevision,productionRevision:input.productionRevision,format:input.format,exporterSha256:producer,serverToolRevision:initial.serverToolRevision,startedAt:new Date().toISOString(),frames:[],history:[]};
    if(fs.existsSync(ledgerFile)){
      const old=JSON.parse(fs.readFileSync(ledgerFile,'utf8'));verifyLedger(old,input,producer,i=>fs.readFileSync(path.join(frames,String(i).padStart(6,'0')+'.png')),args['exporter-fix-reason']??'');
      checkpointOwned=true;
      ledger={...old,status:'running',exporterSha256:producer,history:[...(old.history??[]),...(old.error?[{kind:'recovered-error',message:old.error}]:[])]};delete ledger.error;
      if(old.exporterSha256!==producer)ledger.history.push({kind:'exporter-only-repair',from:old.exporterSha256,to:producer,reason:args['exporter-fix-reason']});
      if(old.status==='complete'&&!args.probe){console.log(JSON.stringify({status:'complete',stage:'frames-only',reusedVerifiedFrames:ledger.frames.length}));return;}
    }else if(fs.existsSync(frames)&&fs.readdirSync(frames).length)throw new Error('Unowned existing frame files; refusing overwrite');
    checkpointOwned=true;
    const metadata=args['cdp-file']??(process.platform==='darwin'?path.join(os.homedir(),'Library/Application Support/Google/Chrome/DevToolsActivePort'):null);
    if(!metadata)throw new Error('Pass --cdp-file for the existing visible Chrome profile; no browser will be launched');
    client=await connectExisting(metadata,url);
    await client.evaluate(`(async()=>{await window.sceneReadyPromise;if(typeof window.frame!=='function'||typeof window.pauseScenePreview!=='function')throw new Error('Canvas bridge/pauseScenePreview required');const loaded=window.sceneLoadedRevisions;if(!loaded||loaded.visualRevision!==${JSON.stringify(input.visualRevision)}||loaded.audioPlanRevision!==${JSON.stringify(input.audioPlanRevision)})throw new Error('Loaded page is not the approved visual/plan revision');if(navigator.userAgent.includes('HeadlessChrome'))throw new Error('Existing visible Chrome required');window.pauseScenePreview();if(window.__memphisFullExport)window.__memphisFullExport.cancel=true;const controls=Array.from(document.querySelectorAll('[data-memphis-control]')).map(el=>({el,disabled:el.disabled}));controls.forEach(v=>v.el.disabled=true);let status=document.getElementById('memphis-export-status');if(!status){status=document.createElement('p');status.id='memphis-export-status';document.body.append(status);}document.getElementById('memphis-export-cancel')?.remove();const cancel=document.createElement('button');cancel.id='memphis-export-cancel';cancel.textContent='取消导出';const lock={runId:${JSON.stringify(runId)},cancel:false,controls};cancel.onclick=()=>{lock.cancel=true;};document.body.append(cancel);lock.unload=e=>{e.preventDefault();e.returnValue='';};window.addEventListener('beforeunload',lock.unload);window.__memphisFullExport=lock;return true;})()`);
    const options={runId,format:input.format,expected:review.samplePixelHashes,token:initial.token,visualRevision:input.visualRevision,audioPlanRevision:input.audioPlanRevision};
    const probe=await client.evaluate(`(${captureBatch.toString()})(${JSON.stringify({...options,indices:input.preview.frames,persist:false})})`);
    fs.writeFileSync(path.join(work,'export-probe.json'),JSON.stringify({visualRevision:input.visualRevision,method:'synchronous PNG; existing Chrome',samples:probe},null,2)+'\n');
    if(args.probe){console.log(JSON.stringify({probeOnly:true,samples:probe,fullFramesSaved:0}));return;}
    save();
    for(let start=ledger.frames.length;start<input.format.frameCount;start+=batch){
      const current=await state();if(current.serverToolRevision!==initial.serverToolRevision)throw new Error('Receiver tools changed during export');
      const indices=Array.from({length:Math.min(batch,input.format.frameCount-start)},(_,i)=>i+start);
      const captured=await client.evaluate(`(${captureBatch.toString()})(${JSON.stringify({...options,indices,persist:true})})`);
      for(const frame of captured){const bytes=fs.readFileSync(path.join(frames,String(frame.index).padStart(6,'0')+'.png'));if(sha(bytes)!==frame.pngSha256||bytes.length!==frame.pngBytes)throw new Error('Disk PNG differs from acknowledged bytes');ledger.frames.push(frame);}
      save();console.log(JSON.stringify({exported:ledger.frames.length,total:input.format.frameCount,stage:'frames-only'}));
    }
    await state();if(ledger.frames.length!==input.format.frameCount)throw new Error('Incomplete sequence');
    for(const i of input.preview.frames)if(ledger.frames[i].pixelSha256!==review.samplePixelHashes[i])throw new Error('Final approved sample mismatch');
    ledger.status='complete';ledger.completedAt=new Date().toISOString();delete ledger.error;save();
    console.log(JSON.stringify({status:'complete',stage:'frames-only',framesDirectory:frames,next:'Synthesize audio, encode and verify; this is not a finished MP4.'}));
  }catch(error){if(ledger&&checkpointOwned&&!args.probe){ledger.status='failed';ledger.error=error.message;save();}throw error;}
  finally{
    if(client){try{await client.evaluate(`(()=>{const l=window.__memphisFullExport;if(l?.runId===${JSON.stringify(runId)}){l.cancel=true;l.controls.forEach(v=>v.el.disabled=v.disabled);window.removeEventListener('beforeunload',l.unload);delete window.__memphisFullExport;document.getElementById('memphis-export-cancel')?.remove();}return true;})()`);}catch{}try{await client.close();}catch{}}
    if(lockOwned&&JSON.parse(fs.readFileSync(lockFile,'utf8')).runId===runId)fs.unlinkSync(lockFile);
  }
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(e=>{console.error(e.message);process.exitCode=1;});
