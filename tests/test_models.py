from ani_py.core.models import Anime, AudioTrack, Episode, StreamInfo, Subtitle


def test_anime_creation():
    anime = Anime(slug="naruto", title="Naruto")
    assert anime.slug == "naruto"
    assert anime.title == "Naruto"
    assert anime.status == ""
    assert anime.episode_count == 0


def test_episode_creation():
    ep = Episode(number=1, title="Enter: Naruto Uzumaki!", anime_slug="naruto")
    assert ep.number == 1
    assert ep.anime_slug == "naruto"


def test_subtitle_creation():
    sub = Subtitle(language="English", url="https://example.com/sub.srt", default=True)
    assert sub.language == "English"
    assert sub.default is True


def test_audio_track_creation():
    track = AudioTrack(language="Japanese")
    assert track.language == "Japanese"
    assert track.url is None


def test_stream_info_defaults():
    stream = StreamInfo(m3u8_url="https://example.com/stream.m3u8")
    assert stream.source_name == ""
    assert stream.subtitles == []
    assert stream.audio_tracks == []
