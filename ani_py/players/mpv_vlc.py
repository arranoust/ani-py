from __future__ import annotations

import shutil
import subprocess
import sys

from rich.console import Console

from ani_py.config import ANIZONE_URL

console = Console()


def _find_player(name: str) -> str | None:
    """Find player binary path, return None if not found."""
    return shutil.which(name)


def play_mpv(
    m3u8_url: str,
    title: str = "",
    subtitles: list[str] | None = None,
) -> None:
    """Play m3u8 stream using mpv."""
    mpv = _find_player("mpv")
    if not mpv:
        console.print("[red]mpv not found. Install mpv first.[/red]")
        sys.exit(1)

    cmd = [mpv]

    if title:
        cmd += [f"--force-media-title={title}"]

    cmd += [
        f"--referrer={ANIZONE_URL}",
        f"--http-header-fields=Referer: {ANIZONE_URL}/",
        m3u8_url,
    ]

    if subtitles:
        for sub in subtitles:
            cmd += ["--sub-file=" + sub]

    console.print("[cyan]Playing via mpv...[/cyan]")
    subprocess.run(cmd)


def play_vlc(
    m3u8_url: str,
    title: str = "",
    subtitles: list[str] | None = None,
) -> None:
    """Play m3u8 stream using VLC."""
    vlc = _find_player("vlc")
    if not vlc:
        console.print("[red]VLC not found. Install VLC first.[/red]")
        sys.exit(1)

    cmd = [vlc]

    if subtitles:
        for sub in subtitles:
            cmd += ["--sub-file=" + sub]

    cmd += [
        f"--http-referrer={ANIZONE_URL}/",
        m3u8_url,
    ]

    console.print("[cyan]Playing via VLC...[/cyan]")
    subprocess.run(cmd)


def play(
    m3u8_url: str,
    player: str = "mpv",
    title: str = "",
    subtitles: list[str] | None = None,
) -> None:
    """Play stream using specified player."""
    if player == "vlc":
        play_vlc(m3u8_url, title=title, subtitles=subtitles)
    else:
        play_mpv(m3u8_url, title=title, subtitles=subtitles)


def check_players() -> dict[str, bool]:
    """Check which players are available."""
    return {
        "mpv": _find_player("mpv") is not None,
        "vlc": _find_player("vlc") is not None,
    }
