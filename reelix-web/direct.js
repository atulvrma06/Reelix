// Only user-authorized original file objects on supported HTTPS storage hosts.
// No streaming manifests, platform extractors, redirects or server-side proxy.
export function parseDirectFile(raw) {
  let url;
  try { url = new URL(String(raw || "").trim()); }
  catch { throw new Error("Enter a complete HTTPS link to your original video file."); }
  const host = url.hostname.toLowerCase();
  const allowed = host === "storage.googleapis.com" || host.endsWith(".storage.googleapis.com") ||
    host === "s3.amazonaws.com" || /(?:^|\.)s3(?:[.-][a-z0-9-]+)*\.amazonaws\.com$/.test(host) ||
    /^[a-z0-9]+\.blob\.core\.windows\.net$/.test(host) ||
    /^[a-z0-9-]+\.r2\.dev$/.test(host) ||
    /^[a-z0-9-]+\.supabase\.co$/.test(host) && url.pathname.startsWith("/storage/v1/object/");
  if (url.protocol !== "https:" || url.username || url.password || url.port || !allowed)
    throw new Error("Use an HTTPS file link from supported cloud storage. YouTube and other streaming URLs cannot be imported.");
  const ext = url.pathname.match(/\.(mp4|webm|mov)$/i)?.[1]?.toLowerCase();
  if (!ext) throw new Error("Choose a direct .mp4, .webm or .mov file URL, not a sharing page.");
  let name = url.pathname.split("/").at(-1);
  try { name = decodeURIComponent(name); } catch {}
  name = name.replace(/[\\/\x00-\x1f\x7f]/g, "_").slice(-180);
  url.hash = "";
  return {url:url.href, name, type:ext==="webm"?"video/webm":ext==="mov"?"video/quicktime":"video/mp4"};
}

export async function importDirectFile(input, {signal,limit,onProgress=()=>{}}) {
  const info = parseDirectFile(input);
  let response;
  try {
    response = await fetch(info.url, {signal, mode:"cors", credentials:"omit", redirect:"error", referrerPolicy:"no-referrer", cache:"no-store"});
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The file host blocked browser access or the link redirects. Enable CORS on your storage, use a valid direct link, or upload the file instead.");
  }
  if (!response.ok) throw new Error("The storage server returned HTTP "+response.status+". Check the file permissions or link expiry.");
  const type = (response.headers.get("content-type") || "").split(";")[0].trim().toLowerCase();
  if (type && !["video/mp4","video/webm","video/quicktime","application/octet-stream","binary/octet-stream"].includes(type))
    throw new Error("The link did not return a supported original video file.");
  const declared = Number(response.headers.get("content-length") || 0);
  if (declared > limit) { await response.body?.cancel(); throw new Error("The video exceeds the 500 MB limit."); }
  if (!response.body) throw new Error("Your browser cannot stream this file. Upload the original file instead.");
  const reader = response.body.getReader(), chunks=[];
  let total=0;
  try {
    while (true) {
      const {value,done}=await reader.read();
      if(done)break;
      total+=value.byteLength;
      if(total>limit)throw new Error("The video exceeds the 500 MB limit.");
      chunks.push(value);
      onProgress(total,declared);
    }
  } finally { await reader.cancel().catch(()=>{}); reader.releaseLock(); }
  if(!total)throw new Error("The returned file was empty.");
  return new File(chunks, info.name, {type:info.type});
}
