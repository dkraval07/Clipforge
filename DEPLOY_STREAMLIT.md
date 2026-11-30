# Putting ClipForge online with Streamlit

`streamlit_app.py` is a small public version of ClipForge. It only accepts uploads, handles videos up to 10 minutes,
makes up to 3 clips and uses the tiny or base Whisper model. The full app (`app.py`) is for your own computer.

## Before you start: what the free Streamlit Community Cloud can and can't do
- Shared, small machine: Streamlit's docs list about 2 CPU cores and up to roughly 2.7 GB of memory (figures from
  their last published update; they may change). No GPU.
- Apps go to sleep after 12 hours without visitors, and anyone can wake them with one click.
- Disk is temporary. Files disappear when the app restarts, so users must download their clips straight away.
- Expect even a 5 minute video to take several minutes. Long videos, big Whisper models, action scoring and speaker
  labels are too heavy for it, which is why the public version leaves them out.

## Steps
1. Create a GitHub account and a new repository (public is fine for the free tier), for example `clipforge`.
2. Put the whole project folder in it. In the project folder, in a terminal:
   ```
   git init
   git add .
   git commit -m "ClipForge"
   git branch -M main
   git remote add origin https://github.com/YOUR-NAME/clipforge.git
   git push -u origin main
   ```
   The `.gitignore` keeps your `.venv`, jobs and presets out of the repo. Never commit videos or API keys.
3. Go to https://share.streamlit.io and sign in with GitHub.
4. Press **Create app**, then choose your repository, the `main` branch and the main file `streamlit_app.py`.
5. Open **Advanced settings** and pick Python 3.11 or 3.12.
6. Press **Deploy**. The first build installs `requirements.txt` (Python libraries) and `packages.txt` (ffmpeg), which
   takes several minutes.
7. When the app opens, test with a 1 to 2 minute video. The first run also downloads the Whisper model.
8. Your link looks like `https://YOUR-APP-NAME.streamlit.app`. You can change the name in the app settings.

To update the app later, change the files and `git push`. Streamlit redeploys on its own.

## Things to decide before sharing the link
- **Copyright:** anyone can upload anything. The app already tells people to upload only videos they have the right
  to use. Do not add link downloading to the public version: it invites copyright problems, and YouTube often blocks
  the addresses of shared cloud servers.
- **Cost of abuse:** the app handles one job at a time, so a few people can block it. If that matters, add a simple
  password with `st.secrets` or move to a bigger host.
- **Privacy:** uploaded videos sit on the server until the next job or restart. Say so on the page.

## If the free tier is too small
- **Hugging Face Spaces** (Docker): can run the full Flask app on a free CPU machine, and you can rent a GPU. It
  needs a Dockerfile; ask and I will write it.
- **Your own computer, shared temporarily:** a tunnel such as Cloudflare Tunnel or ngrok can show a Streamlit app
  running on your laptop to a friend or recruiter. Only tunnel `streamlit_app.py`, never `app.py`: the full app can
  read file paths on the machine it runs on.
