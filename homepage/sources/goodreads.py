"""The last book I finished and the one I am reading, from Goodreads' embeddable widgets."""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from datetime import date, datetime

from homepage import http
from homepage.model import Book

GOODREADS = "https://www.goodreads.com"
# The profile and shelf pages answer scripts with an anti-bot challenge (an empty HTTP 202) and
# the shelf RSS is gone. This widget is what Goodreads offers for embedding on other sites.
GOODREADS_WIDGET = (
    f"{GOODREADS}/review/custom_widget/185113793.Books?shelf=read&sort=date_read&order=d"
    "&num_books=1&show_author=1&show_cover=1&show_title=1&show_rating=1&show_review=0"
)
NO_BOOK = "no finished book in the Goodreads widget"
# My latest updates; the only public place that still shows how far into a book I am.
GOODREADS_UPDATES = f"{GOODREADS}/widgets/user_update_widget?user=185113793&num_updates=10"


def _text(raw: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())


def fetch_book(widget_url: str = GOODREADS_WIDGET, get: Callable[..., bytes] = http.get) -> Book:
    script = get(widget_url).decode("utf-8", errors="replace")
    # The widget is JavaScript holding the HTML in one string: undo its escapes.
    page = re.sub(r"\\(.)", lambda m: "\n" if m.group(1) == "n" else m.group(1), script)
    # Goodreads caches the widget by user, not by query, so check which shelf actually came back.
    if "?shelf=read&" not in page:
        raise ValueError(f"{NO_BOOK} (empty answer, or another shelf)")
    entries = page.split('class="gr_custom_each_container_')
    entry = entries[1] if len(entries) > 1 else ""
    title = re.search(r'class="gr_custom_title_[^"]*">\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', entry, re.S)
    if not title:
        raise ValueError(NO_BOOK)
    author = re.search(r'class="gr_custom_author_[^"]*">.*?<a[^>]*>(.*?)</a>', entry, re.S)
    cover = re.search(r'<img[^>]*\ssrc="([^"]+/books/[^"]+)"', entry)
    # Stars are pictures: one per point, "50pct" for a half. All inactive means unrated.
    stars = re.search(r'class="gr_custom_rating_[^"]*">(.*?)</div>', entry, re.S)
    stars = stars.group(1) if stars else ""
    rating = stars.count("star_active") + stars.count("star_50pct") / 2
    src = html.unescape(cover.group(1)) if cover else ""
    book_id = re.search(r"/(\d+)\._S[XY]\d+_\.", src)
    review = html.unescape(title.group(1)).split("?")[0]
    return Book(
        title=_text(title.group(2)),
        author=_text(author.group(1)) if author else "",
        cover=re.sub(r"\._S[XY]\d+_\.", "._SX318_.", src),
        url=f"{GOODREADS}/book/show/{book_id.group(1)}" if book_id else review,
        page=None,
        pages=None,
        finished=True,
        rating=rating or None,
    )


def _day(label: str, today: str) -> str:
    """ISO date of a widget heading: "December 31" (this past year) or "October 05, 2025"."""
    now = date.fromisoformat(today)
    for text in (label, f"{label}, {now.year}"):
        try:
            day = datetime.strptime(text, "%B %d, %Y").date()
        except ValueError:
            continue
        return (day.replace(year=day.year - 1) if day > now else day).isoformat()
    return today


def fetch_progress(today: str, widget_url: str = GOODREADS_UPDATES, get: Callable[..., bytes] = http.get) -> Book | None:
    """The book of my newest progress update, or None when the widget lists none (older updates
    drop off it). Raises when the answer is not the widget."""
    page = get(widget_url).decode("utf-8", errors="replace")
    if 'class="updateAction"' not in page:
        raise ValueError("no updates in the Goodreads widget")
    day = today
    for entry in re.split(r'<div class="update\b[^"]*"\s*>', page)[1:]:
        heading = re.search(r"<p>([^<]+)</p>", entry)
        if heading:  # a date heads the first update of each day only
            day = _day(heading.group(1).strip(), today)
        action = re.search(r'class="updateAction">(.*?)</div>', entry, re.S)
        action = _text(action.group(1)) if action else ""
        percent = re.search(r"\bis (\d+)% done with\b", action)
        pages = re.search(r"\bis on page (\d+) of (\d+) of\b", action)
        title = re.search(r'class="bookTitle"[^>]*href="(/book/show/(\d+)[^"]*)"[^>]*>(.*?)</a>', entry, re.S)
        if not (percent or pages) or not title:
            continue
        author = re.search(r'class="authorName"[^>]*>(.*?)</a>', entry, re.S)
        cover = re.search(r'<img[^>]*\ssrc="([^"]+/books/[^"]+)"', entry)
        return Book(
            title=re.sub(r"\s*\([^()]*#[^()]*\)$", "", _text(title.group(3))),  # drop "(Series, #1)"
            author=_text(author.group(1)) if author else "",
            cover=re.sub(r"\._S[XY]\d+_\.", "._SX318_.", html.unescape(cover.group(1))) if cover else "",
            url=f"{GOODREADS}/book/show/{title.group(2)}",
            page=int(pages.group(1)) if pages else None,
            pages=int(pages.group(2)) if pages else None,
            percent=int(percent.group(1)) if percent else None,
            date=day,
        )
    return None
