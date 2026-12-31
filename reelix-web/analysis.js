// Local audio analysis. No audio or frames are sent to a server.
export const SAMPLE_RATE = 16000;
export const WINDOW = 0.1;
export async function decodeMono(file, duration, signal) {
  if (duration > 30 * 60 || file.size > 200 * 1024 * 1024) {
    throw new Error("Audio analysis supports videos up to 30 minutes and 200 MB. Use a smaller source or turn off advanced audio options.");
  }
  if (signal.aborted) throw new DOMException("Cancelled","AbortError");
  const Offline = window.OfflineAudioContext || window.webkitOfflineAudioContext;
  if (!Offline) throw new Error("Local audio analysis is unavailable in this browser.");
  try {
    const data = await file.arrayBuffer();
    if (signal.aborted) throw new DOMException("Cancelled","AbortError");
    const audio = await new Offline(1, 1, SAMPLE_RATE).decodeAudioData(data);
    if (signal.aborted) throw new DOMException("Cancelled","AbortError");
    const mono = new Float32Array(audio.length);
    for (let channel=0;channel<audio.numberOfChannels;channel++) {
      const values = audio.getChannelData(channel);
      for(let i=0;i<values.length;i++) mono[i] += values[i]/audio.numberOfChannels;
    }
    return mono;
  } catch(e) {
    if(e?.name==="AbortError")throw e;
    throw new Error("Your browser could not decode this video's audio for analysis. Try an H.264/AAC MP4, or disable highlights, silence trimming and captions.");
  }
}
export function energyWindows(samples, sampleRate=SAMPLE_RATE, step=WINDOW) {
  const n=Math.max(1,Math.round(sampleRate*step));
  const values=new Float32Array(Math.ceil(samples.length/n));
  for(let i=0;i<values.length;i++){
    let sum=0;const start=i*n,end=Math.min(samples.length,start+n);
    for(let j=start;j<end;j++)sum+=samples[j]*samples[j];
    values[i]=Math.sqrt(sum/Math.max(1,end-start));
  }
  return {values,step,duration:samples.length/sampleRate};
}
function percentile(values,q) {
  if(!values.length)return 0;
  const sorted=Array.from(values).sort((a,b)=>a-b);
  return sorted[Math.min(sorted.length-1,Math.max(0,Math.floor(q*(sorted.length-1))))];
}
export function highlightPlan(energy,duration,length,count) {
  if(!(duration>0&&length>0&&count>0))return [];
  const {values,step}=energy, cap=Math.min(duration,energy.duration);
  if(duration<=length)return [{start:0,end:duration,part:null,highlight:true}];
  const sum=[0], square=[0];
  for(const v of values){sum.push(sum.at(-1)+v);square.push(square.at(-1)+v*v);}
  const starts=new Set([0,Math.max(0,duration-length)]);
  for(let i=0;i+length<=duration;i+=2)starts.add(i);
  const candidates=[];
  for(const start of starts){
    const end=Math.min(start+length,duration),a=Math.min(values.length,Math.floor(start/step)),b=Math.min(values.length,Math.ceil(Math.min(end,cap)/step));
    const n=Math.max(1,b-a),mean=(sum[b]-sum[a])/n||0,rms=Math.sqrt(Math.max(0,(square[b]-square[a])/n))||0;
    candidates.push({start,end,part:null,highlight:true,score:.65*mean+.35*rms});
  }
  candidates.sort((a,b)=>b.score-a.score||a.start-b.start);
  const chosen=[];
  for(const c of candidates){if(chosen.length>=count)break;if(chosen.every(p=>c.end<=p.start+.001||c.start>=p.end-.001))chosen.push(c);}
  return chosen.sort((a,b)=>a.start-b.start);
}
export function silencePlan(energy,start,end,{minGap=.8,padding=.18}={}) {
  const {values,step}=energy;
  const lo=Math.max(0,Math.floor(start/step)),hi=Math.min(values.length,Math.ceil(end/step));
  const levels=values.slice(lo,hi);
  const baseline=percentile(levels,.8);
  // If no meaningful audible signal is detected, preserve the video.
  if(baseline<.004 || hi<=lo+1)return [{start,end}];
  const threshold=Math.max(.004,Math.min(.022,baseline*.10));
  const gaps=[];let begin=null;
  for(let i=lo;i<=hi;i++){
    const quiet=i<hi&&values[i]<threshold;
    if(quiet&&begin===null)begin=i;
    if(!quiet&&begin!==null){
      const a=Math.max(start,begin*step),b=Math.min(end,i*step);
      if(b-a>=minGap){const from=a+padding,to=b-padding;if(to-from>.35)gaps.push({start:from,end:to});}
      begin=null;
    }
  }
  const kept=[];let cursor=start;
  for(const gap of gaps){if(gap.start>cursor+.01)kept.push({start:cursor,end:gap.start});cursor=gap.end;}
  if(end>cursor+.01)kept.push({start:cursor,end});
  const total=kept.reduce((n,r)=>n+r.end-r.start,0);
  return total<.5||kept.length>40?[{start,end}]:kept;
}
export function sliceAudio(samples,a,b) {
  return samples.slice(Math.max(0,Math.floor(a*SAMPLE_RATE)), Math.min(samples.length,Math.ceil(b*SAMPLE_RATE)));
}
export function hasSignal(samples) {
  if(!samples.length)return false;
  let sum=0,peak=0;
  for(let i=0;i<samples.length;i+=4){sum+=samples[i]*samples[i];peak=Math.max(peak,Math.abs(samples[i]));}
  return Math.sqrt(sum/Math.ceil(samples.length/4))>.003&&peak>.015;
}
export function normalizeCaptions(chunks, offset, duration) {
  const result=[];
  for(const chunk of chunks||[]){
    const t=chunk.timestamp, text=String(chunk.text||"").trim();
    if(!text||!Array.isArray(t)||!Number.isFinite(t[0]))continue;
    const start=Math.max(0,Math.min(duration,t[0]));
    const end=Math.max(start,Math.min(duration,Number.isFinite(t[1])?t[1]:duration));
    if(end-start>.03) result.push({start:start+offset,end:end+offset,text});
  }
  return result.sort((a,b)=>a.start-b.start);
}
