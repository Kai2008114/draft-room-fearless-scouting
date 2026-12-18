"""Draft analytics for Fearless-Draft League of Legends scouting.

Everything here reads .cache/draft.sqlite (built by etl.py from the local GRID clone).
Every number returned carries its sample size `n` so coaches can judge how much to trust it.
"""
import math, sqlite3, pathlib, collections, random

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / ".cache" / "draft.sqlite"

# Draft order by *selection priority*: F = team with first selection (not always blue side), S = the other team.
ORDER = ["F", "S", "F", "S", "F", "S",            # ban phase 1
         "F", "S", "S", "F", "F", "S",            # pick phase 1
         "S", "F", "S", "F",                      # ban phase 2
         "S", "F", "F", "S"]                      # pick phase 2
KIND = ["ban"] * 6 + ["pick"] * 6 + ["ban"] * 4 + ["pick"] * 4


class Data:
    def __init__(self, path=DB):
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        self.games = [dict(r) for r in db.execute("select * from game order by started_at")]
        self.gkey = {(g["series_id"], g["game_no"]): g for g in self.games}
        self.acts = collections.defaultdict(list)
        for r in db.execute("select * from act order by series_id, game_no, pos"):
            self.acts[(r["series_id"], r["game_no"])].append(dict(r))
        self.players = collections.defaultdict(list)
        for r in db.execute("select * from pickrole"):
            self.players[(r["series_id"], r["game_no"], r["team_id"])].append(dict(r))
        self.champs = sorted({a["champ"] for al in self.acts.values() for a in al})
        self.cidx = {c: i for i, c in enumerate(self.champs)}
        self.teams = {}
        for g in self.games:
            self.teams[g["blue_id"]] = g["blue"]; self.teams[g["red_id"]] = g["red"]
        self._prep()
        self.m = None
        if sqlite3.connect(path).execute("select count(*) from sqlite_master where name='macro'").fetchone()[0]:
            from macro import Macro
            self.m = Macro(self, path)
        self._fit()

    # ---- derived per-game records -------------------------------------------------
    def _prep(self):
        """Per game: picks/bans per team id, locked-out champions (Fearless), team Elo before the game."""
        self.G = []
        elo = collections.defaultdict(lambda: 1500.0)
        series_used = collections.defaultdict(set)      # series -> champions picked in earlier games (locked)
        self.team_games = collections.defaultdict(list)
        for g in self.games:
            sid, n = g["series_id"], g["game_no"]
            al = self.acts[(sid, n)]
            rec = {"g": g, "picks": {g["blue_id"]: [], g["red_id"]: []}, "bans": {g["blue_id"]: [], g["red_id"]: []}}
            for a in al:
                rec["picks" if a["kind"] == "pick" else "bans"][a["team_id"]].append(a["champ"])
            rec["fp_side"] = al[0]["side"] if al else "blue"
            rec["locked"] = set(series_used[sid])
            rec["elo"] = (elo[g["blue_id"]], elo[g["red_id"]])
            self.G.append(rec)
            for t in (g["blue_id"], g["red_id"]):
                self.team_games[t].append(rec)
            series_used[sid] |= set(rec["picks"][g["blue_id"]]) | set(rec["picks"][g["red_id"]])
            if g["winner_side"]:
                eb, er = elo[g["blue_id"]], elo[g["red_id"]]
                p = 1 / (1 + 10 ** ((er - eb) / 400))
                s = 1.0 if g["winner_side"] == "blue" else 0.0
                elo[g["blue_id"]] += 24 * (s - p); elo[g["red_id"]] -= 24 * (s - p)
        self.elo = dict(elo)

    # ---- win-probability model ---------------------------------------------------
    def _feat(self, blue, red, elo_b, elo_r, use_elo=True, use_champs=True):
        f = {"side": 1.0}
        if use_elo:
            f["elo"] = (elo_b - elo_r) / 100.0
        if use_champs:
            for c in blue: f["c:" + c] = f.get("c:" + c, 0) + 1.0
            for c in red: f["c:" + c] = f.get("c:" + c, 0) - 1.0
        return f

    @staticmethod
    def _train(X, y, l2, epochs=400, lr=0.15):
        w = collections.defaultdict(float)
        n = len(X)
        for _ in range(epochs):
            grad = collections.defaultdict(float)
            for f, t in zip(X, y):
                z = sum(w[k] * v for k, v in f.items())
                p = 1 / (1 + math.exp(-max(-30, min(30, z))))
                for k, v in f.items():
                    grad[k] += (p - t) * v
            for k in list(grad):
                reg = 0 if k in ("side", "elo") else l2 * w[k]
                w[k] -= lr * (grad[k] / n + reg)
        return dict(w)

    @staticmethod
    def _score(w, X, y):
        ll = acc = 0
        for f, t in zip(X, y):
            z = sum(w.get(k, 0) * v for k, v in f.items())
            p = min(max(1 / (1 + math.exp(-z)), 1e-6), 1 - 1e-6)
            ll -= t * math.log(p) + (1 - t) * math.log(1 - p)
            acc += (p > .5) == (t == 1)
        return {"logloss": round(ll / len(X), 4), "acc": round(acc / len(X), 4), "n": len(X)}

    def _fit(self):
        rows = [r for r in self.G if r["g"]["winner_side"] and len(r["picks"][r["g"]["blue_id"]]) == 5]
        cut = int(len(rows) * .8)
        def mk(rs, **kw):
            X = [self._feat(r["picks"][r["g"]["blue_id"]], r["picks"][r["g"]["red_id"]], *r["elo"], **kw) for r in rs]
            y = [1 if r["g"]["winner_side"] == "blue" else 0 for r in rs]
            return X, y
        self.eval = {}
        for name, kw, l2 in [("side only", dict(use_elo=False, use_champs=False), 0),
                             ("team strength (Elo)", dict(use_elo=True, use_champs=False), 0),
                             ("draft only", dict(use_elo=False, use_champs=True), 0.05),
                             ("draft + team strength", dict(use_elo=True, use_champs=True), 0.05)]:
            Xtr, ytr = mk(rows[:cut], **kw); Xte, yte = mk(rows[cut:], **kw)
            w = self._train(Xtr, ytr, l2, epochs=200)
            self.eval[name] = self._score(w, Xte, yte)
        self.eval["split"] = f"train first {cut} games, test last {len(rows) - cut} (chronological)"
        X, y = mk(rows, use_elo=True, use_champs=True)
        self.w = self._train(X, y, 0.05, epochs=300)

    def win_prob(self, blue, red, elo_b=1500., elo_r=1500., team_strength=True):
        f = self._feat(blue, red, elo_b if team_strength else 0, elo_r if team_strength else 0)
        z = sum(self.w.get(k, 0) * v for k, v in f.items())
        return 1 / (1 + math.exp(-z))

    # ---- team profile (scouting) -------------------------------------------------
    def find_team(self, q):
        q = str(q).lower()
        for t, n in self.teams.items():
            if t == q or n.lower() == q: return t
        for t, n in self.teams.items():
            if q in n.lower(): return t
        return None

    def team_list(self):
        out = []
        for t, name in self.teams.items():
            gs = self.team_games[t]
            if len(gs) >= 8:
                wins = sum(1 for r in gs if r["g"]["winner_id"] == t)
                out.append({"id": t, "name": name, "games": len(gs), "wins": wins, "elo": round(self.elo.get(t, 1500)),
                            "last": gs[-1]["g"]["started_at"][:10]})
        return sorted(out, key=lambda x: (-int(x["last"].replace("-", "")), -x["games"]))

    def profile(self, tid):
        gs = self.team_games[tid]
        N = len(gs)
        def side_of(r): return "blue" if r["g"]["blue_id"] == tid else "red"
        pick, ban_by, ban_against = collections.Counter(), collections.Counter(), collections.Counter()
        pwin = collections.Counter(); first_rot = collections.Counter(); byg = collections.defaultdict(collections.Counter)
        gcount = collections.Counter()
        opp = lambda r: r["g"]["red_id"] if r["g"]["blue_id"] == tid else r["g"]["blue_id"]
        for r in gs:
            won = r["g"]["winner_id"] == tid
            gn = min(r["g"]["game_no"], 3)
            gcount[gn] += 1
            for c in r["picks"][tid]:
                pick[c] += 1; pwin[c] += won; byg[gn][c] += 1
            for c in r["bans"][tid]: ban_by[c] += 1
            for c in r["bans"][opp(r)]: ban_against[c] += 1
            al = self.acts[(r["g"]["series_id"], r["g"]["game_no"])]
            fp = [a for a in al if a["kind"] == "pick"]
            if fp and fp[0]["team_id"] == tid:
                first_rot[fp[0]["champ"]] += 1
        wins = sum(1 for r in gs if r["g"]["winner_id"] == tid)
        bw = [r for r in gs if side_of(r) == "blue"]; rw = [r for r in gs if side_of(r) == "red"]
        wr = lambda rs: {"n": len(rs), "w": sum(1 for r in rs if r["g"]["winner_id"] == tid)}
        champ_rows = []
        for c, k in pick.most_common(25):
            champ_rows.append({"champ": c, "picked": k, "pick_rate": round(k / N, 3), "wins": pwin[c], "n": k,
                               "g1": byg[1][c], "g2": byg[2][c], "g3p": byg[3][c]})
        bans_for = [{"champ": c, "n": k, "rate": round(k / N, 3)} for c, k in ban_by.most_common(12)]
        bans_vs = [{"champ": c, "n": k, "rate": round(k / N, 3)} for c, k in ban_against.most_common(12)]
        # player signatures
        sig = collections.defaultdict(lambda: collections.Counter()); sigw = collections.Counter()
        for r in gs:
            s = r["g"]["series_id"], r["g"]["game_no"], tid
            for p in self.players[s]:
                sig[p["player"]][p["champ"]] += 1
                sigw[(p["player"], p["champ"])] += r["g"]["winner_id"] == tid
        players = []
        for p, cnt in sig.items():
            tot = sum(cnt.values())
            if tot >= 6:
                players.append({"player": p, "games": tot, "top": [{"champ": c, "n": k, "w": sigw[(p, c)]} for c, k in cnt.most_common(4)]})
        players.sort(key=lambda x: -x["games"])
        return {"id": tid, "name": self.teams[tid], "games": N, "wins": wins, "elo": round(self.elo.get(tid, 1500)),
                "blue": wr(bw), "red": wr(rw), "by_game": dict(gcount), "picks": champ_rows, "bans_by": bans_for,
                "bans_against": bans_vs, "players": players[:6], "insights": self.insights(tid, pick, N),
                "last": gs[-1]["g"]["started_at"][:10]}

    def insights(self, tid, pick, N):
        """Evidence-backed, coach-readable findings about one opponent."""
        out = []
        gs = self.team_games[tid]
        top = [c for c, _ in pick.most_common(3)]
        if top and N >= 8:
            c0, k0 = pick.most_common(1)[0]
            w0 = sum(1 for r in gs if c0 in r["picks"][tid] and r["g"]["winner_id"] == tid)
            out.append({"kind": "comfort", "n": k0, "text": f"Most-played champion: {c0} in {k0}/{N} games ({k0 * 100 // N}%), won {w0}.",
                        "champs": [c0]})
        # Fearless pool burn: how do they fare when their top-3 are locked out?
        locked_n = lock_w = free_n = free_w = 0
        for r in gs:
            if r["g"]["game_no"] == 1: continue
            lk = len(set(top) & r["locked"])
            w = r["g"]["winner_id"] == tid
            if lk >= 1: locked_n += 1; lock_w += w
            else: free_n += 1; free_w += w
        if locked_n >= 5 and free_n >= 5:
            out.append({"kind": "fearless", "n": locked_n + free_n,
                        "text": (f"Fearless lock effect: in Game 2+ with at least one of their top-3 ({', '.join(top)}) already locked they win "
                                 f"{lock_w}/{locked_n} ({lock_w * 100 // locked_n}%); when none are locked {free_w}/{free_n} ({free_w * 100 // free_n}%)."),
                        "champs": top})
        # Game-1 vs later priority shift
        g1 = [r for r in gs if r["g"]["game_no"] == 1]; later = [r for r in gs if r["g"]["game_no"] >= 3]
        if len(g1) >= 8 and len(later) >= 8:
            c1 = collections.Counter(c for r in g1 for c in r["picks"][tid]); c3 = collections.Counter(c for r in later for c in r["picks"][tid])
            shifts = sorted(((c3[c] / len(later) - c1[c] / len(g1), c) for c in set(c1) | set(c3)))
            drop, gain = shifts[0], shifts[-1]
            if gain[0] > .08:
                out.append({"kind": "shift", "n": len(later),
                            "text": (f"Game 3+ draft shift (n={len(later)} vs {len(g1)} Game-1 drafts): picks up {gain[1]} "
                                     f"(+{round(gain[0] * 100)}pp) once the Game-1 staples run dry; {drop[1]} falls {round(-drop[0] * 100)}pp."),
                            "champs": [gain[1], drop[1]]})
        # Blue/red asymmetry
        b = [r for r in gs if r["g"]["blue_id"] == tid]; rd = [r for r in gs if r["g"]["red_id"] == tid]
        if len(b) >= 10 and len(rd) >= 10:
            bw = sum(1 for r in b if r["g"]["winner_id"] == tid); rw = sum(1 for r in rd if r["g"]["winner_id"] == tid)
            if abs(bw / len(b) - rw / len(rd)) > .15:
                s = "blue" if bw / len(b) > rw / len(rd) else "red"
                out.append({"kind": "side", "n": N, "text": f"Side split: {bw}/{len(b)} on blue vs {rw}/{len(rd)} on red - noticeably stronger on {s}.", "champs": []})
        return out

    # ---- Fearless draft board ----------------------------------------------------
    def board(self, series):
        """series: dict(us=teamId, opp=teamId, games=[{picks_us, picks_opp}], current={...})  -> locked + availability"""
        locked = set()
        for gm in series.get("games", []):
            locked |= set(gm.get("us", [])) | set(gm.get("opp", []))
        return locked

    def recommend(self, us, opp, locked, us_side, bans, picks_us, picks_opp, turn):
        """Suggestions for the next action. turn = index into ORDER (0..19). Returns ranked list with evidence."""
        kind = KIND[turn]
        taken = set(locked) | set(bans) | set(picks_us) | set(picks_opp)
        avail = [c for c in self.champs if c not in taken]
        e_us, e_opp = self.elo.get(us, 1500), self.elo.get(opp, 1500)
        if us_side == "blue": eb, er = e_us, e_opp
        else: eb, er = e_opp, e_us
        def wp_us(pu, po):
            b, r = (pu, po) if us_side == "blue" else (po, pu)
            p = self.win_prob(b, r, eb, er)
            return p if us_side == "blue" else 1 - p
        base = wp_us(picks_us, picks_opp)
        out = []
        og = self.team_games[opp]; ug = self.team_games[us]
        opp_pick = collections.Counter(c for r in og for c in r["picks"][opp])
        us_pick = collections.Counter(c for r in ug for c in r["picks"][us])
        # opponent's pick likelihood among *still available* champions (Fearless-renormalised)
        pool = sum(opp_pick[c] for c in avail) or 1
        upool = sum(us_pick[c] for c in avail) or 1
        opp_wr = collections.Counter();
        for r in og:
            for c in r["picks"][opp]: opp_wr[c] += r["g"]["winner_id"] == opp
        for c in avail:
            if kind == "ban":
                # banning c: opponent loses it. gain = how much they'd have gained from it, weighted by chance they take it
                p_take = opp_pick[c] / max(1, len(og))
                delta = base - wp_us(picks_us, picks_opp + [c])
                score = p_take * 60 + max(delta, 0) * 100
                if opp_pick[c] == 0 and delta < .004: continue
                out.append({"champ": c, "score": round(score, 2), "why": [
                    f"{self.teams[opp]} picks it in {opp_pick[c]}/{len(og)} games ({opp_pick[c] * 100 // max(1, len(og))}%), won {opp_wr[c]}",
                    f"model: {self.teams[opp]} adding it shifts {self.teams[us]}'s win chance {round(-delta * 100, 1):+}pp"],
                    "n": opp_pick[c], "delta_pp": round(-delta * 100, 1)})
            else:
                delta = wp_us(picks_us + [c], picks_opp) - base
                comfort = us_pick[c] / upool
                score = delta * 100 + comfort * 120
                out.append({"champ": c, "score": round(score, 2), "why": [
                    f"model: adding it shifts {self.teams[us]}'s win chance {round(delta * 100, 1):+}pp",
                    f"{self.teams[us]} played it in {us_pick[c]}/{len(ug)} games ({us_pick[c] * 100 // max(1, len(ug))}%)",
                    f"{opp_pick[c] * 100 // max(1, len(og))}% of {self.teams[opp]}'s games include it"],
                    "n": us_pick[c], "delta_pp": round(delta * 100, 1)})
        out.sort(key=lambda x: -x["score"])
        return {"kind": kind, "base_win": round(base, 4), "suggestions": out[:8], "available": len(avail)}


_data = None
def get():
    global _data
    if _data is None:
        _data = Data()
    return _data


if __name__ == "__main__":
    d = Data()
    print(len(d.games), "games", len(d.champs), "champs")
    for k, v in d.eval.items(): print(k, v)
    t = d.find_team("Cloud9")
    p = d.profile(t)
    print(p["name"], p["games"], p["wins"], p["elo"])
    for i in p["insights"]: print("-", i["text"])
