"""ClipForge for Streamlit: a small public demo (upload a video, get short vertical clips).

Run locally:   streamlit run streamlit_app.py
The full app (links, pause/resume, editor, AI helper, big files) is app.py; this version trades features for
something that fits a small shared server: upload only, short videos, tiny/base Whisper, a few clips."""
from __future__ import annotations

import io
import json
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from pathlib import Path

import streamlit as st

from clipper.captions import STYLES, normalize_style
from clipper.pipeline import run_pipeline
from clipper.render import ASPECTS, probe, tools_ok

MAX_MINUTES = 10          # longest video the public demo accepts
MAX_CLIPS = 3
MODELS = ["tiny", "base"]
ROOT = Path(tempfile.gettempdir())


def make_opts(source, aspect, layout, style, captions, hook, progress_bar, count, min_len, max_len, model,
              language, translate):
    return {
        "aspect": aspect, "layout": layout, "style": normalize_style(STYLES[style]),
        "captions": captions, "hook": hook, "progress_bar": progress_bar, "gpu": False,
        "count": count, "min_len": min_len, "max_len": max_len, "audio_track": 0,
        "dedupe": True, "motion": False, "translate": translate, "ai": "off", "ai_model": "",
        "speakers": False, "speaker_count": 2, "export_subs": True, "target_mb": 0,
        "whisper_model": model, "language": language or None, "manual": "", "source": str(source),
    }


def run_job(opts, workdir, on_update):
    """Run the whole pipeline and return the list of clips (dicts from clips.json)."""
    def update(stage=None, progress=None, log=None, **kw):
        on_update(stage, progress, log)
    run_pipeline(workdir, opts, update, lambda: False)
    return json.loads((Path(workdir) / "clips.json").read_text())


def clean_old_jobs(max_age=3600):
    for d in ROOT.glob("clipforge_*"):
        try:
            if time.time() - d.stat().st_mtime > max_age:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


@st.cache_resource
def job_lock():
    return threading.Lock()          # one job at a time keeps a small server alive


def main():
    st.set_page_config(page_title="ClipForge", page_icon="\U0001F3AC", layout="wide")
    st.title("ClipForge")
    st.write("Turn a long video into short, captioned, vertical clips. Upload a video, press the button, download the clips.")

    with st.sidebar:
        st.header("Settings")
        aspect = st.radio("Format", list(ASPECTS), horizontal=True)
        layout = st.radio("Layout", ["smart", "blur"], format_func=lambda x: "Follow the speaker" if x == "smart" else "Blurred background", horizontal=True)
        style = st.selectbox("Caption style", list(STYLES), format_func=lambda k: STYLES[k]["label"])
        captions = st.toggle("Captions", True)
        hook = st.toggle("Title hook", True)
        bar = st.toggle("Progress bar", True)
        count = st.slider("Number of clips", 1, MAX_CLIPS, 2)
        min_len, max_len = st.slider("Clip length (seconds)", 10, 90, (20, 45))
        model = st.selectbox("Speech model", MODELS, help="tiny is fastest. base is a little more accurate.")
        language = st.text_input("Language code (blank = detect)", "", max_chars=5)
        translate = st.toggle("Translate speech to English", False)
        st.caption(f"Public demo limits: videos up to {MAX_MINUTES} minutes, {MAX_CLIPS} clips, no links.")

    if not tools_ok():
        st.error("ffmpeg is not installed on this server. Add `ffmpeg` to packages.txt.")
        return

    up = st.file_uploader("Video", type=["mp4", "mov", "mkv", "webm", "m4v"])
    st.caption("Your video is processed on the server and deleted when you start a new job or the server restarts. "
               "Only upload videos you have the right to use.")
    go = st.button("Make clips", type="primary", disabled=up is None)

    if go and up is not None:
        clean_old_jobs()
        old = st.session_state.pop("result", None)
        if old:
            shutil.rmtree(old["dir"], ignore_errors=True)
        lock = job_lock()
        if not lock.acquire(blocking=False):
            st.warning("Another video is being processed right now. Please try again in a minute or two.")
        else:
            workdir = ROOT / f"clipforge_{uuid.uuid4().hex[:10]}"
            workdir.mkdir()
            try:
                src = workdir / ("upload" + (Path(up.name).suffix.lower() or ".mp4"))
                src.write_bytes(up.getbuffer())
                _, _, dur = probe(src)
                if dur > MAX_MINUTES * 60:
                    st.error(f"This video is {dur / 60:.0f} minutes long. The demo accepts up to {MAX_MINUTES} minutes. "
                             "Trim it first, or run ClipForge on your own computer for long videos.")
                    shutil.rmtree(workdir, ignore_errors=True)
                else:
                    progress = st.progress(0.0, text="Starting")
                    log_box, lines = st.empty(), []

                    def on_update(stage, p, log):
                        if p is not None:
                            progress.progress(min(max(float(p), 0.0), 1.0), text=stage or "Working")
                        if log:
                            lines.append(log)
                            log_box.code("\n".join(lines[-6:]), language=None)

                    opts = make_opts(src, aspect, layout, style, captions, hook, bar, count, min_len, max_len,
                                     model, language.strip(), translate)
                    clips = run_job(opts, workdir, on_update)
                    progress.progress(1.0, text="Done")
                    st.session_state["result"] = {"dir": str(workdir), "clips": clips, "title": Path(up.name).stem}
            except Exception as e:
                st.error(f"Something went wrong: {e}")
                shutil.rmtree(workdir, ignore_errors=True)
            finally:
                lock.release()

    res = st.session_state.get("result")
    if res and Path(res["dir"]).exists():
        cdir = Path(res["dir"]) / "clips"
        st.subheader(f"{len(res['clips'])} clip(s) ready")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for f in sorted(cdir.iterdir()):
                if f.suffix in {".mp4", ".srt", ".vtt", ".txt", ".csv"}:
                    z.write(f, f.name)
        st.download_button("Download everything (.zip)", buf.getvalue(), file_name="clipforge-clips.zip", mime="application/zip")
        cols = st.columns(min(3, len(res["clips"])))
        for i, c in enumerate(res["clips"]):
            with cols[i % len(cols)]:
                st.video(str(cdir / c["file"]))
                st.markdown(f"**{c['title']}**")
                if c.get("summary"):
                    st.write(c["summary"])
                st.caption(f"{c['duration']:.0f}s  |  {' '.join(c.get('hashtags', []))}")
                st.download_button("Download clip", (cdir / c["file"]).read_bytes(), file_name=c["file"],
                                   mime="video/mp4", key=f"dl{i}")


if __name__ == "__main__":
    main()
