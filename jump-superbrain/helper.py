# Local helper: panel <-> extension. Binds 127.0.0.1 only, no credentials.
# Jobs carry the packet the user approved. Results return here, then panel
# synthesizes. Stalled seats are dropped at timeout and named BLOCKED.
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

VERSION = "0.2"
PORT = 8797
_lock = threading.Lock()
_runs = {}   # run_id -> {created, timeout, seats:{name:{state,host,packet,reply,reason}}}


def new_run(prompt, seats, timeout=120):
    run_id = secrets.token_hex(8)
    with _lock:
        _runs[run_id] = {
            "created": time.time(), "timeout": timeout, "prompt": prompt,
            "seats": {s["name"]: {"state": "waiting", "host": s.get("host", ""),
                                  "packet": s.get("packet", ""), "reply": "",
                                  "reason": ""} for s in seats}}
    return run_id


def claim_job(host):
    """Extension content script claims the waiting job for its host."""
    now = time.time()
    with _lock:
        for run_id, run in _runs.items():
            if now - run["created"] > run["timeout"]:
                continue
            for name, seat in run["seats"].items():
                if seat["state"] == "waiting" and seat["host"] == host:
                    seat["state"] = "running"
                    return {"run_id": run_id, "seat": name,
                            "packet": seat["packet"],
                            "timeout": run["timeout"]}
    return None


def post_result(run_id, seat, state, reply="", reason=""):
    with _lock:
        run = _runs.get(run_id)
        if not run or seat not in run["seats"]:
            return False
        run["seats"][seat].update(state=state, reply=reply, reason=reason)
        return True


def run_status(run_id):
    now = time.time()
    with _lock:
        run = _runs.get(run_id)
        if not run:
            return None
        expired = now - run["created"] > run["timeout"]
        out = []
        for name, seat in run["seats"].items():
            state, reason = seat["state"], seat["reason"]
            if expired and state in ("waiting", "running"):
                state = "blocked"
                reason = reason or "timeout, seat dropped as stalled"
            out.append({"seat": name, "state": state, "reply": seat["reply"],
                        "reason": reason})
        finished = all(s["state"] in ("done", "blocked") for s in out)
        return {"run_id": run_id, "finished": finished, "seats": out,
                "elapsed": round(now - run["created"], 1)}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send({})

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/health":
            self._send({"ok": True, "app": "Oliver Jump Superbrain",
                        "version": VERSION})
        elif u.path == "/job":
            job = claim_job((q.get("host") or [""])[0])
            self._send({"job": job})
        elif u.path == "/run":
            st = run_status((q.get("id") or [""])[0])
            self._send(st or {"error": "unknown run"}, 200 if st else 404)
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        try:
            data = json.loads(self.rfile.read(
                int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception:
            data = {}
        if u.path == "/run":
            seats = data.get("seats") or []
            if not (1 <= len(seats) <= 8):
                self._send({"error": "pick 1 to 8 seats"}, 400)
                return
            rid = new_run(data.get("prompt", ""), seats,
                          int(data.get("timeout", 120)))
            self._send({"run_id": rid})
        elif u.path == "/result":
            ok = post_result(data.get("run_id", ""), data.get("seat", ""),
                             data.get("state", "blocked"),
                             data.get("reply", ""), data.get("reason", ""))
            self._send({"ok": ok}, 200 if ok else 404)
        else:
            self._send({"error": "not found"}, 404)


def serve(port=PORT):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    serve()
    print("Oliver Jump helper v" + VERSION + " on 127.0.0.1:" + str(PORT))
    while True:
        time.sleep(3600)
