# ani-py

CLI tool to browse, stream, and download anime from your terminal.

## Features

- Search anime with fuzzy matching
- Stream episodes with **mpv** or **VLC**
- Download episodes via ffmpeg
- Subtitle selection (shows available tracks)
- Interactive mode — just type `ani-py`
- Multi-provider support (extensible)

## Requirements

- Python 3.10+
- [mpv](https://mpv.io/) or [VLC](https://www.videolan.org/) installed
- [ffmpeg](https://ffmpeg.org/) (for downloads)

## Installation

### Via pipx (recommended)

```bash
# Install pipx (if not installed)
# Arch Linux
sudo pacman -S python-pipx

# macOS
brew install pipx

# Other
pip install --user pipx

# Install ani-py
pipx install git+https://github.com/arranoust/ani-py.git
```

### From source

```bash
git clone https://github.com/arranoust/ani-py.git
cd ani-py
pipx install .
```

## Usage

### Interactive mode

```bash
ani-py
```

This launches a guided flow: search -> pick anime -> pick episode -> play/download.

### Direct commands

```bash
# Search and play
ani-py play "naruto" -e 1

# Play with specific player
ani-py play "naruto" -e 1 -p vlc

# Play with subtitles
ani-py play "naruto" -e 1 --sub "English"

# Download
ani-py download "naruto" -e 1 -o ~/anime

# Show anime info
ani-py info "naruto"

# Search and pick interactively
ani-py search "one piece"
```

### All commands

| Command | Description |
|---------|-------------|
| `ani-py` | Interactive mode |
| `ani-py search <query>` | Search and select interactively |
| `ani-py play <query>` | Stream episode directly |
| `ani-py download <query>` | Download episode |
| `ani-py info <query>` | Show anime details |
| `ani-py providers` | List available providers |
| `ani-py set-default <name>` | Set default provider |

### Global options

```
--provider NAME    Use a specific provider (overrides config default)
--version          Show version
-h, --help         Show help
```

### Per-command options

```
play:
  -e, --episode   Episode number (default: 1)
  -p, --player    Player to use: mpv or vlc (default: mpv)
  --sub           Subtitle language (e.g. "English")

download:
  -e, --episode   Episode number (default: 1)
  -o, --output    Output directory (default: .)
  --sub           Subtitle language
```

## Providers

Default provider: `anizone`

### List available providers

```bash
ani-py providers
```

### Use a specific provider

```bash
ani-py --provider myprovider play "naruto"
```

### Add your own provider

1. Create `ani_py/providers/myprovider.py`:

```python
from ani_py.core.provider import BaseProvider
from ani_py.core.models import Anime, Episode, StreamInfo

class MyProvider(BaseProvider):
    name = "myprovider"

    def search(self, query: str) -> list[Anime]:
        # Implement search logic
        ...

    def get_anime_details(self, slug: str) -> Anime:
        # Implement details logic
        ...

    def get_episodes(self, slug: str) -> list[Episode]:
        # Implement episodes logic
        ...

    def get_stream_info(self, slug: str, episode: int) -> StreamInfo:
        # Implement stream extraction logic
        ...
```

2. Register in `ani_py/providers/registry.py`:

```python
def _register() -> None:
    if not PROVIDERS:
        from ani_py.providers.anizone import AniZoneProvider
        from ani_py.providers.myprovider import MyProvider

        PROVIDERS["anizone"] = AniZoneProvider
        PROVIDERS["myprovider"] = MyProvider
```

3. Done! Use it with `ani-py --provider myprovider`.

## Configuration

Config file: `~/.config/ani-py/config.toml`

### Config file format

```toml
[default]
provider = "anizone"
player = "mpv"
```

### Set defaults

```bash
# Set default provider
ani-py set-default myprovider
```

### Priority order

1. CLI flag `--provider` (highest)
2. Config file
3. Built-in default (`anizone`)

## Example

```
$ ani-py play "naruto" -e 1 --sub "English"
Playing: Naruto
Playing via mpv...
  Video  --vid=3  (h264 1440x1080 23.976 fps)
  Audio  --aid=1  (aac 2ch 48000 Hz) [default]
  Subs   --sid=1  'subtitle.srt' (subrip) [external]
```

## Development

```bash
# Clone
git clone https://github.com/arranoust/ani-py.git
cd ani-py

# Setup
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check .
```

## Uninstall

```bash
pipx uninstall ani-py
```

## License

[GPL-3.0](LICENSE)
