---
title: Car Cyberdeck, tech I build into my car
date: 2026-10-28
project: car-cyberdeck
kind: intro
summary: Open-source firmware for ESP32 screens and a Garmin watch app in my Honda City. It reads the car's live engine data for six gauge screens, runs the inside and outside LED lights by touch, voice, gamepad or watch, and shows the song on Spotify as a Game Boy-style Pokémon battle.
role: Side project, 2026
cover: images/car-cyberdeck/dashboard-night.jpg
cover_alt: Both screens and the phone at night on the dashboard of my car
code: https://github.com/jvitorcosta/car-cyberdeck
---

## What it is

A set of cheap ESP32 touchscreens and a small app on my Garmin watch that make my car more fun to drive. They talk to each other over the phone's hotspot, with no server, and to the car itself through a Bluetooth OBD-II adapter.

## Reading the car

The black deck reads the car live: speed, RPM, throttle, engine load, coolant, intake and battery. It draws them on six gauge screens I designed, from a race-wheel layout to a film-monitor look, with a 0-100 km/h timer, the trip and its fuel cost, the average km/l since ignition and the range left in the tank. The tank level comes from the instrument cluster, through a Honda-specific request standard OBD-II doesn't cover. The deck only listens and never writes to the car, and it refuses to switch screens above 3 km/h.

## The lights

![The yellow lights screen at night](images/car-cyberdeck/yellow-deck-night.jpg)

A second screen drives the car's inside and outside LED controllers over Bluetooth, with a terminal-style dashboard. I control them by touch, Siri, a PS3 controller or the watch, and in music mode they follow the colour of each song.

## The music

![The Game Boy Advance shell on the dashboard, showing a song as a Pokémon battle](images/car-cyberdeck/companion.jpg)

Where it started: the song playing on Spotify as an old Game Boy-style Pokémon battle, with a random Pokémon walking the HP bar and synced lyrics in the dialogue box, Japanese and Chinese included. A karaoke view shows the lyrics full screen, and the watch can start any of my playlists.

## The part I'm careful about

It lives in a moving car on a phone hotspot that drops all the time, so it has to fail safely. It boots straight to the gauges without waiting for WiFi, updates go over WiFi, and if a new version crashes early the deck rolls back to the last good one. Watchdogs and back-offs keep it from hanging when a link drops, and the requests that change the lights are signed, so other devices on the hotspot can't take over. What can only be checked on the road goes on a list of car checks.

**Stack:** C++17, Arduino, PlatformIO, ESP32 and ESP32-S3, Bluetooth LE, OBD-II, Garmin Connect IQ, host-side unit tests, CI, tagged releases
