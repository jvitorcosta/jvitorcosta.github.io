"""The live rows of the Right now box: Spotify, Letterboxd, MyAnimeList, Goodreads, Strava."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from homepage.markup import ARROW, Page, clip, esc, safe_url
from homepage.model import Activity, Anime, Book, Film, LiveData, Song

SPOTIFY_ENDPOINT = "https://spotify-now-playing-ashen-two.vercel.app/api/now-playing.json"


def _row(url: str, inner: str) -> str:
    url = safe_url(url)
    if url:
        return f'<a class="row" href="{esc(url)}">{inner}</a>'
    return f'<div class="row">{inner}</div>'


def _thumb(src: str, tall: bool = False, field: str = "") -> str:
    attrs = f' data-field="{field}"' if field else ""
    src = safe_url(src)
    if not src and not field:
        return ""
    src_attr = f' src="{esc(src)}"' if src else ""
    cls = "th tall" if tall else "th"
    h = 66 if tall else 46
    return f'<img class="{cls}"{attrs}{src_attr} alt="" width="46" height="{h}" loading="lazy">'


def _song(p: Page, song: Song | None) -> str:
    """Spotify row. Without a saved song it is a hidden, empty shell that site.js fills.

    The saved song is hours old by the time anyone reads the page, so it always renders as
    "last played"; only site.js's live fetch may switch the row to playing (ON, bars).
    """
    shell = song is None
    song = Song("", "", "", "", False) if shell else replace(song, playing=False)
    label_key = "listening" if song.playing else "last_played"
    s = p.c.strings
    labels = " ".join(
        f'data-{key.replace("_", "-")}-{lang}="{esc(s[lang][key])}"'
        for key in ("listening", "last_played") for lang in ("en", "pt")
    )
    hidden = "" if song.playing else " hidden"
    body = (
        f'<span class="k px" data-field="label">{"" if shell else p.t(label_key)}</span>'
        f'<span class="t"><span data-field="title">{esc(song.title)}</span>'
        f' <span class="badge" data-field="badge"{hidden}>ON</span></span>'
        f'<span data-field="artist">{esc(song.artist)}</span>'
    )
    inner = _thumb(song.cover, field="cover") + f'<div class="body">{body}</div>'
    playing = "true" if song.playing else "false"
    row = f'<a class="row">{inner}</a>' if shell else _row(song.url, inner)
    return (f'<li id="spotify-row"{" hidden" if shell else ""} data-endpoint="{SPOTIFY_ENDPOINT}" '
            f'data-playing="{playing}" {labels}>{row}{p.go("spotify")}</li>')


def _stars(rating: float | None) -> str:
    if rating is None:
        return ""
    whole = int(rating)
    return "★" * whole + ("½" if rating - whole >= 0.5 else "")


def _marks_text(rating: float | None, liked: bool) -> dict[str, str]:
    """What the star and heart glyphs say, for screen readers ("3.5 stars, liked")."""
    words = {"en": [], "pt": []}
    if rating is not None:
        n = f"{rating:g}"
        one = rating == 1
        words["en"].append(f"{n} star" + ("" if one else "s"))
        words["pt"].append(f"{n.replace('.', ',')} estrela" + ("" if one else "s"))
    if liked:
        words["en"].append("liked")
        words["pt"].append("curtiu")
    return {lang: ", ".join(w) for lang, w in words.items()}


def _film(p: Page, film: Film, updated: str = "") -> str:
    year = f" ({esc(film.year)})" if film.year else ""
    glyphs = " ".join(m for m in (_stars(film.rating), "♥" if film.liked else "") if m)
    marks = (f'<span aria-hidden="true">{glyphs}</span>'
             f'<span class="sr">{p.both(_marks_text(film.rating, film.liked))}</span>'
             if glyphs else "")
    detail = " · ".join(m for m in (marks, p.date(film.watched)) if m)
    review = (f'<br><i class="review">“{esc(clip(film.review, 70))}”</i>'
              if film.review else "")
    body = (f'<span class="k px">{p.t("watched")}</span>'
            f'<span class="t">{esc(clip(film.title, 80))}{year}</span>{detail}{review}{p.updated(updated)}')
    inner = _thumb(film.poster, tall=True) + f'<div class="body">{body}</div>'
    return f"<li>{_row(film.url, inner)}{p.go('letterboxd')}</li>"


def _anime(p: Page, anime: Anime, updated: str = "") -> str:
    """What I'm watching, with episode progress; else the last one I finished, with my score."""
    bar = ""
    if not anime.watching:
        detail = (f'<span aria-hidden="true">★</span> {anime.score}/10 · ' if anime.score else "")
        detail += p.date(anime.date)
    elif anime.episodes:
        detail = p.t("ep_of", ep=anime.episode, eps=anime.episodes)
        bar = f'<div class="hp"><i style="width:{round(100 * anime.episode / anime.episodes)}%"></i></div>'
    else:
        detail = p.t("ep", ep=anime.episode)
    body = (f'<span class="k px">{p.t("anime_watching" if anime.watching else "watched")}</span>'
            f'<span class="t">{esc(clip(anime.title, 80))}</span>{detail}{bar}{p.updated(updated)}')
    inner = _thumb(anime.cover, tall=True) + f'<div class="body">{body}</div>'
    return f"<li>{_row(anime.url, inner)}{p.go('myanimelist')}</li>"


def _bar(percent: int) -> str:
    return f'<div class="hp"><i style="width:{percent}%"></i></div>'


def _book(p: Page, book: Book, updated: str = "") -> str:
    detail = esc(book.author)
    bar = ""
    if book.page is not None and book.pages:
        detail += " · " + p.t("page_of", page=book.page, pages=book.pages)
        bar = _bar(round(100 * book.page / book.pages))
    elif book.percent is not None:
        detail += f" · {book.percent}%"
        bar = _bar(book.percent)
    if book.rating:
        n = f"{book.rating:g}"
        detail += f' · <span aria-hidden="true">★</span> {p.both({"en": n, "pt": n.replace(".", ",")})}/5'
    if book.date:
        detail += " · " + p.date(book.date)
    body = (f'<span class="k px">{p.t("read" if book.finished else "reading")}</span>'
            f'<span class="t">{esc(clip(book.title, 80))}</span>{detail}{bar}{p.updated(updated)}')
    inner = _thumb(book.cover, tall=True) + f'<div class="body">{body}</div>'
    return f"<li>{_row(book.url, inner)}{p.go('goodreads')}</li>"


def _duration(minutes: int) -> str:
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60}h{minutes % 60:02d}"


def _activity(p: Page, act: Activity, updated: str = "") -> str:
    if act.distance_km:  # 0 or missing means no distance (weights, boxing): show the duration
        headline = f"{act.title} · {act.distance_km:.1f} km"
        parts = [esc(_duration(act.moving_min))]
    else:
        headline = f"{act.title} · {_duration(act.moving_min)}"
        parts = []
    if act.detail:
        parts.append(esc(act.detail))
    when = p.date(act.date)
    if when:
        parts.append(when)
    # Strava brand rule: a link to Strava data must read "View on Strava", in every language.
    link = safe_url(act.url) or safe_url(p.c.links.get("strava", ""))
    view = (f'<a class="strava-link" href="{esc(link)}">'
            f'{p.both({"en": "View on Strava", "pt": "View on Strava"})}</a>' if link else "")
    body = (f'<span class="k px">{p.t("moving")}</span>'
            f'<span class="t">{esc(headline)}</span>{" · ".join(parts)}{view}{p.updated(updated)}')
    inner = (f'<div class="stv" aria-hidden="true">{esc(act.emoji)}</div>'
             f'<div class="body">{body}</div>')
    return f'<li><div class="row">{inner}</div>{p.go("strava")}</li>'


QUIET_DAYS = 3  # a source this many days behind is stuck, not just between refreshes


def _stuck_since(live: LiveData, name: str) -> str:
    """The row's last good day when it is old enough to be worth saying, else ""."""
    day = live.updated.get(name, "")
    try:
        quiet = (date.fromisoformat(live.today) - date.fromisoformat(day)).days
    except (TypeError, ValueError):
        return ""
    return day if quiet >= QUIET_DAYS else ""


def right_now(p: Page, live: LiveData) -> str:
    # A row that has been stuck for days says since when; a fresh one needs no date.
    others = [
        render(p, value, _stuck_since(live, name))
        for render, value, name in ((_film, live.film, "film"), (_anime, live.anime, "anime"),
                                    (_book, live.book, "book"), (_activity, live.activity, "activity"))
        if value is not None
    ]
    # Hidden while only the empty Spotify shell is in it; site.js reveals it after a fetch.
    hidden = " hidden" if live.song is None and not others else ""
    rows = [_song(p, live.song)] + others
    return (f'<section class="box" id="right-now"{hidden}>'
            f'<h2 class="h px"><span>{ARROW}{p.t("right_now")}'
            f'<span class="cursor" aria-hidden="true">_</span>{p.zh("right_now")}</span></h2>'
            f'<ul class="menu">{"".join(rows)}</ul></section>')
