"""Procedural 3D cartoon studio. Browser renders and records the scene."""
import asyncio
import base64
import json
import tempfile
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

def cartoon_ui():
    st.subheader("3D Cartoon Studio")
    st.caption("Real procedural 3D geometry, not animated photos. Browser WebGL rendering; no GPU server or paid API. Export is WebM.")
    st.caption("Optional square face photos: these are flat textures on the moving 3D heads, not reconstructed 3D faces.")
    photos={}
    for name in ("saamp","yamraj","chitragupt"):
        photo=st.file_uploader(name.title()+" face photo",type=["png","jpg","jpeg"],key="cartoon_photo_"+name)
        if photo:
            try:
                from PIL import Image, ImageOps
                import io
                if photo.size>5*1024*1024:
                    raise ValueError("Photo exceeds 5 MB")
                im=Image.open(photo)
                if im.width*im.height>16000000:
                    raise ValueError("Photo too large")
                im=ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"),(512,512))
                buf=io.BytesIO()
                im.save(buf,format="JPEG",quality=85)
                photos[name]="data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")
            except Exception:
                st.warning("Invalid or oversized photo for "+name)
    script=st.text_area("Dialogue (one speaker per line)", "Yamraj: चल साँप, तेरा टाइम खत्म!\nSaamp: अबे, अभी तो केंचुली भी नहीं बदली!\nChitragupt: महाराज, गलत एड्रेस है।\nYamraj: साला गूगल मैप!\nSaamp: बच गया मैं!\nYamraj: हँस मत बे, कल तेरी बारी है!",max_chars=1000)
    if st.button("Prepare 3D cartoon",key="cartoon_prepare"):
        try:
            import edge_tts
            voices={"saamp":("hi-IN-MadhurNeural","+18Hz"),"yamraj":("hi-IN-MadhurNeural","-25Hz"),"chitragupt":("hi-IN-SwaraNeural","-8Hz")}
            lines=[x.split(":",1) for x in script.splitlines() if x.strip()]
            if not 1<=len(lines)<=10 or any(len(x)!=2 or x[0].strip().lower() not in voices or not x[1].strip() for x in lines):
                raise ValueError("Use Saamp, Yamraj or Chitragupt followed by a colon and dialogue.")
            async def generate(folder):
                out=[]
                for i,(speaker,words) in enumerate(lines):
                    speaker=speaker.strip().lower()
                    voice,pitch=voices[speaker]
                    path=folder/f"{i}.mp3"
                    await edge_tts.Communicate(words.strip(),voice,rate="+12%",pitch=pitch).save(str(path))
                    out.append({"speaker":speaker,"audio":base64.b64encode(path.read_bytes()).decode("ascii")})
                return out
            with tempfile.TemporaryDirectory() as td:
                st.session_state["cartoon_audio"]=asyncio.run(generate(Path(td)))
        except Exception as e:
            st.error("Voice preparation failed. Check Edge TTS connectivity and dialogue format.")
    if "cartoon_audio" in st.session_state:
        html=Path(__file__).with_name("cartoon_scene.html").read_text(encoding="utf-8")
        components.html(html.replace("__AUDIO_DATA__",json.dumps(st.session_state["cartoon_audio"])).replace("__PHOTO_DATA__",json.dumps(photos)),height=790,scrolling=True)
