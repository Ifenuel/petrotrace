"""Check the chain and signature of a MeterGuard trial pack."""
from http.server import BaseHTTPRequestHandler
import json
import sys
from pathlib import Path

MAX_BODY = 3 * 1024 * 1024


def _core():
    here = Path(__file__).resolve()
    for base in list(here.parents) + [Path.cwd()]:
        if (base / "mgcore" / "engine.py").exists():
            if str(base) not in sys.path:
                sys.path.insert(0, str(base))
            break
    else:
        raise RuntimeError("MeterGuard core files are missing from the function bundle.")
    from mgcore import engine, service

    return engine, service


class handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._json(405, {"ok": False, "error": "Send a MeterGuard pack file with POST to check it."})

    def do_POST(self):
        try:
            engine, service = _core()
        except Exception as exc:
            self._json(500, {"ok": False, "error": "MeterGuard is not ready on this server.", "detail": str(exc)})
            return

        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = 0
        if length <= 0:
            self._json(400, {"ok": False, "error": "Choose a MeterGuard JSON pack file and try again."})
            return
        if length > MAX_BODY:
            self._json(413, {"ok": False, "error": "The pack file is too large to check here."})
            return

        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"ok": False, "error": "This file is not valid JSON. Choose the JSON pack that came with the PDF."})
            return

        pack = data.get("pack") if isinstance(data, dict) and "pack" in data else data
        try:
            verdict = engine.verify_pack(pack, service.trial_key())
            if isinstance(pack, dict) and pack.get("trial") and not verdict.get("signature_ok") and "site key" in str(verdict.get("detail", "")):
                verdict["detail"] = "The signature does not match the trial key. The pack was changed after signing or came from another run."
        except Exception:
            verdict = {
                "ok": False,
                "signature_ok": False,
                "chain_ok": False,
                "broken_at": None,
                "detail": "This file is not a MeterGuard evidence pack.",
            }
        self._json(200, verdict)
