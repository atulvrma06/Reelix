// MediaPipe detector, loaded only when smart crop is enabled.
const VERSION="0.10.21";
const BASE="https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@"+VERSION;
const MODEL="https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite";
export async function createTracker() {
  const {FaceDetector,FilesetResolver}=await import(BASE+"/vision_bundle.mjs");
  const fileset=await FilesetResolver.forVisionTasks(BASE+"/wasm");
  const detector=await FaceDetector.createFromOptions(fileset,{
    baseOptions:{modelAssetPath:MODEL,delegate:"CPU"},runningMode:"IMAGE",minDetectionConfidence:.55
  });
  const scratch=document.createElement("canvas"),ctx=scratch.getContext("2d",{willReadFrequently:true});
  if(!ctx){detector.close();throw new Error("Face detection is unavailable.");}
  let last=-Infinity,target=.5,targetY=.5,x=.5,y=.5, misses=0,found=0;
  return {
    get found(){return found},
    reset(){last=-Infinity;target=.5;targetY=.5;x=.5;y=.5;misses=0;},
    update(video){
      const vw=video.videoWidth,vh=video.videoHeight;
      if(!vw||!vh)return {x,y};
      const now=performance.now();
      if(now-last>=350){
        last=now;
        try{
          scratch.width=Math.min(320,vw);scratch.height=Math.max(1,Math.round(scratch.width*vh/vw));
          ctx.drawImage(video,0,0,scratch.width,scratch.height);
          const detections=(detector.detect(scratch).detections||[]).filter(d=>d.boundingBox);
          if(detections.length){
            // Prefer the largest face, with gentle bias toward the previous focus point.
            detections.sort((a,b)=>{
              const score=d=>{const q=d.boundingBox,c=(q.originX+q.width/2)/scratch.width;return q.width*q.height*(1-.35*Math.abs(c-target));};
              return score(b)-score(a);
            });
            const b=detections[0].boundingBox;
            target=Math.max(0,Math.min(1,(b.originX+b.width/2)/scratch.width));
            targetY=Math.max(0,Math.min(1,(b.originY+b.height/2)/scratch.height));
            found++;misses=0;
          }else if(++misses>=6){target=.5;targetY=.5;}
        }catch(error){throw new Error("Face detection stopped working. Select center crop and retry.");}
      }
      x+=(target-x)*.08;y+=(targetY-y)*.08;
      return {x,y};
    },
    dispose(){detector.close();}
  };
}
