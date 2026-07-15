from __future__ import annotations

import subprocess
from pathlib import Path

from rich.console import Console

from ani_py.config import ANIZONE_URL
from ani_py.utils.http import get

console = Console()


def download_m3u8(url: str, output_path: str | Path, ffmpeg_path: str = "ffmpeg") -> Path:
    """Download an m3u8 stream to a local file using ffmpeg."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        ffmpeg_path,
        "-y",
        "-headers", f"Referer: {ANIZONE_URL}/\r\n",
        "-i", url,
        "-c", "copy",
        "-movflags", "+faststart",
        str(output_path),
    ]

    with console.status("[bold green]Downloading..."):
        result = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=600,
        )

    if result.returncode != 0:
        stderr = result.stderr.decode(errors="replace")
        raise RuntimeError(f"ffmpeg failed: {stderr[-500:]}")

    return output_path


def download_subtitle(url: str, output_path: str | Path) -> Path:
    """Download a subtitle file."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    resp = get(url)
    resp.raise_for_status()
    output_path.write_bytes(resp.content)
    return output_path
