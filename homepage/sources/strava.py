"""The latest Strava activity, through the Strava API with my own app's refresh token.

Only what the row shows is kept: sport, title, distance, moving time, speed or pace, PR count,
date and the activity link. Never the map, start/end points, heart rate or other health data.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Callable

from homepage import http
from homepage.model import Activity

TOKEN_URL = "https://www.strava.com/oauth/token"
ACTIVITIES_URL = "https://www.strava.com/api/v3/athlete/activities?per_page=10"
ACTIVITY_URL = "https://www.strava.com/api/v3/activities"
EMOJI = {
    "Ride": "🚴", "MountainBikeRide": "🚵", "GravelRide": "🚴", "EBikeRide": "🚴", "EMountainBikeRide": "🚵", "VirtualRide": "🚴",
    "Run": "🏃", "TrailRun": "🏃", "VirtualRun": "🏃", "Walk": "🚶", "Hike": "🥾", "Swim": "🏊",
    "WeightTraining": "🏋️", "Workout": "💪", "Crossfit": "💪", "Yoga": "🧘", "Rowing": "🚣",
    "Volleyball": "🏐", "Soccer": "⚽", "Tennis": "🎾",
}
# Sports Strava shows as a pace rather than a speed.
PACE = {"Run", "TrailRun", "VirtualRun", "Walk", "Hike"}
# Outdoor rides above either speed were in the car; my bike rides average 9-14 km/h, top 50.
RIDES = {"Ride", "MountainBikeRide", "GravelRide", "EBikeRide", "EMountainBikeRide"}
DRIVE_AVERAGE_KMH, DRIVE_TOP_KMH = 30, 60
# Sports where the distance says something. Anywhere else (volleyball, weights) it is the watch counting
# steps around a court, so only the time is shown.
DISTANCE = PACE | RIDES | {
    "VirtualRide", "Handcycle", "Velomobile", "Swim", "Rowing", "VirtualRow", "Kayaking", "Canoeing",
    "StandUpPaddling", "InlineSkate", "IceSkate", "RollerSki", "NordicSki", "BackcountrySki", "AlpineSki",
    "Snowboard", "Snowshoe", "Wheelchair", "Sail", "Windsurf", "Kitesurf", "Skateboard",
}
# Slower on foot than walking, a "run" or "walk" is mostly standing still: only the time is shown. A hike
# keeps its distance (climbing is that slow) but gets no pace.
WALK_KMH = 3


def fetch_activity(
    client_id: str,
    client_secret: str,
    refresh_token: str,
    get: Callable[..., bytes] = http.get,
    post: Callable[[str, dict], bytes] = http.post,
) -> Activity | None:
    token = json.loads(post(TOKEN_URL, {
        "client_id": client_id, "client_secret": client_secret,
        "grant_type": "refresh_token", "refresh_token": refresh_token,
    }))["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    activities = json.loads(get(ACTIVITIES_URL, headers=headers))
    for a in activities:
        if a.get("visibility") == "only_me" or _drive(a):
            continue
        # The list sends pr_count 0; the activity's own page has the real count. Without it the
        # row still shows, just without PRs.
        try:
            detail = json.loads(get(f"{ACTIVITY_URL}/{a['id']}", headers=headers))
            # Its pr_count can still be lower than the app's (1 against 3 on the 4 Nov ride), so the
            # segment efforts marked as my best (pr_rank 1) are counted too and the higher one wins.
            efforts = detail.get("segment_efforts") or []
            segment_prs = sum(1 for e in efforts if e.get("pr_rank") == 1)
            pr_count = int(detail.get("pr_count", a.get("pr_count")) or 0)
            print(f"Strava PRs: {len(efforts)} segments, {segment_prs} segment PRs, pr_count {pr_count}",
                  file=sys.stderr)
            a = dict(a, pr_count=max(pr_count, segment_prs))
        except Exception as exc:
            print(f"::warning::Strava PR count not read: {exc}", file=sys.stderr)
        return _row(a)
    return None


def _drive(a: dict) -> bool:
    """A car trip saved as a ride (laps pressed at speed cameras): faster than any bike ride."""
    if (a.get("sport_type") or a.get("type")) not in RIDES:
        return False
    meters, seconds = float(a.get("distance") or 0), int(a.get("moving_time") or 0)
    average = meters / seconds * 3.6 if seconds else 0
    return average > DRIVE_AVERAGE_KMH or float(a.get("max_speed") or 0) * 3.6 > DRIVE_TOP_KMH


def _row(a: dict) -> Activity:
    sport = a.get("sport_type") or a.get("type") or "Workout"
    meters, seconds = float(a.get("distance") or 0), int(a.get("moving_time") or 0)
    # Slower than 1 km/h is GPS noise (GPS off, indoors): no distance, so no pace or speed from it.
    crawl = seconds > 0 and meters / seconds * 3.6 < 1
    slow = sport in PACE and meters * 3.6 < WALK_KMH * seconds
    timed = crawl or sport not in DISTANCE or (slow and sport != "Hike")
    km = 0 if timed else round(meters / 1000, 1)
    detail = []
    if km > 0 and seconds > 0:
        if sport not in PACE:
            detail.append(f"{meters / seconds * 3.6:.1f} km/h")
        elif not slow:
            per_km = round(seconds / (meters / 1000))
            detail.append(f"{per_km // 60}:{per_km % 60:02d} /km")
    prs = int(a.get("pr_count") or 0)
    if prs:
        detail.append(f"{prs} PR" + ("s" if prs > 1 else ""))
    return Activity(
        sport=sport,
        emoji=EMOJI.get(sport, "🏅"),
        title=str(a.get("name") or sport),
        distance_km=km if km > 0 else None,
        moving_min=round(seconds / 60),
        detail=" · ".join(detail),
        date=str(a.get("start_date_local") or "")[:10],
        url=f"https://www.strava.com/activities/{a['id']}",
    )
