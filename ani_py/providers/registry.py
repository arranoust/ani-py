"""Provider registry — maps provider names to their classes."""

from __future__ import annotations

from ani_py.config import load_config
from ani_py.core.provider import BaseProvider

PROVIDERS: dict[str, type[BaseProvider]] = {}


def _register() -> None:
    """Lazily register providers to avoid circular imports."""
    if not PROVIDERS:
        from ani_py.providers.anizone import AniZoneProvider

        PROVIDERS["anizone"] = AniZoneProvider


def get_provider(name: str | None = None) -> BaseProvider:
    """Return a provider instance by name. Falls back to config/default."""
    _register()
    if name is None:
        name = load_config()["provider"]
    cls = PROVIDERS.get(name)
    if not cls:
        available = ", ".join(sorted(PROVIDERS))
        raise ValueError(f"Unknown provider: {name!r}. Available: {available}")
    return cls()


def list_providers(default: str | None = None) -> dict[str, bool]:
    """Return {name: is_default} mapping."""
    _register()
    if default is None:
        default = load_config()["provider"]
    return {name: name == default for name in sorted(PROVIDERS)}
