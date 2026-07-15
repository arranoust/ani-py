from __future__ import annotations

from abc import ABC, abstractmethod

from ani_py.core.models import Anime, Episode, StreamInfo


class BaseProvider(ABC):
    """Abstract base class for anime providers."""

    name: str = "base"

    @abstractmethod
    def search(self, query: str) -> list[Anime]:
        """Search for anime by query."""

    @abstractmethod
    def get_anime_details(self, slug: str) -> Anime:
        """Get detailed info about an anime."""

    @abstractmethod
    def get_episodes(self, slug: str) -> list[Episode]:
        """Get list of episodes for an anime."""

    @abstractmethod
    def get_stream_info(self, slug: str, episode: int) -> StreamInfo:
        """Get streaming URL and metadata for an episode."""
