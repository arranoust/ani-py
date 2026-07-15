"""Centralized configuration constants and config file handling."""

from __future__ import annotations

from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore[no-redef]

ANIZONE_URL = "https://anizone.to"

CONFIG_DIR = Path.home() / ".config" / "ani-py"
CONFIG_FILE = CONFIG_DIR / "config.toml"

DEFAULTS: dict[str, str] = {
    "provider": "anizone",
    "player": "mpv",
}


def load_config() -> dict[str, str]:
    """Load config from ~/.config/ani-py/config.toml, merge with defaults."""
    config = DEFAULTS.copy()
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "rb") as f:
                user_config = tomllib.load(f)
            config.update(user_config.get("default", {}))
        except (tomllib.TOMLDecodeError, OSError):
            pass
    return config


def save_config(key: str, value: str) -> None:
    """Save a key-value pair to the config file, preserving other keys."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    config = load_config()
    config[key] = value
    lines = ["[default]"]
    for k, v in config.items():
        lines.append(f'{k} = "{v}"')
    CONFIG_FILE.write_text("\n".join(lines) + "\n")
