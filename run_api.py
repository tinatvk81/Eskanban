import os
import subprocess
import sys
from pathlib import Path

api_dir = Path(__file__).resolve().parent / "apps" / "api"
os.chdir(api_dir)

# Apply database migrations before starting the API.
subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"],
    check=True,
)

# Start FastAPI.
os.execv(
    sys.executable,
    [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        os.environ.get("PORT", "8000"),
    ],
)