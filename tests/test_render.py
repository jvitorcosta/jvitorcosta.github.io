import html as htmllib
import re
import tomllib
from pathlib import Path

import pytest

from homepage.content import Content, Job, PartyMember, StudyItem, StudySubtopic, StudyTopic
from homepage.model import Activity, Anime, Book, Film, LiveData, Repo, Song
from homepage.render import clip, render_home, safe_url

ROOT = Path(__file__).resolve().parents[1]
STRINGS = tomllib.loads((ROOT / "data" / "strings.toml").read_text(encoding="utf-8"))
GOODREADS = "https://www.goodreads.com/user/show/185113793-vitor-pinheiro"
LINKS = {
    "instagram": "", "github": "https://github.com/jvitorcosta",
    "linkedin": "https://www.linkedin.com/in/jvpro/", "email": "mailto:joaovpro17@gmail.com",
    "spotify": "", "letterboxd": "https://letterboxd.com/zubu/", "goodreads": GOODREADS,
    "strava": "", "myanimelist": "https://myanimelist.net/animelist/yulong17",
    "resume": "Vitor_Pinheiro_Resume.pdf",
}
SONG = Song("Taxi Lunar", "Geraldo Azevedo", "assets/live/c.jpg",
            "https://open.spotify.com/track/1", True)
FILM = Film("Hope", "2026", 3.5, True, "2026-11-05", "começa bem pra caramba",
            "assets/live/p.jpg", "https://letterboxd.com/zubu/film/hope/")
BOOK = Book("Can't Hurt Me", "David Goggins", "assets/live/b.jpg",
            "https://www.goodreads.com/book/1", 210, 366)
ANIME = Anime("Cyberpunk: Edgerunners", "assets/live/a.jpg",
              "https://myanimelist.net/anime/42310/Cyberpunk__Edgerunners", True, 1, 10, None, "2026-11-08")
ACTIVITY = Activity("Ride", "🚴", "Night Ride", 5.0, 25, "12.1 km/h · 3 PRs", "2026-11-04", "")


def esc(s: str) -> str:
    return htmllib.escape(s, quote=True)


def member(repo, tag="WRIST", url="", picture="", emoji=""):
    return PartyMember(repo=repo, tag=tag, picture=picture, name={"en": repo, "pt": repo},
                       blurb={"en": f"{repo} en", "pt": f"{repo} pt"}, url=url, emoji=emoji)


PARTY = [member("car-cyberdeck", "DAILY", emoji="🚗"),
         member("garmin-watchfaces", picture="https://x/w.jpg")]


def repo(name, description="plain words", homepage=""):
    return Repo(name, description, f"https://github.com/jvitorcosta/{name}", homepage, "2026-11-01")


REPOS = [repo("car-cyberdeck"), repo("garmin-watchfaces"),
         repo("solvedor", "my thesis", "https://solvedor.app"), repo("ask-vitor")]


def content(**kw):
    base = dict(strings=STRINGS, links=dict(LINKS), party=list(PARTY),
                jobs=[Job("Senior AI/ML Engineer", "Qubika", "Feb 2026", "Jul 2026"),
                      Job("AI/ML Software Engineer", "Nubank", "Sep 2022", "Jul 2026")],
                activity=ACTIVITY)
    base.update(kw)
    return Content(**base)


def live(**kw):
    base = dict(song=SONG, film=FILM, book=BOOK, activity=ACTIVITY, anime=ANIME)
    base.update(kw)
    return LiveData(**base)


def render(tmp_path, c=None, lv=None, repos=None):
    return render_home(c or content(), lv or live(), REPOS if repos is None else repos, tmp_path)


def section(html, start, end=None):
    """The box with id `start`, up to its closing tag (`end` is kept for older call sites)."""
    i = html.index(f'id="{start}"')
    return html[i:html.index("</section>", i)]


STUDY = [
    StudyTopic("agents", {"en": "Agentic systems & MCP", "pt": "Agentes e MCP"}, 38, True, "study", [
        StudySubtopic("Agent loops", 25, [StudyItem("E5 Agents", 50), StudyItem("ReAct", 0)]),
        StudySubtopic("Tools and MCP", 50, [StudyItem("Build an MCP server", 100), StudyItem("MCP vs API", 0)])]),
    StudyTopic("evals", {"en": "Evaluation", "pt": "Avaliação"}, 0, False, "study", [
        StudySubtopic("Judges", 0, [StudyItem("S6 Evaluation", 0)])]),
    StudyTopic("agent-labs", {"en": "Agent labs", "pt": "Laboratórios de agentes"}, 10, False, "lab", [
        StudySubtopic("MCP server", 10, [StudyItem("One tool", 10)])]),
]


def study_box(tmp_path, topics=STUDY):
    return section(render(tmp_path, content(study=topics, study_updated="2026-11-23")), "study")


def test_study_card_shows_only_the_current_topic_until_opened(tmp_path):
    box = study_box(tmp_path)
    head = box[:box.index('<div class="groups"')]
    assert "Agentic systems &amp; MCP" in head and "38%" in head
    assert "Evaluation" not in head and "Agent labs" not in head
    assert "Nov 23" in box and "23 nov" in box


def test_study_card_has_the_path_label_and_no_why_sentence(tmp_path):
    box = study_box(tmp_path)
    head = box[:box.index('<div class="groups"')]
    assert "AI Engineer / AI FDE path" in head
    assert "become a better" not in box and "melhor" not in box
    assert "as of" in box and "Nov 23" in box


def test_study_tree_groups_topics_and_labs_with_subtopics_and_concepts(tmp_path):
    box = study_box(tmp_path)
    tree = box[box.index('</svg>'):]  # the list under the map
    topics_at, labs_at = tree.index("Topics"), tree.index("Labs and practice")
    assert topics_at < tree.index("Evaluation") < labs_at < tree.index("Agent labs")
    for text in ("Agent loops", "Tools and MCP", "Judges", "MCP server", "E5 Agents",
                 "Build an MCP server", "S6 Evaluation", "One tool", "Avaliação"):
        assert text in tree
    assert tree.count('class="sub"') == 4
    assert tree.count('class="item done"') == 1 and tree.count('class="item part"') == 2
    assert tree.count('class="item todo"') == 3


def test_study_links_only_inside_the_section(tmp_path):
    box = study_box(tmp_path)
    hrefs = re.findall(r'href="([^"]*)"', box)
    assert hrefs and all(h.startswith("#study-") for h in hrefs)
    ids = set(re.findall(r'id="([^"]+)"', box))
    assert all(h[1:] in ids for h in hrefs)  # every square lands on a real topic


def test_study_map_is_an_svg_tree_with_one_square_per_topic(tmp_path):
    box = study_box(tmp_path)
    svg = box[box.index("<svg"):box.index("</svg>")]
    assert svg.count('class="sn') == 3 and svg.count('class="sn now"') == 1
    assert svg.count("<path") == 2 + 3  # root to Topics and Labs, then each group to its leaves
    assert "TOPICS" in svg and "LABS" in svg and "TÓPICOS" in svg
    assert "<span" not in svg  # a span would break out of the SVG when parsed as HTML
    assert 'aria-label="Agentic systems &amp; MCP, 38%"' in svg and "http" not in svg
    assert box.index("<svg") < box.index('class="gh"')  # the map leads, the list follows


def test_study_map_squares_are_44_px_tap_areas_on_a_phone(tmp_path):
    topics = [StudyTopic(str(n), {"en": f"T{n}", "pt": f"T{n}"}, 10, n == 0, "study", []) for n in range(5)]
    svg = study_box(tmp_path, topics + [StudyTopic("lab", {"en": "L", "pt": "L"}, 0, False, "lab", [])])
    view_w = float(re.search(r'viewBox="0 0 ([\d.]+) ', svg).group(1))
    hits = [(float(w), float(h)) for w, h in re.findall(r'class="hit"[^>]* width="([\d.]+)" height="([\d.]+)"', svg)]
    assert len(hits) == 6 and all(w >= 44 and h >= 44 for w, h in hits)
    # A phone's card is about 300 px wide: the drawing may not be wider than that, or it shrinks the squares.
    assert view_w <= 300
    # The two groups are stacked, so the Labs group sits below the Topics group.
    boxes = [int(y) for y in re.findall(r'class="gbox" x="[\d.]+" y="(\d+)" width="72"', svg)]
    assert boxes[1] > boxes[0] + 100


def test_study_map_fills_by_percent_and_never_hides_a_started_topic(tmp_path):
    topics = [StudyTopic("a", {"en": "A", "pt": "A"}, 100, False, "study", []),
              StudyTopic("b", {"en": "B", "pt": "B"}, 0, True, "study", []),
              StudyTopic("c", {"en": "C", "pt": "C"}, 2, False, "study", [])]
    svg = study_box(tmp_path, topics)
    heights = [int(h) for h in re.findall(r'class="fl"[^>]* height="(\d+)"', svg)]
    assert heights == [22, 0, 2]


def test_study_labels_name_their_bars(tmp_path):
    box = study_box(tmp_path)
    ids = re.findall(r'id="([^"]+)"', box)
    assert len(ids) == len(set(ids))
    for m in re.finditer(r'aria-labelledby="([^"]+)"', box):
        assert m.group(1) in ids


def test_study_without_labs_has_no_labs_group(tmp_path):
    box = study_box(tmp_path, STUDY[:2])
    assert "Labs and practice" not in box and "Topics" in box


def test_study_section_is_left_out_without_topics(tmp_path):
    assert 'id="study"' not in render(tmp_path, content())


def test_study_section_sits_after_projects(tmp_path):
    html = render(tmp_path, content(study=STUDY))
    assert html.index('id="pc-box"') < html.index('id="study"')


def test_sections_in_order(tmp_path):
    # Code order is the wide-screen order, left column first; phones move Lately up and Work to the end.
    html = render(tmp_path)
    idx = [html.index(f'id="{s}"') for s in ("trainer", "party", "work", "right-now", "pc-box")]
    assert "#party { order" not in (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
    assert idx == sorted(idx)
    assert html.startswith("<!doctype html>")
    assert '<html lang="en" class="pal-nu">' in html


def test_every_text_in_both_languages(tmp_path):
    html = render(tmp_path)
    for key in ("greeting", "intro", "right_now", "last_played", "watched", "reading", "moving",
                "party", "pc_box", "all_on_github", "work", "work_line", "footer"):
        for lang in ("en", "pt"):
            text = esc(STRINGS[lang][key])
            assert f'<span lang="{lang}">{text}</span>' in html, (lang, key)
    assert html.count('<span lang="en">') == html.count('<span lang="pt">')


def test_head(tmp_path):
    html = render(tmp_path)
    assert f"<title>{esc(STRINGS['en']['page_title'])}</title>" in html
    assert f'property="og:title" content="{esc(STRINGS["en"]["page_title"])}"' in html
    assert f'property="og:description" content="{esc(STRINGS["en"]["page_description"])}"' in html
    # Versioned so LinkedIn and other link previews refetch the image when it changes.
    assert re.search(r'property="og:image" content="https://jvitorcosta\.github\.io/og-image\.png\?v=[0-9a-f]{8}"', html)
    assert '<link rel="canonical" href="https://jvitorcosta.github.io/">' in html
    assert re.search(r'<link rel="stylesheet" href="assets/site\.css\?v=[0-9a-f]{8}">', html)
    assert re.search(r'<script src="assets/site\.js\?v=[0-9a-f]{8}" defer></script>', html)
    assert "fonts.googleapis.com" not in html and "fonts.gstatic.com" not in html
    ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', html).group(1)
    assert '"addressLocality": "Manaus"' in ld and '"addressCountry": "BR"' in ld
    assert "https://github.com/jvitorcosta" in ld and "instagram" not in ld


def test_palette_and_language_buttons(tmp_path):
    html = render(tmp_path)
    for p, label in (("night", "Mandarin"), ("nu", "Purpura")):
        assert f'<button type="button" data-palette="{p}" aria-label="{label}"' in html
    assert 'data-palette="pocket"' not in html
    assert ('<button type="button" data-lang-toggle aria-label="EN / PT, switch language">'
            '<span class="l-en">EN</span> / <span class="l-pt">PT</span></button>') in html


def test_profile_icons_link_to_profiles(tmp_path):
    html = render(tmp_path)
    assert 'href="https://letterboxd.com/zubu/"' in html
    assert f'href="{GOODREADS}"' in html


def test_rows_link_to_items(tmp_path):
    html = render(tmp_path)
    for url in (SONG.url, FILM.url, BOOK.url):
        assert f'<a class="row" href="{url}"' in html


def test_empty_links_are_not_rendered(tmp_path):
    html = render(tmp_path)
    assert 'alt="Instagram"' not in html
    assert 'href=""' not in html
    assert 'alt="GitHub"' in html


def test_missing_live_value_omits_row(tmp_path):
    html = render(tmp_path, lv=live(book=None, anime=None))
    assert esc(STRINGS["en"]["reading"]) not in html
    assert esc(BOOK.title) not in html
    assert 'class="hp"' not in html
    assert "<li></li>" not in html


def test_all_rows_missing_hides_the_box(tmp_path):
    html = render(tmp_path, lv=LiveData(None, None, None, None))
    # only the hidden Spotify shell is left, so the box stays hidden until JS fills it
    assert '<section class="box" id="right-now" hidden>' in html
    assert len(re.findall(r"<li[ >]", section(html, "right-now", "pc-box"))) == 1


def test_spotify_shell_when_no_song(tmp_path):
    html = render(tmp_path, lv=live(song=None))
    row = re.search(r'<li id="spotify-row"[^>]*>.*?</li>', html, re.S).group(0)
    head = row.split(">", 1)[0]
    assert " hidden" in head
    assert ('data-endpoint="https://spotify-now-playing-ashen-two.vercel.app/api/'
            'now-playing.json"') in head
    for field in ("cover", "title", "artist", "label", "badge"):
        assert f'data-field="{field}"' in row
    assert "src=" not in row.split('class="go"')[0]
    assert 'data-field="title"></span>' in row
    assert 'data-field="artist"></span>' in row
    assert '<section class="box" id="right-now">' in html


def test_spotify_row(tmp_path):
    html = render(tmp_path)
    row = re.search(r'<li id="spotify-row".*?</li>', html, re.S).group(0)
    assert ('data-endpoint="https://spotify-now-playing-ashen-two.vercel.app/api/'
            'now-playing.json"') in row
    for field in ("cover", "title", "artist", "label"):
        assert f'data-field="{field}"' in row
    assert f'<a class="row" href="{SONG.url}"' in row


def test_saved_song_never_renders_as_playing(tmp_path):
    # SONG.playing is True, but the build ran hours ago: only site.js's live fetch may say ON.
    html = render(tmp_path)
    row = re.search(r'<li id="spotify-row".*?</li>', html, re.S).group(0)
    assert 'data-playing="false"' in row and 'data-playing="true"' not in row
    assert '<span class="badge" data-field="badge" hidden>ON</span>' in row
    label = re.search(r'data-field="label">(.*?)</span></span>', row, re.S).group(0)
    assert esc(STRINGS["en"]["last_played"]) in label
    assert esc(STRINGS["en"]["listening"]) not in label


def test_spotify_row_says_last_played_when_not_playing(tmp_path):
    song = Song(SONG.title, SONG.artist, SONG.cover, SONG.url, False)
    html = render(tmp_path, lv=live(song=song))
    label = re.search(r'data-field="label">(.*?)</span></span>', html, re.S).group(0)
    assert esc(STRINGS["en"]["last_played"]) in label
    assert esc(STRINGS["pt"]["last_played"]) in label
    assert esc(STRINGS["en"]["listening"]) not in label
    assert 'data-playing="false"' in html


def test_progress_bar_width(tmp_path):
    html = render(tmp_path)
    assert "width:57%" in html


def test_anime_row_shows_episode_progress_after_the_film(tmp_path):
    html = render(tmp_path)
    row = html[html.index(ANIME.url) - 30:html.index("Can&#x27;t Hurt Me")]
    assert '<span lang="en">WATCHING</span><span lang="pt">ASSISTINDO</span>' in row
    assert '<span lang="en">ep 1 of 10</span><span lang="pt">ep 1 de 10</span>' in row
    assert "width:10%" in row and "Cyberpunk: Edgerunners" in row
    assert 'href="https://myanimelist.net/animelist/yulong17"' in row
    assert html.index(FILM.url) < html.index(ANIME.url) < html.index(BOOK.url)


def test_finished_anime_shows_my_score(tmp_path):
    anime = Anime("Death Note", "", "https://myanimelist.net/anime/1535", False, 37, 37, 9, "2026-11-07")
    html = render(tmp_path, lv=live(anime=anime))
    row = html[html.index(anime.url) - 30:html.index("Can&#x27;t Hurt Me")]
    assert '<span lang="en">FINISHED</span>' in row and "9/10" in row
    assert 'class="hp"' not in row and "ep 37" not in row


def test_airing_anime_without_episode_count_has_no_bar(tmp_path):
    anime = Anime("One Piece", "", "https://myanimelist.net/anime/21", True, 3, 0, None, "2026-11-07")
    html = render(tmp_path, lv=live(anime=anime, book=None))
    assert '<span lang="en">ep 3</span>' in html and 'class="hp"' not in html


def test_progress_bar_needs_both_numbers(tmp_path):
    book = Book(BOOK.title, BOOK.author, BOOK.cover, BOOK.url, None, 366)
    assert 'class="hp"' not in render(tmp_path, lv=live(book=book, anime=None))


def test_escapes_and_clips(tmp_path):
    title = 'Tom & Jerry <3 "Live"' + "x" * 80
    film = Film(title, "2026", None, False, "2026-11-05", "r" * 100, "p.jpg", "https://x/f")
    html = render(tmp_path, lv=live(film=film))
    assert "Tom &amp; Jerry &lt;3 &quot;Live&quot;" in html
    assert "<3" not in html
    clipped = clip(title, 80)
    assert len(clipped) == 80 and clipped.endswith("…")
    assert esc(clipped) in html
    assert "r" * 69 + "…" in html and "r" * 70 not in html


def test_clip_leaves_short_text():
    assert clip("short", 10) == "short"
    assert clip("", 10) == ""


def test_pc_box_excludes_party_and_shows_more(tmp_path):
    repos = [repo("car-cyberdeck"), repo("garmin-watchfaces")] + [repo(f"r{i}") for i in range(12)]
    box = section(render(tmp_path, repos=repos), "pc-box", "work")
    assert box.count('class="repo"') == 5
    assert ">r4<" in box and ">r5<" not in box
    assert "car-cyberdeck" not in box
    assert "+ 7 more" in box
    assert 'href="https://github.com/jvitorcosta?tab=repositories"' in box


def test_pc_box_without_extra_repos_has_no_more_row(tmp_path):
    box = section(render(tmp_path), "pc-box", "work")
    assert 'class="more"' not in box
    assert box.count('class="repo"') == 2


def test_pc_box_links_case_study_and_live_demo(tmp_path):
    _case_page(tmp_path, "solvedor")
    box = section(render(tmp_path), "pc-box", "work")
    assert 'href="blog/solvedor.html"' in box
    assert 'href="https://solvedor.app"' in box
    assert esc(STRINGS["en"]["try_it"]) in box
    assert 'href="https://github.com/jvitorcosta/ask-vitor"' in box
    assert "+ 0" not in box


def test_party_links(tmp_path):
    _case_page(tmp_path, "car-cyberdeck")
    party = section(render(tmp_path), "party", "right-now")
    assert '<a class="mon" href="blog/car-cyberdeck.html"' in party
    assert '<a class="mon" href="https://github.com/jvitorcosta/garmin-watchfaces"' in party
    assert "🚗" in party and 'src="https://x/w.jpg"' in party
    assert ">DAILY<" in party
    assert '<span lang="pt">car-cyberdeck pt</span>' in party


def test_missing_party_repo_is_skipped_with_warning(tmp_path, capsys):
    party = PARTY + [member("ghost"), member("explicit", url="https://example.com/e")]
    html = render(tmp_path, c=content(party=party))
    captured = capsys.readouterr()
    assert "::warning::party repo ghost not found" in captured.err
    assert captured.out == ""
    assert "explicit" not in captured.err
    assert "ghost" not in html
    assert 'href="https://example.com/e"' in html


def test_repo_without_description_shows_name_only(tmp_path):
    box = section(render(tmp_path, repos=[repo("bare", "")]), "pc-box", "work")
    row = re.search(r'<div class="repo">(.*?)</div>', box, re.S).group(1)
    assert re.fullmatch(r'\s*<a href="[^"]+"><b>bare</b></a>\s*', row), row


def test_repo_description_is_clipped(tmp_path):
    html = render(tmp_path, repos=[repo("long", "d" * 100)])
    assert "d" * 59 + "…" in html and "d" * 60 not in html


def test_no_map_or_coordinates(tmp_path):
    html = render(tmp_path).lower()
    for word in ("polyline", "latlng", "map_url", "summary_polyline", "start_latlng"):
        assert word not in html


def test_activity_without_url_is_not_a_link(tmp_path):
    html = render(tmp_path)
    assert '<div class="row">' in html
    assert "Night Ride · 5.0 km" in html
    assert "25 min" in html and "12.1 km/h · 3 PRs" in html


def test_activity_without_distance_shows_duration(tmp_path):
    act = Activity("WeightTraining", "🏋️", "Leg day", None, 50, "", "2026-11-03",
                   "https://www.strava.com/activities/1")
    html = render(tmp_path, lv=live(activity=act))
    assert '<a class="row"' not in html.split('id="party"')[0].split("Leg day")[0][-300:]
    assert "Leg day · 50 min" in html
    link = re.search(r'<a class="strava-link" href="([^"]+)">(.*?)</a>', html).groups()
    assert link[0] == "https://www.strava.com/activities/1"
    assert link[1] == '<span lang="en">View on Strava</span><span lang="pt">View on Strava</span>'
    assert "Leg day" not in link[1]


def test_activity_row_is_never_a_link_and_falls_back_to_profile(tmp_path):
    act = Activity("Run", "🏃", "Morning Run", 5.0, 30, "", "2026-11-03",
                   "https://www.strava.com/activities/2")
    html = render(tmp_path, lv=live(activity=act))
    row = html[html.index("Morning Run") - 400:html.index("Morning Run")]
    assert '<div class="row">' in row and '<a class="row"' not in row
    profile = "https://www.strava.com/athletes/1"
    html = render(tmp_path, c=content(links={**LINKS, "strava": profile}))
    assert f'<a class="strava-link" href="{profile}">' in html
    assert 'class="strava-link"' not in render(tmp_path)  # no url, no profile


def test_unsafe_urls_are_not_links(tmp_path):
    bad = "javascript:alert(1)"
    song = Song("S", "A", "c.jpg", bad, True)
    film = Film("F", "2026", None, False, "2026-11-05", "", "p.jpg", " JavaScript:alert(1)")
    party = PARTY + [member("evil", url=bad)]
    repos = REPOS + [Repo("x", "d", bad, bad, "")]
    links = {**LINKS, "letterboxd": "data:text/html,hi", "github": bad}
    html = render(tmp_path, c=content(party=party, links=links),
                  lv=live(song=song, film=film), repos=repos)
    assert "javascript:" not in html.lower()
    assert "data:text" not in html
    assert 'href=""' not in html


def test_safe_url():
    assert safe_url("https://x.y/z") == "https://x.y/z"
    assert safe_url("http://x.y") == "http://x.y"
    assert safe_url("mailto:a@b.c") == "mailto:a@b.c"
    assert safe_url("projects/a.html") == "projects/a.html"
    assert safe_url("assets/live/c.jpg") == "assets/live/c.jpg"
    for bad in ("javascript:alert(1)", "java	script:x", "data:x", "vbscript:x", "//evil.com", ""):
        assert safe_url(bad) == "", bad


def test_pc_box_hand_written_text(tmp_path):
    texts = {"ask-vitor": {"en": "a chatbot that only knows my CV", "pt": "um chatbot que só conhece meu CV"}}
    box = section(render(tmp_path, c=content(pc_box=texts)), "pc-box", "work")
    assert ('<span><span lang="en">a chatbot that only knows my CV</span>'
            '<span lang="pt">um chatbot que só conhece meu CV</span></span>') in box
    assert "<span>my thesis</span>" in box  # falls back to the GitHub description


def test_no_powered_by_strava(tmp_path):
    # The activity row is typed by hand, not fetched from Strava's API, so no API credit.
    assert "Powered by" not in render(tmp_path)


def test_work_section(tmp_path):
    work = section(render(tmp_path), "work")
    assert "Qubika · " in work and "Nubank · " in work
    assert 'href="https://www.linkedin.com/in/jvpro/"' in work


def test_no_external_image_sources(tmp_path):
    html = render(tmp_path, content(party=[member("car-cyberdeck", emoji="🚗")]))
    srcs = re.findall(r'src="([^"]*)"', html)
    assert srcs and not [s for s in srcs if re.match(r"(https?:)?//", s)]
    for icon in ("spotify", "letterboxd", "myanimelist", "goodreads", "strava"):
        assert re.search(rf'src="assets/icons/{icon}\.svg\?v=[0-9a-f]{{8}}"', html)


def test_language_toggle_label_contains_visible_text(tmp_path):
    html = render(tmp_path)
    m = re.search(r'data-lang-toggle aria-label="([^"]+)">(.*?)</button>', html)
    visible = re.sub(r"<[^>]+>", "", m.group(2))
    assert m.group(1).startswith(visible)  # WCAG 2.5.3: the name starts with the visible text


def test_vendored_icons_are_plain_svgs():
    for icon in ("spotify", "letterboxd", "myanimelist", "goodreads", "strava", "instagram", "github", "linkedin", "email"):
        svg = (ROOT / "assets" / "icons" / f"{icon}.svg").read_text(encoding="utf-8")
        assert svg.startswith("<svg") and "<script" not in svg and "href" not in svg


def _case_page(tmp_path, slug):
    """A project's intro post: the homepage links to it."""
    (tmp_path / "blog" / "posts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "blog" / "posts" / f"{slug}.md").write_text(
        "---\ntitle: T\ndate: 2026-01-01\nsummary: S\n---\n\nx\n", encoding="utf-8")


def test_pc_box_case_field_links_the_case_page_and_keeps_github_and_try(tmp_path):
    _case_page(tmp_path, "solvedor")
    texts = {"or-solver": {"en": "solves school maths", "pt": "resolve contas", "case": "solvedor"}}
    repos = [repo("or-solver", "desc", "https://solvedor.app")]
    box = section(render(tmp_path, c=content(pc_box=texts), repos=repos), "pc-box", "work")
    row = re.search(r'<div class="repo">(.*?)</div>', box, re.S).group(1)
    assert row.startswith('<a href="blog/solvedor.html"><b>or-solver</b><span>')
    assert 'href="https://github.com/jvitorcosta/or-solver"' in row
    assert 'href="https://solvedor.app"' in row


def test_pc_box_case_field_without_the_page_links_github(tmp_path):
    texts = {"or-solver": {"en": "a", "pt": "b", "case": "solvedor"}}
    box = section(render(tmp_path, c=content(pc_box=texts), repos=[repo("or-solver")]),
                  "pc-box", "work")
    assert "blog/solvedor.html" not in box
    assert box.count('href="https://github.com/jvitorcosta/or-solver"') == 1


def test_pc_box_case_field_must_be_a_plain_slug(tmp_path):
    _case_page(tmp_path, "solvedor")
    texts = {"or-solver": {"en": "a", "pt": "b", "case": "../solvedor"}}
    box = section(render(tmp_path, c=content(pc_box=texts), repos=[repo("or-solver")]),
                  "pc-box", "work")
    assert "blog/" not in box


def test_a_broken_intro_is_not_linked(tmp_path):
    _case_page(tmp_path, "solvedor")
    (tmp_path / "blog" / "posts" / "solvedor.md").write_text("no header\n", encoding="utf-8")
    assert "blog/solvedor.html" not in render(tmp_path)


def test_work_links_the_resume_case_page_when_it_exists(tmp_path):
    assert "resume-as-code" not in section(render(tmp_path), "work")
    _case_page(tmp_path, "resume-as-code")
    work = section(render(tmp_path), "work")
    assert ('<a href="blog/resume-as-code.html"><span lang="en">How my resume is built</span>'
            '<span lang="pt">Como meu currículo é feito</span> ›</a>') in work


def test_section_arrows_are_hidden_from_screen_readers(tmp_path):
    html = render(tmp_path)
    h2s = re.findall(r"<h2.*?</h2>", html, re.S)
    assert len(h2s) == 4
    for h2 in h2s:
        assert '<span aria-hidden="true">▶</span>' in h2
        assert "▶" not in h2.replace('<span aria-hidden="true">▶</span>', "")


def test_star_rating_has_a_text_alternative(tmp_path):
    row = section(render(tmp_path), "right-now", "pc-box")
    assert '<span aria-hidden="true">★★★½ ♥</span>' in row
    assert ('<span class="sr"><span lang="en">3.5 stars, liked</span>'
            '<span lang="pt">3,5 estrelas, curtiu</span></span>') in row


def test_star_text_variants(tmp_path):
    def sr(rating, liked):
        film = Film("F", "2026", rating, liked, "2026-11-05", "", "", "https://x/f")
        m = re.search(r'<span class="sr">(<span lang="en">[^<]*</span>'
                      r'<span lang="pt">[^<]*</span>)</span>', section(
                          render(tmp_path, lv=live(film=film)), "right-now", "pc-box")
                      .split("Letterboxd")[0].split("F</span>")[-1])
        return m.group(1) if m else ""

    assert sr(1.0, False) == '<span lang="en">1 star</span><span lang="pt">1 estrela</span>'
    assert sr(4.0, False) == '<span lang="en">4 stars</span><span lang="pt">4 estrelas</span>'
    assert sr(None, True) == '<span lang="en">liked</span><span lang="pt">curtiu</span>'
    assert sr(None, False) == ""


def test_palette_labels_follow_the_language(tmp_path):
    top = render(tmp_path).split("</header>")[0]
    assert 'role="group" aria-label="Colours" data-aria-en="Colours" data-aria-pt="Cores"' in top
    for en, pt in (("Mandarin", "Mandarim"), ("Purpura", "Púrpura")):
        assert f'aria-label="{en}" data-aria-en="{en}" data-aria-pt="{pt}"' in top


def test_skip_link_is_first_and_lands_on_the_trainer_card(tmp_path):
    html = render(tmp_path)
    body = html[html.index("<body>"):]
    assert body.startswith('<body>\n<a class="skip" href="#trainer">')
    assert "Skip to content" in body and "Pular para o conteúdo" in body
    assert html.index('class="skip"') < html.index('<header class="top">') < html.index('id="trainer"')


def test_footer_is_a_landmark_outside_main(tmp_path):
    html = render(tmp_path)
    assert html.index("</main>") < html.index('<footer class="foot">')
    assert html.index('<footer class="foot">') < html.index("</body>")


def test_early_palette_script_runs_before_the_stylesheet(tmp_path):
    head = render(tmp_path).split("</head>")[0]
    m = re.search(r"<script>(.*?)</script>", head, re.S)
    assert m and m.start() < head.index('<link rel="stylesheet" href="assets/site.css?v=')
    script = m.group(1)
    assert script.lstrip().startswith("try{") and "catch(e){}" in script
    assert 'localStorage.getItem("palette")' in script
    assert "/^(night|nu)$/" in script
    assert '"pal-"+p' in script and 'setAttribute("data-pal",p)' in script
    assert script.count("{") == script.count("}") and script.count("(") == script.count(")")


def test_early_script_also_applies_the_language(tmp_path):
    # A Portuguese visitor must not see English for a moment while site.js loads.
    script = re.search(r"<script>(.*?)</script>", render(tmp_path).split("</head>")[0], re.S).group(1)
    assert 'localStorage.getItem("lang")' in script
    assert "navigator.language" in script and "h.lang=" in script
    assert script.count("try{") == script.count("catch(e){}") == 2  # storage can throw on its own


def test_page_requests_no_third_party_fonts(tmp_path):
    html = render(tmp_path)
    assert "googleapis" not in html and "gstatic" not in html
    assert 'rel="preconnect"' not in html
    hosts = re.findall(r'(?:src|href)="(https?://[^"/]+)', html.split("</head>")[0])
    assert hosts == ["https://jvitorcosta.github.io"]  # canonical link only


def test_trainer_card_shows_the_pixel_avatar(tmp_path):
    html = render(tmp_path)
    assert '<img class="ava" src="assets/avatar.png" alt="" width="72" height="72">' in html
    assert '>V</div>' not in html


def test_trainer_card_shows_the_motto_once_in_spanish(tmp_path):
    # The motto is Spanish in both languages, so it is written once and read out as Spanish.
    html = render(tmp_path)
    assert html.count('<p class="motto" lang="es">') == 1
    assert "“Dios me prepara a fuego lento.”" in html


def test_tab_and_home_screen_icons(tmp_path):
    head = render(tmp_path).split("</head>")[0]
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in head
    # The .ico comes first, with its size, so older browsers and link scanners find a raster icon.
    assert head.index('<link rel="icon" href="favicon.ico" sizes="32x32">') < head.index('href="favicon.svg"')
    assert '<link rel="apple-touch-icon" href="apple-touch-icon.png">' in head


def test_asset_version_follows_the_file_content():
    # Phones kept old icons next to a new stylesheet; a content hash in the URL makes them refetch.
    import hashlib
    from homepage.markup import SITE_ROOT, versioned
    data = (SITE_ROOT / "assets" / "site.css").read_bytes()
    assert versioned("assets/site.css") == "assets/site.css?v=" + hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()[:8]


def test_trainer_card_shows_the_full_name_and_the_chinese_name(tmp_path):
    html = render(tmp_path)
    name = re.search(r'<h1 class="px name">(.*?)</h1>', html).group(1)
    assert name.count("VITOR PINHEIRO") == 2  # English and Portuguese spans
    # Written once, marked as Chinese so it is read out and drawn with a font that has the glyphs.
    assert name.count('<span class="zh" lang="zh-Hans">白玉龙</span>') == 1


def test_clip_cuts_at_a_word_boundary():
    review = "Interessante como só o carinho da casada acalma esse pilantra Dormi em pé"
    assert clip(review, 70) == "Interessante como só o carinho da casada acalma esse pilantra Dormi…"


def test_long_titles_wrap_instead_of_being_cut(tmp_path):
    title = "Can't Hurt Me: Master Your Mind and Defy the Odds"
    book = Book(title, BOOK.author, BOOK.cover, BOOK.url, 210, 366)
    assert esc(title) in render(tmp_path, lv=live(book=book))


@pytest.mark.parametrize("box, en, pt, zh", [
    ("party", "FAVORITES", "FAVORITOS", "最爱"),
    ("right-now", "LATELY", "ULTIMAMENTE", "最近"),
    ("pc-box", "PROJECTS", "PROJETOS", "项目"),
    ("work", "EXPERIENCE", "EXPERIÊNCIA", "经历"),
])
def test_section_headings_carry_a_chinese_subtitle(tmp_path, box, en, pt, zh):
    heading = re.search(r"<h2 .*?</h2>", section(render(tmp_path), box), re.S).group(0)
    assert f'<span lang="en">{en}</span><span lang="pt">{esc(pt)}</span>' in heading
    assert f'<span class="zh" lang="zh-Hans">{zh}</span>' in heading


def test_footer_names_every_source_and_the_real_cadence(tmp_path):
    foot = render(tmp_path).split('<footer class="foot">')[1]
    assert "Spotify, Letterboxd, MyAnimeList, Goodreads, Strava and GitHub" in foot
    assert "every 4 hours" in foot and "a cada 4 horas" in foot


def test_a_role_with_details_opens_and_keeps_its_summary(tmp_path):
    details = (("", ("Built <a thing> & shipped it.",)), ("Data platform", ("Cut landing time.",)))
    jobs = [Job("Senior AI/ML Engineer", "Qubika", "Feb 2026", "Jul 2026", details),
            Job("AI/ML Software Engineer", "Nubank", "Sep 2022", "Jul 2026")]
    work = section(render(tmp_path, c=content(jobs=jobs)), "work")
    assert work.count('<details class="job"') == 1  # a native disclosure, no JS
    assert '<details class="job" open>' not in work  # every role starts closed
    first, rest = work.split("</details></li>", 1)  # the end of the first role
    assert "<summary><b>Senior AI/ML Engineer</b>Qubika · " in first
    assert "<li>Built &lt;a thing&gt; &amp; shipped it.</li>" in first
    # a headed group is its own small disclosure with a count (closed here: it is not the first group)
    assert ('<details class="grp"><summary><span>Data platform</span><span class="n">1</span></summary>'
            "<ul><li>Cut landing time.</li></ul></details>") in first
    assert 'lang="en-US"' in first and 'lang="en"' not in first.split("</summary>")[1]
    assert "<li><b>AI/ML Software Engineer</b>Nubank" in rest  # no details: a plain row
    assert "Tap a role" in work and "Toque em um cargo" in work


def test_no_details_means_no_hint_and_no_disclosure(tmp_path):
    work = section(render(tmp_path), "work")
    assert "<details" not in work and "Tap a role" not in work


def test_work_lists_each_role_with_its_dates(tmp_path):
    work = section(render(tmp_path), "work")
    assert '<ol class="jobs">' in work
    assert "<b>Senior AI/ML Engineer</b>" in work
    assert ('Qubika · <span lang="en">Feb 2026 – Jul 2026</span>'
            '<span lang="pt">fev 2026 – jul 2026</span>') in work
    assert work.index("Qubika") < work.index("Nubank")


def test_palette_dots_have_a_visible_name(tmp_path):
    top = render(tmp_path).split('<header class="top">')[1].split("</header>")[0]
    assert 'title="Mandarin" data-title-en="Mandarin" data-title-pt="Mandarim"' in top


def test_pc_box_row_has_a_title_and_a_tag(tmp_path):
    texts = {"ask-vitor": {"en": "a", "pt": "b", "title_en": "Ask Vitor", "title_pt": "Pergunte ao Vitor",
                           "tag": "ai"}}
    box = section(render(tmp_path, c=content(pc_box=texts)), "pc-box", "work")
    assert ('<b><span lang="en">Ask Vitor</span><span lang="pt">Pergunte ao Vitor</span> '
            '<span class="tag"><span lang="en">AI</span><span lang="pt">IA</span></span></b>') in box
    assert "<b>solvedor</b>" in box  # no title: the repo name, no tag


def test_pinned_repos_lead_the_pc_box_in_file_order(tmp_path):
    texts = {"r9": {"en": "a", "pt": "b", "pin": "true"}, "r3": {"en": "a", "pt": "b", "pin": "true"}}
    repos = [repo(f"r{i}") for i in range(12)]
    box = section(render(tmp_path, c=content(pc_box=texts), repos=repos), "pc-box", "work")
    names = re.findall(r"<b>(r\d+)</b>", box)
    assert names[:3] == ["r9", "r3", "r0"] and len(names) == 5


def test_coursework_comes_after_the_other_unpinned_rows(tmp_path):
    texts = {"r0": {"en": "a", "pt": "b", "tag": "uni"}, "r1": {"en": "a", "pt": "b", "tag": "course"},
             "r2": {"en": "a", "pt": "b", "tag": "gadget"}}
    repos = [repo(f"r{i}") for i in range(4)]
    box = section(render(tmp_path, c=content(pc_box=texts), repos=repos), "pc-box", "work")
    assert re.findall(r"<b>(r\d)", box) == ["r2", "r3", "r0", "r1"]


def test_sections_sit_in_two_columns_and_phones_show_work_last(tmp_path):
    html = render(tmp_path)
    side = re.search(r'<div class="col side">(.*?)</div><!-- /side -->', html, re.S).group(1)
    assert 'id="trainer"' in side and 'id="party"' in side and 'id="work"' in side
    assert 'id="right-now"' not in side
    rest = html.split("<!-- /side -->")[1]
    for s in ("right-now", "pc-box"):
        assert f'id="{s}"' in rest
    css = (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
    phone = css[css.index("@media (max-width: 899px)"):]
    phone = phone[:phone.index("\n}")]
    assert ".col { display: contents; }" in phone and "#right-now { order: 1; }" in phone
    assert "position: sticky" not in css
    assert html.index('<div class="cols">') > html.index('<header class="top">')


def test_trainer_card_keeps_the_four_contact_buttons(tmp_path):
    # The resume lives in Experience, next to the jobs it describes.
    nav = re.search(r'<nav class="links">(.*?)</nav>', section(render(tmp_path), "trainer")).group(1)
    assert re.findall(r'href="([^"]+)"', nav) == [
        "https://github.com/jvitorcosta", "https://www.linkedin.com/in/jvpro/", "mailto:joaovpro17@gmail.com"]
    assert "Resume" not in nav and 'class="primary"' not in nav


def test_trainer_buttons_show_only_their_pixel_tile_and_keep_a_name(tmp_path):
    links = {**LINKS, "instagram": "https://www.instagram.com/joaovpi/"}
    nav = re.search(r'<nav class="links">(.*?)</nav>', section(render(tmp_path, c=content(links=links)), "trainer")).group(1)
    tiles = re.findall(r'<a href="[^"]+" title="(\w+)"><img src="assets/icons/(\w+)\.svg\?v=[0-9a-f]{8}" '
                       r'alt="(\w+)" width="40" height="40"></a>', nav)
    # No visible text: the image's alt names the link for screen readers, the title shows it on hover.
    assert tiles == [(n, n.lower(), n) for n in ("Instagram", "GitHub", "LinkedIn", "Email")]
    assert re.sub(r"<[^>]+>", "", nav) == ""
    assert not re.findall(r'<img[^>]*src="(?!assets/)', nav)


def test_experience_leads_its_buttons_with_the_resume(tmp_path):
    work = section(render(tmp_path), "work")
    row = re.search(r'<div class="links">(.*?)</div>', work).group(1)
    assert row == ('<a class="primary" href="Vitor_Pinheiro_Resume.pdf">'
                   '<span lang="en">Resume (PDF)</span><span lang="pt">Currículo (PDF)</span></a>'
                   '<a href="https://www.linkedin.com/in/jvpro/">LinkedIn ›</a>')
    assert work.index("</ol>") < work.index('class="primary"')


def test_experience_without_a_resume_link_keeps_linkedin_only(tmp_path):
    work = section(render(tmp_path, content(links=dict(LINKS, resume=""))), "work")
    assert 'class="primary"' not in work and "LinkedIn ›" in work


def test_trainer_card_shows_the_status_pill_after_the_motto(tmp_path):
    strings = {"en": dict(STRINGS["en"], status="Riding to work"), "pt": dict(STRINGS["pt"], status="Indo pedalando")}
    card = section(render(tmp_path, content(strings=strings)), "trainer")
    pill = ('<p class="status"><i aria-hidden="true"></i>'
            '<span lang="en">Riding to work</span><span lang="pt">Indo pedalando</span></p>')
    assert card.count(pill) == 1
    assert card.index('class="motto"') < card.index(pill) < card.index('<nav class="links">')


def test_no_status_hides_the_pill(tmp_path):
    strings = {lang: {k: v for k, v in s.items() if k != "status"} for lang, s in STRINGS.items()}
    assert 'class="status"' not in render(tmp_path, content(strings=strings))


def test_pill_line_is_short_in_both_languages():
    # It sits in a small pill, so it must stay short in both languages.
    assert STRINGS["en"]["status"] == "There is no tomorrow."
    assert STRINGS["pt"]["status"] == "Não existe amanhã."
    assert all(len(STRINGS[lang]["status"]) <= 30 for lang in ("en", "pt"))


def test_resume_pdf_is_published_with_the_site():
    pdf = ROOT / "Vitor_Pinheiro_Resume.pdf"
    assert pdf.is_file() and pdf.read_bytes()[:5] == b"%PDF-"
    links = tomllib.loads((ROOT / "data" / "links.toml").read_text(encoding="utf-8"))
    assert links["resume"] == "Vitor_Pinheiro_Resume.pdf"


def test_experience_line_is_about_problems_not_one_industry(tmp_path):
    work = section(render(tmp_path), "work")
    assert ('<span lang="en">5 years solving real problems with software and AI.</span>'
            '<span lang="pt">5 anos resolvendo problemas reais com software e IA.</span>') in work
    assert "banks" not in work and "bancos" not in work


ASK_API = "https://ask.example.workers.dev"


def ask_content(**links):
    return content(links={**LINKS, "ask_api": ASK_API, **links})


def test_no_ask_api_means_no_ask_markup(tmp_path):
    for links in ({}, {"ask_api": ""}):
        html = render(tmp_path, content(links={**LINKS, **links}))
        assert "data-ask-open" not in html and 'id="ask"' not in html and "ask.js" not in html


def test_ask_api_renders_button_section_and_script(tmp_path):
    html = render(tmp_path, ask_content())
    header = html[html.index('<header class="top">'):html.index("</header>")]
    assert header.index("data-ask-open") < header.index("data-lang-toggle")
    opener = ('data-ask-open hidden aria-controls="ask" aria-expanded="false">'
              '<span aria-hidden="true">▶</span> ')
    assert f'<button type="button" class="ask-open" {opener}' in header
    assert ">ASK ME<" in header and ">PERGUNTE<" in header
    nav = re.search(r'<nav class="links">(.*?)</nav>', section(html, "trainer")).group(1)
    assert nav.startswith(f'<button type="button" {opener}')
    assert ">TALK<" in nav and ">FALAR<" in nav
    # The ▶ is decoration in the markup, never part of the spoken label.
    for key in ("ask_open", "ask_talk"):
        assert "▶" not in STRINGS["en"][key] and "▶" not in STRINGS["pt"][key]
    assert html.index('id="trainer"') < html.index('id="ask"') < html.index('id="party"')
    ask = section(html, "ask")
    for hook in ('id="ask-title"', 'class="ask-answer"', 'aria-live="polite"', 'class="ask-sources"',
                 'class="ask-chips"', '<form class="ask-form"', 'maxlength="500"',
                 'class="ask-error"', 'role="alert"', 'href="site-privacy.html"'):
        assert hook in ask
    assert ask.count("data-ask-q") == 3
    assert re.search(r"<button[^>]*(?:hidden[^>]*data-ask-stop|data-ask-stop[^>]*hidden)", ask)
    from homepage.markup import versioned
    script = f'<script src="{versioned("assets/ask.js")}" defer></script>'
    assert html.index("</main>") < html.index(script) < html.index("</body>")


def test_ask_script_is_cache_busted(tmp_path):
    html = render(tmp_path, ask_content())
    assert re.search(r'<script src="assets/ask\.js\?v=[0-9a-f]{8}" defer></script>', html)


def test_ask_close_button_only_with_ask_api(tmp_path):
    assert "data-ask-close" not in render(tmp_path, content(links=LINKS))
    ask = section(render(tmp_path, ask_content()), "ask")
    button = re.search(r'<button type="button" class="ask-close" data-ask-close [^>]*>✕</button>', ask)
    assert button, "close button missing"
    tag = button.group(0)
    assert 'aria-label="Close"' in tag and 'data-aria-en="Close"' in tag and 'data-aria-pt="Fechar"' in tag
    # Shares a header row with the VITOR: title, before the answer.
    head = re.search(r'<div class="ask-head">(.*?)</div>', ask).group(1)
    assert 'id="ask-title"' in head and "data-ask-close" in head
    assert ask.index('class="ask-head"') < ask.index('class="ask-answer"')


def test_ask_send_button_has_a_name_in_both_languages(tmp_path):
    ask = section(render(tmp_path, ask_content()), "ask")
    tag = re.search(r'<button type="submit"[^>]*>A</button>', ask).group(0)
    # The name starts with the visible "A" (WCAG 2.5.3, label in name).
    assert 'aria-label="A: Send"' in tag and 'data-aria-en="A: Send"' in tag and 'data-aria-pt="A: Enviar"' in tag


def test_ask_section_starts_hidden_with_endpoint(tmp_path):
    html = render(tmp_path, ask_content(ask_api=ASK_API + "/"))
    tag = re.search(r'<section [^>]*id="ask"[^>]*>', html).group(0)
    assert " hidden" in tag and 'class="box ask"' in tag and 'aria-labelledby="ask-title"' in tag
    assert f'data-endpoint="{ASK_API}/ask/stream"' in tag
    assert re.search(r'<[^>]*class="ask-error"[^>]*hidden', section(html, "ask"))


def test_ask_strings_in_both_languages(tmp_path):
    keys = ("ask_open", "ask_talk", "ask_greeting", "ask_notice", "ask_placeholder", "ask_stop",
            "ask_fallback_hint", "ask_rate_limited", "ask_down", "ask_suggest", "ask_followups", "privacy_link",
            "ask_close", "ask_send", "ask_email", "footer_privacy")
    for key in keys:
        assert STRINGS["en"][key].strip() and STRINGS["pt"][key].strip() and STRINGS["en"][key] != STRINGS["pt"][key]
    assert len(STRINGS["en"]["ask_suggest"].split("|")) == len(STRINGS["pt"]["ask_suggest"].split("|")) == 3
    assert len(STRINGS["en"]["ask_followups"].split("|")) == len(STRINGS["pt"]["ask_followups"].split("|")) == 6
    html = render(tmp_path, ask_content())
    assert "Hi! I&#x27;m a bot that knows Vitor&#x27;s CV" in html
    assert "Oi! Sou um bot que conhece o currículo" in html
    assert "I need a short break. Try again in a minute." in html
    assert "Não consigo responder agora. Meu currículo está aqui." in html
    ask = section(html, "ask")
    assert 'data-followups-en="' in ask and 'data-followups-pt="' in ask
    assert 'data-ask-msg="fallback"' in ask and "mailto:joaovpro17@gmail.com" in ask
    assert "Vitor_Pinheiro_Resume.pdf" in ask
    fallback = re.search(r'<p data-ask-msg="fallback">.*?</p>', ask).group(0)
    assert '<span lang="en">Email</span><span lang="pt">E-mail</span> ›</a>' in fallback


def test_ask_api_must_be_https_or_local(tmp_path):
    for api in ("http://ask.example.com", "ask.example.com", "javascript:alert(1)", "ftp://x.dev",
                "https://", "http://localhost.evil.com"):
        html = render(tmp_path, ask_content(ask_api=api))
        assert 'id="ask"' not in html and "data-ask-open" not in html, api
    for api in ("https://ask.example.com", "http://localhost:8000", "http://127.0.0.1:8000"):
        html = render(tmp_path, ask_content(ask_api=api))
        assert f'data-endpoint="{api}/ask/stream"' in html, api


def test_ask_strings_are_escaped(tmp_path):
    en = {**STRINGS["en"], "ask_suggest": 'a<b>|"c"|d'}
    c = content(strings={**STRINGS, "en": en}, links={**LINKS, "ask_api": ASK_API})
    ask = section(render(tmp_path, c), "ask")
    assert "<b>" not in ask and "&lt;b&gt;" in ask


def test_footer_links_site_privacy_page(tmp_path):
    foot = render(tmp_path).split('<footer class="foot">')[1]
    assert '<a href="site-privacy.html">' in foot
    assert ">Privacy<" in foot and ">Privacidade<" in foot
    assert "How this works" not in foot  # that label belongs to the dialogue's notice


def test_site_privacy_page_exists():
    page = (ROOT / "site-privacy.html").read_text(encoding="utf-8")
    assert page.count('<div lang="en">') >= 1 and page.count('<div lang="pt">') >= 1
    for fact in ("90 days", "90 dias", "Upstash", "Anthropic", "Vercel", "GitHub Pages", "never saved in the question log"):
        assert fact in page
    for fact in ("kept only in memory, for at most an hour, to count questions per visitor",
                 "por no máximo uma hora, para contar perguntas por visitante",
                 "Anthropic processes the question under its own API data policy",
                 "A Anthropic trata a pergunta conforme a própria política de dados da API",
                 "(when it is turned on)", "(quando está ligado)"):
        assert fact in page
    assert "then dropped" not in page and "depois descartado" not in page
    links = tomllib.loads((ROOT / "data" / "links.toml").read_text(encoding="utf-8"))
    assert links["email"] in page
    assert "https://jvitorcosta.github.io/site-privacy.html" in (ROOT / "sitemap.xml").read_text(encoding="utf-8")


@pytest.mark.parametrize("distance", [0, 0.0, None])
def test_activity_with_zero_or_missing_distance_omits_it(tmp_path, distance):
    act = Activity("WeightTraining", "🏋️", "Leg day", distance, 50, "", "2026-11-03", "")
    html = render(tmp_path, lv=live(activity=act))
    assert "Leg day · 50 min" in html
    assert "0.0 km" not in html and "Leg day · 0" not in html


def test_site_privacy_page_headings_are_scoped_to_each_language():
    page = (ROOT / "site-privacy.html").read_text(encoding="utf-8")
    en = re.search(r'<div lang="en">(.*?)</div>', page, re.S).group(1)
    pt = re.search(r'<div lang="pt">(.*?)</div>', page, re.S).group(1)
    assert "<h1>Privacy of this site and Ask Vitor</h1>" in en
    assert "<h1>Privacidade deste site e do Ask Vitor</h1>" in pt
    assert re.findall(r"<h2>(.*?)</h2>", pt) == ["O site", "Ask Vitor"]
    assert "Privacidade" not in en and "Privacy of this site" not in pt


def test_footer_has_back_to_top_link(tmp_path):
    html = render(tmp_path)
    foot = html[html.index('<footer class="foot">'):html.index("</footer>")]
    link = re.search(r'<a href="#top"[^>]*>(.*?)</a>', foot)
    assert link, "footer has no back-to-top link"
    for lang in ("en", "pt"):
        assert f'<span lang="{lang}">{esc(STRINGS[lang]["back_to_top"])}</span>' in link.group(1)
    # With no element called "top", browsers scroll "#top" to the very top of the page.
    assert 'id="top"' not in html and 'name="top"' not in html


def test_palette_name_shows_next_to_the_dots(tmp_path):
    html = render(tmp_path)
    for key, en, pt in (("night", "Mandarin", "Mandarim"), ("nu", "Purpura", "Púrpura")):
        assert (f'<span class="pn pn-{key}"><span lang="en">{en}</span><span lang="pt">{pt}</span></span>') in html
    assert 'class="pname" aria-hidden="true"' in html


def test_theme_color_follows_the_palette(tmp_path):
    html = render(tmp_path)
    assert '<meta name="theme-color" content="#820ad1">' in html
    assert "#8f1d1d" in html  # the early script knows the Mandarin colour
    css = (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
    for key, colour in (("night", "#8f1d1d"), ("nu", "#820ad1")):
        assert f".pal-{key} {{ --bg:{colour};" in css  # same colour as the palette background


def test_every_role_starts_closed_and_the_hint_has_tap_and_click(tmp_path):
    details = (("", ("Did a thing.",)),)
    jobs = [Job("A", "Plain", "Jan 2026", "Feb 2026"),
            Job("B", "First", "Jan 2025", "Dec 2025", details),
            Job("C", "Second", "Jan 2024", "Dec 2024", details)]
    work = section(render(tmp_path, c=content(jobs=jobs)), "work")
    assert '<details class="job" open>' not in work and work.count('<details class="job"') == 2
    assert work.index("<summary><b>B</b>") < work.index("</details>") < work.index("<summary><b>C</b>")
    assert '<span class="tap">' in work and '<span class="click">' in work
    assert "Click a role to see what I did there." in work and "Clique em um cargo" in work


def test_the_first_headed_group_of_a_role_opens_and_the_rest_stay_closed(tmp_path):
    details = (("AI systems", ("One.", "Two.")), ("Data platform", ("Three.",)), ("Analytics", ("Four.",)))
    work = section(render(tmp_path, c=content(jobs=[Job("A", "Nubank", "Jan 2022", "Jan 2023", details)])), "work")
    assert work.count('<details class="grp"') == 3 and work.count('<details class="grp" open>') == 1
    assert work.index('<details class="grp" open>') < work.index("<span>Data platform</span>")
    assert '<span class="n">2</span>' in work  # the count of bullets in the first group


def test_a_row_stuck_for_days_says_when_its_source_last_answered(tmp_path):
    lv = live(updated={"film": "2026-11-24", "anime": "2026-11-23", "book": "2026-11-22",
                       "activity": "2026-11-21", "song": "2026-11-01"}, today="2026-11-27")
    box = section(render(tmp_path, lv=lv), "right-now")
    for en, pt in (("Updated Nov 24", "Atualizado em 24 nov"), ("Updated Nov 23", "Atualizado em 23 nov"),
                   ("Updated Nov 22", "Atualizado em 22 nov"), ("Updated Nov 21", "Atualizado em 21 nov")):
        assert f'<span class="upd"><span lang="en">{en}</span><span lang="pt">{pt}</span></span>' in box
    assert box.count('class="upd"') == 4  # the Spotify row is live in the browser, so it has none


def test_a_fresh_row_has_no_updated_line(tmp_path):
    lv = live(updated={"film": "2026-11-27", "anime": "2026-11-26", "book": "2026-11-25"}, today="2026-11-27")
    assert 'class="upd"' not in section(render(tmp_path, lv=lv), "right-now")


def test_a_row_without_a_known_fetch_date_has_no_updated_line(tmp_path):
    box = section(render(tmp_path, lv=live(updated={"film": "not a date"}, today="2026-11-27")), "right-now")
    assert 'class="upd"' not in box


def test_the_two_main_fonts_are_preloaded_before_the_stylesheet(tmp_path):
    html = render(tmp_path)
    links = re.findall(r'<link rel="preload" href="([^"]+)" as="font" type="font/woff2" crossorigin>', html)
    # The same URLs as in site.css (no ?v=), or the browser would download each font twice.
    assert links == ["assets/fonts/press-start-2p-latin.woff2", "assets/fonts/inter-latin.woff2"]
    css = (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
    for href in links:
        assert (ROOT / href).is_file() and f"url({href.removeprefix('assets/')})" in css
    assert html.index('rel="preload"') < html.index('rel="stylesheet"')


def test_every_generated_page_preloads_the_fonts_with_a_path_that_fits_it(tmp_path):
    from homepage.blog import parse_post
    from homepage.render import render_404, render_blog_index, render_blog_post
    from tests.test_blog import SAMPLE

    post = parse_post(SAMPLE, "sample-post")
    for html, prefix in ((render_blog_post(content(), post), "../"), (render_blog_index(content(), [post]), "../"),
                         (render_404(content()), "/")):
        assert html.count('rel="preload"') == 2
        assert f'<link rel="preload" href="{prefix}assets/fonts/inter-latin.woff2" as="font"' in html


def test_the_trainer_card_writes_the_addresses_out_for_paper():
    c = content()
    c.links.update({"email": "mailto:me@example.com", "linkedin": "https://www.linkedin.com/in/me/",
                    "github": "https://github.com/me"})
    html = render_home(c, live(), [], ROOT)
    assert ('<p class="print-only">me@example.com · linkedin.com/in/me · github.com/me · '
            'jvitorcosta.github.io</p>') in html
    c.links["email"] = ""
    assert '<p class="print-only">linkedin.com/in/me · ' in render_home(c, live(), [], ROOT)
