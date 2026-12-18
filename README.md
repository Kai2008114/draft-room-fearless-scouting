# Draft Room - Fearless scouting for League of Legends coaches

Category 2 entry (Macro Scouting & Draft Management) for the Cloud9 x JetBrains "Sky's The Limit" hackathon.

A coach opens it, picks an opponent, and gets (1) a scouting page whose every number shows its sample size, and
(2) a **Fearless Draft room**: a 20-step pick/ban board that tracks the shrinking champion pool across a series,
shows a live win-chance bar, and ranks bans/picks with the evidence behind each suggestion.

## Screenshots

| Scout | Macro |
|---|---|
| ![Scout](docs/01-scout.png) | ![Macro](docs/02-macro.png) |
| **Objective priority** | **Fearless Draft (mid-draft)** |
| ![Objectives](docs/03-macro-objectives.png) | ![Draft](docs/04-draft.png) |
| **Game 2: locked pool** | **Method & limits** |
| ![Fearless lock](docs/06-fearless-lock.png) | ![Method](docs/05-method.png) |

Screenshots show aggregate statistics computed locally from the GRID hackathon data; no raw data is included in this repository.

## Run (no dependencies, Python 3.14; on 3.13 or older `pip install zstandard`)

```
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git   # next to this repo, NOT inside it
set STL_DATA_DIR=..\stl-hackathon-2026-grid-starter          # PowerShell: $env:STL_DATA_DIR="..\stl-hackathon-2026-grid-starter"
python app/etl.py        # ~45 s: draft picks/bans -> .cache/draft.sqlite (derived data, git-ignored)
python app/macro_etl.py  # ~2 min: objectives, towers, plates, kills with game-clock time
python app/server.py     # http://127.0.0.1:8765
python tests/test_smoke.py
```

The GRID data is licensed for the hackathon only and is **not** in this repository; the app reads a local clone.

## What it does
- **Scout**: record, side split, pick rates by Fearless game number (G1 / G2 / G3+), player signatures, bans for/against, and auto-written findings
  ("with a top-3 champion already locked they win 37/58 ...") each with n.
- **Fearless Draft**: official LoL order (ban 6 / pick 6 / ban 4 / pick 4 by first-selection priority, which is *not* always blue side - 203 of 1,535 games had red first),
  Game 1-5 tabs, locked-pool carry-over (hard Fearless), click-to-apply suggestions for our turns, "expect from opponent" on theirs.
- **Macro**: objective priority (how often, median time, win-rate when got vs not vs league), tempo ladder, game-length profile, kill-diff at 10:00, first-tower lane,
  scuttle side, kill-location heat map by phase, and an auto-written "how to play against them" playbook limited to early, contestable objectives. Draft room also shows comp pace.
- **Method & limits**: held-out model comparison; says plainly that team strength carries almost all of the signal.

## Macro limits
The feed has no jungle-camp events, so "jungle pathing" = scuttle side/timing and objective contest timing. Win-rates by objective are correlations. `team-destroyed-tower` is incomplete in the feed; towers come from `player-destroyed-tower`.

## Data checks
667 of 728 series parsed with every pick matching rosters (1,535 games); 61 skipped (pick/ban count mismatch or roster mismatch), not guessed.
Every multi-game series in the data is hard-Fearless (0 repeated picks).

## JetBrains tools
PyCharm 2026.3.2 was used to open the project, create the `.venv` interpreter, run `app/server.py` and `tests/test_smoke.py`, and debug the `/api/profile` handler with a breakpoint (`docs/pycharm-run.jpg`, `docs/pycharm-test-run.jpg`, `docs/pycharm-debug-*.jpg`; `.idea/` is committed as evidence). See AI_SHOWCASE.md for the full account, including what was and was not done in JetBrains tools.

## Demo video
`video/` holds the 88 s demo (`draft-room-demo.mp4` + `.srt`), built with the recorder scripts; it is git-ignored because of file size - upload it to YouTube.

## License
MIT (code). GRID data: see the data repository's license.
