# fly-in-viz

A Tk window that replays a fly-in run on the map. Personal tool, not part
of the turn-in (`make dist` excludes `extras/`).

## Run

From the repo root:

```sh
uv run --project extras/fly_in_viz fly-in-viz data/maps/medium/02_circular_loop.txt
```

The first run creates `extras/fly_in_viz/.venv` with `fly_in` installed
editable from `../../src`, so changes to the simulator show up without
reinstalling.

## Keys

| key | action |
|---|---|
| space | play / pause |
| right / left | one turn forward / back |
| l | show / hide zone names (hidden at first on dense maps) |

## Checks

```sh
cd extras/fly_in_viz
uv run pytest -q
uv run mypy --strict src tests
uv run flake8 src tests
```
