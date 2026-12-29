"""Builds Streamlit's login settings from environment variables, then starts the app."""
import json
import subprocess
import sys

from .settings import ROOT, env

keys = {"redirect_uri": env("REDIRECT_URI", "http://localhost:8501/oauth2callback"),
        "cookie_secret": env("COOKIE_SECRET"),
        "client_id": env("GOOGLE_CLIENT_ID"),
        "client_secret": env("GOOGLE_CLIENT_SECRET"),
        "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration"}
missing = [k for k, v in keys.items() if not v]
if missing:
    sys.exit(f"Login settings missing: {', '.join(missing)}")

folder = ROOT / ".streamlit"
folder.mkdir(exist_ok=True)
(folder / "secrets.toml").write_text(
    "[auth]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in keys.items()), encoding="utf-8")

sys.exit(subprocess.run([sys.executable, "-m", "streamlit", "run", "prod/ui.py",
                         "--server.port", env("PORT", "8501"), *sys.argv[1:]], cwd=ROOT).returncode)
