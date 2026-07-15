from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Subtitle:
    language: str
    url: str
    default: bool = False


@dataclass
class AudioTrack:
    language: str
    url: str | None = None


@dataclass
class StreamInfo:
    m3u8_url: str
    source_name: str = ""
    duration: str = ""
    audio_tracks: list[AudioTrack] = field(default_factory=list)
    subtitles: list[Subtitle] = field(default_factory=list)


@dataclass
class Episode:
    number: int
    title: str
    anime_slug: str
    url: str = ""


@dataclass
class Anime:
    slug: str
    title: str
    status: str = ""
    episode_count: int = 0
    cover_url: str = ""
    tags: list[str] = field(default_factory=list)
    synopsis: str = ""
    year: str = ""
    anime_type: str = ""
