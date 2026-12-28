"""The last book I finished, from Goodreads' embeddable "my books" widget."""

from __future__ import annotations

import html
import re
from collections.abc import Callable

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
