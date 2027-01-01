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


UPDATES = (Path(__file__).parent / "fixtures" / "goodreads-updates.html").read_bytes()


def test_reads_the_book_in_progress():
    book = goodreads.fetch_progress("2027-01-02", get=_get(UPDATES))
    assert (book.title, book.author, book.percent) == ("Jurassic Park", "Michael Crichton", 26)
    assert book.date == "2026-12-31" and not book.finished
    assert book.url == "https://www.goodreads.com/book/show/40604658"
    assert book.cover.endswith("40604658._SX318_.jpg")


def test_reads_progress_logged_by_page():
    body = UPDATES.replace(b"is 26% done with", b"is on page 110 of 466 of")
    book = goodreads.fetch_progress("2027-01-02", get=_get(body))
    assert (book.page, book.pages, book.percent) == (110, 466, None)


def test_no_progress_update_in_the_widget():
    assert goodreads.fetch_progress("2027-01-02", get=_get(UPDATES.replace(b"done with", b"into"))) is None


def test_anything_but_the_updates_widget_is_an_error():
    with pytest.raises(ValueError):
        goodreads.fetch_progress("2027-01-02", get=_get(b""))
