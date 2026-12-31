import io
import json
import logging
import re
import threading
import math
import http.client
import ipaddress
import socket
import ssl
import time
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import numpy as np
import streamlit as st
import yt_dlp


# ==========================================
# CONFIG
# ==========================================

st.set_page_config(
    page_title="Reelix AI | Shorts Studio",
    page_icon="✂️",
    layout="wide",
)

APP_NAME = "REELIX"
DEVELOPER = "Atul Verma"
PHONE = "+91 6005090551"
PHONE_LINK = "+916005090551"
EMAIL = "vermaatul2946@gmail.com"

MAX_DURATION = 10800  # 180 minutes
MAX_SOURCE_BYTES = 500 * 1024 * 1024
MAX_BATCH_BYTES = 200 * 1024 * 1024
SESSION_COOLDOWN = 10
VIDEO_EXTS = {".mp4", ".webm", ".mkv", ".mov"}
DEFAULT_BGUTIL_URL = "https://bgutil-ytdlp-pot-provider-3r7r.onrender.com"


# ==========================================
# DESIGN
# ==========================================

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

:root {
    --bg: #07080f;
    --card: rgba(20, 20, 40, .62);
    --line: rgba(255, 255, 255, .08);
    --violet: #8b5cf6;
    --pink: #ec4899;
    --cyan: #22d3ee;
    --text: #f5f4ff;
    --muted: #9b9dbd;
}

html, body, [class*="css"], .stApp {
    font-family: 'Plus Jakarta Sans', sans-serif;
}

.stApp {
    background:
        radial-gradient(1000px 520px at 12% -8%, rgba(139, 92, 246, .38), transparent 60%),
        radial-gradient(800px 520px at 95% 0%, rgba(236, 72, 153, .24), transparent 60%),
        radial-gradient(900px 600px at 50% 115%, rgba(34, 211, 238, .14), transparent 60%),
        var(--bg);
    color: var(--text);
}

/* subtle grid texture */
.stApp::before {
    content: "";
    position: fixed; inset: 0;
    background-image:
        linear-gradient(rgba(255,255,255,.025) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,.025) 1px, transparent 1px);
    background-size: 46px 46px;
    mask-image: radial-gradient(ellipse at 50% 0%, #000 20%, transparent 75%);
    -webkit-mask-image: radial-gradient(ellipse at 50% 0%, #000 20%, transparent 75%);
    pointer-events: none;
    z-index: 0;
}

#MainMenu, footer, [data-testid="stToolbar"] { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }

.block-container {
    max-width: 1000px;
    padding-top: 1.2rem;
    padding-bottom: 4rem;
    position: relative;
    z-index: 1;
}

/* ---------- Nav ---------- */
.nav {
    display: flex; align-items: center; justify-content: space-between;
    padding: 10px 4px 0;
}
.logo {
    display: flex; align-items: center; gap: 10px;
    font-weight: 800; letter-spacing: .32em; font-size: .95rem; color: #fff;
}
.logo-mark {
    width: 34px; height: 34px; border-radius: 11px;
    display: grid; place-items: center; font-size: 1rem;
    background: linear-gradient(135deg, var(--violet), var(--pink));
    box-shadow: 0 8px 24px -6px rgba(168, 85, 247, .8);
}
.nav-tag {
    font-size: .74rem; color: var(--muted); font-weight: 600;
    padding: 6px 12px; border-radius: 999px;
    border: 1px solid var(--line); background: rgba(255,255,255,.03);
}

/* ---------- Hero ---------- */
.hero { text-align: center; padding: 48px 8px 12px; }

.pill {
    display: inline-flex; align-items: center; gap: 8px;
    padding: 7px 16px; border-radius: 999px;
    background: rgba(139, 92, 246, .12);
    border: 1px solid rgba(139, 92, 246, .35);
    color: #ddd2ff; font-size: .74rem; font-weight: 700; letter-spacing: .16em;
}
.dot {
    width: 7px; height: 7px; border-radius: 50%; background: #34d399;
    box-shadow: 0 0 0 0 rgba(52, 211, 153, .7);
    animation: pulse 2s infinite;
}
@keyframes pulse {
    70% { box-shadow: 0 0 0 9px rgba(52, 211, 153, 0); }
    100% { box-shadow: 0 0 0 0 rgba(52, 211, 153, 0); }
}

.hero h1 {
    font-size: clamp(2.5rem, 6.4vw, 4.8rem);
    line-height: 1.04; letter-spacing: -0.05em; font-weight: 800;
    color: #fff; margin: 24px 0 16px;
}
.grad {
    background: linear-gradient(100deg, #a78bfa 0%, #f472b6 50%, #22d3ee 100%);
    background-size: 200% auto;
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: shine 6s linear infinite;
}
@keyframes shine { to { background-position: 200% center; } }

.hero p {
    color: var(--muted); font-size: 1.08rem; line-height: 1.65;
    max-width: 580px; margin: 0 auto;
}

/* ---------- Feature cards ---------- */
.features {
    display: grid; grid-template-columns: repeat(4, 1fr);
    gap: 14px; margin: 34px 0 30px;
}
.feature {
    padding: 18px 16px; border-radius: 18px;
    background: var(--card); border: 1px solid var(--line);
    backdrop-filter: blur(12px);
    transition: transform .25s ease, border-color .25s ease;
}
.feature:hover { transform: translateY(-4px); border-color: rgba(139, 92, 246, .5); }
.feature .ic {
    width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center;
    font-size: 1.1rem; margin-bottom: 12px;
    background: linear-gradient(135deg, rgba(139,92,246,.3), rgba(236,72,153,.22));
}
.feature b { display: block; font-size: .9rem; color: #fff; margin-bottom: 3px; }
.feature span { font-size: .78rem; color: var(--muted); line-height: 1.45; }
@media (max-width: 800px) { .features { grid-template-columns: repeat(2, 1fr); } }

/* ---------- Main cards ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(160deg, rgba(30, 27, 62, .72), rgba(12, 14, 32, .72));
    border: 1px solid rgba(139, 92, 246, .2);
    border-radius: 24px;
    box-shadow: 0 30px 80px -30px rgba(0, 0, 0, .8), inset 0 1px 0 rgba(255,255,255,.05);
    backdrop-filter: blur(16px);
    padding: .9rem 1rem;
}

h2, h3 { letter-spacing: -0.03em; font-weight: 800; color: #fff; }
label, .stRadio label p, .stSlider label p, .stCheckbox label p {
    color: #cfd0ea !important; font-weight: 600 !important; font-size: .88rem !important;
}

/* ---------- Segmented radio ---------- */
div[role="radiogroup"] {
    background: rgba(255,255,255,.04);
    border: 1px solid var(--line);
    border-radius: 14px; padding: 5px; gap: 4px; width: fit-content;
}
div[role="radiogroup"] > label {
    padding: 8px 18px; border-radius: 10px; margin: 0 !important;
    cursor: pointer; transition: background .2s ease;
}
div[role="radiogroup"] > label > div:first-child { display: none; }
div[role="radiogroup"] > label:has(input:checked) {
    background: linear-gradient(110deg, #7c4dff, #c04ee8 60%, #ec4899);
    box-shadow: 0 6px 20px -6px rgba(168, 85, 247, .8);
}
div[role="radiogroup"] > label:has(input:checked) p { color: #fff !important; }

/* ---------- Inputs ---------- */
.stTextInput input {
    background: rgba(255, 255, 255, .05) !important;
    border: 1px solid rgba(255, 255, 255, .12) !important;
    border-radius: 14px !important;
    color: #fff !important;
    padding: 14px 16px !important;
}
.stTextInput input:focus {
    border-color: var(--violet) !important;
    box-shadow: 0 0 0 4px rgba(139, 92, 246, .22) !important;
}

[data-testid="stFileUploaderDropzone"] {
    background: rgba(139, 92, 246, .05);
    border: 1.5px dashed rgba(139, 92, 246, .5);
    border-radius: 18px;
    padding: 28px;
    transition: background .2s ease, border-color .2s ease;
}
[data-testid="stFileUploaderDropzone"]:hover {
    background: rgba(139, 92, 246, .1);
    border-color: var(--pink);
}

[data-testid="stSlider"] [role="slider"] {
    background: #fff !important;
    box-shadow: 0 0 0 5px rgba(139, 92, 246, .35);
}

/* ---------- Buttons ---------- */
.stButton button, .stDownloadButton button {
    border-radius: 16px;
    font-weight: 700;
    min-height: 54px;
    letter-spacing: .01em;
    transition: transform .15s ease, box-shadow .2s ease, background .2s ease;
}
.stButton button {
    background: linear-gradient(110deg, #7c4dff, #c04ee8 60%, #ec4899);
    color: #fff; border: 0;
    box-shadow: 0 12px 34px -10px rgba(168, 85, 247, .8);
}
.stButton button:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 18px 42px -10px rgba(168, 85, 247, 1);
    color: #fff;
}
.stButton button:disabled { opacity: .35; }

.stDownloadButton button {
    background: rgba(255, 255, 255, .05);
    border: 1px solid rgba(139, 92, 246, .4);
    color: #ebe6ff;
}
.stDownloadButton button:hover {
    border-color: var(--violet);
    background: rgba(139, 92, 246, .18);
    color: #fff;
}

/* ---------- Progress ---------- */
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, #7c4dff, #ec4899, #22d3ee);
    border-radius: 999px;
}

/* ---------- Results ---------- */
.badge {
    display: inline-block; padding: 5px 13px; border-radius: 999px;
    font-size: .76rem; font-weight: 700; margin: 0 6px 6px 0;
    background: rgba(139, 92, 246, .16); color: #ddd2ff;
    border: 1px solid rgba(139, 92, 246, .32);
}
.badge.hot {
    background: rgba(244, 114, 182, .14); color: #fcd3e8;
    border-color: rgba(244, 114, 182, .38);
}
.meter {
    height: 8px; border-radius: 999px; background: rgba(255,255,255,.07);
    overflow: hidden; margin: 8px 0 14px;
}
.meter > div {
    height: 100%; border-radius: 999px;
    background: linear-gradient(90deg, #7c4dff, #ec4899, #fbbf24);
}

[data-testid="stVideo"] video {
    border-radius: 18px; max-height: 480px; background: #000;
    box-shadow: 0 20px 50px -20px rgba(0,0,0,.9);
}

hr { border-color: rgba(255, 255, 255, .08) !important; }

/* ---------- Footer ---------- */
.footer {
    text-align: center; padding: 38px 15px 10px; margin-top: 64px;
    border-top: 1px solid rgba(139, 92, 246, .2); color: var(--muted);
}
.footer h2 {
    letter-spacing: .5em; font-weight: 800; margin-bottom: 4px;
    background: linear-gradient(100deg, #a78bfa, #f472b6);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent;
}
.footer p { margin: 4px 0; }
.footer a { color: #c4b5fd; text-decoration: none; }
.footer a:hover { color: #fff; }
</style>
"""

HERO = """
<div class="nav">
  <div class="logo"><span class="logo-mark">✂</span>REELIX</div>
  <span class="nav-tag">Free Shorts Studio · v2</span>
</div>

<div class="hero">
  <span class="pill"><span class="dot"></span>AI SHORTS STUDIO</span>
  <h1>Long videos.<br><span class="grad">Shorts that stand out.</span></h1>
  <p>Create highlights from the most energetic moments, or split a video into
     numbered chronological parts, ready to post.</p>
</div>

<div class="features">
  <div class="feature"><div class="ic">🎧</div><b>Energy detection</b><span>Finds exciting moments or splits into numbered parts</span></div>
  <div class="feature"><div class="ic">📱</div><b>Up to 4K</b><span>True vertical for Shorts, Reels &amp; TikTok</span></div>
  <div class="feature"><div class="ic">🌫️</div><b>Blurred backdrop</b><span>No ugly black bars, ever</span></div>
  <div class="feature"><div class="ic">📦</div><b>One-click ZIP</b><span>Download every clip in one go</span></div>
</div>
"""

st.markdown(CSS, unsafe_allow_html=True)
st.markdown(HERO, unsafe_allow_html=True)


# ==========================================
# HELPERS
# ==========================================

def get_secret(key, default=""):
    """Read from Streamlit secrets, then environment variables."""
    try:
        value = st.secrets.get(key)
        if value:
            return value
    except Exception:
        pass
    return os.getenv(key, default)


class UserInputError(ValueError):
    """A deliberately safe validation message."""


@st.cache_resource
def processing_lock():
    return threading.Lock()


def validate_source_size(src):
    if not 0 < src.stat().st_size <= MAX_SOURCE_BYTES:
        raise UserInputError("Video file must be non-empty and no larger than 500 MB.")


def media_input_args(src):
    """Force a real video container and disable FFmpeg network access."""
    validate_source_size(src)
    with src.open("rb") as file:
        header = file.read(16)
    common = ["-protocol_whitelist", "file,pipe"]
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return common + ["-f", "matroska", "-i", str(src)]
    if len(header) >= 8 and header[4:8] in {b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip"}:
        return common + ["-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0", "-i", str(src)]
    raise UserInputError("Unsupported video container. Upload MP4, MOV, MKV or WEBM.")


def youtube_video_url(url):
    """Accept a single video ID, not a playlist or arbitrary extractor target."""
    try:
        if not isinstance(url, str) or len(url) > 4096 or any(ord(c) < 32 for c in url):
            raise ValueError
        p = urlparse(url.strip())
        if p.scheme != "https" or p.username or p.password or p.port not in (None, 443):
            raise ValueError
        if p.hostname == "youtu.be":
            video_id = p.path.strip("/")
        elif p.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
            if p.path == "/watch":
                video_id = parse_qs(p.query, max_num_fields=64).get("v", [""])[0]
            else:
                match = re.fullmatch(r"/(?:shorts|live|embed)/([A-Za-z0-9_-]{11})/?", p.path)
                video_id = match.group(1) if match else ""
        else:
            video_id = ""
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            raise ValueError
    except (ValueError, TypeError):
        raise UserInputError("Enter a valid HTTPS YouTube video URL.") from None
    return "https://www.youtube.com/watch?v=" + video_id


def run_command(args, cwd=None):
    try:
        result = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=900,
            cwd=cwd,
        )
    except subprocess.CalledProcessError:
        raise RuntimeError("Media processing failed.") from None
    return result.stdout


def get_video_duration(src):
    output = run_command([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "format=duration:stream=width,height",
        "-of", "json", *media_input_args(src),
    ])
    try:
        metadata = json.loads(output)
        stream = metadata["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
        duration = float(metadata["format"]["duration"])
    except (ValueError, TypeError, KeyError, IndexError, OverflowError):
        raise UserInputError("The file is not a readable video.") from None
    if not (0 < width <= 4096 and 0 < height <= 4096 and width * height <= 4096 * 2160):
        raise UserInputError("Input video resolution exceeds the supported 4K limit.")
    if not math.isfinite(duration) or not 0 < duration <= MAX_DURATION:
        raise UserInputError("Video must be under 180 minutes.")
    return duration


def fmt_time(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def find_node():
    node_path = shutil.which("node")
    if node_path:
        return node_path
    try:
        import nodejs_wheel  # provided by the nodejs-wheel package
        nodejs_wheel.node(["--version"])
        return shutil.which("node")
    except Exception:
        return None


# ==========================================
# YOUTUBE DOWNLOAD
# ==========================================

def download_direct(url, folder):
    """Fetch a bounded HTTPS MP4 from a public IP, without redirects."""
    try:
        if not isinstance(url, str) or len(url) > 4096 or any(ord(c) < 32 for c in url):
            raise ValueError
        parsed = urlparse(url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                or parsed.password or parsed.port not in (None, 443)
                or parsed.fragment or not parsed.path.lower().endswith(".mp4")):
            raise ValueError
    except (ValueError, TypeError):
        raise UserInputError("Enter a public HTTPS URL ending in .mp4.") from None
    host = parsed.hostname
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(entry[4][0] for entry in addresses))
        permitted = bool(ips) and all(
            ipaddress.ip_address(ip).is_global and not ipaddress.ip_address(ip).is_multicast
            for ip in ips
        )
    except (OSError, ValueError):
        raise UserInputError("The video server could not be resolved.") from None
    if not permitted:
        raise UserInputError("Only public video servers are allowed.")
    class PinnedHTTPS(http.client.HTTPSConnection):
        def connect(self):
            raw = socket.create_connection((ips[0], 443), timeout=20)
            try:
                self.sock = self._context.wrap_socket(raw, server_hostname=host)
            except Exception:
                raw.close()
                raise
    conn = PinnedHTTPS(host, timeout=20, context=ssl.create_default_context())
    limit = 200 * 1024 * 1024
    target = folder / "source.mp4"
    deadline = time.monotonic() + 180
    try:
        path = parsed.path + ("?" + parsed.query if parsed.query else "")
        conn.request("GET", path, headers={"Accept": "video/mp4, application/octet-stream"})
        response = conn.getresponse()
        if response.status != 200:
            raise UserInputError(f"Video server returned HTTP {response.status}. Redirects are not supported.")
        mime = response.getheader("Content-Type", "").split(";")[0].strip().lower()
        if mime not in {"video/mp4", "application/octet-stream"}:
            raise UserInputError("The URL did not return an MP4 video.")
        declared = response.getheader("Content-Length")
        if declared and int(declared) > limit:
            raise UserInputError("Direct video limit is 200 MB.")
        total = 0
        with target.open("wb") as output:
            while True:
                if time.monotonic() > deadline:
                    raise UserInputError("Direct download timed out.")
                chunk = response.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    raise UserInputError("Direct video limit is 200 MB.")
                output.write(chunk)
        if not total:
            raise UserInputError("Empty video response.")
        return target
    finally:
        conn.close()


@st.cache_resource
def flashdata_budget():
    import threading
    return {"lock": threading.Lock(), "used": 0}


def download_flashdata(url, folder, progress):
    import requests
    import uuid
    canonical_url = youtube_video_url(url)
    key = get_secret("FLASHDATA_API_KEY")
    if not key:
        raise UserInputError("FlashData API is not configured.")
    # Shared, conservative process-local cap. Provider-side hard limits are also required.
    budget = flashdata_budget()
    limit = max(0, min(20, int(get_secret("FLASHDATA_MAX_JOBS", "2"))))
    with budget["lock"]:
        if budget["used"] >= limit:
            raise UserInputError("YouTube test quota reached. Use upload or direct MP4.")
        budget["used"] += 1
    host = "youtube-downloader-video-audio-and-shorts-by-flashdata.p.rapidapi.com"
    base = "https://" + host
    headers = {"X-RapidAPI-Key": key, "X-RapidAPI-Host": host}
    def call(method, path, **kwargs):
        try:
            response = requests.request(method, base + path, headers=headers,
                                        timeout=30, allow_redirects=False, **kwargs)
        except requests.RequestException:
            raise UserInputError("FlashData connection failed.") from None
        if response.status_code not in (200, 201, 202):
            raise UserInputError(f"FlashData API returned HTTP {response.status_code}. Check subscription and quota.")
        return response.json()
    # Submit endpoint path must match the provider's POST code snippet.
    submit_path = get_secret("FLASHDATA_SUBMIT_PATH")
    if not re.fullmatch(r"/rapidapi/youtube-download/[A-Za-z0-9/_-]*", submit_path or ""):
        raise UserInputError("FlashData submit endpoint is not configured.")
    try:
        response = requests.post(base + submit_path, headers={**headers, "Idempotency-Key": uuid.uuid4().hex},
                                 json={"url": canonical_url,
                                       "download_type": "audio_video", "output_format": "mp4",
                                       "video_quality": "<=360", "fps": "<=30", "audio_language": "original"},
                                 timeout=30, allow_redirects=False)
    except requests.RequestException:
        raise UserInputError("FlashData submission failed.") from None
    if response.status_code not in (200, 201, 202):
        raise UserInputError(f"FlashData submit returned HTTP {response.status_code}. Check subscription and quota.")
    job = response.json()
    job_id = job.get("id", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", job_id):
        raise UserInputError("FlashData did not return a valid task ID.")
    path = "/rapidapi/youtube-download/jobs/" + job_id
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        progress.progress(8, text="Waiting for FlashData conversion...")
        status = call("GET", path)
        state = str(status.get("status", "")).lower()
        if state in {"completed", "complete", "success", "succeeded", "ready", "finished", "done"}:
            break
        if state in {"failed", "error", "cancelled", "expired", "canceled"}:
            raise UserInputError("FlashData conversion failed.")
        time.sleep(5)
    else:
        raise UserInputError("FlashData conversion timed out or returned an unknown status.")
    file = call("GET", path + "/file")
    if int(file.get("size_bytes") or 0) > 200 * 1024 * 1024:
        raise UserInputError("Converted video exceeds 200 MB.")
    progress.progress(10, text="Downloading converted MP4...")
    return download_direct(file.get("download_url", ""), folder)


def download_youtube(url, folder, quality=1080):
    url = youtube_video_url(url)

    extractor_args = {
        "youtube": {"player_client": ["mweb", "web_safari", "tv"]},
    }
    download_deadline = time.monotonic() + 900

    def enforce_download_budget(_status):
        if time.monotonic() > download_deadline:
            raise UserInputError("YouTube download timed out.")
        # Both audio and video streams count toward the same download budget.
        total = sum(f.stat().st_size for f in folder.iterdir() if f.is_file())
        if total > MAX_SOURCE_BYTES:
            raise UserInputError("YouTube download exceeds 500 MB.")

    options = {
        # Prefer IPv4: some hosted environments resolve YouTube media to IPv6
        # addresses that can fail with HTTP 403 during the media download.
        "source_address": "0.0.0.0",
        "extractor_args": extractor_args,
        "format": f"bv*[height<={quality}]+ba/b[height<={quality}]",
        "merge_output_format": "mp4",
        "outtmpl": str(folder / "source.%(ext)s"),
        "noplaylist": True,
        "max_filesize": MAX_SOURCE_BYTES,
        "progress_hooks": [enforce_download_budget],
        "socket_timeout": 45,
        "retries": 8,
        "fragment_retries": 8,
        "extractor_retries": 5,
        "file_access_retries": 3,
        "quiet": True,
        "no_warnings": True,
        "verbose": False,
    }

    node_path = find_node()
    if node_path:
        options["js_runtimes"] = {"node": {"path": node_path}}

    # BGUtil PO-token provider (HTTP). Secret/env var overrides the default.
    bgutil_url = get_secret("BGUTIL_BASE_URL", DEFAULT_BGUTIL_URL)
    if bgutil_url:
        extractor_args["youtubepot-bgutilhttp"] = {"base_url": [bgutil_url]}

    # Optional BGUtil script provider.
    bgutil_home = get_secret("BGUTIL_SERVER_HOME")
    if bgutil_home:
        extractor_args["youtubepot-bgutilscript"] = {"server_home": [bgutil_home]}

    # Do not expose the owner's authenticated YouTube session to public users.

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)
        if not info or info.get("is_live"):
            raise UserInputError("Invalid or live video.")

        duration = float(info.get("duration") or 0)
        if not 0 < duration <= MAX_DURATION:
            raise UserInputError("Video must be under 180 minutes.")

        # Reuse the freshly extracted metadata and signed media URLs rather than
        # extracting the video a second time before download.
        ydl.process_ie_result(info, download=True)

    files = [
        f for f in folder.glob("source.*")
        if f.suffix.lower() in VIDEO_EXTS
    ]

    if not files:
        raise RuntimeError("Downloaded video not found.")

    validate_source_size(files[0])
    return files[0]


# ==========================================
# AUDIO HIGHLIGHT DETECTION
# ==========================================

def analyze_audio(src, duration, clip_length, count, progress):
    """Return (start_times, hype_scores 0-100) for the loudest moments."""

    progress.progress(15, text="Analyzing video audio...")

    sample_rate = 2000
    total_seconds = int(duration) + 1

    try:
        raw_audio = run_command([
            "ffmpeg", "-v", "error",
            *media_input_args(src),
            "-t", str(min(duration, MAX_DURATION)),
            "-vn", "-ac", "1", "-ar", str(sample_rate),
            "-f", "s16le", "-",
        ])

        audio = np.frombuffer(raw_audio, dtype="<i2").astype(np.float32) / 32768.0

        if len(audio) < sample_rate:
            raise UserInputError("No audio found.")

        usable = (len(audio) // sample_rate) * sample_rate
        per_second = audio[:usable].reshape(-1, sample_rate)
        energy = np.sqrt(np.mean(per_second ** 2, axis=1))

    except Exception:
        energy = np.zeros(total_seconds, dtype=np.float32)

    # Pad so every window slice is full length.
    needed = total_seconds + clip_length
    if len(energy) < needed:
        energy = np.pad(energy, (0, needed - len(energy)))

    progress.progress(25, text="Finding interesting moments...")

    last_start = int(duration - clip_length)
    if last_start < 0:
        raise UserInputError("Video is shorter than clip duration.")

    starts = list(range(0, last_start + 1, 5))
    if last_start not in starts:
        starts.append(last_start)

    # Rolling window means via prefix sums.
    prefix = np.concatenate(([0.0], np.cumsum(energy)))
    scores = {
        s: float((prefix[s + clip_length] - prefix[s]) / clip_length)
        for s in starts
    }

    ranked = sorted(starts, key=lambda s: scores[s], reverse=True)

    selected = []
    for start in ranked:
        if all(abs(start - prev) >= clip_length for prev in selected):
            selected.append(start)
        if len(selected) == count:
            break

    # Fallback (silent video / not enough separate windows): spread evenly.
    if len(selected) < count:
        selected = [
            int(i * (duration - clip_length) / max(count - 1, 1))
            for i in range(count)
        ]
        for s in selected:
            if s not in scores:
                scores[s] = float((prefix[s + clip_length] - prefix[s]) / clip_length)

    selected = sorted(selected)

    # Hype score: window loudness relative to the loudest window.
    peak = max(scores.values())
    peak = peak if peak > 0 else 1.0
    hype = [int(round(100 * scores[s] / peak)) for s in selected]

    return selected, hype


# ==========================================
# GENERATE VERTICAL SHORTS
# ==========================================

# Sharp video centred over a blurred, zoomed copy of itself (no black bars).
VERTICAL_FILTER = (
    "[0:v]split=2[bg][fg];"
    "[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
    "crop=1080:1920,boxblur=28:6,eq=brightness=-0.06[bgb];"
    "[fg]scale=1080:1920:force_original_aspect_ratio=decrease:"
    "force_divisible_by=2[fgs];"
    "[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p[v]"
)


@st.cache_resource
def caption_model():
    from faster_whisper import WhisperModel
    return WhisperModel("tiny", device="cpu", compute_type="int8", cpu_threads=2, num_workers=1)


def make_captions(src, folder, start, length, settings):
    raw = run_command(["ffmpeg", "-v", "error", "-ss", str(start),
                       *media_input_args(src), "-t", str(length), "-vn", "-ac", "1",
                       "-ar", "16000", "-f", "f32le", "-"])
    audio = np.frombuffer(raw, dtype="<f4").copy()
    if not audio.size:
        return False
    model = caption_model()
    segments, _ = model.transcribe(audio, language=settings["language"],
                                   beam_size=1, word_timestamps=True)
    def stamp(t):
        cs = max(0, round(t * 100))
        return f"{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}"
    def clean(t):
        return t.replace("\\", " ").replace("{", "(").replace("}", ")").replace("\n", " ").strip()
    color = "&H00" + settings["color"][5:7] + settings["color"][3:5] + settings["color"][1:3]
    alignment = {"Bottom": 2, "Center": 5, "Top": 8}[settings["position"]]
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{settings['font']},{settings['size']},{color},&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,{alignment},80,80,240,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for segment in segments:
        if settings["animated"]:
            for word in segment.words or []:
                t = clean(word.word)
                if t and word.start < length and word.end > word.start:
                    events.append(f"Dialogue: 0,{stamp(word.start)},{stamp(min(length, word.end))},Default,,0,0,0,,{t}")
        else:
            t = clean(segment.text)
            if t and segment.start < length and segment.end > segment.start:
                events.append(f"Dialogue: 0,{stamp(segment.start)},{stamp(min(length, segment.end))},Default,,0,0,0,,{t}")
    if not events:
        return False
    (folder / "captions.ass").write_text(header + "\n".join(events), encoding="utf-8")
    return True


def plan_parts(duration, count, length, first_part=1):
    """Return contiguous numbered parts (including a shorter final part) and the total."""
    if not math.isfinite(duration) or not 0 < duration <= MAX_DURATION:
        raise UserInputError("Maximum supported video duration is 180 minutes.")
    if not 1 <= count <= 5 or not 30 <= length <= 60 or first_part < 1:
        raise UserInputError("Choose 1–5 parts, a duration of 30–60 seconds, and a valid starting part.")
    # Ignore a negligible container-duration rounding tail (< 0.05 seconds).
    total = max(1, math.ceil(max(0.0, duration - 0.05) / length))
    if first_part > total:
        raise UserInputError(f"This video has only {total} part(s) at {length} seconds each.")
    plan = []
    for number in range(first_part, min(total, first_part + count - 1) + 1):
        start = (number - 1) * length
        stop = duration if number == total else min(start + length, duration)
        plan.append((number, start, stop - start))
    return plan, total


def write_part_label(folder, number, duration):
    """Burn a separate safe-area top label into the video using the existing ASS renderer."""
    cs = max(1, math.ceil(duration * 100))
    end = f"{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}"
    label = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Part,Noto Sans,72,&H00FFFFFF,&H00FFFFFF,&H50201515,&H50201515,-1,0,0,0,100,100,1,0,3,18,0,8,72,72,108,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,{end},Part,,0,0,0,,Part {int(number)}
"""
    (folder / "part_label.ass").write_text(label, encoding="utf-8")


def generate_clips(src, folder, count, length, progress, captions=None, quality=1080,
                   part_mode=False, first_part=1, show_part_label=True):
    width, height = {480: (480, 854), 720: (720, 1280), 1080: (1080, 1920), 1440: (1440, 2560), 2160: (2160, 3840)}[quality]
    vertical_filter = VERTICAL_FILTER.replace("1080:1920", f"{width}:{height}").replace("force_original_aspect_ratio", "flags=lanczos:force_original_aspect_ratio")
    duration = get_video_duration(src)

    if not 0 < duration <= MAX_DURATION:
        raise UserInputError("Maximum supported video duration is 180 minutes.")

    if part_mode:
        ordered, total_parts = plan_parts(duration, count, length, first_part)
        segments = [(start, actual_length, number, None) for number, start, actual_length in ordered]
        progress.progress(25, text=f"Preparing parts {ordered[0][0]}–{ordered[-1][0]} of {total_parts}...")
    else:
        if duration < count * length:
            raise UserInputError("Video is too short for the selected number of clips.")
        starts, hype = analyze_audio(src, duration, length, count, progress)
        segments = [(start, length, None, score) for start, score in zip(starts, hype)]
        total_parts = None

    results = []
    batch_bytes = 0

    for index, (start, actual_length, part_number, score) in enumerate(segments):
        label = f"part {part_number}" if part_mode else f"clip {index + 1}"
        filename = f"Reelix_Part_{part_number:03d}.mp4" if part_mode else f"Reelix_Short_{index + 1:02d}.mp4"
        output = folder / filename

        progress.progress(
            30 + int(70 * index / len(segments)),
            text=f"Rendering {label} ({index + 1}/{len(segments)})...",
        )

        video_filter = vertical_filter
        if captions:
            try:
                progress.progress(30 + int(70 * index / len(segments)), text=f"Transcribing {label}...")
                if make_captions(src, folder, start, actual_length, captions):
                    video_filter = vertical_filter[:-3] + "[base];[base]ass=captions.ass[v]"
                else:
                    st.warning(f"Clip {index + 1}: no speech detected; exporting without captions.")
            except Exception as exc:
                logging.getLogger("reelix").warning("Caption transcription unavailable (%s)", type(exc).__name__)
                st.warning(f"Clip {index + 1}: transcription unavailable; exporting without captions.")
        if part_mode and show_part_label:
            write_part_label(folder, part_number, actual_length)
            # Add the label after optional speech captions. Existing filters end with [v].
            video_filter = video_filter[:-3] + "[before_part];[before_part]ass=part_label.ass[v]"
        run_command([
            "ffmpeg", "-v", "error", "-y",
            "-ss", str(start),
            *media_input_args(src),
            "-t", f"{actual_length:.6f}",
            "-filter_complex", video_filter,
            "-map", "[v]",
            "-map", "0:a:0?",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "17",
            "-threads", "2",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            "-fs", str(MAX_BATCH_BYTES - batch_bytes + 1024 * 1024),
            str(output),
        ], cwd=str(folder))

        if not output.exists() or output.stat().st_size == 0:
            raise RuntimeError("A clip could not be rendered.")

        batch_bytes += output.stat().st_size
        if batch_bytes >= MAX_BATCH_BYTES:
            raise UserInputError("Output batch exceeds 200 MB. Choose fewer clips or lower resolution.")
        results.append({
            "name": output.name,
            "data": output.read_bytes(),
            "start": start,
            "duration": actual_length,
            "hype": score,
            "part_number": part_number,
            "total_parts": total_parts,
            "resolution": f"{width}×{height}",
        })

    progress.progress(100, text="All clips are ready!")
    return results


# ==========================================
# MAIN USER INTERFACE
# ==========================================

studio = "Shorts Studio"


if studio == "Animated Story Studio":
    from animated_story_studio import animated_story_ui
    animated_story_ui()
    st.stop()
if False:
    from ai_video_studio import ai_video_ui
    ai_video_ui()
    st.stop()
if False:
    from story_maker import story_ui
    story_ui(run_command, make_captions)
    st.stop()

with st.container(border=True):

    st.subheader("✦ Create your shorts")

    mode = st.radio(
        "Source",
        ["Upload video", "Direct MP4 link", "YouTube link"],
        horizontal=True,
    )

    url = ""
    upload = None

    if mode == "YouTube link":
        url = st.text_input(
            "YouTube URL",
            placeholder="https://www.youtube.com/watch?v=...",
        )
        st.caption("YouTube may restrict cloud downloads. Upload or use an authorized direct MP4 link if this fails.")
    elif mode == "Direct MP4 link":
        url = st.text_input("Direct HTTPS MP4 URL", placeholder="https://example.com/video.mp4")
        st.caption("Public MP4 file, up to 200 MB; redirects are not supported.")
    else:
        upload = st.file_uploader(
            "Upload your video",
            type=["mp4", "mov", "mkv", "webm"],
        )

    create_mode = st.radio(
        "Creation mode", ["Highlights", "Sequential parts"], horizontal=True,
        help="Highlights picks high-energy moments. Sequential parts splits the original video in order."
    )
    part_mode = create_mode == "Sequential parts"
    col1, col2 = st.columns(2, gap="large")
    if part_mode:
        count = col1.slider("Parts per batch", 1, 5, 3, key="parts_count")
        length = col2.slider("Part duration (seconds)", 30, 60, 60, step=5, key="parts_length")
        first_part = int(st.number_input("Starting part", min_value=1, max_value=360, value=1, step=1))
        show_part_label = st.checkbox("Show part number on video", value=True)
        st.caption(f"Parts {first_part}–{first_part + count - 1}, from {fmt_time((first_part-1)*length)}. Up to five per batch; the last part may be shorter.")
    else:
        count = col1.slider("Number of clips", 1, 5, 5)
        length = col2.slider("Clip duration (seconds)", 30, 60, 40, step=5)
        first_part = 1
        show_part_label = False

    quality = st.selectbox("Video quality", [480, 720, 1080, 1440, 2160], index=2,
                           format_func=lambda q: {480: "480p SD", 720: "720p HD", 1080: "1080p Full HD", 1440: "1440p 2K", 2160: "2160p 4K Ultra HD"}[q])
    if quality > 1080:
        st.warning("High-resolution export requires more RAM and processing time. Local execution is recommended.")
    if mode == "YouTube link" and get_secret("FLASHDATA_API_KEY"):
        st.caption("FlashData currently downloads at up to 360p. Higher export resolutions upscale that source, not restore detail.")
    captions = None
    if st.checkbox("AI subtitles (experimental, slower on free hosting)"):
        language = st.selectbox("Speech language", ["Auto detect", "English", "Hindi"])
        captions = {
            "language": {"Auto detect": None, "English": "en", "Hindi": "hi"}[language],
            "animated": st.checkbox("Word-by-word captions", value=True),
            "font": st.selectbox("Caption font", ["Noto Sans", "Noto Sans Devanagari", "DejaVu Sans"]),
            "size": st.slider("Caption size", 40, 100, 72),
            "color": st.color_picker("Caption colour", "#FFFF00"),
            "position": st.selectbox("Caption position", ["Bottom", "Center", "Top"]),
        }
        st.caption("First use downloads a small speech model. Try one clip first. Hindi uses Devanagari script.")
    allowed = st.checkbox("I own this video or have permission to process it.")

    generate = st.button(
        "✦ Generate parts" if part_mode else "✦ Generate shorts",
        use_container_width=True,
        disabled=not allowed,
    )


# ==========================================
# PROCESSING
# ==========================================

if generate:

    if not allowed:
        st.error("Please confirm you have permission to process the video.")
        st.stop()
    if time.monotonic() - st.session_state.get("last_generation", -SESSION_COOLDOWN) < SESSION_COOLDOWN:
        st.warning("Please wait a few seconds before starting another job.")
        st.stop()
    lock = processing_lock()
    if not lock.acquire(blocking=False):
        st.warning("Reelix is busy processing another video. Try again shortly.")
        st.stop()

    try:
        st.session_state.pop("clips", None)
        st.session_state.pop("zip", None)
        progress = st.progress(0, text="Preparing video...")
        with tempfile.TemporaryDirectory(prefix="Reelix_") as temporary:

            folder = Path(temporary)

            if mode == "Upload video":
                if upload is None:
                    raise UserInputError("Please upload a video first.")

                suffix = Path(upload.name).suffix.lower()
                if suffix not in VIDEO_EXTS:
                    raise UserInputError("Upload MP4, MOV, MKV or WEBM.")
                if not 0 < upload.size <= MAX_SOURCE_BYTES:
                    raise UserInputError("Upload a non-empty video up to 500 MB.")
                src = folder / ("source" + suffix)
                with src.open("wb") as output:
                    output.write(upload.getbuffer())

            elif mode == "Direct MP4 link":
                progress.progress(5, text="Downloading MP4...")
                src = download_direct(url.strip(), folder)
            else:
                if not url.strip():
                    raise UserInputError("Please enter a YouTube URL.")

                progress.progress(5, text="Downloading video...")
                if get_secret("FLASHDATA_API_KEY"):
                    src = download_flashdata(url.strip(), folder, progress)
                else:
                    src = download_youtube(url.strip(), folder, quality)

            clips = generate_clips(src, folder, count, length, progress, captions, quality,
                                   part_mode=part_mode, first_part=first_part, show_part_label=show_part_label)

        # Build the ZIP once, not on every rerun.
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
            for clip in clips:
                archive.writestr(clip["name"], clip["data"])

        st.session_state["clips"] = clips
        st.session_state["zip"] = buffer.getvalue()

        st.success("Your numbered parts are ready! 🎉" if part_mode else "Your clips are ready! 🎉")

    except subprocess.TimeoutExpired:
        st.error("Processing timed out. Try a shorter video.")

    except UserInputError as error:
        st.error(str(error))

    except Exception as error:
        message = str(error).lower()
        logging.getLogger("reelix").warning("Processing failed (%s)", type(error).__name__)
        if mode == "YouTube link" and not get_secret("FLASHDATA_API_KEY") and any(term in message for term in ("403", "429", "not a bot", "sign in")):
            st.error("YouTube restricted this cloud server. Upload an authorized video file or use a direct MP4 link instead.")
        elif mode == "YouTube link":
            st.error("YouTube download or processing failed. Try uploading an authorized video file.")
        else:
            st.error("Video processing failed. Check the file or link and try again.")
    finally:
        st.session_state["last_generation"] = time.monotonic()
        lock.release()


# ==========================================
# RESULTS
# ==========================================

if st.session_state.get("clips"):

    st.markdown("<br>", unsafe_allow_html=True)
    clips = st.session_state["clips"]
    is_parts = clips[0].get("part_number") is not None
    st.subheader("✦ Your parts" if is_parts else "✦ Your shorts")
    if is_parts:
        first = clips[0]["part_number"]
        last = clips[-1]["part_number"]
        total = clips[0]["total_parts"]
        st.caption(f"Parts {first}–{last} of {total}")
        if last < total:
            st.info(f"Continue with Starting part = {last + 1}. Keep the same source and part duration for continuous coverage.")
        else:
            st.success("Reached the end of the source video.")

    for index, clip in enumerate(clips):

        with st.container(border=True):

            left, right = st.columns([1, 1], gap="large")

            with left:
                st.video(clip["data"])

            with right:
                if is_parts:
                    st.markdown(f"### Part {clip['part_number']:02d}")
                    st.caption(f"{fmt_time(clip['start'])}–{fmt_time(clip['start'] + clip['duration'])} · {clip['duration']:.1f} sec")
                else:
                    st.markdown(f"### Short {index + 1:02d}")
                    st.markdown(
                        f'<span class="badge">⏱ Starts at {fmt_time(clip["start"])}</span>'
                        f'<span class="badge hot">🔥 Hype {clip["hype"]}%</span>',
                        unsafe_allow_html=True,
                    )
                    st.markdown(
                        f'<div class="meter"><div style="width:{clip["hype"]}%"></div></div>',
                        unsafe_allow_html=True,
                    )

                st.caption(f"{clip.get('resolution', '1080×1920')} · MP4 · ready for Shorts, Reels & TikTok")

                st.download_button(
                    "⬇ Download MP4",
                    data=clip["data"],
                    file_name=clip["name"],
                    mime="video/mp4",
                    key=f"download_{index}",
                    use_container_width=True,
                )

    st.download_button(
        "⬇ Download all parts (ZIP)" if is_parts else "⬇ Download all clips (ZIP)",
        data=st.session_state["zip"],
        file_name=f"Reelix_parts_{first:03d}-{last:03d}.zip" if is_parts else "Reelix_shorts.zip",
        mime="application/zip",
        use_container_width=True,
    )


# ==========================================
# FOOTER
# ==========================================

st.markdown(f"""
<div class="footer">
<h2>{APP_NAME}</h2>
<p>Long Videos. Viral Shorts.</p>
<p>Designed &amp; Developed by <strong style="color:white;">{DEVELOPER}</strong></p>
<p>📞 <a href="tel:{PHONE_LINK}">{PHONE}</a></p>
<p>✉️ <a href="mailto:{EMAIL}">{EMAIL}</a></p>
<p>Free to use. No subscription or account required.</p>
<p style="font-size:12px;">© 2026–2027 Reelix AI by {DEVELOPER}. All rights reserved in original Reelix software. Third-party components retain their respective licences.</p>
</div>
""", unsafe_allow_html=True)
