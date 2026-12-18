"""Second ETL pass: macro events (objectives, towers, plates, kills) with game-clock time.

Run after etl.py:  STL_DATA_DIR=... python app/macro_etl.py
Adds tables `macro` and `gamelen` to .cache/draft.sqlite (derived data; git-ignored).
Game time = sum of running intervals between game-started/stopped-gameClock events (verified against the
feed's own seriesState clock on a sample).
"""
import csv, json, os, pathlib, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
try:
    from compression import zstd
    _open = lambda p: zstd.open(p, "rt", encoding="utf-8")
except ImportError:
    import zstandard
    _open = lambda p: zstandard.open(p, "rt", encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.environ.get("STL_DATA_DIR", ROOT.parent / "stl-grid-data"))
DB = ROOT / ".cache" / "draft.sqlite"
KEYS = ('"player-completed-slay', '"player-destroyed-tower"', '"team-completed-destroyTurretPlate', '"player-killed-player"',
        '"game-started-gameClock"', '"game-stopped-gameClock"', '"series-started-game"', '"team-won-game"')


def ts(s):
    return datetime.fromisoformat(s).timestamp()


def pos_of(state):
    p = ((state or {}).get("game") or {}).get("position")
    return (p["x"], p["y"]) if p else (None, None)


def parse(path):
    """-> (macro rows, gamelen rows) for one series feed. Rows are keyed by GRID game_id."""
    out, glen = [], {}
    game = None; run = None; acc = 0.0
    def now(t): return acc + (t - run if run is not None else 0)
    with _open(path) as f:
        for line in f:
            if not any(k in line for k in KEYS):
                continue
            env = json.loads(line); t = ts(env["occurredAt"])
            for ev in env["events"]:
                ty = ev["type"]; a = ev["actor"]
                if ty == "series-started-game":
                    game = ev["target"]["id"]; run = None; acc = 0.0
                elif ty == "game-started-gameClock":
                    if run is None: run = t
                elif ty == "game-stopped-gameClock":
                    if run is not None: acc += t - run; run = None
                    if game: glen[game] = acc
                elif ty == "team-won-game":
                    if game: glen[game] = now(t)
                elif game is None:
                    continue
                elif ty.startswith("player-completed-slay"):
                    st = a.get("state") or {}
                    x, y = pos_of(st)
                    out.append((game, st.get("teamId"), st.get("side"), now(t), "obj", ty[len("player-completed-slay"):], x, y))
                elif ty == "player-destroyed-tower":      # team-destroyed-tower is incomplete in the feed (4 of 9 in a sample game)
                    st = a.get("state") or {}
                    out.append((game, st.get("teamId"), st.get("side"), now(t), "tower", ev["target"]["id"], None, None))
                elif ty.startswith("team-completed-destroyTurretPlate"):
                    st = a.get("state") or {}
                    out.append((game, a["id"], st.get("side"), now(t), "plate", ty[len("team-completed-destroyTurretPlate"):], None, None))
                elif ty == "player-killed-player":
                    st = a.get("state") or {}
                    x, y = pos_of(st)
                    out.append((game, st.get("teamId"), st.get("side"), now(t), "kill", (ev["target"].get("state") or {}).get("name"), x, y))
    return out, glen


def work(args):
    sid, rel = args
    try:
        return sid, parse(DATA / rel), None
    except Exception as e:                       # one bad feed must not stop the batch
        return sid, ([], {}), repr(e)


def main():
    db = sqlite3.connect(DB)
    games = {(r[0], r[1]): r for r in db.execute("select series_id, game_id, game_no from game")}
    gno = {g: (s, n) for (s, g), (_, _, n) in games.items()}
    files = {r["series_id"]: r["file"] for r in csv.DictReader(open(DATA / "lol" / "series.csv", encoding="utf-8"))}
    sids = sorted({s for s, _ in games})
    db.executescript("drop table if exists macro; drop table if exists gamelen;"
                     "create table macro(series_id, game_no, game_id, team_id, side, t, kind, detail, x, y);"
                     "create table gamelen(series_id, game_no, game_id, secs);")
    errs = 0
    with ProcessPoolExecutor(max_workers=int(os.environ.get("MACRO_WORKERS", "2"))) as ex:
        for i, (sid, (rows, glen), err) in enumerate(ex.map(work, [(s, files[s]) for s in sids], chunksize=4)):
            if err: errs += 1; print("ERR", sid, err); continue
            for r in rows:
                if r[0] in gno:
                    s, n = gno[r[0]]
                    db.execute("insert into macro values (?,?,?,?,?,?,?,?,?,?)", (s, n, r[0], r[1], r[2], round(r[3], 1), r[4], r[5], r[6], r[7]))
            for g, secs in glen.items():
                if g in gno:
                    s, n = gno[g]; db.execute("insert into gamelen values (?,?,?,?)", (s, n, g, round(secs, 1)))
            if i % 100 == 0: print(i, "/", len(sids), flush=True)
    db.commit()
    print("macro rows", db.execute("select count(*) from macro").fetchone()[0], "gamelen", db.execute("select count(*) from gamelen").fetchone()[0], "errors", errs)


if __name__ == "__main__":
    main()
