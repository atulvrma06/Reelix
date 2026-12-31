// Whisper is downloaded on demand, and the audio samples are processed in this worker.
let transcriber;
let loading;
async function getTranscriber(id) {
  if(transcriber)return transcriber;
  if(!loading)loading=(async()=>{
    const {pipeline,env}=await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1");
    env.allowLocalModels=false;
    env.useBrowserCache=true;
    if(env.backends?.onnx?.wasm)env.backends.onnx.wasm.numThreads=1;
    transcriber=await pipeline("automatic-speech-recognition","onnx-community/whisper-tiny",{
      device:"wasm",dtype:"q8",progress_callback:(p)=>{
        if(p.status==="progress"&&Number.isFinite(p.progress))self.postMessage({id,type:"progress",message:"Loading caption model: "+Math.round(p.progress)+"%"});
        else if(p.status==="initiate")self.postMessage({id,type:"progress",message:"Downloading caption model…"});
      }
    });
    return transcriber;
  })();
  try{return await loading}catch(e){loading=null;throw e;}
}
self.onmessage=async({data})=>{
  const {id,audio,language}=data;
  try{
    const pipe=await getTranscriber(id);
    self.postMessage({id,type:"progress",message:"Transcribing speech locally…"});
    const options={return_timestamps:true,task:"transcribe",chunk_length_s:25,stride_length_s:4};
    if(language==="en") options.language="english";
    if(language==="hi") options.language="hindi";
    const result=await pipe(audio,options);
    self.postMessage({id,type:"done",chunks:result.chunks||[]});
  }catch(error){self.postMessage({id,type:"error",message:"The on-device caption model could not load or run. Check your connection and device memory, or turn captions off. "+(error?.message||"").slice(0,120)});}
};
