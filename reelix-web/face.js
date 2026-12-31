// A small, quantized face detector that runs on the CPU; no WebGL is required.
const BASE="https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15";
export async function createTracker(){
  const faceapi=await import(BASE+"/dist/face-api.esm.js");
  await faceapi.tf.setBackend("cpu");
  await faceapi.tf.ready();
  await faceapi.nets.tinyFaceDetector.loadFromUri(BASE+"/model");
  const scratch=document.createElement("canvas"),ctx=scratch.getContext("2d",{willReadFrequently:true});
  if(!ctx)throw new Error("Face detection is unavailable.");
  const options=new faceapi.TinyFaceDetectorOptions({inputSize:224,scoreThreshold:.5});
  let last=-Infinity,target=.5,targetY=.5,x=.5,y=.5,misses=0,found=0,busy=false,disposed=false,failed=false,epoch=0;
  let pending=null;
  return {
    get found(){return found},
    get failed(){return failed},
    reset(){epoch++;last=-Infinity;target=.5;targetY=.5;x=.5;y=.5;misses=0;},
    update(video){
      const vw=video.videoWidth,vh=video.videoHeight;
      if(!vw||!vh)return {x,y};
      const now=performance.now();
      if(!busy&&!failed&&!disposed&&now-last>=450){
        last=now;busy=true;const current=epoch;
        try{
          scratch.width=Math.min(320,vw);scratch.height=Math.max(1,Math.round(scratch.width*vh/vw));
          ctx.drawImage(video,0,0,scratch.width,scratch.height);
          pending=faceapi.detectAllFaces(scratch,options).then(detections=>{
            if(disposed||epoch!==current)return;
            if(detections.length){
              detections.sort((a,b)=>{const score=d=>{const q=d.box,c=(q.x+q.width/2)/scratch.width;return q.width*q.height*(1-.35*Math.abs(c-target));};return score(b)-score(a);});
              const b=detections[0].box;
              target=Math.max(0,Math.min(1,(b.x+b.width/2)/scratch.width));
              targetY=Math.max(0,Math.min(1,(b.y+b.height/2)/scratch.height));found++;misses=0;
            }else if(++misses>=4){target=.5;targetY=.5;}
          }).catch(()=>{failed=true;target=.5;targetY=.5;}).finally(()=>{busy=false;});
        }catch(error){busy=false;failed=true;target=.5;targetY=.5;}
      }
      x+=(target-x)*.08;y+=(targetY-y)*.08;return {x,y};
    },
    dispose(){
      disposed=true;
      const release=()=>{try{faceapi.nets.tinyFaceDetector.dispose()}catch{}};
      if(pending)pending.finally(release);else release();
    }
  };
}
