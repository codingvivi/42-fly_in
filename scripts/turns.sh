#!/bin/sh
# Print the turn count for every map: one output line per turn, so wc -l.
# usage: sh scripts/turns.sh   (from the repo root)

for map in data/maps/*/*.txt; do
    # wc -l pads its number with spaces on macOS; tr strips them
    turns=$(uv run python -m fly_in "$map" | wc -l | tr -d ' ')
    printf '%-50s %s\n' "$map" "$turns"
done
