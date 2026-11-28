import json
from pathlib import Path
from urllib.parse import parse_qs

import pytest

from homepage.sources.strava import fetch_activity

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "strava-activities.json").read_text(encoding="utf-8"))
CREDS = {"client_id": "id", "client_secret": "secret", "refresh_token": "refresh"}


def fake(activities, details=None):
    """`details` maps an activity id to what the single-activity request returns; by default it
    echoes the list entry, as a raising callable it fails."""
    calls = []
    by_id = {str(a["id"]): a for a in activities}

    def post(url, data):
        calls.append(("post", url, data))
        return json.dumps({"access_token": "access", "refresh_token": "refresh"}).encode()

    def get(url, headers=None):
        calls.append(("get", url, headers))
        if "/athlete/activities" in url:
            return json.dumps(activities).encode()
        activity_id = url.rsplit("/", 1)[1]
        detail = (details or {}).get(activity_id, by_id[activity_id])
        if callable(detail):
            detail()
        return json.dumps(detail).encode()

    return calls, get, post


def fetch(activities=FIXTURE, details=None):
    calls, get, post = fake(activities, details)
    return fetch_activity(**CREDS, get=get, post=post), calls


def test_refreshes_the_token_then_reads_the_latest_activities():
    _, calls = fetch()
    (kind, url, data), (kind2, url2, headers) = calls[:2]
    assert (kind, url) == ("post", "https://www.strava.com/oauth/token")
    assert data == {"client_id": "id", "client_secret": "secret",
                    "grant_type": "refresh_token", "refresh_token": "refresh"}
    assert kind2 == "get" and url2.startswith("https://www.strava.com/api/v3/athlete/activities?")
    assert headers == {"Authorization": "Bearer access"}


def test_ride_becomes_the_row_with_speed_and_prs():
    act, _ = fetch()
    assert act.sport == "Ride" and act.emoji == "🚴" and act.title == "Lunch Ride"
    assert act.distance_km == 11.9 and act.moving_min == 47
    assert act.detail == "15.3 km/h · 12 PRs"
    assert act.date == "2026-11-06"
    assert act.url == "https://www.strava.com/activities/20885035443"


def test_pr_count_comes_from_the_activity_itself():
    # The list endpoint sends pr_count 0; only the single-activity request has the real number.
    listed = dict(FIXTURE[0], pr_count=0)
    act, calls = fetch([listed], details={"20885035443": dict(FIXTURE[0], pr_count=12)})
    assert act.detail == "15.3 km/h · 12 PRs"
    assert calls[-1] == ("get", "https://www.strava.com/api/v3/activities/20885035443",
                         {"Authorization": "Bearer access"})


def test_pr_count_counts_segment_prs_when_the_activity_says_fewer(capsys):
    # The 4 Nov ride: the app shows 3 PRs, the API's pr_count said 1.
    efforts = [{"pr_rank": 1}, {"pr_rank": 1}, {"pr_rank": 1}, {"pr_rank": 2}, {"pr_rank": None}]
    detail = dict(FIXTURE[0], pr_count=1, segment_efforts=efforts)
    act, _ = fetch([dict(FIXTURE[0], pr_count=0)], details={"20885035443": detail})
    assert act.detail == "15.3 km/h · 3 PRs"
    assert "5 segments, 3 segment PRs, pr_count 1" in capsys.readouterr().err


def test_failed_activity_request_keeps_the_listed_values():
    def down():
        raise OSError("503")

    act, _ = fetch([dict(FIXTURE[0], pr_count=0)], details={"20885035443": down})
    assert act.title == "Lunch Ride" and act.detail == "15.3 km/h"


def test_run_shows_pace_and_no_prs():
    act, _ = fetch(FIXTURE[1:])
    assert act.emoji == "🏃" and act.detail == "5:30 /km"


def test_activity_without_distance_shows_only_time():
    act, _ = fetch([{"id": 3, "name": "Weights", "sport_type": "WeightTraining",
                     "start_date_local": "2026-11-04T19:00:00Z", "distance": 0, "moving_time": 3600}])
    assert act.distance_km is None and act.moving_min == 60 and act.detail == ""
    assert act.emoji == "🏋️"


@pytest.mark.parametrize("meters", [8.8, 60, 900])
def test_run_with_almost_no_distance_shows_only_time(meters):
    # A run that logged a few metres (GPS off) showed "2507:45 /km". Under 1 km/h is not a distance.
    act, _ = fetch([{"id": 4, "name": "Afternoon Run", "sport_type": "Run",
                     "start_date_local": "2026-11-25T17:00:00Z", "distance": meters, "moving_time": 3600 if meters > 100 else 1324}])
    assert act.distance_km is None and act.detail == ""


def one(sport, meters, seconds, **extra):
    act, _ = fetch([{"id": 5, "name": "Activity", "sport_type": sport, "start_date_local": "2026-11-27T19:00:00Z",
                     "distance": meters, "moving_time": seconds, **extra}])
    return act


@pytest.mark.parametrize("sport", ["Volleyball", "Soccer", "WeightTraining", "Tennis", "Workout"])
def test_sport_that_is_not_about_distance_shows_only_time(sport):
    # "Evening Volleyball · 4.4 km · 2.0 km/h" says nothing: the watch counted steps around a court.
    act = one(sport, 4400, 7740)
    assert act.distance_km is None and act.moving_min == 129 and act.detail == ""


@pytest.mark.parametrize("sport, emoji", [("Volleyball", "🏐"), ("Soccer", "⚽"), ("Tennis", "🎾")])
def test_ball_sports_have_their_own_emoji(sport, emoji):
    assert one(sport, 4400, 7740).emoji == emoji


def test_sport_that_is_not_about_distance_still_shows_prs():
    assert one("Soccer", 4400, 3600, pr_count=2).detail == "2 PRs"


@pytest.mark.parametrize("sport", ["Run", "TrailRun", "VirtualRun", "Walk"])
def test_slower_than_walking_on_foot_shows_only_time(sport):
    act = one(sport, 500, 1278)  # 1.4 km/h: the morning "run" that showed "0.5 km" and "42:35 /km"
    assert act.distance_km is None and act.moving_min == 21 and act.detail == ""


@pytest.mark.parametrize("meters, km, detail", [
    (999, None, ""),  # just under 3 km/h
    (1000, 1.0, "20:00 /km"),  # 3 km/h, a slow walk
])
def test_walking_speed_is_the_limit(meters, km, detail):
    act = one("Walk", meters, 1200)
    assert act.distance_km == km and act.detail == detail


def test_slow_hike_keeps_its_distance_without_a_pace():
    act = one("Hike", 4000, 7200)  # 2 km/h uphill is still 4 km walked
    assert act.distance_km == 4.0 and act.detail == ""


@pytest.mark.parametrize("sport, detail", [(sport, "2.4 km/h") for sport in (
    "Swim", "Rowing", "GravelRide", "EMountainBikeRide", "Wheelchair", "Sail", "Windsurf", "Kitesurf",
    "Skateboard")])
def test_other_distance_sports_keep_distance_and_speed(sport, detail):
    act = one(sport, 1200, 1800)
    assert act.distance_km == 1.2 and act.detail == detail


def test_private_activities_are_skipped():
    hidden = dict(FIXTURE[0], visibility="only_me")
    act, _ = fetch([hidden, FIXTURE[1]])
    assert act.title == "Morning Run"


@pytest.mark.parametrize("drive", [
    {"distance": 9658.4, "moving_time": 1019, "max_speed": 24.54},  # 34.1 km/h average
    {"distance": 9000.0, "moving_time": 1800, "max_speed": 19.0},  # 18 km/h, but 68 km/h top
])
def test_drives_logged_as_rides_are_skipped(drive):
    # Laps pressed in the car for open-radars-manaus get saved as rides.
    act, _ = fetch([dict(FIXTURE[0], **drive), FIXTURE[1]])
    assert act.title == "Morning Run"


def test_drive_logged_as_an_e_mountain_bike_ride_is_skipped():
    drive = dict(FIXTURE[0], sport_type="EMountainBikeRide", distance=9658.4, moving_time=1019)
    act, _ = fetch([drive, FIXTURE[1]])
    assert act.title == "Morning Run"


def test_fast_bike_ride_still_shows():
    act, _ = fetch([dict(FIXTURE[0], max_speed=14.0)])
    assert act.title == "Lunch Ride"


def test_no_activities_means_no_row():
    act, _ = fetch([])
    assert act is None


def test_never_keeps_location_or_health_fields():
    # The row is public: no route, start/end point or heart rate may ever reach it.
    act, _ = fetch()
    text = json.dumps(act.__dict__)
    for leak in ("abc123", "-3.1", "-60.0", "151"):
        assert leak not in text


def test_failed_token_refresh_raises_so_the_last_value_is_kept():
    def post(url, data):
        raise OSError("401")

    with pytest.raises(OSError):
        fetch_activity(**CREDS, get=lambda url, headers=None: b"[]", post=post)
