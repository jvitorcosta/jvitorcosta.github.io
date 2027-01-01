from dataclasses import replace
import json
import re
import shutil
from pathlib import Path

import pytest

from homepage.build import build, default_sources
from homepage.knowledge import NEVER_SHARE_PATTERNS
from homepage.model import Anime, Book, Film, Repo, Song
from homepage.state import load_state, save_state

ROOT = Path(__file__).resolve().parents[1]
POSTER = "https://a.ltrbxd.com/resized/poster.jpg"
COVER = "https://i.gr-assets.com/images/cover.jpg"
SONG_COVER = "https://i.scdn.co/image/abc"
PIC = "https://raw.githubusercontent.com/jvitorcosta/x/HEAD/p.png"
EXTERNAL = ("ltrbxd.com", "gr-assets.com", "scdn.co", "raw.githubusercontent.com")

FILM = Film("Hope", "2026", 3.5, True, "2026-11-05", "bom", POSTER, "https://letterboxd.com/zubu/film/hope/")
BOOK = Book("Can't Hurt Me", "David Goggins", COVER, "https://www.goodreads.com/book/1", 210, 366)
SONG = Song("Taxi Lunar", "Geraldo Azevedo", SONG_COVER, "https://open.spotify.com/track/1", False)
REPOS = [Repo("car-cyberdeck", "dash", "https://github.com/jvitorcosta/car-cyberdeck", "", "2026-11-01T00:00:00Z")]


def fake_get(url, headers=None):
    return b"img:" + url.encode()


def failing_get(url, headers=None):
    raise OSError("offline")


def boom():
    raise RuntimeError("layout changed")


def sources(**over):
    s = {"song": lambda: SONG, "film": lambda: FILM, "book": lambda: BOOK, "repos": lambda: REPOS}
    s.update(over)
    return s


@pytest.fixture
def site(tmp_path):
    # Skip a local, git-ignored state.json so it cannot leak into the build under test.
    shutil.copytree(ROOT / "data", tmp_path / "data", ignore=shutil.ignore_patterns("state.json"))
    shutil.copytree(ROOT / "assets", tmp_path / "assets")
    return tmp_path


def srcs(html):
    return re.findall(r'src="([^"]*)"', html)


def test_build_writes_index_and_state(site):
    index = build(site, sources(), get=fake_get)
    assert index == site / "index.html"
    html = index.read_text(encoding="utf-8")
    assert "Hope" in html and "Can&#x27;t Hurt Me" in html or "Hurt Me" in html
    state = load_state(site / "data" / "state.json")
    assert set(state) == {"song", "film", "book", "repos", "updated", "finished"}
    assert (site / "assets" / "live").is_dir()


def test_failing_source_keeps_previous_value(site, capsys):
    from homepage.model import to_dict
    save_state(site / "data" / "state.json", {"book": to_dict(BOOK)})
    build(site, sources(book=boom), get=fake_get)
    captured = capsys.readouterr()
    assert "Hurt Me" in (site / "index.html").read_text(encoding="utf-8")
    assert "::warning::book not updated: layout changed" in captured.err
    assert "::warning::" not in captured.out


def test_empty_repo_list_keeps_previous_repos(site, capsys):
    build(site, sources(), get=fake_get)
    before = load_state(site / "data" / "state.json")["repos"]
    build(site, sources(repos=lambda: []), get=fake_get)
    assert load_state(site / "data" / "state.json")["repos"] == before
    assert "::warning::repos not updated" in capsys.readouterr().err


def test_images_are_local(site):
    build(site, sources(), get=fake_get)
    html = (site / "index.html").read_text(encoding="utf-8")
    assert html.count("assets/live/") >= 3
    for s in srcs(html):
        assert not any(h in s for h in EXTERNAL), s
    assert len(list((site / "assets" / "live").iterdir())) >= 3


def test_failed_download_never_hotlinks(site):
    party = site / "data" / "party.toml"
    party.write_text(party.read_text(encoding="utf-8").replace(
        'picture = "assets/party/open-radars-manaus-map.svg"', 'picture = "%s"' % PIC, 1), encoding="utf-8")
    assert PIC in party.read_text(encoding="utf-8")
    build(site, sources(), get=failing_get)
    html = (site / "index.html").read_text(encoding="utf-8")
    for s in srcs(html):
        assert not any(h in s for h in EXTERNAL), s
    assert PIC not in html


def test_failed_download_keeps_cached_path_for_unchanged_item(site):
    build(site, sources(), get=fake_get)
    first = (site / "index.html").read_text(encoding="utf-8")
    build(site, sources(), get=failing_get)
    assert (site / "index.html").read_text(encoding="utf-8") == first


def test_unused_images_are_pruned(site):
    build(site, sources(), get=fake_get)
    before = set((site / "assets" / "live").iterdir())
    other = Film("Other", "2025", 4.0, False, "2026-11-06", "", "https://a.ltrbxd.com/other.jpg", "")
    build(site, sources(film=lambda: other), get=fake_get)
    after = set((site / "assets" / "live").iterdir())
    assert len(after) == len(before) and after != before


def test_second_build_is_byte_identical(site):
    build(site, sources(), get=fake_get)
    files = ("index.html", "data/state.json")
    first = {f: (site / f).read_bytes() for f in files}
    build(site, sources(), get=fake_get)
    assert {f: (site / f).read_bytes() for f in files} == first
    assert b"\r" not in first["index.html"] and first["data/state.json"].endswith(b"\n")


def test_missing_song_renders_shell(site):
    build(site, sources(song=lambda: None), get=fake_get)
    assert "data-field" in (site / "index.html").read_text(encoding="utf-8")


def test_image_warning_names_the_item(site, capsys):
    build(site, sources(), get=failing_get)
    err = capsys.readouterr().err
    assert "::warning::film poster image not cached: offline" in err
    assert "::warning::book cover image not cached: offline" in err


def test_source_quiet_for_a_week_is_reported(site, capsys, monkeypatch, tmp_path):
    # A scraper that breaks quietly keeps its last value; this is how anyone finds out.
    state_path = site / "data" / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    state["updated"] = {"book": "2026-10-26"}
    state_path.write_text(json.dumps(state), encoding="utf-8")
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    def boom():
        raise RuntimeError("page changed")

    build(site, sources(book=boom), get=fake_get, today="2026-11-05")
    assert "::warning::book has not updated for 10 days" in capsys.readouterr().err
    assert "| book | 2026-10-26 | 10 |" in summary.read_text(encoding="utf-8")


def test_no_summary_when_every_source_is_fresh(site, monkeypatch, tmp_path):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    build(site, sources(), get=fake_get, today="2026-11-05")
    assert not summary.exists()


def test_stale_sources_are_handed_to_the_alert_job(site, monkeypatch, tmp_path):
    # The workflow fails a job after the deploy when this output is set, so GitHub emails.
    state_path = site / "data" / "state.json"
    state_path.write_text(json.dumps({"updated": {"book": "2026-10-26", "film": "2026-10-20"}}), encoding="utf-8")
    output = tmp_path / "output.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    build(site, sources(book=boom, film=boom), get=fake_get, today="2026-11-05")
    assert output.read_text(encoding="utf-8") == "stale=film book\n"


def test_no_output_when_every_source_is_fresh(site, monkeypatch, tmp_path):
    output = tmp_path / "output.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    build(site, sources(), get=fake_get, today="2026-11-05")
    assert not output.exists()


STRAVA = __import__("homepage.model", fromlist=["Activity"]).Activity(
    "Ride", "🚴", "Lunch Ride", 11.9, 47, "15.3 km/h · 12 PRs", "2026-11-06",
    "https://www.strava.com/activities/1")


def test_strava_activity_replaces_the_hand_written_one(site):
    build(site, sources(activity=lambda: STRAVA), get=fake_get, today="2026-11-06")
    html = (site / "index.html").read_text(encoding="utf-8")
    assert "Lunch Ride · 11.9 km" in html and "Night Ride" not in html
    assert load_state(site / "data" / "state.json")["activity"]["title"] == "Lunch Ride"


def test_strava_down_keeps_the_last_strava_activity(site):
    build(site, sources(activity=lambda: STRAVA), get=fake_get)
    build(site, sources(activity=boom), get=fake_get)
    assert "Lunch Ride" in (site / "index.html").read_text(encoding="utf-8")


def test_strava_down_with_nothing_saved_falls_back_to_the_hand_written_row(site):
    build(site, sources(activity=boom), get=fake_get)
    assert "Night Ride" in (site / "index.html").read_text(encoding="utf-8")


def test_strava_is_only_used_when_its_secrets_are_set(monkeypatch):
    from homepage.build import default_sources
    for key in ("STRAVA_CLIENT_ID", "STRAVA_CLIENT_SECRET", "STRAVA_REFRESH_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    assert "activity" not in default_sources()
    monkeypatch.setenv("STRAVA_CLIENT_ID", "1")
    monkeypatch.setenv("STRAVA_CLIENT_SECRET", "s")
    monkeypatch.setenv("STRAVA_REFRESH_TOKEN", "r")
    assert "activity" in default_sources()


def test_build_writes_a_404_page_in_the_site_style(site):
    build(site, sources(), get=fake_get, today="2026-11-07")
    page = (site / "404.html").read_text(encoding="utf-8")
    assert re.search(r'href="/assets/site\.css\?v=[0-9a-f]{8}"', page)
    assert 'href="/"' in page
    assert '<meta name="robots" content="noindex">' in page
    assert "\r" not in page


ANIME = Anime("Cyberpunk: Edgerunners", "https://cdn.myanimelist.net/r/192x272/images/anime/1818/126435.jpg",
              "https://myanimelist.net/anime/42310", True, 1, 10, None, "2026-11-08")


def test_anime_row_with_a_local_cover(site):
    build(site, sources(anime=lambda: ANIME), get=fake_get)
    html = (site / "index.html").read_text(encoding="utf-8")
    assert "Cyberpunk: Edgerunners" in html and "cdn.myanimelist.net" not in html
    assert load_state(site / "data" / "state.json")["anime"]["title"] == "Cyberpunk: Edgerunners"


def test_failing_anime_source_keeps_the_last_one(site):
    build(site, sources(anime=lambda: ANIME), get=fake_get)
    build(site, sources(anime=boom), get=fake_get)
    assert "Cyberpunk: Edgerunners" in (site / "index.html").read_text(encoding="utf-8")


def test_default_sources_include_my_anime_list():
    assert "anime" in default_sources()


def test_build_writes_knowledge_json(site):
    build(site, sources(), get=fake_get, today="2026-11-12")
    path = site / "knowledge.json"
    first = path.read_bytes()
    data = json.loads(first)
    assert data["version"] == 1 and data["facts"]
    build(site, sources(), get=fake_get, today="2026-11-12")
    assert path.read_bytes() == first


def test_knowledge_json_holds_no_never_share_category(site):
    build(site, sources(), get=fake_get, today="2026-11-12")
    facts = json.loads((site / "knowledge.json").read_text(encoding="utf-8"))["facts"]
    assert facts
    for fact in facts:
        for pattern in NEVER_SHARE_PATTERNS:
            assert not pattern.search(fact["text"]), f"{fact['id']} matches {pattern.pattern}"


@pytest.mark.parametrize("leak", [
    "CPF 123.456.789-09", "call +55 92 99999-0000", "lives at Rua das Flores 123", "salary of R$ 20k/month",
    "heart rate 150", "ran at 165 bpm", "weighs 80 kg", "passport number",
])
def test_never_share_patterns_catch_known_leaks(leak):
    assert any(p.search(leak) for p in NEVER_SHARE_PATTERNS)


def test_build_writes_one_page_per_blog_post(site):
    posts = site / "blog" / "posts"
    posts.mkdir(parents=True)
    shutil.copy(ROOT / "tests" / "fixtures" / "blog" / "sample-post.md", posts / "sample-post.md")
    (posts / "broken.md").write_text("no header\n", encoding="utf-8")  # reported, not fatal
    build(site, sources(), get=fake_get)
    page = (site / "blog" / "sample-post.html").read_bytes().decode("utf-8")
    assert "A sample post for the tests" in page and "\r" not in page
    assert not (site / "blog" / "broken.html").exists()
    assert "sample-post.html" in (site / "blog" / "index.html").read_text(encoding="utf-8")
    assert "<id>https://jvitorcosta.github.io/blog/sample-post.html</id>" in (site / "blog" / "feed.xml").read_text(encoding="utf-8")
    assert 'href="blog/"' in (site / "index.html").read_text(encoding="utf-8")  # the BLOG link on the home page


def test_build_without_posts_writes_no_blog_folder(site):
    build(site, sources(), get=fake_get)
    assert not (site / "blog").exists()


def test_finished_book_keeps_the_day_it_was_first_seen(site):
    done = replace(BOOK, page=None, pages=None, finished=True, rating=4.5)
    state = site / "data" / "state.json"
    build(site, sources(book=lambda: done), get=fake_get, today="2026-12-01")
    build(site, sources(book=lambda: done), get=fake_get, today="2026-12-09")
    assert load_state(state)["book"]["date"] == "2026-12-01"
    html = (site / "index.html").read_text(encoding="utf-8")
    assert "READ" in html and "4,5" in html


def test_hand_written_finish_date_wins(site):
    done = replace(BOOK, finished=True, url="https://www.goodreads.com/book/show/7")
    (site / "data" / "books.toml").write_text('[finished]\n"7" = 2026-11-30\n', encoding="utf-8")
    build(site, sources(book=lambda: done), get=fake_get, today="2026-12-09")
    assert load_state(site / "data" / "state.json")["book"]["date"] == "2026-11-30"


DONE = replace(BOOK, page=None, pages=None, finished=True, date="")
NOW = Book("Jurassic Park", "Michael Crichton", COVER, "https://www.goodreads.com/book/show/2", None, None,
           percent=26, date="2026-12-05")


def _shown(site, progress, today):
    build(site, sources(book=lambda: DONE, progress=progress), get=fake_get, today=today)
    return load_state(site / "data" / "state.json")["book"]


def test_book_in_progress_replaces_the_finished_one(site):
    _shown(site, lambda: None, "2026-12-01")
    assert _shown(site, lambda: NOW, "2026-12-05")["title"] == "Jurassic Park"
    html = (site / "index.html").read_text(encoding="utf-8")
    assert "READING" in html and "26%" in html and "width:26%" in html


def test_progress_is_kept_when_it_drops_off_the_widget(site):
    _shown(site, lambda: None, "2026-12-01")
    _shown(site, lambda: NOW, "2026-12-05")
    assert _shown(site, lambda: None, "2026-12-09")["percent"] == 26
    assert _shown(site, boom, "2026-12-10")["percent"] == 26


def test_done_or_older_progress_leaves_the_finished_book_and_its_date(site):
    _shown(site, lambda: None, "2026-12-01")
    _shown(site, lambda: NOW, "2026-12-05")
    for over in (replace(NOW, percent=100), replace(NOW, date="2026-11-30"), replace(NOW, url=DONE.url)):
        shown = _shown(site, lambda: over, "2026-12-09")
        assert shown["finished"] and shown["date"] == "2026-12-01"
