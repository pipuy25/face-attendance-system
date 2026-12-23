"""Windows convenience launcher. Only installs into ml/.venv on a fresh machine."""

import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root.parent)
url = "http://127.0.0.1:8765/"


def ready():
    try:
        with urllib.request.urlopen(url, timeout=1) as r:
            return b"Face Lab" in r.read(1024)
    except OSError:
        return False


def launch():
    for _ in range(120):
        if ready():
            webbrowser.open(url)
            return
        time.sleep(1)


def install():
    env = root / ".venv"
    exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    stamp = env / ".face-requirements"
    digest = hashlib.sha256((root / "requirements.txt").read_bytes()).hexdigest()
    os.environ.setdefault("UV_LINK_MODE", "copy")
    uv = shutil.which("uv")
    if not exe.exists():
        if uv:
            subprocess.run([uv, "venv", "--python", "3.11", str(env)], check=True)
        else:
            if not (3, 11) <= sys.version_info[:2] <= (3, 12):
                sys.exit("Install Python 3.11 or 3.12, or install uv.")
            subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
    if not stamp.exists() or stamp.read_text() != digest:
        cmd = (
            [uv, "pip", "install", "--python", str(exe)]
            if uv
            else [str(exe), "-m", "pip", "install"]
        )
        subprocess.run(cmd + ["-r", "ml/requirements.txt"], check=True)
        stamp.write_text(digest)
    return exe


if __name__ == "__main__":
    if ready():
        webbrowser.open(url)
    else:
        exe = install()
        print("Face Lab: " + url + "   Stop: Ctrl+C", flush=True)
        threading.Thread(target=launch, daemon=True).start()
        sys.exit(subprocess.call([str(exe), "-m", "ml.demo"]))
