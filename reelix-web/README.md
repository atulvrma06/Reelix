# Reelix Web — AdSense verification edition
This independent, static video editor is the upload-only version of Reelix. It does not modify the existing Streamlit application. Optional YouTube references use an embedded player only; the original uploaded media file is required for exports. It uses native browser MediaRecorder, Canvas and Web Audio; there are no server-side media uploads. Optional face detection and speech recognition load pinned third-party runtimes and model files on demand.

## Deploy
Use a commercial-use-compatible static hosting plan with a stable public domain. For Netlify import this repository and set production branch `adsense-web`, leave build command blank, and publish directory `reelix-web` (or set base directory `reelix-web` and publish directory `.`). `_headers` applies security headers. No environment variables or secrets are needed. A free hosting plan may have usage limits.

## AdSense
Publisher ID verified from the owner's AdSense dashboard screenshot. The site's static HTML includes the google-adsense-account meta tag and the root ads.txt file contains the publisher declaration. After deploy, confirm the public domain and the root /ads.txt URL work and select an available verification method in AdSense. Request review only after the site is fully functional. Approval is not guaranteed.
Ads are deliberately not enabled; no ad JavaScript, cookies or trackers are present. After approval, configure Google Privacy & messaging / appropriate consent mechanism, review the site's privacy policy against the actual setup, add the approved AdSense snippet and adjust CSP to permit only required Google hosts. Verify consent handling and ad positions, and never encourage artificial views or clicks.

## Testing
Run `python -m http.server 8000 --directory reelix-web` from the repository root. Open localhost:8000 in a supported browser. Choose an original local video, select mode, start, duration, quality and accept rights confirmation. Check the generated clip, audio, 9:16 framing and ZIP archive. The recording is real-time; keep the tab visible. Native MP4 is preferred where supported; WebM is fallback. Audio-energy highlights, silence removal, and optional local Whisper captions and CPU face crop are available. Advanced audio analysis is limited to 30 minutes and 200 MB. AI models may require substantial memory/downloads; check captions and framing before publishing. YouTube reference link previews and timestamp selection are supported, but there is no YouTube stream downloader or 4K export.

