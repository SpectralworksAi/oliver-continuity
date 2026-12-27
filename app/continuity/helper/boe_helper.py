"""Optional Oliver Continuity helper mirror. The extension saves without it.
If running, records are also written to data/ with read-back verify."""
import hashlib, json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.0.23"
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

def fnv(text):
    h = 0x811C9DC5
    for ch in text:
        h ^= ord(ch); h = (h * 0x01000193) & 0xFFFFFFFF
    return "%08x:%d" % (h, len(text))

class HelperServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

class H(BaseHTTPRequestHandler):
    timeout = 30
    def _send(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers(); self.close_connection = True
        try: self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError): pass
    def do_OPTIONS(self): self._send({"ok": True})
    def do_GET(self):
        if self.path == "/health":
            self._send({"ok": True, "service": "oliver-continuity", "version": VERSION, "pid": os.getpid()})
        else: self._send({"ok": False}, 404)
    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
            if n < 0 or n > 64 * 1024 * 1024: raise ValueError("body too large")
            req = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/save":
                os.makedirs(DATA, exist_ok=True)
                text = json.dumps(req["value"], ensure_ascii=False)
                key = "".join(ch for ch in str(req["key"]) if ch.isalnum() or ch in "-_") or "record"
                path = os.path.join(DATA, "record-" + key + ".json")
                tmp = path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f: f.write(text)
                os.replace(tmp, path)
                with open(path, encoding="utf-8") as f: back = f.read()
                ok = back == text
                self._send({"ok": ok, "hash": fnv(text), "sha256": hashlib.sha256(text.encode()).hexdigest()})
            else: self._send({"ok": False}, 404)
        except Exception as e:
            self._send({"ok": False, "error": str(e)}, 500)
    def log_message(self, *a): pass

if __name__ == "__main__":
    print("Oliver Continuity helper v%s on 127.0.0.1:8796 (optional mirror)" % VERSION)
    HelperServer(("127.0.0.1", 8796), H).serve_forever(poll_interval=0.5)
