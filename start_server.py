import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv" / "bin" / "python.exe"


def main() -> None:
    log = (ROOT / "server.log").open("a", encoding="utf-8")
    err = (ROOT / "server.err.log").open("a", encoding="utf-8")
    subprocess.Popen(
        [
            str(PYTHON),
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        cwd=ROOT,
        stdout=log,
        stderr=err,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    print("Smart Campus server starting at http://127.0.0.1:8000")


if __name__ == "__main__":
    main()

