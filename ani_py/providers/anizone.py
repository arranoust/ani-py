from __future__ import annotations

import json
import re
import string
from difflib import SequenceMatcher

from bs4 import BeautifulSoup

from ani_py.config import ANIZONE_URL
from ani_py.core.models import Anime, AudioTrack, Episode, StreamInfo, Subtitle
from ani_py.core.provider import BaseProvider
from ani_py.utils.http import get


def _normalize(text: str) -> str:
    """Normalize text for fuzzy comparison: lowercase, strip punctuation, collapse whitespace."""
    text = text.lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text).strip()


def _make_subtitle_url(url: str) -> str:
    """Ensure a subtitle URL is absolute."""
    if url.startswith("//"):
        return f"https:{url}"
    if url.startswith("http"):
        return url
    return f"{ANIZONE_URL}{url}"


def _extract_json_from_xdata(xdata: str, key: str) -> dict[str, str]:
    """Extract a JSON.parse(...) dict from an x-data attribute by key name."""
    pattern = rf"{key}:\s*JSON\.parse\('(.+?)'\)"
    match = re.search(pattern, xdata)
    if not match:
        return {}
    try:
        json_str = match.group(1).encode("utf-8").decode("unicode_escape")
        return json.loads(json_str)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _get_preferred_title(titles: dict[str, str]) -> str:
    """Get preferred title from multilingual titles dict."""
    return titles.get("1") or titles.get("10") or titles.get("5") or next(
        iter(titles.values()), ""
    )


def _parse_meta_from_spans(spans: list) -> dict[str, str | int]:
    """Parse metadata (status, episode_count, year, anime_type) from a list of <span> tags."""
    result: dict[str, str | int] = {
        "status": "",
        "episode_count": 0,
        "anime_type": "",
        "year": "",
    }
    for span in spans:
        part = span.get_text(strip=True)
        if not part:
            continue
        if part in ("Ongoing", "Completed", "Hiatus", "Cancelled"):
            result["status"] = part
        elif "Eps" in part or "Episode" in part:
            try:
                result["episode_count"] = int(re.search(r"(\d+)", part).group(1))
            except (AttributeError, ValueError):
                pass
        elif part.isdigit() and len(part) == 4:
            result["year"] = part
        elif (
            not part[0].isdigit()
            and part not in ("Official Site", "Start Watching")
        ):
            result["anime_type"] = part
    return result


def _rank_results(results: list[Anime], query: str) -> list[Anime]:
    """Rank search results by relevance to query using fuzzy matching."""
    query_norm = _normalize(query)
    scored: list[tuple[int, Anime]] = []

    for anime in results:
        title_norm = _normalize(anime.title)
        if title_norm == query_norm:
            score = 100
        elif title_norm.startswith(query_norm):
            score = 90
        elif query_norm in title_norm:
            score = 80
        else:
            score = int(SequenceMatcher(None, query_norm, title_norm).ratio() * 80)
        scored.append((score, anime))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [a for _, a in scored]


class AniZoneProvider(BaseProvider):
    name = "anizone"

    def search(self, query: str) -> list[Anime]:
        results = self._search_query(query)

        if not results:
            words = [w for w in _normalize(query).split() if len(w) > 1]
            seen = {a.slug for a in results}
            for word in words:
                for anime in self._search_query(word):
                    if anime.slug not in seen:
                        results.append(anime)
                        seen.add(anime.slug)

        return _rank_results(results, query)

    def _search_query(self, query: str) -> list[Anime]:
        """Parse search results from a single query to anizone.to."""
        resp = get(f"{ANIZONE_URL}/anime", params={"search": query})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        results = []
        seen_slugs = set()

        for card in soup.select("div[x-data]"):
            xdata = card.get("x-data", "")
            if "anmTitles" not in xdata:
                continue

            slug_el = card.select_one("[wire\\:key^='a-']")
            if not slug_el:
                continue
            key = slug_el.get("wire:key", "")
            slug = key.removeprefix("a-").split("-")[0]
            if not slug or slug in seen_slugs:
                continue
            seen_slugs.add(slug)

            titles = _extract_json_from_xdata(xdata, "anmTitles")
            title = _get_preferred_title(titles) or slug

            meta_el = card.select_one(".text-xs.h-4.line-clamp-1")
            meta_spans = meta_el.select("span") if meta_el else []
            meta = _parse_meta_from_spans(meta_spans)

            tags = []
            for tag_el in card.select("a[href*='/tag/']"):
                tag_name = tag_el.get_text(strip=True)
                if tag_name:
                    tags.append(tag_name)

            cover_el = card.select_one("img[src*='/images/anime/']")
            cover_url = cover_el["src"] if cover_el and cover_el.get("src") else ""

            results.append(Anime(
                slug=slug,
                title=title,
                status=meta["status"],
                episode_count=meta["episode_count"],
                cover_url=cover_url,
                tags=tags,
                year=meta["year"],
                anime_type=meta["anime_type"],
            ))

        return results

    def get_anime_details(self, slug: str) -> Anime:
        resp = get(f"{ANIZONE_URL}/anime/{slug}")
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        title = slug
        title_tag = soup.select_one("title")
        if title_tag:
            raw = title_tag.get_text(strip=True)
            if " — " in raw:
                title = raw.split(" — ")[0].strip()
            elif raw:
                title = raw
        if title == slug:
            for el in soup.select("[x-data]"):
                xdata = el.get("x-data", "")
                if "anmTitles" in xdata:
                    titles = _extract_json_from_xdata(xdata, "anmTitles")
                    preferred = _get_preferred_title(titles)
                    if preferred:
                        title = preferred
                    break

        synopsis = ""
        synopsis_el = soup.select_one("div:has(> h3.sr-only)")
        if synopsis_el:
            h3 = synopsis_el.select_one("h3.sr-only")
            if h3:
                for sib in h3.find_next_siblings():
                    text = sib.get_text(strip=True)
                    if text:
                        synopsis = text
                        break

        meta_spans = soup.select(
            ".text-slate-100 span.inline-block, .text-slate-100 span[title]"
        )
        meta = _parse_meta_from_spans(meta_spans)

        tags = []
        for tag_el in soup.select("a[href*='/tag/']"):
            tag_name = tag_el.get("title") or tag_el.get_text(strip=True)
            if tag_name and tag_name not in ("Official Site",):
                tags.append(tag_name)

        cover_el = soup.select_one("img[src*='/images/anime/']")
        cover_url = cover_el["src"] if cover_el and cover_el.get("src") else ""

        return Anime(
            slug=slug,
            title=title,
            status=meta["status"],
            episode_count=meta["episode_count"],
            cover_url=cover_url,
            tags=tags,
            synopsis=synopsis,
            year=meta["year"],
            anime_type=meta["anime_type"],
        )

    def _get_max_pages(self, soup: BeautifulSoup) -> int:
        """Extract maxPages from x-data on the anime page."""
        for el in soup.select("[x-data]"):
            xdata = el.get("x-data", "")
            if "maxPages" in xdata:
                match = re.search(r"maxPages:\s*(\d+)", xdata)
                if match:
                    return int(match.group(1))
        return 1

    def _extract_episodes_from_page(self, soup: BeautifulSoup, slug: str) -> dict[int, str]:
        """Extract episode numbers and titles from a single page."""
        episodes: dict[int, str] = {}

        for el in soup.select("[x-data]"):
            xdata = el.get("x-data", "")
            if "epsTitles" not in xdata:
                continue

            titles = _extract_json_from_xdata(xdata, "epsTitles")
            ep_title = _get_preferred_title(titles)

            ep_link = el.select_one(f"a[href*='/anime/{slug}/']")
            if not ep_link:
                continue
            href = ep_link.get("href", "")
            match = re.search(rf"/anime/{re.escape(slug)}/(\d+)", href)
            if not match:
                continue

            ep_num = int(match.group(1))
            episodes[ep_num] = ep_title or f"Episode {ep_num}"

        return episodes

    def get_episodes(self, slug: str) -> list[Episode]:
        resp = get(f"{ANIZONE_URL}/anime/{slug}")
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        max_pages = self._get_max_pages(soup)
        all_episodes: dict[int, str] = {}

        page1_eps = self._extract_episodes_from_page(soup, slug)
        all_episodes.update(page1_eps)

        for page in range(2, max_pages + 1):
            page_resp = get(f"{ANIZONE_URL}/anime/{slug}", params={"page": page})
            page_resp.raise_for_status()
            page_soup = BeautifulSoup(page_resp.text, "html.parser")
            page_eps = self._extract_episodes_from_page(page_soup, slug)
            all_episodes.update(page_eps)

        episodes = [
            Episode(
                number=num,
                title=title,
                anime_slug=slug,
                url=f"{ANIZONE_URL}/anime/{slug}/{num}",
            )
            for num, title in all_episodes.items()
        ]
        episodes.sort(key=lambda e: e.number)
        return episodes

    def get_stream_info(self, slug: str, episode: int) -> StreamInfo:
        resp = get(f"{ANIZONE_URL}/anime/{slug}/{episode}")
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        m3u8_url = ""
        media_player = soup.select_one("media-player[src]")
        if media_player:
            m3u8_url = media_player.get("src", "")

        if not m3u8_url:
            for script in soup.select("script"):
                text = script.string or ""
                match = re.search(r'(https?://[^\s"\']+\.m3u8)', text)
                if match:
                    m3u8_url = match.group(1)
                    break

        source_name = ""
        duration = ""
        for btn in soup.select("button[disabled]"):
            text = btn.get_text(" ", strip=True)
            if "Source:" in text or "Duration:" in text:
                source_match = re.search(r"Source:\s*(\w+)", text)
                dur_match = re.search(r"Duration:\s*([\d:]+)", text)
                if source_match:
                    source_name = source_match.group(1)
                if dur_match:
                    duration = dur_match.group(1)

        subtitles = []
        for track in soup.select("track[data-type='ass'], track[data-type='srt']"):
            sub_url = track.get("src", "")
            if not sub_url:
                continue
            label = track.get("label", track.get("srclang", ""))
            default = track.get("default") is not None
            subtitles.append(Subtitle(
                language=label,
                url=_make_subtitle_url(sub_url),
                default=default,
            ))

        audio_tracks = []
        audio_divs = soup.select("div:has(> div:-soup-contains('Audio:'))")
        for div in audio_divs:
            for span in div.select("span"):
                text = span.get_text(strip=True)
                if text and text != "Audio:" and len(text) < 30:
                    audio_tracks.append(AudioTrack(language=text))

        return StreamInfo(
            m3u8_url=m3u8_url,
            source_name=source_name,
            duration=duration,
            subtitles=subtitles,
            audio_tracks=audio_tracks,
        )
