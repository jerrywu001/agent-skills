type Track=ReadonlyArray<ReadonlyArray<number|undefined>>;
const clamp=(v:number)=>Math.max(0,Math.min(1,v));
export function ease(v:number){const f=clamp(v);return f*f*(3-2*f);}
export function envelope(t:number,a:number,b:number,c:number,d:number){return ease((t-a)/(b-a))*(1-ease((t-c)/(d-c)));}

// Preserve velocity across through-points; stop at reversals and hard cuts.
// Interpolate optical distance in stops, not metres, for long macro moves.
export function trackAt(keys:Track,t:number,distanceIndex:number){
  const i=Math.max(0,Math.min(keys.length-2,keys.findLastIndex(k=>k[0]!<=t)));
  const dt=(n:number)=>keys[n+1][0]!-keys[n][0]!;
  const duration=dt(i),f=duration<.05?0:clamp((t-keys[i][0]!)/duration);
  return (col:number)=>{
    const at=(n:number)=>col===distanceIndex?Math.log(keys[n][col]!):keys[n][col]??0;
    const slope=(n:number)=>(at(n+1)-at(n))/dt(n);
    const tangent=(n:number)=>{
      if(n===0||n===keys.length-1||dt(n-1)<.05||dt(n)<.05)return 0;
      const a=slope(n-1),b=slope(n);return a*b<=0?0:2*a*b/(a+b);
    };
    const p=at(i)+(at(i+1)-at(i))*ease(f)+f*(1-f)*duration*((1-f)*tangent(i)-f*tangent(i+1));
    return col===distanceIndex?Math.exp(p):p;
  };
}

// Anchor in film coordinates after camera projection. Trace the line from the
// mechanism outwards, then settle the label. No frame history or DOM overlay.
export function leader(ctx:CanvasRenderingContext2D,label:string,px:number,py:number,vertical:boolean,
  opacity:number,age:number,accent:string,font:string){
  const x=vertical?94:108,y=vertical?Math.min(515,Math.max(437,py-195)):Math.max(352,Math.min(445,py-110));
  const edge=vertical?Math.min(px-88,888-px,py-430,1280-py):Math.min(px-470,1790-px,py-105,806-py);
  if(opacity<=0||edge<=0)return;
  const reveal=ease(age/.38),elbow=Math.min(px-40,x+(vertical?306:325));
  const run=Math.hypot(px-elbow,py-y)+Math.abs(elbow-x);
  ctx.save();ctx.globalAlpha=opacity*ease(edge/46);ctx.lineCap='round';ctx.lineJoin='round';
  ctx.shadowColor='#03111d';ctx.shadowBlur=8;ctx.lineWidth=vertical?3:2.5;
  ctx.strokeStyle=accent;ctx.fillStyle=accent;
  ctx.beginPath();ctx.arc(px,py,6,0,Math.PI*2);ctx.fill();
  ctx.beginPath();ctx.arc(px,py,14+14*(1-reveal),0,Math.PI*2);ctx.stroke();
  ctx.setLineDash([Math.max(.01,reveal*run),run+2]);ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(elbow,y);ctx.lineTo(x,y);ctx.stroke();
  ctx.globalAlpha*=ease((age-.14)/.24);ctx.font=`600 ${vertical?44:46}px ${font}`;ctx.fillStyle='#fffaf3';
  ctx.textAlign='left';ctx.fillText(label,x,y-42+8*(1-reveal),vertical?340:350);ctx.restore();
}
