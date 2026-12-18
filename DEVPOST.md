# Devpost text - Cloud9 x JetBrains: Sky's The Limit 2026 (Category 2: LoL Macro Scouting & Draft Management)
Check against https://cloud9.devpost.com/rules before submitting. Items marked **[YOU]** cannot be done by the assistant.

**Name**: Draft Room
**Tagline**: A Fearless-Draft scouting and planning tool for League of Legends coaches, with every number showing its sample size.
**Category**: Category 2 (LoL) - Macro Scouting & Draft Management System

## Inspiration
Fearless series change what a draft means: every champion picked in Game 1 is gone for both teams in Game 2. Coaches still plan this in spreadsheets. We wanted one place where an opponent's tendencies, the shrinking pool and the evidence behind each suggestion sit together.

## What it does
- **Scout**: record, side split, most-played champions by Fearless game number (G1 / G2 / G3+), player signatures, bans for and against, and auto-written findings such as "in Game 2+ with at least one of their top-3 champions locked they win 37/58 (63%)", each with n.
- **Macro**: how often an opponent gets each objective (scuttle, grubs, herald, drake, tower, Baron, Atakhan), median time, win rate when they get it vs not vs the league, a tempo ladder, game-length profile, kill difference at 10:00, a kill-location heat map by game phase, and a "how to play against them" playbook limited to early, contestable objectives.
- **Fearless Draft room**: the real 20-step order (ban 6 / pick 6 / ban 4 / pick 4 by first-selection priority), Game 1-5 tabs, hard-Fearless pool carry-over, a live win-chance bar, ranked ban/pick suggestions with evidence strings, expected opponent actions on their turns, and a comp-pace read (average game length of the picked champions).
- **Method & limits**: held-out model comparison, stated plainly.

## How it differs
It is built around the Fearless rule rather than single-game draft stats, and it shows its uncertainty: sample size on every finding, correlation labels on objective win rates, and the model's weak draft signal on its own page.

## How we built it
Python 3.14 standard library only (no framework): `etl.py` and `macro_etl.py` stream the GRID event feeds (zstd JSON Lines) into a local SQLite file; `analysis.py`/`macro.py` compute profiles, a logistic win model (side + team Elo + champions) and suggestions; `server.py` serves JSON and a vanilla-JS single page. 667 of 728 series parsed with every pick matching the rosters (1,535 games); 61 were skipped, not guessed. Every multi-game series in the data is hard-Fearless (0 repeated picks), and first selection is not always blue side (203 of 1,535 games), so the draft order follows selection priority.

## Who it is for
Analysts and coaches preparing a best-of-3/5 against a specific opponent. **Not validated with real coaches.** We have not tested whether the suggestions improve results.

## Challenges
- The feed's `team-destroyed-tower` event is incomplete (4 of 9 in a sample game); towers come from `player-destroyed-tower`.
- There are no jungle-camp events, only objective monsters, so "jungle pathing" is limited to scuttle side/timing and objective contest timing.
- Game time had to be rebuilt from GRID clock start/stop events (pauses excluded).

## What we learned
On 1,535 games, team strength carries almost all the win signal: held-out accuracy is 56.7% for side only, 65.5% with team Elo, 53.1% for draft only and 64.8% with both (log-loss 0.6534 vs 0.6566 for Elo alone). Champion picks add a small edge, so the app presents model shifts as hints and puts evidence first.

## What's next
Player-role tracking, ward and vision events, patch-aware champion strength, a real calibration study against held-out series, and VALORANT support using the same Fearless-style board.

Limits today: no jungle camp routes, no roles, win model draft signal is weak, no validation with coaches.

## Built with
Python 3.14, SQLite, vanilla JavaScript, GRID esports data (hackathon starter), PyCharm (project, `.venv` interpreter and run configuration), Claude Code **[YOU: add Junie/Air/other JetBrains tools only if you actually used them]**

## Try it out
- Code: https://github.com/Kai2008114/draft-room-fearless-scouting (MIT)
- Run: see README. The app reads a local clone of the GRID starter repo; no GRID data is included in this repository.
- Demo video: **[YOU: YouTube URL, public]** (`video/draft-room-demo.mp4`, 87 s, with `video/draft-room-demo.srt`)

## Disclosure
- Build window / pre-existing code and data: built during the submission period; no pre-existing project. Data: the official GRID starter repository, used locally under its hackathon license and not redistributed.
- AI coding assistant: Claude Code (Anthropic) wrote most of the code under human direction. JetBrains: PyCharm 2026.3.2 hosted the project and `.venv` interpreter, ran `app/server.py`, ran `tests/test_smoke.py`, and was used for a debugger session (breakpoint at `server.py:29`, Variables, Step Over) - screenshots in `docs/pycharm-*.jpg`; `.idea/` committed. These steps were driven by an AI agent through screen clicks. **[YOU: add what you did yourself in PyCharm/Junie/Air, e.g. debugger, inspections, test runs; do not claim more than was done]**
- Runtime model: none (no LLM at runtime; a small logistic regression trained locally).
- Third-party libraries: none (Python standard library; `zstandard` only on Python < 3.14).
- Demo video: screen capture of the app running locally; synthetic voice (Microsoft Edge TTS via `edge-tts`); background pad synthesised by our own script. No third-party music, no game art.
- Riot: no Riot assets or names used beyond champion names as data labels.

## Bonus (Best AI-Powered Workflow Story)
Use `AI_SHOWCASE.md` in the repo root; paste its raw URL. Only submit it if it describes JetBrains tools you really used.


## Gallery images (upload in this order)
`docs/01-scout.png`, `docs/02-macro.png`, `docs/03-macro-objectives.png`, `docs/04-draft.png`, `docs/06-fearless-lock.png`, `docs/05-method.png`
