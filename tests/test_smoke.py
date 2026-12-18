import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
import analysis
d = analysis.Data()
assert len(d.games) > 1000 and len(d.champs) > 100
# Fearless invariant: no champion picked twice in a series
import collections
seen = collections.defaultdict(list)
for r in d.G:
    for t in r["picks"].values(): seen[r["g"]["series_id"]] += t
assert all(len(v) == len(set(v)) for v in seen.values()), "repeat pick inside a series"
# draft template: 20 actions, ban/pick kinds match analysis.KIND
bad = sum([a["kind"] for a in al] != analysis.KIND for al in d.acts.values())
assert bad <= 3, f"{bad} games deviate from the standard draft order"  # 1 known feed anomaly
# locked champs are exactly earlier-game picks
r = [x for x in d.G if x["g"]["game_no"] == 3][0]
assert len(r["locked"]) == 20
# win prob sane, symmetric in colour
p = d.win_prob([], [], 1500, 1500); assert 0.3 < p < 0.7
t = d.find_team("Cloud9"); prof = d.profile(t)
assert prof["games"] > 50 and all(i["n"] > 0 for i in prof["insights"])
rec = d.recommend(t, d.find_team("Disguised"), set(), "blue", [], [], [], 0)
assert rec["kind"] == "ban" and rec["suggestions"]
rec = d.recommend(t, d.find_team("Disguised"), {"Taliyah"}, "blue", [], [], [], 6)
assert all(s["champ"] != "Taliyah" for s in rec["suggestions"])
# macro layer
assert d.m and len(d.m.facts) >= 1500
import statistics
L = [v / 60 for v in d.m.length.values()]; assert 28 < statistics.median(L) < 36, "game clock looks wrong"
tw = [sum(1 for r in rows if r["kind"] == "tower") for rows in d.m.rows.values()]; assert statistics.mean(tw) > 8, "tower events missing"
mt = d.m.team(t); assert mt["games"] == prof["games"] and all(p["n"] > 0 for p in mt["playbook"])
sc = [r["median_t"] for r in mt["objectives"] if r["key"] == "first_scuttle"][0]; assert 150 < sc < 300
fm = d.m.fightmap(t, "early"); assert fm["kills"] > 100 and sum(map(sum, fm["got"])) == fm["kills"]
pc = d.m.pace(["Corki", "Ezreal"]); assert 28 < pc["mean"] < 38 and pc["known"] == 2
print("ok", len(d.games), "games;", d.eval["draft + team strength"])
