from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import click
import questionary
from rich.console import Console
from rich.table import Table

from ani_py import __version__
from ani_py.config import load_config, save_config
from ani_py.core.models import Anime, StreamInfo, Subtitle
from ani_py.players.mpv_vlc import check_players
from ani_py.players.mpv_vlc import play as play_stream
from ani_py.providers.registry import get_provider, list_providers
from ani_py.utils.download import download_m3u8, download_subtitle

console = Console()


def _get_provider(ctx: click.Context) -> object:
    """Get the provider instance from click context."""
    return ctx.obj["provider"]


def _safe_questionary(func, *args, **kwargs):
    """Run a questionary function with error handling for non-TTY environments."""
    try:
        question = func(*args, **kwargs)
        return question.ask()
    except (EOFError, KeyboardInterrupt):
        console.print("\n[red]Interactive mode requires a terminal.[/red]")
        return None


def _print_anime_table(animes: list[Anime]) -> None:
    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Title", max_width=40)
    table.add_column("Eps", justify="center", width=6)
    table.add_column("Status", width=10)
    table.add_column("Year", width=5)
    table.add_column("Type", width=10)

    for i, a in enumerate(animes, 1):
        table.add_row(
            str(i),
            a.title,
            str(a.episode_count) if a.episode_count else "-",
            a.status or "-",
            a.year or "-",
            a.anime_type or "-",
        )

    console.print(table)


def _select_anime(results: list[Anime]) -> Anime | None:
    """Let user select an anime from search results."""
    choices = [f"{i}. {a.title}" for i, a in enumerate(results, 1)]
    selected = _safe_questionary(questionary.select, "Select anime:", choices=choices)
    if not selected:
        return None
    idx = int(selected.split(".")[0]) - 1
    return results[idx]


def _show_anime_details(anime: Anime, provider: object) -> Anime:
    """Load and display anime details. Returns the detailed Anime object."""
    with console.status("[bold green]Loading details..."):
        details = provider.get_anime_details(anime.slug)

    console.print(f"\n[bold]{details.title}[/bold]")
    if details.status:
        console.print(f"  Status: {details.status}")
    if details.episode_count:
        console.print(f"  Episodes: {details.episode_count}")
    if details.year:
        console.print(f"  Year: {details.year}")
    if details.anime_type:
        console.print(f"  Type: {details.anime_type}")
    if details.tags:
        console.print(f"  Tags: {', '.join(details.tags[:8])}")
    if details.synopsis:
        syn = details.synopsis[:300]
        if len(details.synopsis) > 300:
            syn += "..."
        console.print(f"\n  {syn}")

    return details


def _select_episode(anime: Anime, provider: object) -> int | None:
    """Let user select an episode for the given anime."""
    with console.status("[bold green]Loading episodes..."):
        episodes = provider.get_episodes(anime.slug)

    if not episodes:
        console.print("[yellow]No episodes found.[/yellow]")
        return None

    console.print(f"\n[bold]{anime.title}[/bold] — {len(episodes)} episodes")

    choices = [f"{ep.number}. {ep.title}" for ep in episodes]
    choices.append("Enter episode number manually")

    selected = _safe_questionary(
        questionary.select, "Select episode:", choices=choices
    )
    if not selected:
        return None

    if "Enter episode number" in selected:
        ep_input = _safe_questionary(questionary.text, "Episode number:")
        try:
            return int(ep_input)
        except (ValueError, TypeError):
            return None

    return int(selected.split(".")[0])


def _select_player() -> str:
    """Let user select a media player."""
    players = check_players()
    available = [p for p, ok in players.items() if ok]

    if not available:
        console.print("[red]No supported player found (mpv/vlc).[/red]")
        sys.exit(1)

    if len(available) == 1:
        return available[0]

    result = _safe_questionary(questionary.select, "Player:", choices=available)
    return result or "mpv"


def _select_subtitle(subtitles: list[Subtitle]) -> str | None:
    """Let user select a subtitle from available tracks. Returns subtitle URL or None."""
    if not subtitles:
        console.print("[dim]No subtitles available.[/dim]")
        return None

    choices = ["No subtitle"] + [sub.language for sub in subtitles]

    selected = _safe_questionary(questionary.select, "Subtitle:", choices=choices)
    if not selected or selected == "No subtitle":
        return None

    idx = choices.index(selected) - 1
    return subtitles[idx].url


def _match_subtitle(subtitles: list[Subtitle], lang: str) -> str | None:
    """Match a subtitle by language string (fuzzy, case-insensitive). Returns URL or None."""
    lang_lower = lang.lower()
    for sub in subtitles:
        if lang_lower in sub.language.lower():
            return sub.url
    return None


def _do_play(
    anime: Anime,
    episode: int,
    player: str,
    stream: StreamInfo,
    subtitle_url: str | None = None,
) -> None:
    """Play an episode using a pre-fetched StreamInfo."""
    if not stream.m3u8_url:
        console.print("[red]Could not find stream URL.[/red]")
        sys.exit(1)

    title = f"{anime.title} - Episode {episode}"

    sub_files = []
    if subtitle_url:
        ext = subtitle_url.rsplit(".", 1)[-1] if "." in subtitle_url else "ass"
        tmp = Path(tempfile.mktemp(suffix=f".{ext}"))
        download_subtitle(subtitle_url, tmp)
        sub_files.append(str(tmp))

    play_stream(stream.m3u8_url, player=player, title=title, subtitles=sub_files or None)


def _do_download(
    anime: Anime,
    episode: int,
    output_dir: str,
    stream: StreamInfo,
    subtitle_url: str | None = None,
) -> None:
    """Download an episode using a pre-fetched StreamInfo."""
    if not stream.m3u8_url:
        console.print("[red]Could not find stream URL.[/red]")
        sys.exit(1)

    safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in anime.title)
    filename = f"{safe_title} - E{episode:03d}.mp4"
    output_path = Path(output_dir) / filename

    console.print(f"[cyan]Downloading to {output_path}...[/cyan]")
    download_m3u8(stream.m3u8_url, output_path)
    console.print(f"[green]Saved to {output_path}[/green]")

    if subtitle_url:
        ext = subtitle_url.rsplit(".", 1)[-1] if "." in subtitle_url else "ass"
        sub_path = Path(output_dir) / f"{safe_title} - E{episode:03d}.sub.{ext}"
        try:
            download_subtitle(subtitle_url, sub_path)
            console.print(f"[dim]Subtitle saved: {sub_path}[/dim]")
        except Exception as e:
            console.print(f"[yellow]Subtitle download failed: {e}[/yellow]")


def _flow_after_search(results: list[Anime], provider: object) -> None:
    """Shared interactive flow: select anime -> details -> episode -> play/download."""
    anime = _select_anime(results)
    if not anime:
        return

    details = _show_anime_details(anime, provider)

    episode = _select_episode(details, provider)
    if not episode:
        return

    action = _safe_questionary(
        questionary.select, "Action:", choices=["Play", "Download", "Cancel"]
    )

    if action in ("Play", "Download"):
        with console.status("[bold green]Fetching stream info..."):
            stream = provider.get_stream_info(details.slug, episode)

        subtitle_url = _select_subtitle(stream.subtitles)

        if action == "Play":
            player = _select_player()
            _do_play(details, episode, player, stream, subtitle_url=subtitle_url)
        elif action == "Download":
            output_dir = _safe_questionary(
                questionary.text, "Output directory:", default="."
            ) or "."
            _do_download(details, episode, output_dir, stream, subtitle_url=subtitle_url)


@click.group(invoke_without_command=True)
@click.option(
    "--provider",
    "provider_name",
    default=None,
    help="Anime provider to use (default: from config or anizone).",
)
@click.version_option(__version__, prog_name="ani-py")
@click.pass_context
def main(ctx: click.Context, provider_name: str | None) -> None:
    """ani-py -- Browse and watch anime from terminal."""
    ctx.ensure_object(dict)
    try:
        ctx.obj["provider"] = get_provider(provider_name)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        sys.exit(1)
    if ctx.invoked_subcommand is None:
        _interactive_mode(ctx)


def _interactive_mode(ctx: click.Context) -> None:
    provider = _get_provider(ctx)
    console.print("[bold cyan]ani-py[/bold cyan] -- Browse and watch anime\n")

    query = _safe_questionary(questionary.text, "Search anime:")
    if not query:
        return

    with console.status("[bold green]Searching..."):
        results = provider.search(query)

    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return

    _print_anime_table(results)
    _flow_after_search(results, provider)


@main.command()
@click.argument("query")
@click.pass_context
def search(ctx: click.Context, query: str) -> None:
    """Search for anime and pick one to play/download."""
    provider = _get_provider(ctx)
    with console.status("[bold green]Searching..."):
        results = provider.search(query)

    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return

    _print_anime_table(results)
    _flow_after_search(results, provider)


@main.command("play")
@click.argument("query")
@click.option("-e", "--episode", type=int, default=1, help="Episode number")
@click.option("-p", "--player", type=click.Choice(["mpv", "vlc"]), default="mpv", help="Player")
@click.option("--sub", "subtitle_lang", type=str, default=None, help="Subtitle language")
@click.pass_context
def play_cmd(
    ctx: click.Context, query: str, episode: int, player: str, subtitle_lang: str | None
) -> None:
    """Search and play anime directly."""
    provider = _get_provider(ctx)
    with console.status("[bold green]Searching..."):
        results = provider.search(query)

    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return

    anime = results[0]
    console.print(f"[cyan]Playing: {anime.title}[/cyan]")

    with console.status("[bold green]Fetching stream info..."):
        stream = provider.get_stream_info(anime.slug, episode)

    subtitle_url = None
    if subtitle_lang:
        subtitle_url = _match_subtitle(stream.subtitles, subtitle_lang)
        if not subtitle_url and stream.subtitles:
            console.print("[yellow]Subtitle not found. Available:[/yellow]")
            for sub in stream.subtitles:
                console.print(f"  - {sub.language}")
            sys.exit(1)

    _do_play(anime, episode, player, stream, subtitle_url=subtitle_url)


@main.command("download")
@click.argument("query")
@click.option("-e", "--episode", type=int, default=1, help="Episode number")
@click.option("-o", "--output", type=str, default=".", help="Output directory")
@click.option("--sub", "subtitle_lang", type=str, default=None, help="Subtitle language")
@click.pass_context
def download_cmd(
    ctx: click.Context,
    query: str,
    episode: int,
    output: str,
    subtitle_lang: str | None,
) -> None:
    """Search and download anime episode directly."""
    provider = _get_provider(ctx)
    with console.status("[bold green]Searching..."):
        results = provider.search(query)

    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return

    anime = results[0]
    console.print(f"[cyan]Downloading: {anime.title}[/cyan]")

    with console.status("[bold green]Fetching stream info..."):
        stream = provider.get_stream_info(anime.slug, episode)

    subtitle_url = None
    if subtitle_lang:
        subtitle_url = _match_subtitle(stream.subtitles, subtitle_lang)
        if not subtitle_url and stream.subtitles:
            console.print("[yellow]Subtitle not found. Available:[/yellow]")
            for sub in stream.subtitles:
                console.print(f"  - {sub.language}")
            sys.exit(1)

    _do_download(anime, episode, output, stream, subtitle_url=subtitle_url)


@main.command()
@click.argument("query")
@click.pass_context
def info(ctx: click.Context, query: str) -> None:
    """Show anime info."""
    provider = _get_provider(ctx)
    with console.status("[bold green]Searching..."):
        results = provider.search(query)

    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return

    anime = results[0]
    with console.status("[bold green]Loading details..."):
        details = provider.get_anime_details(anime.slug)

    console.print(f"\n[bold]{details.title}[/bold]")
    if details.status:
        console.print(f"  Status: {details.status}")
    if details.episode_count:
        console.print(f"  Episodes: {details.episode_count}")
    if details.year:
        console.print(f"  Year: {details.year}")
    if details.anime_type:
        console.print(f"  Type: {details.anime_type}")
    if details.tags:
        console.print(f"  Tags: {', '.join(details.tags)}")
    if details.synopsis:
        console.print(f"\n  {details.synopsis}")


@main.command()
def providers() -> None:
    """List available providers and show current default."""
    config = load_config()
    default = config["provider"]
    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Provider", min_width=15)
    table.add_column("Default", justify="center", width=8)

    for name, is_default in list_providers(default).items():
        table.add_row(name, "*" if is_default else "")

    console.print(table)
    console.print(f"\n[dim]Current default: {default}[/dim]")
    console.print("[dim]Config file: ~/.config/ani-py/config.toml[/dim]")


@main.command("set-default")
@click.argument("name")
def set_default(name: str) -> None:
    """Set the default provider (saved to config file)."""
    available = list_providers()
    if name not in available:
        console.print(f"[red]Unknown provider: {name!r}[/red]")
        console.print(f"Available: {', '.join(sorted(available))}")
        sys.exit(1)
    save_config("provider", name)
    console.print(f"[green]Default provider set to: {name}[/green]")
