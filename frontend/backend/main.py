import asyncio
import json
import os
import shutil
import subprocess
import sys
import traceback
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from typing import List

from utils.pipeline import MAX_BATCH_FILES

app = FastAPI()

BACKEND_ROOT = Path(__file__).resolve().parent
JOB_SCRIPT = BACKEND_ROOT / "job_worker.py"

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

TIFF_EXTENSIONS = {".tif", ".tiff"}


@app.get("/health")
async def health():
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    return {
        "status": "ok",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        "groq_configured": bool(os.getenv("GROQ_API_KEY")),
        "use_groq": os.getenv("USE_GROQ", "1").lower() in ("1", "true", "yes"),
    }


def _run_subprocess_job(args: list, timeout_sec: int) -> str:

    meta = Path(UPLOAD_FOLDER) / f"_job_meta_{uuid.uuid4().hex}.json"
    meta_abs = str(meta.resolve())

    flags = (
        getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if sys.platform == "win32"
        else 0
    )

    try:

        proc = subprocess.run(
            args + [meta_abs],
            cwd=str(BACKEND_ROOT),
            stdin=subprocess.DEVNULL,
            timeout=timeout_sec,
            creationflags=flags,
        )

    except subprocess.TimeoutExpired as e:

        raise RuntimeError(
            f"Processing timed out after {timeout_sec // 60} minutes."
        ) from e

    if proc.returncode != 0:

        err_path = BACKEND_ROOT / UPLOAD_FOLDER / "last_job_error.txt"
        tail = ""

        if err_path.is_file():

            try:

                blob = err_path.read_text(encoding="utf-8", errors="replace")
                tail = blob[-3500:] if len(blob) > 3500 else blob

            except OSError:

                tail = ""

        crash_hint = ""

        if proc.returncode != 0 and not tail.strip():

            crash_hint = (
                "\n(Native crash or worker exit — see pipeline_trace.txt.)"
            )

        raise RuntimeError(
            f"BOQ pipeline process exited ({proc.returncode}). "
            f"See uploads/last_job_error.txt and pipeline_trace.txt. "
            f"Detail:\n{tail}{crash_hint}"
        )

    try:

        data = json.loads(meta.read_text(encoding="utf-8"))
        return data["excel_path"]

    except (json.JSONDecodeError, OSError, KeyError) as e:

        raise RuntimeError(f"Invalid job metadata: {e}") from e

    finally:

        try:

            meta.unlink(missing_ok=True)

        except OSError:

            pass


def _run_pipeline_job(file_path: str, filename: str) -> str:

    return _run_subprocess_job(
        [
            sys.executable,
            str(JOB_SCRIPT),
            str(Path(file_path).resolve()),
            filename,
        ],
        timeout_sec=930,
    )


def _run_batch_job(file_entries: list) -> str:

    manifest_path = Path(UPLOAD_FOLDER) / f"_batch_{uuid.uuid4().hex}.json"

    manifest_path.write_text(
        json.dumps({"files": file_entries}),
        encoding="utf-8",
    )

    timeout = min(7200, 900 * max(1, len(file_entries)))

    try:

        return _run_subprocess_job(
            [
                sys.executable,
                str(JOB_SCRIPT),
                str(manifest_path.resolve()),
            ],
            timeout_sec=timeout,
        )

    finally:

        try:

            manifest_path.unlink(missing_ok=True)

        except OSError:

            pass


def _safe_filename(name: str) -> str:

    return Path(name).name.replace("..", "_")


def _save_upload(upload: UploadFile) -> tuple[str, str]:

    original = _safe_filename(upload.filename or "upload.bin")
    stored = f"{uuid.uuid4().hex}_{original}"
    file_path = os.path.join(UPLOAD_FOLDER, stored)

    with open(file_path, "wb") as buffer:

        shutil.copyfileobj(upload.file, buffer)

    return file_path, original


@app.post("/process-drawing/")
async def process_drawing(file: UploadFile = File(...)):

    file_path, filename = _save_upload(file)

    try:

        loop = asyncio.get_event_loop()

        excel_file = await loop.run_in_executor(
            None,
            _run_pipeline_job,
            file_path,
            filename,
        )

        return FileResponse(
            path=excel_file,
            filename="BOQ.xlsx",
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )

    except Exception as exc:

        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/process-drawings-batch")
@app.post("/process-drawings-batch/")
async def process_drawings_batch(
    files: List[UploadFile] = File(...),
):

    if not files:

        raise HTTPException(status_code=400, detail="No files uploaded")

    if len(files) > MAX_BATCH_FILES:

        raise HTTPException(
            status_code=400,
            detail=f"Maximum {MAX_BATCH_FILES} files per batch",
        )

    saved = []

    for upload in files:

        name = _safe_filename(upload.filename or "")

        ext = Path(name).suffix.lower()

        if ext not in TIFF_EXTENSIONS:

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Batch endpoint accepts TIFF only (.tif, .tiff). "
                    f"Rejected: {name}"
                ),
            )

        file_path, original = _save_upload(upload)

        saved.append({"path": file_path, "name": original})

    try:

        loop = asyncio.get_event_loop()

        excel_file = await loop.run_in_executor(
            None,
            _run_batch_job,
            saved,
        )

        return FileResponse(
            path=excel_file,
            filename="BOQ_batch.xlsx",
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )

    except Exception as exc:

        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc)) from exc
