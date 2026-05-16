import socket
import subprocess
import sys
import time
from pathlib import Path

import requests
import streamlit as st

st.set_page_config(
    page_title="AI Structural Quantity Estimator"
)

BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 8000
BACKEND_URL = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
FRONTEND_DIR = Path(__file__).resolve().parent
BACKEND_DIR = FRONTEND_DIR / "backend"

MAX_BATCH_TIFF = 10


def _port_open() -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.settimeout(1.0)
        return sock.connect_ex((BACKEND_HOST, BACKEND_PORT)) == 0
    finally:
        sock.close()


def backend_is_running():
    try:
        r = requests.get(f"{BACKEND_URL}/health", timeout=3)
        return r.status_code == 200
    except requests.exceptions.RequestException:
        return False


def ensure_backend():

    if backend_is_running():
        return True

    if _port_open() and not backend_is_running():
        st.error(
            "Port 8000 is in use, but the API health check failed. "
            "Close the other program or run the backend only once."
        )
        return False

    ss = st.session_state

    if ss.get("_backend_spawned") and not _port_open():
        ss["_backend_spawned"] = False

    if not ss.get("_backend_spawned"):
        try:
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "main:app",
                    "--host",
                    BACKEND_HOST,
                    "--port",
                    str(BACKEND_PORT),
                ],
                cwd=str(BACKEND_DIR),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
        except OSError as e:
            st.error(
                "Could not start the backend automatically. "
                "Run **start_backend.bat** or **start_all.bat** instead. "
                f"Detail: {e}"
            )
            return False

        ss["_backend_spawned"] = True

    with st.spinner("Starting backend server (first time ~5–30 s)..."):
        for _ in range(45):
            if backend_is_running():
                return True
            time.sleep(1)

    st.error(
        "Backend did not respond in time. "
        "Double-click **start_all.bat** (recommended), or **start_backend.bat**."
    )
    return False


def _show_request_error(exc):

    if isinstance(exc, requests.exceptions.ConnectionError):
        st.session_state.pop("_backend_spawned", None)
        st.error(
            "Lost connection to the backend. Run **start_backend.bat**, "
            "then refresh this page."
        )
    elif isinstance(exc, requests.exceptions.ReadTimeout):
        st.error(
            "Request timed out. Batch jobs can take a long time "
            f"(up to ~{MAX_BATCH_TIFF * 15} minutes for {MAX_BATCH_TIFF} TIFF files)."
        )
    else:
        st.error(str(exc))


st.title("AI Structural Quantity Estimation")
st.caption(
    "Pipeline: OpenCV → EasyOCR → **Gemini** (extract) → **Groq** (validate) → Full BOQ (OpenPyXL)"
)

if not ensure_backend():
    st.stop()

if backend_is_running():
    st.success("Backend connected (port 8000)")
    try:
        h = requests.get(f"{BACKEND_URL}/health", timeout=3).json()
        parts = []
        if h.get("gemini_configured"):
            parts.append("Gemini")
        if h.get("groq_configured") and h.get("use_groq"):
            parts.append("Groq")
        if parts:
            st.caption(f"AI: {' + '.join(parts)} enabled")
        elif not h.get("gemini_configured"):
            st.warning("Set GEMINI_API_KEY in .env for BOQ extraction.")
    except requests.exceptions.RequestException:
        pass
else:
    st.error(
        "Backend is not responding. Run **start_backend.bat** or **start_all.bat**."
    )

tab_single, tab_batch = st.tabs(
    ["Single drawing", f"Batch TIFF (up to {MAX_BATCH_TIFF})"]
)

with tab_single:

    uploaded_file = st.file_uploader(
        "Upload one structural drawing",
        type=["png", "jpg", "jpeg", "tif", "tiff", "pdf"],
        key="single_upload",
        help="PNG, JPEG, TIFF, or PDF — one file.",
    )

    if uploaded_file:

        st.success(f"Uploaded: {uploaded_file.name}")

        if st.button("Generate BOQ", disabled=not backend_is_running(), key="btn_single"):

            try:

                with st.spinner("Processing... This may take 2–15 minutes."):

                    response = requests.post(
                        f"{BACKEND_URL}/process-drawing/",
                        files={
                            "file": (
                                uploaded_file.name,
                                uploaded_file.getvalue(),
                                uploaded_file.type,
                            )
                        },
                        timeout=900,
                    )

                if response.status_code == 200:

                    st.success("BOQ generated")

                    st.download_button(
                        label="Download BOQ Excel",
                        data=response.content,
                        file_name="BOQ.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )

                else:

                    st.error(f"Backend error: {response.text}")

            except Exception as e:
                _show_request_error(e)

with tab_batch:

    st.markdown(
        f"Upload **up to {MAX_BATCH_TIFF} TIFF files** (.tif / .tiff). "
        "All drawings are processed and merged into **one Excel workbook**."
    )

    batch_files = st.file_uploader(
        "Upload TIFF drawings (multi-select)",
        type=["tif", "tiff"],
        accept_multiple_files=True,
        key="batch_upload",
    )

    if batch_files:

        if len(batch_files) > MAX_BATCH_TIFF:

            st.error(f"Please upload at most {MAX_BATCH_TIFF} TIFF files.")
            st.stop()

        st.success(f"{len(batch_files)} file(s) selected")

        with st.expander("File list", expanded=True):

            for i, f in enumerate(batch_files, start=1):
                st.write(f"{i}. {f.name}")

        if st.button(
            f"Generate combined BOQ ({len(batch_files)} TIFF)",
            disabled=not backend_is_running(),
            key="btn_batch",
        ):

            try:

                multipart = []

                for f in batch_files:

                    multipart.append(
                        (
                            "files",
                            (
                                f.name,
                                f.getvalue(),
                                f.type or "image/tiff",
                            ),
                        )
                    )

                minutes = max(15, len(batch_files) * 12)

                with st.spinner(
                    f"Processing {len(batch_files)} TIFF file(s)... "
                    f"Estimated up to ~{minutes} minutes."
                ):

                    response = requests.post(
                        f"{BACKEND_URL}/process-drawings-batch/",
                        files=multipart,
                        timeout=max(900, minutes * 60),
                    )

                if response.status_code == 200:

                    st.success(
                        f"Combined BOQ ready — {len(batch_files)} drawing(s) in one Excel file"
                    )

                    st.download_button(
                        label="Download combined BOQ Excel",
                        data=response.content,
                        file_name="BOQ_batch.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="download_batch",
                    )

                else:

                    st.error(f"Backend error: {response.text}")

            except Exception as e:
                _show_request_error(e)
