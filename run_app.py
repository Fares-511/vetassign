"""One-command launcher for VetAssign AI (Backend + Frontend + Browser).

Usage:
    Double-click `run_app.bat` on Windows, OR run:
        backend\\.venv\\Scripts\\python.exe run_app.py
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = "8000"
FRONTEND_HOST = "127.0.0.1"
FRONTEND_PORT = "5173"
FRONTEND_URL = f"http://{FRONTEND_HOST}:{FRONTEND_PORT}/"


def _find_backend_python() -> str:
    candidates = [
        BACKEND_DIR / ".venv" / "Scripts" / "python.exe",
        BACKEND_DIR / ".venv" / "bin" / "python",
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return sys.executable


def _build_frontend_env_and_npm() -> tuple[dict[str, str], str]:
    env = os.environ.copy()
    extra_node_dirs = [
        Path(r"D:\Node.js"),
        Path(r"C:\Program Files\nodejs"),
    ]
    path_parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    for d in extra_node_dirs:
        if d.is_dir() and str(d) not in path_parts:
            path_parts.insert(0, str(d))
    env["PATH"] = os.pathsep.join(path_parts)

    npm_bin = (
        shutil.which("npm.cmd", path=env["PATH"])
        if os.name == "nt"
        else shutil.which("npm", path=env["PATH"])
    )
    if not npm_bin:
        raise FileNotFoundError(
            "Could not find npm. Install Node.js or add your Node.js folder to PATH."
        )
    return env, npm_bin


def _terminate_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main() -> int:
    print("=" * 64)
    print("  VetAssign AI — Starting Backend & Frontend Servers")
    print("=" * 64)

    env_file = BACKEND_DIR / ".env"
    root_env_file = ROOT_DIR / ".env"
    if not env_file.is_file() and not root_env_file.is_file():
        print(
            "[Note] No .env file found yet. Copy backend/.env.example to backend/.env "
            "and add GEMINI_API_KEY or GROQ_API_KEY before generating assignments.\n"
        )

    py_bin = _find_backend_python()
    fe_env, npm_bin = _build_frontend_env_and_npm()

    backend_cmd = [
        py_bin,
        "-m",
        "uvicorn",
        "app.main:app",
        "--reload",
        "--host",
        BACKEND_HOST,
        "--port",
        BACKEND_PORT,
    ]
    frontend_cmd = [
        npm_bin,
        "run",
        "dev",
        "--",
        "--host",
        FRONTEND_HOST,
        "--port",
        FRONTEND_PORT,
    ]

    print(f"[Backend ] http://{BACKEND_HOST}:{BACKEND_PORT}  (Docs: /docs)")
    print(f"[Frontend] {FRONTEND_URL}")
    print("Press Ctrl+C in this window to stop both servers.\n")

    backend_proc = subprocess.Popen(backend_cmd, cwd=str(BACKEND_DIR))
    frontend_proc = subprocess.Popen(frontend_cmd, cwd=str(FRONTEND_DIR), env=fe_env)

    try:
        time.sleep(2.5)
        if backend_proc.poll() is None and frontend_proc.poll() is None:
            webbrowser.open(FRONTEND_URL)

        while True:
            b_rc = backend_proc.poll()
            f_rc = frontend_proc.poll()
            if b_rc is not None:
                print(f"\n[Backend] exited with code {b_rc}. Stopping frontend...")
                return b_rc
            if f_rc is not None:
                print(f"\n[Frontend] exited with code {f_rc}. Stopping backend...")
                return f_rc
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nShutting down VetAssign AI servers...")
        return 0
    finally:
        _terminate_tree(frontend_proc)
        _terminate_tree(backend_proc)
        print("Stopped cleanly.")


if __name__ == "__main__":
    raise SystemExit(main())
