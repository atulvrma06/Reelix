// Parse only supported YouTube video URLs. Never fetch the video stream.
export function parseYouTubeLink(raw) {
  let text=String(raw||"").trim();
  if (!text) throw new Error("Paste a YouTube video link.");
  if (!/^[a-z][a-z0-9+.-]*:/i.test(text)) text="https://"+text;
  let url;
  try {url=new URL(text)} catch {throw new Error("Enter a valid YouTube video link.")}
  const host=url.hostname.toLowerCase();
  if(!["https:","http:"].includes(url.protocol)||url.username||url.password||url.port||!["youtube.com","www.youtube.com","m.youtube.com","youtu.be","www.youtu.be","youtube-nocookie.com","www.youtube-nocookie.com"].includes(host))
    throw new Error("Use a youtube.com or youtu.be video link.");
  const path=url.pathname.split("/").filter(Boolean);
  let id="";
  if(host==="youtu.be"||host==="www.youtu.be") id=path.length===1?path[0]:"";
  else if(url.pathname==="/watch") id=url.searchParams.get("v")||"";
  else if(path.length===2&&["shorts","live","embed"].includes(path[0])) id=path[1];
  if(!/^[A-Za-z0-9_-]{11}$/.test(id)) throw new Error("This link does not identify one YouTube video. Use a watch, Shorts, live or share link.");
  const hash=new URLSearchParams(url.hash.replace(/^#/,""));
  const time=url.searchParams.get("t")||url.searchParams.get("start")||hash.get("t")||"";
  let start=null;
  if(time){
    if(/^\d+s?$/.test(time)) start=Number(time.replace(/s$/,""));
    else { const m=time.match(/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/i); if(m&&m.slice(1).some(Boolean)) start=Number(m[1]||0)*3600+Number(m[2]||0)*60+Number(m[3]||0); }
    if(!Number.isSafeInteger(start)||start<0||start>86400) start=null;
  }
  const timestamp=start??0;
  return {id,start,watchUrl:"https://www.youtube.com/watch?v="+id+(timestamp?"&t="+timestamp+"s":""),embedUrl:"https://www.youtube-nocookie.com/embed/"+id+(timestamp?"?start="+timestamp:"")};
}
