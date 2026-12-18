"""Build a local draft database from the GRID starter data (never committed).

Usage: STL_DATA_DIR=../stl-grid-data python app/etl.py
Output: .cache/draft.sqlite (derived data; git-ignored, must stay on your machine).
"""
import csv, json, os, pathlib, sqlite3, sys, collections
try:
    from compression import zstd           # Python 3.14+
    _open = lambda p: zstd.open(p, "rt", encoding="utf-8")
except ImportError:                         # Python <=3.13: pip install zstandard
    import zstandard
    _open = lambda p: zstandard.open(p, "rt", encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.environ.get("STL_DATA_DIR", ROOT.parent / "stl-grid-data"))
OUT = ROOT / ".cache" / "draft.sqlite"

def rows(name):
    with open(DATA / "meta" / name, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["title"] == "lol"]

def draft_events(path):
    """Yield (seq, kind, team_id, side, champ_id, champ_name) for pick/ban events, in feed order."""
    with _open(path) as f:
        for line in f:
            if '"team-picked-character"' not in line and '"team-banned-character"' not in line:
                continue
            env = json.loads(line)
            for ev in env["events"]:
                t = ev["type"]
                if t not in ("team-picked-character", "team-banned-character"):
                    continue
                a = ev["actor"]
                side = (a.get("state") or {}).get("side")
                tg = ev["target"]
                nm = (tg.get("stateDelta") or {}).get("name") or (tg.get("state") or {}).get("name")
                yield (env["sequenceNumber"], "pick" if "picked" in t else "ban", a["id"], side, tg["id"], nm)

def main():
    games = [g for g in rows("games.csv") if g["session_valid"] == "True" and g["finished"] == "True"]
    rost = collections.defaultdict(list)
    for r in rows("rosters.csv"):
        rost[(r["series_id"], r["game_id"], r["team_id"])].append(r)
    chars = {r["character_id"]: r["name"] for r in rows("characters.csv")}
    series = {r["series_id"]: r for r in csv.DictReader(open(DATA / "lol" / "series.csv", encoding="utf-8"))}
    by_series = collections.defaultdict(list)
    for g in games:
        by_series[g["series_id"]].append(g)

    OUT.parent.mkdir(exist_ok=True)
    if OUT.exists(): OUT.unlink()
    db = sqlite3.connect(OUT)
    db.executescript("""
    create table game(series_id, game_no, game_id, event, stage, patch, started_at, blue_id, blue, red_id, red, winner_id, winner_side, series_len);
    create table act(series_id, game_no, seq, kind, team_id, side, champ, pos);  -- pos = order within the draft (1..20)
    create table pickrole(series_id, game_no, team_id, side, player, champ);
    """)
    ok = bad = 0; reasons = collections.Counter()
    for sid, gs in by_series.items():
        gs.sort(key=lambda g: g["started_at"])
        path = DATA / series[sid]["file"] if sid in series else None
        if not path or not path.exists(): reasons["nofile"] += 1; continue
        ev = list(draft_events(path))
        if len(ev) != 20 * len(gs):
            reasons["count_mismatch"] += 1; bad += 1; continue
        good = True; batch = []
        for i, g in enumerate(gs):
            chunk = ev[20 * i:20 * i + 20]
            picks = collections.defaultdict(set)
            for (seq, kind, tid, side, cid, nm) in chunk:
                if kind == "pick": picks[tid].add(chars.get(cid, nm))
            for tid in (g["team1_id"], g["team2_id"]):
                if picks[tid] != {r["character_name"] for r in rost[(sid, g["game_id"], tid)]}:
                    good = False
            if not good: break
            blue = (g["team1_id"], g["team1_name"]) if g["team1_side"] == "blue" else (g["team2_id"], g["team2_name"])
            red = (g["team2_id"], g["team2_name"]) if g["team1_side"] == "blue" else (g["team1_id"], g["team1_name"])
            ws = "blue" if g["winner_team_id"] == blue[0] else ("red" if g["winner_team_id"] == red[0] else None)
            batch.append(("game", (sid, i + 1, g["game_id"], series[sid]["event"], series[sid]["stage"], g["patch"], g["started_at"], blue[0], blue[1], red[0], red[1], g["winner_team_id"], ws, len(gs))))
            for pos, (seq, kind, tid, side, cid, nm) in enumerate(chunk, 1):
                batch.append(("act", (sid, i + 1, seq, kind, tid, side, chars.get(cid, nm), pos)))
            for tid in (g["team1_id"], g["team2_id"]):
                for r in rost[(sid, g["game_id"], tid)]:
                    batch.append(("pickrole", (sid, i + 1, tid, r["side"], r["player_name"], r["character_name"])))
        if not good: reasons["roster_mismatch"] += 1; bad += 1; continue
        for tbl, row in batch:
            db.execute(f"insert into {tbl} values ({','.join('?' * len(row))})", row)
        ok += 1
    db.commit()
    n = db.execute("select count(*) from game").fetchone()[0]
    print(f"series ok={ok} skipped={bad} {dict(reasons)} games={n}")

if __name__ == "__main__":
    main()
