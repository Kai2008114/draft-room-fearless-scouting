"""Stdlib-only HTTP server: static UI + JSON API.  python app/server.py  ->  http://127.0.0.1:8765"""
import json, pathlib, sys, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import analysis

WEB = pathlib.Path(__file__).resolve().parent.parent / "web"
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); d = analysis.get()
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/favicon.ico":
            self.send_response(204); self.end_headers(); return
        if u.path == "/api/teams": return self._json(d.team_list())
        if u.path == "/api/champs": return self._json(d.champs)
        if u.path == "/api/model": return self._json({"eval": d.eval, "games": len(d.games), "champs": len(d.champs), "order": analysis.ORDER, "kind": analysis.KIND})
        if u.path == "/api/profile":
            t = d.find_team(q.get("team", ""))
            return self._json(d.profile(t)) if t else self._json({"error": "team not found"}, 404)
        if u.path == "/api/macro":
            t = d.find_team(q.get("team", ""))
            if not t or not d.m: return self._json({"error": "team not found or macro data missing"}, 404)
            return self._json(d.m.team(t))
        if u.path == "/api/fightmap":
            t = d.find_team(q.get("team", ""))
            if not t or not d.m: return self._json({"error": "team not found or macro data missing"}, 404)
            return self._json(d.m.fightmap(t, q.get("phase", "early")))
        p = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
        f = (WEB / p).resolve()
        if WEB not in f.parents or not f.is_file(): return self._json({"error": "not found"}, 404)
        b = f.read_bytes()
        self.send_response(200); self.send_header("Content-Type", MIME.get(f.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path); d = analysis.get()
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if u.path == "/api/recommend":
            us, opp = d.find_team(body["us"]), d.find_team(body["opp"])
            if not us or not opp: return self._json({"error": "team not found"}, 404)
            locked = set(body.get("locked", []))
            r = d.recommend(us, opp, locked, body.get("us_side", "blue"), body.get("bans", []),
                            body.get("picks_us", []), body.get("picks_opp", []), int(body["turn"]))
            return self._json(r)
        if u.path == "/api/pace":
            if not d.m: return self._json({"error": "macro data missing"}, 404)
            return self._json({"us": d.m.pace(body.get("picks_us", [])), "opp": d.m.pace(body.get("picks_opp", []))})
        if u.path == "/api/winprob":
            us, opp = d.find_team(body["us"]), d.find_team(body["opp"])
            side = body.get("us_side", "blue")
            pu, po = body.get("picks_us", []), body.get("picks_opp", [])
            eu, eo = d.elo.get(us, 1500), d.elo.get(opp, 1500)
            b, r = (pu, po) if side == "blue" else (po, pu)
            eb, er = (eu, eo) if side == "blue" else (eo, eu)
            p = d.win_prob(b, r, eb, er)
            return self._json({"us": round(p if side == "blue" else 1 - p, 4)})
        return self._json({"error": "not found"}, 404)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    analysis.get()
    print(f"Draft Room ready: http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
