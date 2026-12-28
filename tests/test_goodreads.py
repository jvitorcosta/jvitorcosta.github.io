from __future__ import annotations

from pathlib import Path

import pytest

from homepage.sources import goodreads

WIDGET = (Path(__file__).parent / "fixtures" / "goodreads-widget.js").read_bytes()


def _get(body: bytes):
    return lambda url, headers=None: body


def test_reads_the_last_finished_book():
    book = goodreads.fetch_book(get=_get(WIDGET))
    assert book.title == "Can't Hurt Me: Master Your Mind and Defy the Odds"
    assert book.author == "David Goggins"
    assert book.finished and book.page is None and book.pages is None
    assert book.rating == 4.5
    assert book.cover.endswith("41721428._SX318_.jpg")
    assert book.url == "https://www.goodreads.com/book/show/41721428"


@pytest.mark.parametrize("body", [
    b"",  # the anti-bot challenge: HTTP 202 with no body
    b"<html><title>Page not found</title></html>",
    WIDGET.replace(b"?shelf=read&", b"?shelf=currently-reading&"),  # a cached answer for another shelf
])
def test_anything_but_the_read_shelf_is_a_failure(body):
    with pytest.raises(ValueError, match="no finished book"):
        goodreads.fetch_book(get=_get(body))
