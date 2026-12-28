"""Docker only: makes the C:\\ paths written in your code work on Linux, without editing it."""
import os
import re
import sys
from pathlib import Path

for source in ("mcp_client.py", "testmcp.py"):
    for path in re.findall(r'r"(C:\\[^"]+)"', Path(source).read_text(encoding="utf-8")):
        if path.endswith("python.exe"):
            link = Path(os.environ.get("LINK_BIN", "/usr/local/bin")) / path
            link.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
            link.chmod(0o755)
        else:
            link = Path(path)
            if not link.is_symlink():
                link.symlink_to(Path(path.split("\\")[-1]).resolve())
        print("linked", path)
