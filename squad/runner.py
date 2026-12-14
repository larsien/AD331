"""Trusted container entrypoint. Generated sources arrive only on stdin."""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(dir="/tmp") as work:
    root = Path(work)
    sources = json.load(sys.stdin)
    for filename in ("solution.py", "test_solution.py"):
        (root / filename).write_text(sources[filename], encoding="utf-8")
    (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    os.chdir(root)
    # Replace this process so Docker reports pytest's exit status.
    os.execv(sys.executable, [
        sys.executable, "-B", "-m", "pytest", "-c", "pytest.ini", "--noconftest",
        "-p", "no:cacheprovider", "-v", "--color=no", "--tb=short", "test_solution.py",
    ])
