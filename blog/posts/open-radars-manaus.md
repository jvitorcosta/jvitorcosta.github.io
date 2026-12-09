---
title: Open Radars, an open map of Manaus speed cameras
date: 2026-12-08
project: open-radars-manaus
kind: intro
summary: Open data on the fixed traffic cameras of Manaus, where a point only gets in after a person has checked it.
role: Side project, 2026
code: https://github.com/jvitorcosta/open-radars-manaus
---

## What it is

An open record of the fixed traffic-enforcement devices in Manaus: speed cameras, electronic speed bumps and red-light cameras. Each point has its position, the direction it watches, the speed limit and the date a person last checked it. Anyone can use the data for a map, an app or a study.

## How a point gets in

1. Official sources give street addresses and directions, but no coordinates.
2. Each address is placed on the OpenStreetMap road network automatically and becomes a candidate. What I see on the street and what people report are candidates too.
3. A person checks the candidate on a review map, adjusts it and confirms it. Only confirmed points are published.
4. Every change is validated by CI, and versions are released with a date, as CSV and GeoJSON.

## Where it stands

It is early. Version 2026.11.2 has eight verified points, all seen in the field, and does not cover the city yet.

## The rules

Only fixed devices on public roads, never police checkpoints or mobile radars. No personal data: no plates, faces or GPS tracks. The data is under the ODbL licence, with the road network © OpenStreetMap contributors, and the code is MIT. The repository only lists where public equipment is. It senses and emits nothing, and it is not a radar detector.
