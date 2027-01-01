# Reelix Web — classic Shorts Studio
The Netlify homepage embeds the owner's existing public Streamlit Shorts Studio at https://reelix.streamlit.app/~/+/?embed=true. The original backend on main is unchanged; it handles uploads, authorised direct file links, permitted YouTube links, clip creation, captions and downloads. The previous local browser editor source remains in this branch for future development but is not loaded by the homepage. YouTube preview and timestamp planning are removed from the public UI.

The studio runs on cloud hosting, not locally. A user can stay on the Netlify page while using the embedded app; a fallback link is provided when embedding is unavailable. The embed loads the app route in a borderless full-viewport layout, using the Streamlit public app embed option. Link conversion depends on the configured backend and its quotas; no provider secrets are exposed or changed here. Do not test downloading third-party copyrighted music or other video assets without authorisation.

## Deploy
Publish the reelix-web directory to the existing Netlify site. The CSP permits only the known Streamlit studio to be framed. Verify that the published HTML includes the correct site ID, the embed points to the owner's app, and ads.txt remains unchanged.

## AdSense
The publisher metadata and ads.txt remain present for account/site verification. Actual ad scripts are NOT enabled. The existing review status and any future approval are independent of the deployment. Google does not permit ads on pages enabling streaming-video downloads if prohibited by the content provider. The link converter's platform authorisation is not independently verified; keep ads disabled unless that is resolved and Google approves the actual published experience. Do not cloak the tool from review. Configure the appropriate consent and privacy settings before any ads go live.
