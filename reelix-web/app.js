import {decodeMono,energyWindows,highlightPlan,silencePlan,sliceAudio,hasSignal,normalizeCaptions} from "./analysis.js";
import {createTracker} from "./face.js";
import {parseYouTubeLink,timestampPlan} from "./youtube.js";
import {importDirectFile} from "./direct.js";
const $ = id => document.getElementById(id);
const controls = {
  file:$("file"), preview:$("preview"), mode:$("mode"), length:$("length"), count:$("count"),
  start:$("start"), quality:$("quality"), frame:$("frame"), label:$("label-part"),
  rights:$("rights"), generate:$("generate"), plan:$("plan"), error:$("error"),
  silence:$("silence"), subtitles:$("subtitles"), language:$("language"),
};
let source = null, sourceURL = null, loading = false, job = null, clips = [], fileRevision = 0;
let savedPart = 1, savedTime = 0, previousMode = controls.mode.value, audioCache=null;
let youtube=null,pendingYoutubeStart=null,plannedTimestamps=[],directTask=null,previousSourceMode=$("source-type").value;
const LIMIT = 500 * 1024 * 1024;
const supported = typeof MediaRecorder !== "undefined" && typeof HTMLCanvasElement.prototype.captureStream === "function" && !!(window.AudioContext || window.webkitAudioContext);
function recorderFormat() {
  if (!supported) return null;
  const candidates = [
    ["video/mp4;codecs=avc1,mp4a.40.2", "mp4"], ["video/mp4", "mp4"], ["video/webm;codecs=vp8,opus", "webm"], ["video/webm", "webm"]
  ];
  return candidates.map(([mime,ext]) => ({mime,ext})).find(f => MediaRecorder.isTypeSupported(f.mime)) || null;
}
const format = recorderFormat();
$("format-info").textContent = format ? "Export format: " + format.ext.toUpperCase() + (format.mime.includes("avc1") ? " (H.264/AAC)" : format.ext === "mp4" ? " (browser-selected codec; social-platform support varies)" : "") + " · Original audio · Processing stays on your device." : "This browser does not support local recording. Try a current version of Chrome or Edge.";
function timecode(t) { const s = Math.max(0, Math.floor(t)); const h = Math.floor(s/3600), m = Math.floor(s/60)%60; return (h ? h + ":" + String(m).padStart(2,"0") : m) + ":" + String(s%60).padStart(2,"0"); }
function sizeText(bytes) { return (bytes/1024/1024).toFixed(1) + " MB"; }
function showError(message="") { controls.error.hidden = !message; controls.error.textContent = message; }
function showWarning(message=""){const el=$("warning");el.hidden=!message;el.textContent=message;}
function appendWarning(message){const el=$("warning");showWarning([el.hidden?"":el.textContent,message].filter(Boolean).join(" "));}
function getPlan() {
  if (!source) return [];
  const parts = controls.mode.value === "parts";
  const length = Number(controls.length.value), startInput = Number(controls.start.value);
  if(controls.mode.value==="highlights"){return [{start:0,end:Math.min(source.duration,length),part:null,highlight:true}]}
  if (!controls.start.value.trim() || !Number.isFinite(startInput) || !Number.isFinite(length) || length<=0 || (parts ? !Number.isInteger(startInput) || startInput < 1 : startInput < 0)) return [];
  const count = parts ? Number(controls.count.value) : 1;
  const start = parts ? (startInput-1)*length : startInput;
  const results = [];
  for (let i=0; i<count; i++) {
    const from = start+i*length;
    if (from >= source.duration - 0.15) break;
    results.push({start:from, end:Math.min(from+length, source.duration), part:parts ? startInput+i : null});
  }
  return results;
}
function syncForm() {
  const parts = controls.mode.value === "parts", highlights=controls.mode.value==="highlights";
  $("count-field").hidden = !parts&&!highlights;
  $("count-label").textContent=highlights?"Number of highlights":"Number of parts";
  $("label-part-field").hidden = !parts;
  $("start-field").hidden=highlights;
  $("start-field").querySelector("label").textContent = parts ? "Starting part" : "Start time (seconds)";
  controls.start.min = parts ? "1" : "0"; controls.start.step = parts ? "1" : "0.1";
  $("mode-help").textContent = parts ? "Split the video into consecutive clips from your chosen start." : highlights ? "Find high-energy audio windows. Energy is a heuristic, not a guarantee of viral reach." : "Trim one clip from a time you choose.";
  controls.generate.textContent = parts ? "Generate parts" : highlights ? "Generate highlights" : "Generate clip";
  $("language-field").hidden=!controls.subtitles.checked;
  $("ai-notice").hidden=!(controls.subtitles.checked||controls.frame.value==="face");
  const plan = getPlan();
  if (directTask) controls.plan.textContent = "Importing your original video file…";
  else if (loading) controls.plan.textContent = "Reading video information…";
  else if (!source) controls.plan.textContent = $("source-type").value==="youtube" ?
    (highlights ? "Upload the original video to analyze audio highlights." : "You can plan timestamps with a YouTube link. Upload the original file to export.") :
    $("source-type").value==="direct" ? "Import your original video from a supported file link to enable export." : "Choose a video to see your clip range.";
  else if(highlights)controls.plan.textContent="Up to "+controls.count.value+" non-overlapping highlights · "+controls.length.value+" seconds each · selected after audio analysis.";
  else if (!plan.length) controls.plan.textContent = "Choose a starting point inside the video.";
  else {
    const range = timecode(plan[0].start) + " – " + timecode(plan.at(-1).end);
    controls.plan.textContent = (parts ? plan.length+" part"+(plan.length===1?"":"s") : "1 clip")+" · "+range+(plan.at(-1).end-plan.at(-1).start < Number(controls.length.value)-0.1 ? " · last clip is shorter" : "");
  }
  const directMode=$("source-type").value==="direct";
  $("file").disabled=!!job||directMode;
  $("import-direct").disabled=!!job||!!directTask;
  $("cancel-import").hidden=!directTask;
  controls.generate.disabled = !!job || !!directTask || loading || !format || !source || !plan.length || !controls.rights.checked;
  renderTimestampPlan();
}
function renderTimestampPlan(){
  const panel=$("timestamp-plan"),list=$("timestamp-list"),status=$("timestamp-status");
  plannedTimestamps=(!source&&$("source-type").value==="youtube"&&youtube&&controls.start.value.trim())?
    timestampPlan(youtube,{mode:controls.mode.value,length:Number(controls.length.value),count:Number(controls.count.value),start:Number(controls.start.value)}):[];
  panel.hidden=!plannedTimestamps.length||!!job;
  list.replaceChildren();status.textContent="";
  for(const item of plannedTimestamps){
    const row=document.createElement("div"),label=document.createElement("span"),link=document.createElement("a");
    row.className="timestamp-row";label.textContent=item.label+" · "+timecode(item.start)+" – "+timecode(item.end);
    link.href=item.url;link.target="_blank";link.rel="noopener noreferrer";link.textContent="Watch from "+timecode(item.start);
    row.append(label,link);list.append(row);
  }
}
$("copy-timestamps").addEventListener("click",async()=>{
  const plan=plannedTimestamps.map(p=>p.label+" | "+timecode(p.start)+" – "+timecode(p.end)+" | "+p.url).join("\n");
  try{await navigator.clipboard.writeText(plan);$("timestamp-status").textContent="Clip plan copied.";}
  catch{$("timestamp-status").textContent="Copy is unavailable in this browser. You can open or copy the individual links.";}
});
function closeYouTubePreview(){
  $("youtube-player").replaceChildren();$("youtube-preview").hidden=true;
}
function youtubeMessage(message=""){const el=$("youtube-message");el.textContent=message;el.hidden=!message;}
function clearYouTubeReference(){
  youtube=null;pendingYoutubeStart=null;closeYouTubePreview();$("youtube-actions").hidden=true;youtubeMessage();renderTimestampPlan();
}
function syncSourceMode(){
  const mode=$("source-type").value,on=mode==="youtube",direct=mode==="direct";
  $("youtube-source").hidden=!on;$("direct-source").hidden=!direct;$("file-field").hidden=direct;
  $("file-label").textContent=on?"Original video file (required for export)":"Video file";
  controls.file.required=!direct;
  if(!on)clearYouTubeReference();
  if(mode!==previousSourceMode&&(direct||previousSourceMode==="direct")){
    cancelDirectImport();controls.file.value="";loadVideoFile(null);$("direct-message").textContent="";
  }
  previousSourceMode=mode;syncForm();
}
$("source-type").addEventListener("change",syncSourceMode);
window.addEventListener("pageshow",syncSourceMode);
$("youtube-url").addEventListener("input",clearYouTubeReference);
$("youtube-url").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();$("load-youtube").click()}});
$("load-youtube").addEventListener("click",()=>{
  clearYouTubeReference();
  try{
    youtube=parseYouTubeLink($("youtube-url").value);
    const frame=document.createElement("iframe");
    frame.src=youtube.embedUrl;frame.title="YouTube video reference";frame.allow="encrypted-media; fullscreen; picture-in-picture";
    frame.allowFullscreen=true;frame.referrerPolicy="strict-origin-when-cross-origin";
    $("youtube-player").append(frame);$("youtube-preview").hidden=false;
    $("youtube-watch").href=youtube.watchUrl;$("youtube-actions").hidden=false;
    $("use-youtube-time").hidden=youtube.start===null;
    if(youtube.start!==null)$("use-youtube-time").textContent="Use timestamp: "+timecode(youtube.start);
    renderTimestampPlan();
  }catch(e){youtubeMessage(e.message);}
});
$("close-youtube").addEventListener("click",closeYouTubePreview);
$("use-youtube-time").addEventListener("click",()=>{
  if(!youtube||youtube.start===null||job)return;
  pendingYoutubeStart=source?null:youtube.start;
  controls.mode.value="custom";controls.mode.dispatchEvent(new Event("change"));
  savedTime=youtube.start;controls.start.value=String(savedTime);syncForm();
  if(source&&savedTime>=source.duration)youtubeMessage("This timestamp is beyond the end of your uploaded video.");
  else youtubeMessage();
});
function clearClips() {
  for (const clip of clips) URL.revokeObjectURL(clip.url);
  clips=[]; $("result-list").replaceChildren(); $("results").hidden=true;
}
controls.file.addEventListener("change",()=>loadVideoFile(controls.file.files?.[0]));
async function loadVideoFile(file) {
  const rev=++fileRevision;
  const preservePlan=$("source-type").value==="youtube";
  const oldStart=Number(controls.start.value);
  const oldMode=controls.mode.value;
  source=null; audioCache=null; loading=false; showError(); showWarning(); clearClips();
  controls.preview.pause(); controls.preview.removeAttribute("src"); controls.preview.load();
  controls.preview.hidden=true; $("preview-empty").hidden=false;
  if(sourceURL) URL.revokeObjectURL(sourceURL); sourceURL=null;
  $("file-info").textContent = "MP4, WebM or MOV · up to 500 MB";
  if(!file){syncForm();return}
  if(!file.size || file.size>LIMIT){showError("Choose a non-empty video up to 500 MB.");syncForm();return}
  loading=true; syncForm();
  try{
    const url=URL.createObjectURL(file); sourceURL=url;
    const metadata=waitMedia(controls.preview,"loadedmetadata",null,15000);
    controls.preview.src=url; controls.preview.load();
    await metadata;
    if(rev!==fileRevision)return;
    if(!Number.isFinite(controls.preview.duration)||controls.preview.duration<0.2||!controls.preview.videoWidth)throw new Error("Choose a video with readable picture and duration.");
    source={file,url,duration:controls.preview.duration,name:file.name,width:controls.preview.videoWidth,height:controls.preview.videoHeight};
    controls.preview.hidden=false; $("preview-empty").hidden=true;
    $("file-info").textContent = file.name+" · "+sizeText(file.size)+" · "+timecode(source.duration)+" · "+source.width+"×"+source.height;
    if(preservePlan){
      if(oldMode==="parts"&&Number.isInteger(oldStart)&&oldStart>=1)savedPart=oldStart;
      if(oldMode==="custom"&&Number.isFinite(oldStart)&&oldStart>=0)savedTime=oldStart;
      if(pendingYoutubeStart!==null)savedTime=pendingYoutubeStart;
    }else{savedPart=1;savedTime=0;}
    pendingYoutubeStart=null;controls.start.value=controls.mode.value==="parts"?String(savedPart):String(savedTime);
  }catch(e){
    if(rev===fileRevision){showError("This video could not be opened by your browser. Try a standard H.264 MP4 or WebM file."); if(sourceURL)URL.revokeObjectURL(sourceURL); sourceURL=null; source=null;}
  }finally{if(rev===fileRevision){loading=false;syncForm();}}
  return rev===fileRevision&&!!source;
}
function cancelDirectImport(){
  if(directTask){directTask.abort();directTask=null;loadVideoFile(null);syncForm();}
}
$("cancel-import").addEventListener("click",()=>{cancelDirectImport();$("direct-message").textContent="Import cancelled.";});
$("direct-url").addEventListener("input",()=>{if(directTask){cancelDirectImport();$("direct-message").textContent="Link changed. Import the new file.";}else if(source&&$("source-type").value==="direct"){loadVideoFile(null);$("direct-message").textContent="Import the new file.";}else $("direct-message").textContent="";});
$("direct-url").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();$("import-direct").click();}});
$("import-direct").addEventListener("click",async()=>{
  if(job||directTask||$("source-type").value!=="direct")return;
  const status=$("direct-message");
  if(!controls.rights.checked){status.textContent="Confirm that you own or have permission to edit this video before importing.";controls.rights.focus();return;}
  const controller=new AbortController();directTask=controller;
  await loadVideoFile(null);
  status.textContent="Connecting to your file host…";syncForm();
  const timer=setTimeout(()=>controller.abort(),120000);
  try{
    const file=await importDirectFile($("direct-url").value,{signal:controller.signal,limit:LIMIT,onProgress:(total,expected)=>{
      if(directTask===controller)status.textContent="Importing "+sizeText(total)+(expected?" / "+sizeText(expected):"")+"…";
    }});
    if(directTask!==controller||controller.signal.aborted)return;
    clearTimeout(timer);status.textContent="Reading imported video…";
    const ok=await loadVideoFile(file);
    if(directTask===controller)status.textContent=ok?"Video imported. Choose your clip settings and generate.":"The file was received but could not be opened. Try a standard MP4.";
  }catch(e){
    if(directTask===controller)status.textContent=controller.signal.aborted?"Import timed out. Try a smaller file or upload it from your device.":e.message;
  }finally{
    clearTimeout(timer);
    if(directTask===controller){directTask=null;syncForm();}
  }
});
controls.mode.addEventListener("change",()=>{
  if(previousMode==="parts")savedPart=Number(controls.start.value)||1;
  if(previousMode==="custom")savedTime=Number(controls.start.value)||0;
  if(controls.mode.value==="parts")controls.start.value=String(savedPart);
  if(controls.mode.value==="custom")controls.start.value=String(savedTime);
  previousMode=controls.mode.value;
  showError();showWarning();syncForm();
});
for(const element of [controls.start,controls.length,controls.count,controls.quality,controls.frame,controls.rights,controls.label,controls.silence,controls.subtitles,controls.language]) element.addEventListener("input",()=>{showError();showWarning();syncForm()});
async function getAudio(signal){
  if(audioCache?.file===source.file)return audioCache;
  const samples=await decodeMono(source.file,source.duration,signal);
  const energy=energyWindows(samples);
  audioCache={file:source.file,samples,energy};
  return audioCache;
}
function captionRequest(worker,audio,language,signal,progress){
  const id=crypto.randomUUID();
  return new Promise((resolve,reject)=>{
    if(signal.aborted){reject(new DOMException("Cancelled","AbortError"));return;}
    let lastProgress=Date.now();
    const finish=(error,data)=>{clearInterval(watchdog);worker.removeEventListener("message",msg);worker.removeEventListener("error",failure);signal.removeEventListener("abort",abort);error?reject(error):resolve(data)};
    const abort=()=>finish(new DOMException("Cancelled","AbortError"));
    const failure=()=>finish(new Error("Caption worker could not start. Turn captions off or try a current desktop browser."));
    const msg=e=>{if(e.data?.id!==id)return;lastProgress=Date.now();if(e.data.type==="progress")progress(e.data.message);else if(e.data.type==="done")finish(null,e.data.chunks);else if(e.data.type==="error")finish(new Error(e.data.message));};
    const watchdog=setInterval(()=>{if(Date.now()-lastProgress>240000)finish(new Error("Caption analysis timed out. Try fewer clips or turn captions off."));},10000);
    worker.addEventListener("message",msg);worker.addEventListener("error",failure,{once:true});signal.addEventListener("abort",abort,{once:true});
    worker.postMessage({id,audio,language},[audio.buffer]);
  });
}
function waitMedia(video,event,signal,timeout=12000) {
  return new Promise((resolve,reject)=>{
    if(signal?.aborted){reject(new DOMException("Cancelled","AbortError"));return}
    const finish=(error)=>{clearTimeout(timer);video.removeEventListener(event,ok);video.removeEventListener("error",bad);signal?.removeEventListener("abort",abort);error?reject(error):resolve()};
    const ok=()=>finish(),bad=()=>finish(new Error("Video playback failed.")),abort=()=>finish(new DOMException("Cancelled","AbortError"));
    const timer=setTimeout(()=>finish(new Error("Video took too long to load.")),timeout);
    video.addEventListener(event,ok,{once:true});video.addEventListener("error",bad,{once:true});signal?.addEventListener("abort",abort,{once:true});
  });
}
async function seek(video,t,signal) {
  if(signal.aborted)throw new DOMException("Cancelled","AbortError");
  if(Math.abs(video.currentTime-t)<0.01 && video.readyState>=2)return;
  const ready=waitMedia(video,"seeked",signal);
  video.currentTime=t; await ready;
}
function drawFrame(video, canvas, ctx, settings, part) {
  const w=canvas.width,h=canvas.height,vw=video.videoWidth,vh=video.videoHeight;
  if(!vw||!vh)return;
  ctx.fillStyle="#0a0b12";ctx.fillRect(0,0,w,h);
  const cover=Math.max(w/vw,h/vh);
  if(settings.frame==="crop"||settings.frame==="face"){
    const focus=settings.tracker?.update(video)||{x:.5,y:.5};
    const dx=Math.min(0,Math.max(w-vw*cover,w/2-focus.x*vw*cover));
    const dy=Math.min(0,Math.max(h-vh*cover,h/2-focus.y*vh*cover));
    ctx.drawImage(video,dx,dy,vw*cover,vh*cover);
  }
  else {
    ctx.save();ctx.filter="blur("+Math.round(w/24)+"px) brightness(0.63)";
    const scale=cover*1.12;ctx.drawImage(video,(w-vw*scale)/2,(h-vh*scale)/2,vw*scale,vh*scale);ctx.restore();
    const fit=Math.min(w/vw,h/vh);ctx.drawImage(video,(w-vw*fit)/2,(h-vh*fit)/2,vw*fit,vh*fit);
  }
  if(settings.partLabel&&part!==null){
    const text="PART "+part; const font=Math.round(w*.045),padding=Math.round(w*.028);
    ctx.font="700 "+font+"px system-ui, sans-serif";ctx.textBaseline="middle";
    const textWidth=ctx.measureText(text).width, boxW=textWidth+padding*2, boxH=font+padding*1.2;
    const x=(w-boxW)/2,y=h*.085;
    ctx.fillStyle="rgba(10,11,18,.83)";ctx.fillRect(x,y,boxW,boxH);
    ctx.fillStyle="#fff";ctx.fillText(text,x+padding,y+boxH/2);
  }
  const caption=settings.captions?.find(c=>video.currentTime>=c.start&&video.currentTime<c.end);
  if(caption){
    const font=Math.round(w*.048),lineH=Math.round(font*1.27),pad=Math.round(w*.025),maxW=w*.86;
    ctx.font="700 "+font+"px system-ui, sans-serif";ctx.textBaseline="middle";ctx.textAlign="center";
    const words=caption.text.split(/\s+/),lines=[];let line="";
    for(const word of words){const candidate=line?line+" "+word:word;if(line&&ctx.measureText(candidate).width>maxW){lines.push(line);line=word;}else line=candidate;}
    if(line)lines.push(line);
    const safeLines=lines.slice(0,5);if(lines.length>5)safeLines[4]+="…";
    const top=h*.81-safeLines.length*lineH;
    ctx.fillStyle="rgba(10,11,18,.81)";ctx.fillRect(w*.05,top-pad,w*.9,safeLines.length*lineH+pad*2);
    ctx.fillStyle="#fff";safeLines.forEach((l,i)=>ctx.fillText(l,w/2,top+(i+.5)*lineH,maxW));
    ctx.textAlign="start";
  }
}
function setProgress(message,value){$("progress-text").textContent=message;$("progress").value=Math.max(0,Math.min(100,value))}
function lockForm(on){for(const el of $("form").querySelectorAll("input,select,button"))el.disabled=on;if(!on)syncForm()}
async function recordSegment(video, canvas, ctx, destination, settings, segment, signal,onProgress) {
  video.pause();
  const ranges=segment.ranges?.length?segment.ranges:[{start:segment.start,end:segment.end}];
  const totalDuration=ranges.reduce((sum,r)=>sum+r.end-r.start,0);
  let rangeIndex=0,elapsedKept=0;
  settings.tracker?.reset();
  await seek(video,ranges[0].start,signal);
  if(video.readyState<2)await waitMedia(video,"loadeddata",signal);
  drawFrame(video,canvas,ctx,settings,segment.part);
  const capture=canvas.captureStream(30);
  const audioTracks=destination.stream.getAudioTracks();
  const stream=new MediaStream([...capture.getVideoTracks(),...audioTracks]);
  const options={mimeType:format.mime,videoBitsPerSecond:settings.width===1080?6500000:3500000,audioBitsPerSecond:128000};
  let recorder;
  try{recorder=new MediaRecorder(stream,options)}catch(e){capture.getTracks().forEach(t=>t.stop());throw new Error("Your browser could not start "+format.ext.toUpperCase()+" recording. Try a different browser or 720p.");}
  return await new Promise((resolve,reject)=>{
    let chunks=[],raf=0,timer,finished=false,reason=null,stopRequested=false,jumping=false;
    const cleanup=()=>{cancelAnimationFrame(raf);clearTimeout(timer);signal.removeEventListener("abort",abort);video.removeEventListener("ended",end);video.removeEventListener("error",bad);video.pause();capture.getTracks().forEach(t=>t.stop())};
    const finish=(error)=>{if(finished)return;finished=true;cleanup();if(error)reject(error);else{const blob=new Blob(chunks,{type:recorder.mimeType||format.mime});blob.size?resolve(blob):reject(new Error("Browser returned an empty clip."))}};
    const stop=(error=null)=>{if(stopRequested||finished)return;stopRequested=true;reason=error;cancelAnimationFrame(raf);video.pause();if(recorder.state!=="inactive"){try{recorder.stop()}catch(e){finish(error||e)}}else finish(error||new Error("Recording did not start."))};
    const abort=()=>stop(new DOMException("Cancelled","AbortError")),end=()=>stop(),bad=()=>stop(new Error("Video playback stopped unexpectedly."));
    recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
    recorder.onstop=()=>finish(reason);
    recorder.onerror=()=>stop(new Error("Video encoding failed. Try 720p or a smaller source."));
    signal.addEventListener("abort",abort,{once:true});video.addEventListener("ended",end,{once:true});video.addEventListener("error",bad,{once:true});
    const frame=()=>{
      if(stopRequested||finished||jumping)return;
      if(signal.aborted){abort();return}
      try{
        drawFrame(video,canvas,ctx,settings,segment.part);
        const range=ranges[rangeIndex],elapsed=Math.max(0,Math.min(range.end-range.start,video.currentTime-range.start));
        onProgress(Math.min(1,(elapsedKept+elapsed)/Math.max(.05,totalDuration)));
        if(video.currentTime>=range.end-.025||video.ended){
          if(rangeIndex===ranges.length-1){end();return;}
          jumping=true;elapsedKept+=range.end-range.start;rangeIndex++;
          video.pause();recorder.pause();
          (async()=>{try{
            await seek(video,ranges[rangeIndex].start,signal);
            if(stopRequested||finished)return;
            drawFrame(video,canvas,ctx,settings,segment.part);
            await video.play();
            if(stopRequested||finished)return;
            recorder.resume();jumping=false;raf=requestAnimationFrame(frame);
          }catch(e){stop(e)}})();
          return;
        }
        raf=requestAnimationFrame(frame);
      }catch(e){stop(e)}
    };
    (async()=>{try{
      if(signal.aborted){abort();return}
      await video.play();
      if(signal.aborted){abort();return}
      recorder.start(1000);
      timer=setTimeout(()=>stop(new Error("Export timed out. Keep the tab visible and try a shorter clip.")),(segment.end-segment.start)*2500+15000);
      frame();
    }catch(e){finish(e)}})();
  });
}
function addClip(blob,segment,index) {
  const ext=blob.type.startsWith("video/mp4")?"mp4":"webm";
  const title=segment.part!==null?"Part "+segment.part:segment.highlight?"Highlight "+(index+1):"Clip "+(index+1);
  const filename=segment.part!==null?"Reelix_part_"+String(segment.part).padStart(3,"0")+"."+ext:"Reelix_clip_"+String(index+1).padStart(2,"0")+"."+ext;
  const url=URL.createObjectURL(blob);
  clips.push({blob,url,filename});$("download-all").disabled=!!job;
  const card=document.createElement("article");card.className="result-card";
  const preview=document.createElement("video");preview.controls=true;preview.playsInline=true;preview.preload="metadata";preview.src=url;
  const heading=document.createElement("h3");heading.textContent=title;
  const info=document.createElement("p");info.className="small";info.textContent=timecode(segment.start)+" – "+timecode(segment.end)+(segment.trimmed>0?" · "+segment.trimmed.toFixed(1)+"s silence removed":"")+" · "+ext.toUpperCase()+" · "+sizeText(blob.size);
  const link=document.createElement("a");link.href=url;link.download=filename;link.className="secondary";link.textContent="Download "+ext.toUpperCase();
  card.append(preview,heading,info,link);$("result-list").append(card);$("results").hidden=false;
}
$("form").addEventListener("submit",async event=>{
  event.preventDefault();let plan=getPlan();if(job||directTask||loading||!source||!format||!controls.rights.checked||!plan.length)return;
  let video=null,audio=null,mediaSource=null,destination=null,worker=null,tracker=null;
  const controller=new AbortController();job=controller;
  const settings={width:Number(controls.quality.value),frame:controls.frame.value,partLabel:controls.label.checked,trimSilence:controls.silence.checked,subtitles:controls.subtitles.checked,language:controls.language.value,highlights:controls.mode.value==="highlights"};
  const canvas=$("render-canvas");canvas.width=settings.width;canvas.height=Math.round(settings.width*16/9/2)*2;
  const ctx=canvas.getContext("2d",{alpha:false});
  showError();showWarning();clearClips();lockForm(true);closeYouTubePreview();controls.preview.pause();controls.preview.hidden=true;$("render-area").hidden=false;$("progress-panel").hidden=false;
  $("cancel").disabled=false;setProgress("Preparing video…",0);
  const handleHidden=()=>{if(document.hidden)controller.abort()};
  document.addEventListener("visibilitychange",handleHidden);
  try{
    if(!ctx)throw new Error("This browser cannot create the vertical canvas.");
    const Audio=window.AudioContext||window.webkitAudioContext;
    audio=new Audio();await audio.resume();
    let analysis=null;
    if(settings.highlights||settings.trimSilence||settings.subtitles){
      setProgress("Reading audio locally…",0);
      analysis=await getAudio(controller.signal);
      if(settings.highlights){
        if(!hasSignal(analysis.samples))throw new Error("No audible signal was detected for audio highlights. Use sequential parts instead.");
        plan=highlightPlan(analysis.energy,source.duration,Number(controls.length.value),Number(controls.count.value));
        if(!plan.length)throw new Error("No highlight ranges were found. Try sequential parts.");
      }
      if(settings.trimSilence)for(const part of plan){
        part.ranges=silencePlan(analysis.energy,part.start,part.end);
        part.trimmed=Math.max(0,part.end-part.start-part.ranges.reduce((n,r)=>n+r.end-r.start,0));
      }
      if(settings.subtitles){
        try{
        worker=new Worker("./caption-worker.js",{type:"module"});
        for(let i=0;i<plan.length;i++){
          const part=plan[i],samples=sliceAudio(analysis.samples,part.start,part.end);
          if(!hasSignal(samples)){part.captions=[];continue;}
          const chunks=await captionRequest(worker,samples,settings.language,controller.signal,message=>setProgress("Clip "+(i+1)+"/"+plan.length+": "+message,0));
          part.captions=normalizeCaptions(chunks,part.start,part.end-part.start);
        }
        if(!plan.some(p=>p.captions?.length))appendWarning("No speech subtitles were detected. The video will export without text.");
        }catch(e){if(e?.name==="AbortError")throw e;appendWarning("Caption generation failed for one or more clips. Available clips will still export. "+e.message);}
        finally{worker?.terminate();worker=null;}
      }
    }
    if(settings.frame==="face"){
      setProgress("Loading face detection model…",0);
      try{const pending=createTracker();let expired=false;let timer;try{tracker=await Promise.race([pending,new Promise((_,reject)=>{timer=setTimeout(()=>{expired=true;reject(new Error("Face model timed out"));},60000)})]);settings.tracker=tracker;}finally{clearTimeout(timer);if(expired)pending.then(t=>t.dispose()).catch(()=>{});}}
      catch(e){settings.frame="crop";appendWarning("Face model could not load. Using center crop instead. Try smart crop again on a supported device.");}
    }
    if(controller.signal.aborted)throw new DOMException("Cancelled","AbortError");
    video=document.createElement("video");video.playsInline=true;video.preload="auto";video.className="render-source";
    // Keep video decoded while the canvas receives frames. No audio is sent to speakers.
    document.body.append(video);
    mediaSource=audio.createMediaElementSource(video);destination=audio.createMediaStreamDestination();mediaSource.connect(destination);
    const loaded=waitMedia(video,"loadeddata",controller.signal,20000);video.src=source.url;video.load();await loaded;
    for(let i=0;i<plan.length;i++){
      const part=plan[i];
      settings.captions=part.captions||[];
      const blob=await recordSegment(video,canvas,ctx,destination,settings,part,controller.signal,p=>setProgress("Exporting "+(part.part!==null?"part "+part.part:"clip")+" ("+(i+1)+"/"+plan.length+")",100*(i+p)/plan.length));
      addClip(blob,part,i);setProgress("Completed "+(i+1)+" of "+plan.length,100*(i+1)/plan.length);
    }
    if(tracker?.failed)appendWarning("Face detection stopped during export. Center cropping was used as a fallback.");
    else if(tracker&&tracker.found===0)appendWarning("No face was detected in these clips. Smart crop used the center of the video.");
    setProgress("All clips ready to download",100);
  }catch(e){
    if(e?.name==="AbortError"){setProgress("Export stopped",$("progress").value);showError("Export stopped. Keep the tab visible while exporting; completed clips are still available.")}
    else{setProgress("Export failed",$("progress").value);showError(e?.message||"Export failed. Try a shorter clip or another browser.");}
  }finally{
    document.removeEventListener("visibilitychange",handleHidden);
    worker?.terminate();try{tracker?.dispose()}catch{}
    if(video){video.pause();video.removeAttribute("src");video.load();video.remove()}
    try{mediaSource?.disconnect();destination?.stream.getTracks().forEach(t=>t.stop());if(audio&&audio.state!=="closed")await audio.close()}catch{}
    job=null;$("download-all").disabled=!clips.length;$("cancel").disabled=true;$("render-area").hidden=true;controls.preview.hidden=!source;lockForm(false);
  }
});
$("cancel").addEventListener("click",()=>job?.abort());
const crcTable=Array.from({length:256},(_,n)=>{for(let k=0;k<8;k++)n=n&1?0xedb88320^(n>>>1):n>>>1;return n>>>0});
function crc32(bytes){let crc=0xffffffff;for(const b of bytes)crc=crcTable[(crc^b)&255]^(crc>>>8);return (crc^0xffffffff)>>>0}
function zipHeader(length){const bytes=new Uint8Array(length);return [bytes,new DataView(bytes.buffer)]}
async function zipBlobs(items){
  const locals=[],central=[];let offset=0,centralLength=0;
  for(const item of items){
    const name=new TextEncoder().encode(item.filename),data=new Uint8Array(await item.blob.arrayBuffer()),crc=crc32(data),size=data.length;
    const [l,lv]=zipHeader(30);lv.setUint32(0,0x04034b50,true);lv.setUint16(4,20,true);lv.setUint16(6,0x800,true);lv.setUint32(14,crc,true);lv.setUint32(18,size,true);lv.setUint32(22,size,true);lv.setUint16(26,name.length,true);
    const [c,cv]=zipHeader(46);cv.setUint32(0,0x02014b50,true);cv.setUint16(4,20,true);cv.setUint16(6,20,true);cv.setUint16(8,0x800,true);cv.setUint32(16,crc,true);cv.setUint32(20,size,true);cv.setUint32(24,size,true);cv.setUint16(28,name.length,true);cv.setUint32(42,offset,true);
    locals.push(l,name,item.blob);central.push(c,name);offset+=l.length+name.length+size;centralLength+=c.length+name.length;
    if(offset+centralLength>0xffffffff)throw new Error("ZIP is too large. Download clips individually.");
  }
  const [end,ev]=zipHeader(22);ev.setUint32(0,0x06054b50,true);ev.setUint16(8,items.length,true);ev.setUint16(10,items.length,true);ev.setUint32(12,centralLength,true);ev.setUint32(16,offset,true);
  return new Blob([...locals,...central,end],{type:"application/zip"});
}
$("download-all").addEventListener("click",async()=>{
  if(job||!clips.length)return;const button=$("download-all");button.disabled=true;button.textContent="Preparing ZIP…";
  try{const blob=await zipBlobs(clips);const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download="Reelix_shorts.zip";document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),60000)}
  catch(e){showError(e?.message||"ZIP failed. Download each clip individually.")}
  finally{button.disabled=false;button.textContent="Download ZIP"}
});
window.addEventListener("pagehide",()=>{directTask?.abort();job?.abort();if(sourceURL)URL.revokeObjectURL(sourceURL);for(const clip of clips)URL.revokeObjectURL(clip.url)});
syncSourceMode();
syncForm();

