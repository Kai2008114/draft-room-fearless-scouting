# AI-powered workflow story

> The bonus prize judges how clearly the entry shows use of JetBrains IDEs, Junie or Air. JetBrains use so far is limited (see below); strengthen it before submitting for the bonus.

## What was built, and how fast
Draft Room (scout, macro layer, Fearless draft board) was built in one extended working session with an AI coding assistant (Claude Code), going from a blank folder to a running app over 1,535 pro games.

## Where the AI helped (this part is real)
1. **Reading an unfamiliar feed.** The assistant sampled one GRID LoL feed, listed event types and found that pick/ban events carry the draft order but not a game number; it chunked events 20 per game and verified every game against the roster table (667 of 728 series passed; the rest were dropped, not guessed).
2. **Catching data traps early.** It noticed that first selection is not always blue side (203 of 1,535 games), that every multi-game series is hard-Fearless, and that `team-destroyed-tower` events are incomplete (4 of 9 in a sample game) - switching to `player-destroyed-tower` raised towers to ~10.9 per game.
3. **Honest modelling.** It trained four models on a chronological split and reported that draft-only accuracy is 53.1% (side only 56.7%, Elo 65.5%, both 64.8%), and the UI was changed to say so.
4. **Verification loop.** Each UI change was driven in a real browser, and bugs were found that way (a hidden fight-map column, empty ban slots struck through, mislabelled opponent suggestions).

## JetBrains tools (what really happened)
- **PyCharm 2026.3.2** (installed with winget): opened the project, created a Python 3.14 `.venv` interpreter through *Settings > Python > Interpreters*, and ran `app/server.py` from the Run button; the Run window printed `Draft Room ready: http://127.0.0.1:8765` (`docs/pycharm-run.jpg`, `.idea/` committed).
- The code itself was written with Claude Code, not with Junie or Air; PyCharm's IDE was driven by an agent through screen clicks (typing into the IDE was not permitted), so no code was edited inside PyCharm in this session.
- **[YOU]** If you then use PyCharm, Junie or Air yourself to change code, add 2-3 concrete moments here and recommit; the bonus prize is judged on exactly this.

## Honest limits
The win model's draft signal is weak, nothing was validated with real coaches, and sound/pacing of the demo video were checked by measurement (-16.2 LUFS, -3.5 dBFS peak), not by ear.
