"""
Runs the BOQ pipeline in a separate interpreter.
Single file: job_worker.py <path> <name> <meta.json>
Batch:      job_worker.py <manifest.json> <meta.json>
"""

import json
import sys
import traceback
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
UPLOAD_LOG = BACKEND / "uploads" / "last_job_error.txt"


def main() -> None:

    UPLOAD_LOG.parent.mkdir(parents=True, exist_ok=True)

    try:

        if len(sys.argv) == 3 and sys.argv[1].endswith(".json"):

            manifest_path = Path(sys.argv[1])
            meta_path = Path(sys.argv[2])

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            from utils.pipeline import run_batch_boq_pipeline

            excel_path = run_batch_boq_pipeline(manifest["files"])

        elif len(sys.argv) >= 4:

            file_path = sys.argv[1]
            filename = sys.argv[2]
            meta_path = Path(sys.argv[3])

            from utils.pipeline import run_boq_pipeline

            excel_path = run_boq_pipeline(file_path, filename)

        else:

            UPLOAD_LOG.write_text(
                "usage:\n"
                "  single: job_worker.py <path> <name> <meta.json>\n"
                "  batch:  job_worker.py <manifest.json> <meta.json>\n",
                encoding="utf-8",
            )
            sys.exit(2)

        meta_path.write_text(
            json.dumps({"excel_path": excel_path}),
            encoding="utf-8",
        )

    except Exception:

        UPLOAD_LOG.write_text(traceback.format_exc(), encoding="utf-8")
        sys.exit(1)


if __name__ == "__main__":
    main()
