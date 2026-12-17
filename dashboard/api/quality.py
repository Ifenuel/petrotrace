from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
from urllib.parse import urlparse, parse_qs

def load():
    here = Path(__file__).resolve()
    for base in (here.parent.parent, here.parent.parent.parent, here.parent.parent.parent.parent, Path.cwd()):
        path = base / "data.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError("data.json was not found in the function bundle")

def payload(self):
    d = load()
    q = parse_qs(urlparse(self.path).query)
    rows = d["quality_issues"]
    severity = (q.get("severity") or [None])[0]
    issue_type = (q.get("issue_type") or [None])[0]
    if severity:
        rows = [r for r in rows if str(r["severity"]).lower() == severity.lower()]
    if issue_type:
        rows = [r for r in rows if str(r["issue_type"]).lower() == issue_type.lower()]
    return {"generated_at": d["generated_at"], "count": len(rows), "data": rows}

class handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Cache-Control", "public, max-age=300")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()

    def do_GET(self):
        try:
            self._json(200, payload(self))
        except Exception as exc:
            self._json(500, {"error": "The API could not build this response.", "detail": str(exc)})
