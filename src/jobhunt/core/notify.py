"""A Windows toast notification for the daily run (M9). Never raises.

On Windows, runs scripts/notify.ps1 (ported from the old pipeline: plain
PowerShell and the WinRT toast API, no extra module). Elsewhere it does nothing.
The text is yours to read on your own screen; it holds counts and short
reasons, never answers or résumé content.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def toast(root: Path, title: str, body: str = "") -> bool:
    """Show it; True if PowerShell reported success."""
    script = root / "scripts" / "notify.ps1"
    if os.name != "nt" or not script.exists():
        return False
    try:
        done = subprocess.run(  # noqa: S603 - fixed program, our own script, no shell
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
             "-Title", title[:120], "-Body", body[:400]],
            capture_output=True, timeout=30, check=False,
        )  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0
