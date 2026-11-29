"""Lightweight story editor: user-supplied scenes, narration and FFmpeg motion."""
import asyncio
import base64
import wave
import hashlib
import re
import requests
import tempfile
from pathlib import Path
import streamlit as st

def story_ui(run_command, make_captions):
    st.subheader("AI Story & Cartoon Studio")
    motion = st.selectbox("Animation style", ["Classic zoom", "Cartoon bounce", "Cinematic pan"])
    target = st.selectbox("Target duration", ["Original narration", 10, 20, 30, 60], index=0)
    dialogue_mode = st.checkbox("Multiple character voices (Edge TTS)")
    if dialogue_mode:
        st.caption("One dialogue per line: Speaker: dialogue. Voices assigned in speaker order.")
    st.caption("Upload your own or licensed scene images in story order. Each image becomes a moving scene. No Gemini video API needed.")
    title = st.text_input("Story title", "The Last Train")
    part = st.number_input("Part number", 1, 100, 1)
    images = st.file_uploader("Scene images (in order)", type=["jpg","jpeg","png"], accept_multiple_files=True, key="story_images")
    narration = st.text_area("Hindi or English narration", "रात के बारह बजे एक सुनसान स्टेशन पर एक रहस्यमयी ट्रेन आई। लेकिन उसके अंदर कोई भी यात्री नहीं था।", max_chars=2000)
    voice = st.selectbox("Narrator", ["Hindi male", "Hindi female", "English male"])
    engine = st.selectbox("Voice engine", ["Free Edge TTS", "Gemini TTS (own API key)", "ElevenLabs (own API key)", "Upload voiceover"])
    if dialogue_mode:
        engine = "Free Edge TTS"
    style = st.selectbox("Voice style", ["Natural Storyteller", "Deep Horror", "Suspense"])
    speed = st.slider("Voice speed (%)", -25, 25, 0)
    pitch = st.slider("Edge voice pitch (Hz)", -30, 30, -8 if style == "Deep Horror" else 0)
    key = voice_id = ""
    custom = None
    if engine == "Gemini TTS (own API key)":
        st.caption("Gemini audio generation uses your API quota. Free access depends on your account and model. Speed and pitch sliders apply to Edge; Gemini uses style instructions.")
        key = st.text_input("Gemini API key", type="password")
        voice_id = st.selectbox("Gemini voice", ["Charon", "Kore", "Orus", "Puck", "Aoede", "Fenrir"])
    elif engine == "ElevenLabs (own API key)":
        st.caption("Uses your own ElevenLabs credits. Preview also consumes credits; generated preview is reused when settings match.")
        key = st.text_input("ElevenLabs API key", type="password")
        voice_id = st.text_input("ElevenLabs voice ID (choose a Hindi-capable voice)")
    elif engine == "Upload voiceover":
        custom = st.file_uploader("Narration audio", type=["mp3","wav","m4a"], key="story_custom_voice")
    signature = hashlib.sha256(repr((dialogue_mode,engine,style,speed,pitch,voice,narration,voice_id,hashlib.sha256(key.encode()).hexdigest(),hashlib.sha256(custom.getbuffer()).hexdigest() if custom else None)).encode()).hexdigest()
    def synthesize(audio):
        if dialogue_mode:
            import edge_tts
            lines = [line.split(":", 1) for line in narration.splitlines() if line.strip()]
            if not 1 <= len(lines) <= 12 or any(len(line)!=2 or not line[0].strip() or not line[1].strip() for line in lines):
                raise ValueError("Use 1–12 lines in Speaker: dialogue format.")
            speakers = {}
            presets = [("hi-IN-MadhurNeural", "+18Hz"), ("hi-IN-MadhurNeural", "-25Hz"), ("hi-IN-SwaraNeural", "-8Hz")]
            with tempfile.TemporaryDirectory() as td:
                folder = Path(td)
                for i,(speaker,words) in enumerate(lines):
                    v, pch = speakers.setdefault(speaker.strip(), presets[len(speakers)%len(presets)])
                    asyncio.run(edge_tts.Communicate(words.strip(),v,rate=f"{speed:+d}%",pitch=pch).save(str(folder/f"line{i}.mp3")))
                listing = folder/"voices.txt"
                listing.write_text("".join(f"file 'line{i}.mp3'\n" for i in range(len(lines))),encoding="utf-8")
                run_command(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(listing),"-c:a","libmp3lame","-f","mp3",str(audio)])
        elif engine == "Upload voiceover":
            if not custom or custom.size > 20*1024*1024:
                raise ValueError("Upload a voiceover under 20 MB.")
            audio.write_bytes(custom.getbuffer())
        elif engine == "Gemini TTS (own API key)":
            if not key or not narration.strip():
                raise ValueError("Enter Gemini API key and narration.")
            direction = {"Natural Storyteller":"Conversational, warm, realistic storytelling with natural rhythm.", "Deep Horror":"Low, intimate, ominous voice, restrained fear and dramatic pauses.", "Suspense":"Build tension gradually with natural pauses and expressive dialogue."}[style]
            prompt = "Read only the narration below, without adding or reading instructions. Speak naturally in the language of the text. " + direction + "\nNarration:\n" + narration
            payload = {"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice_id}}}}}
            try:
                response = requests.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent",headers={"x-goog-api-key":key},json=payload,timeout=(10,120))
            except requests.RequestException:
                raise ValueError("Gemini connection failed. Try again later.") from None
            if response.status_code != 200:
                raise ValueError(f"Gemini HTTP {response.status_code}. Check model availability, API key and quota in Google AI Studio.")
            parts = response.json().get("candidates",[{}])[0].get("content",{}).get("parts",[])
            data = next((p["inlineData"] for p in parts if "inlineData" in p),None)
            if not data or len(data.get("data","")) > 28000000:
                raise ValueError("Gemini returned no usable audio or audio exceeds limit.")
            pcm = base64.b64decode(data["data"],validate=True)
            mime = data.get("mimeType","").lower()
            if "pcm" not in mime and "l16" not in mime:
                raise ValueError("Unexpected Gemini audio format.")
            rate_match = re.search(r"rate=(\d+)",mime)
            rate = int(rate_match.group(1)) if rate_match else 24000
            with wave.open(str(audio),"wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes(pcm)
        elif engine == "ElevenLabs (own API key)":
            if not key or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", voice_id):
                raise ValueError("Enter your API key and valid voice ID.")
            settings = {"stability":0.45 if style == "Natural Storyteller" else 0.35,"similarity_boost":0.75,"style":0.25 if style != "Natural Storyteller" else 0.1,"speed":max(0.7,min(1.2,1+speed/100))}
            with requests.post("https://api.elevenlabs.io/v1/text-to-speech/"+voice_id, headers={"xi-api-key":key,"Accept":"audio/mpeg"}, json={"text":narration,"model_id":"eleven_multilingual_v2","voice_settings":settings}, timeout=(10,90), stream=True) as response:
                if response.status_code != 200:
                    raise ValueError(f"ElevenLabs returned HTTP {response.status_code}. Check key, voice ID and credits.")
                total=0
                with audio.open("wb") as out:
                    for chunk in response.iter_content(65536):
                        total+=len(chunk)
                        if total>20*1024*1024:
                            raise ValueError("Voiceover exceeds 20 MB.")
                        out.write(chunk)
        else:
            import edge_tts
            voices={"Hindi male":"hi-IN-MadhurNeural","Hindi female":"hi-IN-SwaraNeural","English male":"en-US-GuyNeural"}
            asyncio.run(edge_tts.Communicate(narration,voices[voice],rate=f"{speed:+d}%",pitch=f"{pitch:+d}Hz").save(str(audio)))
    if st.button("Preview narration", key="story_preview"):
        try:
            with tempfile.TemporaryDirectory() as temp:
                raw=Path(temp)/"raw.audio"
                mp3=Path(temp)/"preview.mp3"
                synthesize(raw)
                run_command(["ffmpeg","-v","error","-y","-i",str(raw),"-vn","-c:a","libmp3lame",str(mp3)])
                st.session_state["story_voice_preview"]=(signature,mp3.read_bytes())
        except Exception as exc:
            st.error(f"Voice preview failed: {exc}")
    preview=st.session_state.get("story_voice_preview")
    if preview and preview[0]==signature:
        st.audio(preview[1],format="audio/mp3")
    quality = st.selectbox("Story export quality", [720,1080,1440,2160], index=1, format_func=lambda q: f"{q}p" + (" 4K" if q==2160 else ""))
    subtitles = st.checkbox("Burn AI subtitles", value=True, key="story_subtitles")
    music = st.file_uploader("Optional licensed horror background music", type=["mp3","wav","m4a"], key="story_music")
    allowed = st.checkbox("I have permission to use these images and audio", key="story_permission")
    if st.button("Generate story part", disabled=not allowed, key="story_generate"):
        st.session_state.pop("story_result", None)
        try:
            if not 1 <= len(images) <= 10 or (engine != "Upload voiceover" and not narration.strip()):
                raise ValueError("Upload 1–10 images and enter narration.")
            if any(i.size > 15*1024*1024 for i in images):
                raise ValueError("Each image must be under 15 MB.")
            w,h = {720:(720,1280),1080:(1080,1920),1440:(1440,2560),2160:(2160,3840)}[quality]
            with tempfile.TemporaryDirectory(prefix="reelix_story_") as tmp:
                p=Path(tmp)
                audio=p/"voice.mp3"
                voices={"Hindi male":"hi-IN-MadhurNeural","Hindi female":"hi-IN-SwaraNeural","English male":"en-US-GuyNeural"}
                with st.spinner("Creating narration and animated scenes..."):
                    if preview and preview[0]==signature:
                        audio.write_bytes(preview[1])
                    else:
                        raw=p/"raw.audio"
                        synthesize(raw)
                        run_command(["ffmpeg","-v","error","-y","-i",str(raw),"-vn","-c:a","libmp3lame",str(audio)])
                    duration=float(run_command(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)]).decode().strip())
                    if not 0 < duration <= 90:
                        raise ValueError(f"Narration is {duration:.1f} seconds. Keep it under 90 seconds or increase voice speed.")
                    if target != "Original narration":
                        ratio = duration / target
                        if ratio > 2:
                            raise ValueError("Dialogue is too long for selected duration. Shorten the script.")
                        fitted = p/"fitted.wav"
                        tempo = max(0.5, ratio)
                        run_command(["ffmpeg","-v","error","-y","-i",str(audio),"-af",f"atempo={tempo},apad","-t",str(target),str(fitted)])
                        audio = fitted
                        duration = float(target)
                    import math
                    frames=math.ceil(duration*30/len(images))
                    for n,img in enumerate(images):
                        source=p/f"image{n}{Path(img.name).suffix.lower()}"
                        source.write_bytes(img.getbuffer())
                        vf=f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z='min(1.12,1+on*0.0005)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s={w}x{h}:fps=30,format=yuv420p"
                        if motion == "Cartoon bounce":
                            vf=f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z='1.08+0.035*sin(on*0.18)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2+ih*0.008*sin(on*0.18)':d={frames}:s={w}x{h}:fps=30,format=yuv420p"
                        elif motion == "Cinematic pan":
                            vf=f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z=1.15:x='(iw-iw/zoom)*(0.5+0.4*sin(on*0.025))':y='ih/2-ih/zoom/2':d={frames}:s={w}x{h}:fps=30,format=yuv420p"
                        run_command(["ffmpeg","-v","error","-y","-i",str(source),"-vf",vf,"-frames:v",str(frames),"-an","-c:v","libx264","-preset","veryfast","-crf","19","-threads","2",str(p/f"scene{n}.mp4")])
                    (p/"list.txt").write_text("".join(f"file 'scene{n}.mp4'\n" for n in range(len(images))),encoding="utf-8")
                    args=["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(p/"list.txt"),"-i",str(audio)]
                    if music:
                        bg=p/("music"+Path(music.name).suffix.lower())
                        bg.write_bytes(music.getbuffer())
                        args+=["-stream_loop","-1","-i",str(bg),"-filter_complex","[2:a]volume=0.12[bg];[1:a][bg]amix=inputs=2:duration=first:normalize=0[a]","-map","0:v","-map","[a]"]
                    else:
                        args+=["-map","0:v","-map","1:a"]
                    args+=["-t",str(duration),"-c:v","copy","-c:a","aac","-b:a","192k",str(p/"story.mp4")]
                    run_command(args)
                    output=p/"story.mp4"
                    if subtitles:
                        try:
                            settings={"language":"hi" if voice.startswith("Hindi") else "en","animated":True,"font":"Noto Sans Devanagari" if voice.startswith("Hindi") else "Noto Sans","size":72,"color":"#FFFF00","position":"Bottom"}
                            if make_captions(output,p,0,duration,settings):
                                run_command(["ffmpeg","-v","error","-y","-i",str(output),"-vf","ass=captions.ass","-c:v","libx264","-preset","veryfast","-crf","19","-threads","2","-c:a","copy",str(p/"captioned.mp4")],cwd=str(p))
                                output=p/"captioned.mp4"
                            else:
                                st.warning("No captions detected.")
                        except Exception:
                            st.warning("Caption rendering failed; exporting narration without subtitles.")
                    st.session_state["story_result"]=(output.read_bytes(),f"Reelix_Story_Part_{part:02d}.mp4",title)
        except ImportError:
            st.error("Install edge-tts: python -m pip install edge-tts")
        except Exception as exc:
            st.error(f"Story generation failed: {exc}")
    if st.session_state.get("story_result"):
        data,name,story_title=st.session_state["story_result"]
        st.success(story_title+" — story part ready")
        st.video(data)
        st.download_button("Download story part",data,name,"video/mp4",key="story_download")
