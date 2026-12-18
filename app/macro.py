"""Macro layer: objective priority, tempo timings, fight locations and comp pace, from the GRID macro events.

Every statistic returns its sample size. Jungle *route* (camp order) is NOT in the feed: only objective monsters
(scuttlers, grubs, drakes, herald, baron) emit events, so "jungle pathing" here means scuttle side/timing and
objective contest timing - the only jungle signals the data really supports.
"""
import collections, sqlite3, statistics

DRAKES = ("Hextech", "Mountain", "Cloud", "Ocean", "Chemtech", "Infernal")


def mmss(s):
    return f"{int(s // 60)}:{int(s % 60):02d}"


class Macro:
    def __init__(self, d, path):
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        self.rows = collections.defaultdict(list)
        for r in db.execute("select * from macro order by series_id, game_no, t"):
            self.rows[(r["series_id"], r["game_no"])].append(dict(r))
        self.length = {(r["series_id"], r["game_no"]): r["secs"] for r in db.execute("select * from gamelen")}
        self.d = d
        self.facts = {}                           # (series, game) -> per-team facts
        for rec in d.G:
            g = rec["g"]; k = (g["series_id"], g["game_no"])
            if k in self.length:
                self.facts[k] = self._facts(k, g)
        self._baseline()
        self._pace()

    # ---- per game, per team --------------------------------------------------------
    def _facts(self, k, g):
        rows = self.rows.get(k, [])
        T = (g["blue_id"], g["red_id"])
        out = {t: {} for t in T}
        def first(pred):
            for r in rows:
                if pred(r): return r
        scut = first(lambda r: r["kind"] == "obj" and r["detail"].startswith("RiftScuttle"))
        herald = first(lambda r: r["kind"] == "obj" and r["detail"] == "RiftHerald")
        drakes = [r for r in rows if r["kind"] == "obj" and r["detail"].endswith("Drake")]
        grubs = [r for r in rows if r["kind"] == "obj" and r["detail"] == "VoidGrub"]
        baron = first(lambda r: r["kind"] == "obj" and r["detail"] == "Baron")
        atak = first(lambda r: r["kind"] == "obj" and "Atakhan" in r["detail"])
        tower = first(lambda r: r["kind"] == "tower")
        kill = first(lambda r: r["kind"] == "kill")
        cnt = lambda lst, t: sum(1 for r in lst if r["team_id"] == t)
        for t in T:
            o = T[1] if t == T[0] else T[0]
            f = out[t]
            f["first_scuttle"] = (bool(scut) and scut["team_id"] == t, scut["t"] if scut and scut["team_id"] == t else None)
            if scut and scut["team_id"] == t:
                f["scuttle_side"] = "top" if scut["detail"].endswith("Top") else "bot"
            gt = [r["t"] for r in grubs if r["team_id"] == t]
            f["first_grub"] = (bool(grubs) and grubs[0]["team_id"] == t, grubs[0]["t"] if grubs and grubs[0]["team_id"] == t else None)
            f["grub_lead"] = (cnt(grubs, t) > cnt(grubs, o), min(gt) if gt else None)
            f["herald"] = (bool(herald) and herald["team_id"] == t, herald["t"] if herald and herald["team_id"] == t else None)
            f["first_drake"] = (bool(drakes) and drakes[0]["team_id"] == t, drakes[0]["t"] if drakes and drakes[0]["team_id"] == t else None)
            f["drake_lead"] = (cnt(drakes, t) > cnt(drakes, o), None)
            f["first_tower"] = (bool(tower) and tower["team_id"] == t, tower["t"] if tower and tower["team_id"] == t else None)
            if tower and tower["team_id"] == t:
                f["tower_lane"] = tower["detail"].split("-")[2]
            f["first_blood"] = (bool(kill) and kill["team_id"] == t, kill["t"] if kill and kill["team_id"] == t else None)
            f["first_baron"] = (bool(baron) and baron["team_id"] == t, baron["t"] if baron and baron["team_id"] == t else None)
            f["atakhan"] = (bool(atak) and atak["team_id"] == t, atak["t"] if atak and atak["team_id"] == t else None)
            k10 = sum(1 for r in rows if r["kind"] == "kill" and r["t"] <= 600 and r["team_id"] == t)
            k10o = sum(1 for r in rows if r["kind"] == "kill" and r["t"] <= 600 and r["team_id"] == o)
            f["kill_diff10"] = k10 - k10o
            f["plates14"] = sum(1 for r in rows if r["kind"] == "plate" and r["t"] <= 840 and r["team_id"] == t)
        return out

    OBJ = [("first_scuttle", "First scuttle crab", "scuttle"), ("first_grub", "First void grub", "grub"),
           ("grub_lead", "More grubs than opponent", "grub"), ("herald", "Rift Herald", "herald"),
           ("first_drake", "First drake", "drake"), ("drake_lead", "More drakes overall", "drake"),
           ("first_blood", "First blood", "kill"), ("first_tower", "First tower", "tower"),
           ("first_baron", "First Baron", "baron"), ("atakhan", "Atakhan", "atakhan")]

    def _baseline(self):
        """League-wide win rate when a team achieves each objective (context for team-level lifts)."""
        self.base = {}
        for key, *_ in self.OBJ:
            n = w = 0
            for k, fx in self.facts.items():
                g = self.d.gkey[k]
                for t, f in fx.items():
                    if f[key][0]:
                        n += 1; w += g["winner_id"] == t
            self.base[key] = {"n": n, "w": w}

    # ---- team macro profile -----------------------------------------------------------
    def team(self, tid):
        gs = [(k, fx[tid]) for k, fx in self.facts.items() if tid in fx]
        N = len(gs)
        win = lambda k: self.d.gkey[k]["winner_id"] == tid
        rows = []
        for key, label, grp in self.OBJ:
            yes = [(k, f) for k, f in gs if f[key][0]]; no = [(k, f) for k, f in gs if not f[key][0]]
            ts = [f[key][1] for k, f in yes if f[key][1] is not None]
            rows.append({"key": key, "label": label, "group": grp, "n_yes": len(yes), "N": N,
                         "rate": round(len(yes) / N, 3) if N else 0,
                         "median_t": round(statistics.median(ts)) if ts else None,
                         "median_txt": mmss(statistics.median(ts)) if ts else None,
                         "w_yes": sum(win(k) for k, _ in yes), "w_no": sum(win(k) for k, _ in no), "n_no": len(no),
                         "league_wr": round(self.base[key]["w"] / max(1, self.base[key]["n"]), 3)})
        lens = [self.length[k] for k, _ in gs]
        wl = [self.length[k] for k, _ in gs if win(k)]
        scut = collections.Counter(f["scuttle_side"] for _, f in gs if f.get("scuttle_side"))
        lane = collections.Counter(f["tower_lane"] for _, f in gs if f.get("tower_lane"))
        kd = [f["kill_diff10"] for _, f in gs]
        return {"games": N, "objectives": rows,
                "length": {"median": mmss(statistics.median(lens)) if lens else None, "n": len(lens),
                           "win_median": mmss(statistics.median(wl)) if wl else None,
                           "short_wr": self._len_wr(gs, win, lambda s: s < 1800), "long_wr": self._len_wr(gs, win, lambda s: s >= 2100)},
                "scuttle_side": dict(scut), "first_tower_lane": dict(lane),
                "kill_diff10": {"mean": round(sum(kd) / len(kd), 2) if kd else 0, "n": len(kd),
                                "ahead": sum(1 for x in kd if x > 0), "behind": sum(1 for x in kd if x < 0)},
                "plates14": round(sum(f["plates14"] for _, f in gs) / N, 2) if N else 0,
                "playbook": self.playbook(tid, rows, gs)}

    def _len_wr(self, gs, win, pred):
        s = [k for k, _ in gs if pred(self.length[k])]
        return {"n": len(s), "w": sum(win(k) for k in s)}

    def playbook(self, tid, rows, gs):
        """Auto-written, evidence-backed 'how to beat them' macro notes."""
        name = self.d.teams[tid]; out = []
        cands = []
        for r in rows:
            # only early, contestable objectives: Baron/drake-lead are consequences of leading, not levers
            if r["key"] in ("first_scuttle", "first_grub", "grub_lead", "herald", "first_drake", "first_tower") and r["n_yes"] >= 12 and r["n_no"] >= 12:
                wy, wn = r["w_yes"] / r["n_yes"], r["w_no"] / r["n_no"]
                cands.append((wy - wn, r, wy, wn))
        cands.sort(key=lambda x: -x[0])
        for lift, r, wy, wn in cands[:2]:
            if lift < .15: continue
            when = f" Their median is {r['median_txt']} - be set up ~30s earlier." if r["median_t"] and r["group"] != "kill" else ""
            out.append({"n": r["n_yes"] + r["n_no"],
                        "text": (f"{name} win {r['w_yes']}/{r['n_yes']} ({round(wy * 100)}%) when they get: {r['label'].lower()}, "
                                 f"only {r['w_no']}/{r['n_no']} ({round(wn * 100)}%) when they don't (correlation, not proof). Contest it.{when}")})
        slow = [r for r in rows if r["key"] in ("first_drake", "first_tower") and r["n_yes"] >= 12 and r["rate"] < .4]
        for r in slow[:1]:
            out.append({"n": r["N"], "text": f"{name} get {r['label'].lower()} in only {r['n_yes']}/{r['N']} games - a priority they concede."})
        return out

    # ---- fight map ----------------------------------------------------------------------
    def fightmap(self, tid, phase="early", bins=15):
        """Kill locations (killer position) binned on the 15x15 grid. phase early<=14min, mid 14-25, late >25."""
        lo, hi = {"early": (0, 840), "mid": (840, 1500), "late": (1500, 1e9)}[phase]
        got = [[0] * bins for _ in range(bins)]; lost = [[0] * bins for _ in range(bins)]
        ng = ngot = nlost = 0
        for k, fx in self.facts.items():
            if tid not in fx: continue
            ng += 1
            for r in self.rows[k]:
                if r["kind"] != "kill" or r["x"] is None or not (lo <= r["t"] < hi): continue
                bx = min(bins - 1, max(0, int(r["x"] / 15000 * bins))); by = min(bins - 1, max(0, int(r["y"] / 15000 * bins)))
                if r["team_id"] == tid: got[by][bx] += 1; ngot += 1
                else: lost[by][bx] += 1; nlost += 1
        return {"bins": bins, "got": got, "lost": lost, "games": ng, "kills": ngot, "deaths": nlost, "phase": phase}

    # ---- comp pace (links macro to draft) -----------------------------------------------
    def _pace(self):
        by = collections.defaultdict(list)
        for k in self.facts:
            g = self.d.gkey[k]; rec = next((r for r in self.d.G if r["g"] is g), None)
            if rec is None: continue
            for t, ps in rec["picks"].items():
                for c in ps: by[c].append(self.length[k] / 60)
        allm = [x for v in by.values() for x in v]
        self.mean_len = sum(allm) / len(allm) if allm else 32
        self.champ_len = {c: (sum(v) / len(v), len(v)) for c, v in by.items() if len(v) >= 8}

    def pace(self, picks):
        """Shrunk mean game length (minutes) over picked champions that have >=8 games of history."""
        parts = []
        for c in picks:
            if c in self.champ_len:
                m, n = self.champ_len[c]
                parts.append((c, round((m * n + self.mean_len * 15) / (n + 15), 1), n))   # shrink toward league mean
        if not parts: return {"mean": round(self.mean_len, 1), "league": round(self.mean_len, 1), "champs": [], "known": 0}
        return {"mean": round(sum(p[1] for p in parts) / len(parts), 1), "league": round(self.mean_len, 1),
                "champs": parts, "known": len(parts)}
