"""Lightweight story editor: user-supplied scenes, narration and FFmpeg motion."""
import asyncio
import tempfile
from pathlib import Path
import streamlit as st

def story_ui(run_command, make_captions):
    st.subheader("AI Horror Story Maker")
    st.caption("Upload your own or licensed scene images in story order. Each image becomes a moving scene. No Gemini video API needed.")
    title = st.text_input("Story title", "The Last Train")
    part = st.number_input("Part number", 1, 100, 1)
    images = st.file_uploader("Scene images (in order)", type=["jpg","jpeg","png"], accept_multiple_files=True, key="story_images")
    narration = st.text_area("Hindi or English narration", "रात के बारह बजे एक सुनसान स्टेशन पर एक रहस्यमयी ट्रेन आई। लेकिन उसके अंदर कोई भी यात्री नहीं था।", max_chars=2000)
    voice = st.selectbox("Narrator", ["Hindi male", "Hindi female", "English male"])
    quality = st.selectbox("Story export quality", [720,1080,1440,2160], index=1, format_func=lambda q: f"{q}p" + (" 4K" if q==2160 else ""))
    subtitles = st.checkbox("Burn AI subtitles", value=True, key="story_subtitles")
    music = st.file_uploader("Optional licensed horror background music", type=["mp3","wav","m4a"], key="story_music")
    allowed = st.checkbox("I have permission to use these images and audio", key="story_permission")
    if st.button("Generate story part", disabled=not allowed, key="story_generate"):
        st.session_state.pop("story_result", None)
        try:
            import edge_tts
            if not 1 <= len(images) <= 10 or not narration.strip():
                raise ValueError("Upload 1–10 images and enter narration.")
            if any(i.size > 15*1024*1024 for i in images):
                raise ValueError("Each image must be under 15 MB.")
            w,h = {720:(720,1280),1080:(1080,1920),1440:(1440,2560),2160:(2160,3840)}[quality]
            with tempfile.TemporaryDirectory(prefix="reelix_story_") as tmp:
                p=Path(tmp)
                audio=p/"voice.mp3"
                voices={"Hindi male":"hi-IN-MadhurNeural","Hindi female":"hi-IN-SwaraNeural","English male":"en-US-GuyNeural"}
                with st.spinner("Creating narration and animated scenes..."):
                    asyncio.run(edge_tts.Communicate(narration, voices[voice], rate="-10%").save(str(audio)))
                    duration=float(run_command(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)]).decode().strip())
                    if not 0 < duration <= 90:
                        raise ValueError("Keep narration under 90 seconds per part.")
                    import math
                    frames=math.ceil(duration*30/len(images))
                    for n,img in enumerate(images):
                        source=p/f"image{n}{Path(img.name).suffix.lower()}"
                        source.write_bytes(img.getbuffer())
                        vf=f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z='min(1.12,1+on*0.0005)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s={w}x{h}:fps=30,format=yuv420p"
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
