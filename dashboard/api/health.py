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
    return {
        "status": "ok",
        "name": "PetroTrace API",
        "version": "1.0.0",
        "generated_at": d["generated_at"],
        "rows": d["summary"]["country_year_rows"],
        "source_files": len(d.get("sources", [])),
        "endpoints": [
            "/api/health",
            "/api/summary",
            "/api/reconciliation?country=Nigeria&year=2024",
            "/api/quality?severity=HIGH",
            "/api/company-scorecard?country=Nigeria",
            "/api/nigeria/operators",
            "/api/nigeria/operator-gap",
            "/api/nigeria/monthly",
            "/api/nigeria/flare-latest",
            "/api/nigeria/state-ranking",
            "/api/nigeria/spills",
            "/api/meterguard/analyze",
            "/api/meterguard/verify",
            "/api/sources",
        ],
    }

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
