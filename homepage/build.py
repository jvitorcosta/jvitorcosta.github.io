"""Daily build: refresh the live sources, cache their images, render index.html."""

from __future__ import annotations

import os
import sys
import tomllib
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path

from homepage import http
from homepage.blog import load_posts
from homepage.content import load_content
from homepage.images import cache_image, prune
from homepage.knowledge import build_knowledge, write_knowledge
from homepage.model import Activity, Anime, Book, Film, LiveData, Repo, Song, from_dict, to_dict
from homepage.render import render_404, render_blog_feed, render_blog_index, render_blog_post, render_blog_sitemap, render_home
from homepage.sources.github import fetch_repos
from homepage.sources.goodreads import fetch_book, fetch_progress
from homepage.sources.letterboxd import fetch_film
from homepage.sources.myanimelist import fetch_anime
from homepage.sources.spotify import fetch_song
from homepage.sources.strava import fetch_activity
from homepage.state import load_state, refresh, save_state, stale_sources

LIVE_DIR = Path("assets") / "live"


def default_sources(token: str | None = None) -> dict[str, Callable[[], object]]:
    sources: dict[str, Callable[[], object]] = {
        "song": fetch_song,
        "film": fetch_film,
        "book": fetch_book,
        "progress": lambda: fetch_progress(date.today().isoformat()),
        "anime": fetch_anime,
        "repos": lambda: fetch_repos(token=token),
    }
    # Strava only when the workflow has my app's secrets; otherwise data/activity.toml is the row.
    strava = [os.environ.get(k) for k in ("STRAVA_CLIENT_ID", "STRAVA_CLIENT_SECRET", "STRAVA_REFRESH_TOKEN")]
    if all(strava):
        client_id, client_secret, refresh_token = strava
        sources["activity"] = lambda: fetch_activity(client_id, client_secret, refresh_token)
    return sources


def _finish_dates(root: Path) -> dict[str, str]:
    """Hand-written finish dates, by Goodreads book id."""
    path = root / "data" / "books.toml"
    if not path.exists():
        return {}
    return {book_id: str(day) for book_id, day in tomllib.loads(path.read_text(encoding="utf-8")).get("finished", {}).items()}


def _stored_book(state: dict, key: str) -> Book | None:
    try:
        return from_dict(Book, state[key])
    except Exception:  # missing, or not a book
        return None


def _reading(state: dict, fetch: Callable[[], Book | None] | None, finished: Book) -> Book | None:
    """The book in progress, if it is more current than the last finished one. The widget only
    holds recent updates, so the last one seen is kept in the state."""
    try:
        found = fetch() if fetch else None
    except Exception as exc:  # a failing source must never fail the job
        print(f"::warning::reading progress not updated: {exc}", file=sys.stderr)
        found = None
    if found:
        state["reading"] = to_dict(found)
    book = found or _stored_book(state, "reading")
    if not book or book.url == finished.url or book.date < finished.date or book.percent == 100:
        return None
    if book.pages and book.page == book.pages:
        return None
    return book


def build(
    root: Path,
    sources: dict[str, Callable[[], object]] | None = None,
    get: Callable[..., bytes] = http.get,
    today: str | None = None,
) -> Path:
    root = Path(root)
    today = today or date.today().isoformat()
    sources = sources if sources is not None else default_sources()
    content = load_content(root)
    state_path = root / "data" / "state.json"
    state = load_state(state_path)
    live_dir = root / LIVE_DIR
    used: set[str] = set()

    def local(url: str, label: str) -> str:
        """Cache a remote image and return its site path; never keep the remote URL."""
        if not url:
            return ""
        if not url.startswith(("http://", "https://")):
            return url
        try:
            path = cache_image(url, live_dir, get)
        except Exception as exc:
            print(f"::warning::{label} image not cached: {exc}", file=sys.stderr)
            return ""
        used.add(path)
        return path

    song = refresh("song", sources["song"], state, Song, today)
    film = refresh("film", sources["film"], state, Film, today)
    book_fetch = sources["book"]

    def dated_book() -> Book:
        """Goodreads gives no finish date: it is the day the build first saw the book, unless
        data/books.toml says otherwise."""
        found = book_fetch()
        # "book" is what the page shows, which may be the one in progress: remember both.
        seen = next((b.date for key in ("finished", "book") if (b := _stored_book(state, key))
                     and b.url == found.url), "")
        finished = replace(found, date=finish_dates.get(found.url.rsplit("/", 1)[-1]) or seen or today)
        state["finished"] = to_dict(finished)
        return _reading(state, sources.get("progress"), finished) or finished

    finish_dates = _finish_dates(root)
    book = refresh("book", dated_book, state, Book, today)
    repo_fetch = sources["repos"]
    repos = refresh("repos", lambda: repo_fetch() or None, state, Repo, today) or []
    anime = refresh("anime", sources["anime"], state, Anime, today) if "anime" in sources else None
    activity = content.activity  # the hand-written row, when Strava is off or has nothing yet
    if "activity" in sources:
        activity = refresh("activity", sources["activity"], state, Activity, today) or activity

    if song:
        song = replace(song, cover=local(song.cover, "song cover"))
    if film:
        film = replace(film, poster=local(film.poster, "film poster"))
    if book:
        book = replace(book, cover=local(book.cover, "book cover"))
    if anime:
        anime = replace(anime, cover=local(anime.cover, "anime cover"))
    content = replace(
        content,
        party=[replace(m, picture=local(m.picture, f"party {m.repo} picture")) for m in content.party],
    )

    live_dir.mkdir(parents=True, exist_ok=True)
    prune(live_dir, used)
    updated = state.get("updated") if isinstance(state.get("updated"), dict) else {}
    live = LiveData(song=song, film=film, book=book, activity=activity, anime=anime, updated=updated, today=today)
    posts = load_posts(root)
    html = render_home(content, live, repos, root, posts)
    index = root / "index.html"
    index.write_bytes(html.replace("\r\n", "\n").encode("utf-8"))
    if posts:  # the blog exists only once there is a post: no empty index, feed or button
        blog_dir = root / "blog"
        blog_dir.mkdir(exist_ok=True)
        pages = {f"{post.slug}.html": render_blog_post(content, post, posts) for post in posts}
        pages["index.html"] = render_blog_index(content, posts)
        pages["feed.xml"] = render_blog_feed(posts)
        for name, text in pages.items():
            (blog_dir / name).write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
    # Always written (empty without posts): robots.txt lists it, so it must exist.
    (root / "sitemap-blog.xml").write_bytes(render_blog_sitemap(posts).encode("utf-8"))
    (root / "404.html").write_bytes(render_404(content).replace("\r\n", "\n").encode("utf-8"))
    write_knowledge(root / "knowledge.json", build_knowledge(content.about, repos, live, updated, today))
    save_state(state_path, state)
    report_stale(state, today)
    return index


def report_stale(state: dict, today: str) -> None:
    """Warn about sources that kept an old value for over a week, list them in the run summary,
    and hand their names to the workflow's alert job (step output `stale`)."""
    stale = stale_sources(state, today)
    for name, age in stale:
        print(f"::warning::{name} has not updated for {age} days", file=sys.stderr)
    if not stale:
        return
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as f:
            f.write(f"stale={' '.join(name for name, _ in stale)}\n")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        rows = "".join(f"| {name} | {state['updated'][name]} | {age} |\n" for name, age in stale)
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### Sources not updating\n\n| Source | Last update | Days |\n|---|---|---|\n" + rows)


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN") or None
    index = build(Path(__file__).resolve().parents[1], default_sources(token))
    print(f"wrote {index}")


if __name__ == "__main__":
    main()
