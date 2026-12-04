import tempfile
from pathlib import Path
import streamlit as st

def ai_video_ui():
    st.subheader("AI Image-to-Video Studio")
    st.caption("Magic Hour cloud AI — original photo as starting frame, not a primitive 3D model.")
    key=st.text_input("Your Magic Hour API key",type="password",key="mh_key")
    photo=st.file_uploader("Character photo (prefer vertical 9:16)",type=["jpg","jpeg","png"],key="mh_photo")
    if photo:
        st.image(photo,width=220)
    model=st.selectbox("Model",["minimax-h3","ltx-2.5","wan-2.2"])
    seconds=st.selectbox("Duration (seconds)",[3,5,10,15] + ([20,30] if model!="wan-2.2" else []))
    audio=st.checkbox("Generate native audio",value=True,disabled=model=="wan-2.2") and model!="wan-2.2"
    prompt=st.text_area("Motion prompt and dialogue","Preserve the exact character, clothes and background. Natural blinking, facial expressions, head movement and hand gestures. Cinematic 3D CGI. Speak in Hindi: अबे भाई, मैं साँप हूँ, कोई चार्जिंग केबल नहीं!",max_chars=2000)
    st.info(f"Indicative cost: {seconds*24} credits at the previously displayed website rate. API pricing may differ. Check your API balance and pricing before submitting.")
    st.link_button("Check API pricing and balance","https://magichour.ai/developer")
    consent=st.checkbox("I checked API pricing and authorize one generation using my own credits. I have permission to upload this image.")
    if st.button("Generate AI video",disabled=not (key and photo and prompt.strip() and consent)):
        st.session_state.pop("mh_result",None)
        try:
            from magic_hour import Client
            from PIL import Image, ImageOps
            if photo.size>10*1024*1024:
                raise ValueError("Image exceeds 10 MB")
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)
                im=Image.open(photo)
                if im.width*im.height>16000000:
                    raise ValueError("Image dimensions too large")
                im=ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((1536,1536))
                im.save(p/"source.jpg")
                with st.spinner("Generating on Magic Hour. This may take several minutes."):
                    client=Client(token=key.strip())
                    client.v1.image_to_video.generate(
                        assets={"image_file_path":str(p/"source.jpg")},
                        end_seconds=seconds,model=model,resolution="480p",
                        audio=audio,style={"prompt":prompt},name="Reelix AI cartoon",
                        wait_for_completion=True,download_outputs=True,download_directory=str(p))
                    videos=list(p.rglob("*.mp4"))
                    if not videos:
                        st.warning("No MP4 downloaded. Check your Magic Hour project history before retrying.")
                    else:
                        st.session_state["mh_result"]=videos[0].read_bytes()
        except Exception as exc:
            status=getattr(exc,"status_code",None)
            st.error("Generation did not finish in Reelix. "+(f"HTTP {status}. " if status else "")+"Check API key, credits, model access and project history before retrying. A job may already have been submitted.")
    if "mh_result" in st.session_state:
        st.video(st.session_state["mh_result"],format="video/mp4")
        st.download_button("Save MP4",st.session_state["mh_result"],"reelix_ai.mp4","video/mp4")
