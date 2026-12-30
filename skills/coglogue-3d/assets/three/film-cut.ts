type Locale = 'zh' | 'en';
type FilmFormat = keyof typeof targets;

// Editorial targets, not playback limits. Narration and subtitles always run on
// the cut clock. Only the mechanical simulation is sampled in model time.
export const targets = {portrait:75, landscape:150} as const;
type Bilingual<T> = Record<Locale,T>;
export type Timeline = {lengthSeconds:number;scenes:{id:string;start:number}[]};
export type CutPlan = Timeline & {
  format: FilmFormat;
  brandOutro?:boolean;
  scripts: Bilingual<string[][]>;
  events: {outro:number};
  motion: number[][]; // [cut second, model second]; holds and replays are explicit
  shots: number[][]; // [cut second, aim x,y,z, distance, yaw, pitch, optional roll]
  titles?: Bilingual<string[][]>;
  keywords?: Bilingual<string[]>;
  labels?: {start:number;end:number;text:Bilingual<string>;anchor?:number[]}[];
};
export type FilmCut = CutPlan & {
  revision:string;
  closing?:Bilingual<{start:number;end:number;text:string;word:string}[]>;
  cues:Bilingual<number[][]>;
  ends:Bilingual<number[]>;
};
export type Editions = Record<FilmFormat,FilmCut>;

export function validatePlan(plan:CutPlan,format:FilmFormat,ids:string[],production=true){
  const fail=(field:string):never=>{throw Error(`Invalid ${format} cut: ${field}`);};
  const {lengthSeconds:d,scenes,events,scripts}=plan;
  if(plan.format!==format || !Number.isSafeInteger(d) || d<5)fail('format / lengthSeconds');
  if(!Array.isArray(scenes)||scenes.length!==5||ids.length!==5||scenes.some((s,i)=>s.id!==ids[i]||
    !Number.isFinite(s.start)||s.start>=d||(i?s.start<=scenes[i-1].start:s.start!==0)))fail('chapter order / starts');
  if(!Number.isFinite(events?.outro)||events.outro<=scenes[4].start||events.outro>d)fail('outro');
  for(const lang of ['zh','en'] as const){
    const rows=scripts?.[lang];
    if(!Array.isArray(rows)||rows.length!==5||rows.some(row=>!Array.isArray(row)||!row.length||row.some(s=>typeof s!=='string'||!s.trim())))fail(lang+' paragraphs');
    if(plan.titles && (plan.titles[lang]?.length!==2||plan.titles[lang].some(row=>!Array.isArray(row)||!row.length||row.some(s=>!s.trim()))))fail(lang+' titles');
    if(plan.keywords && plan.keywords[lang]?.length!==rows.flat().length)fail(lang+' keywords');
  }
  if(!production)return; // rough narration precedes camera blocking
  for(const name of ['motion','shots'] as const){
    const keys=plan[name];
    if(!Array.isArray(keys)||keys.length<2||keys[0][0]!==0||keys[keys.length-1][0]!==d||keys.some((k,i)=>
      !Array.isArray(k)||k.some(v=>!Number.isFinite(v))||(i>0&&k[0]<=keys[i-1][0])||
      (name==='motion'?k.length!==2||k[1]<0:![7,8].includes(k.length)||k[4]<=0)))fail(name);
  }
  for(const label of plan.labels??[]){
    const {start,end,text,anchor}=label;
    if(!(start>=0&&end>start&&end<=events.outro&&text.zh.trim()&&text.en.trim())||
      (anchor&&(anchor.length!==3||!anchor.every(Number.isFinite))))fail('label');
  }
}

export function validateCut(cut:FilmCut,format:FilmFormat,ids:string[]){
  validatePlan(cut,format,ids);
  if(typeof cut.revision!=='string'||!cut.revision)throw Error(`Missing ${format} audio revision`);
  for(const lang of ['zh','en'] as const){
    const cues=cut.cues[lang],ends=cut.ends[lang];
    let row=0,previous=0;
    if(cues.length!==5)throw Error(`${format}/${lang}: missing chapter cues`);
    cut.scenes.forEach(({start},ch)=>{
      const stop=cut.scenes[ch+1]?.start??cut.events.outro;
      if(cues[ch].length!==cut.scripts[lang][ch].length)throw Error(`${format}/${lang}: wrong cue count`);
      for(const at of cues[ch]){
        const end=ends[row++];
        if(!(Number.isFinite(at)&&Number.isFinite(end)&&at>=start&&at>=previous&&at<end&&end<=stop))throw Error(`${format}/${lang}: check cue ${row}`);
        previous=end;
      }
    });
    if(row!==ends.length)throw Error(`${format}/${lang}: wrong end count`);
    if(cut.closing){
      const lines=cut.closing[lang];
      previous=cut.events.outro;
      if(!lines?.length)throw Error(`${format}/${lang}: missing closing narration`);
      for(const {start,end,text,word} of lines){
        if(!(start>=previous&&start<end&&end<=cut.lengthSeconds&&text.trim()&&text.includes(word)))throw Error(`${format}/${lang}: invalid closing cue`);
        previous=end;
      }
    }
  }
}

export function chapterIndex(t:number,cut:Timeline){return Math.max(0,cut.scenes.findLastIndex(s=>s.start<=t));}

// Switching cuts preserves the current idea, not a percentage of the whole film.
type SwitchingTrack=Timeline & Partial<Pick<FilmCut,'closing'|'events'>>;
export function timeInCut(t:number,from:SwitchingTrack,to:SwitchingTrack){
  if(t>=from.lengthSeconds)return to.lengthSeconds;
  const i=chapterIndex(t,from),a=from.scenes[i].start,b=to.scenes[i].start;
  if(i===from.scenes.length-1&&from.closing&&to.closing&&from.events&&to.events){
    const x=from.events.outro,y=to.events.outro;
    return t<x?b+(t-a)/(x-a)*(y-b):y+(t-x)/(from.lengthSeconds-x)*(to.lengthSeconds-y);
  }
  const part=(Math.max(a,t)-a)/((from.scenes[i+1]?.start??from.lengthSeconds)-a);
  return b+part*((to.scenes[i+1]?.start??to.lengthSeconds)-b);
}

export function modelTime(cut:FilmCut,t:number){
  const keys=cut.motion, i=Math.max(0,keys.findLastIndex(k=>k[0]<=t));
  const [start,a]=keys[i],next=keys[i+1];
  return next?a+(next[1]-a)*Math.max(0,t-start)/(next[0]-start):a;
}

export function cutLine(cut:FilmCut,lang:Locale,t:number){
  if(t>=cut.events.outro)return cut.closing?.[lang].find(c=>t>=c.start&&t<c.end)??null;
  const ch=chapterIndex(t,cut),cues=cut.cues[lang],i=cues[ch].findLastIndex(at=>at<=t);
  if(i<0)return null;
  const row=cues.slice(0,ch).reduce((n,c)=>n+c.length,0)+i,end=cut.ends[lang][row];
  return t<end?{text:cut.scripts[lang][ch][i],start:cues[ch][i],end,word:cut.keywords?.[lang][row]??''}:null;
}
