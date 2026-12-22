from http.server import BaseHTTPRequestHandler
import base64
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse


def load():
    here = Path(__file__).resolve()
    for base in (here.parent.parent, here.parent.parent.parent, here.parent.parent.parent.parent, Path.cwd()):
        path = base / "data.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError("data.json was not found in the function bundle")


def _core():
    here = Path(__file__).resolve()
    for base in list(here.parents) + [Path.cwd()]:
        if (base / "mgcore" / "engine.py").exists():
            if str(base) not in sys.path:
                sys.path.insert(0, str(base))
            break
    else:
        raise RuntimeError("MeterGuard core files are missing from the function bundle.")
    from mgcore import report, service

    return service, report


def _clean_meter(value):
    text = re.sub(r"[^A-Za-z0-9_-]", "", value or "")[:24]
    return text or "FLOW-01"


def _clean_label(value):
    text = (value or "").replace("\\", "/").split("/")[-1]
    text = "".join(ch for ch in text if ch.isprintable())[:80].strip()
    return text or "Uploaded capture"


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
            "POST /api/meterguard/analyze",
            "POST /api/meterguard/verify",
            "/api/sources",
        ],
    }


class handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, status, payload, public=True):
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if public:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Cache-Control", "public, max-age=300")
        else:
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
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
        query = parse_qs(urlparse(self.path).query)
        if query.get("action"):
            self._json(405, {"ok": False, "error": "Send a POST request to run a MeterGuard action."}, public=False)
            return
        try:
            self._json(200, payload(self))
        except Exception as exc:
            self._json(500, {"error": "The API could not build this response.", "detail": str(exc)}, public=True)

    def do_POST(self):
        query = parse_qs(urlparse(self.path).query)
        action = (query.get("action") or [""])[0]
        if action == "analyze":
            self._analyze()
        elif action == "verify":
            self._verify()
        else:
            self._json(404, {"ok": False, "error": "Unknown MeterGuard action."}, public=False)

    def _analyze(self):
        try:
            service, report = _core()
        except Exception as exc:
            self._json(500, {"ok": False, "error": "MeterGuard is not ready on this server.", "detail": str(exc)}, public=False)
            return

        query = parse_qs(urlparse(self.path).query)
        meter_raw = self.headers.get("X-Meter-Id") or (query.get("meter") or [None])[0]
        label_raw = self.headers.get("X-Source-Label") or (query.get("label") or [None])[0]
        meter_id = _clean_meter(unquote(meter_raw or ""))
        label = _clean_label(unquote(label_raw or ""))

        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = 0
        if length <= 0:
            self._json(400, {"ok": False, "error": "Choose a pcap capture file and try again."}, public=False)
            return
        if length > service.MAX_BYTES:
            self._json(413, {
                "ok": False,
                "error": f"The file is larger than {service.MAX_BYTES // (1024 * 1024)} MB. Trim the capture to a few minutes of polling and try again.",
            }, public=False)
            return

        raw = self.rfile.read(length)
        try:
            pack = service.analyse_capture_bytes(
                raw,
                service.trial_key(),
                meter_id=meter_id,
                source_label=label,
                trial=True,
            )
            pdf = report.build_pdf(pack)
        except service.CaptureError as exc:
            self._json(422, {"ok": False, "error": str(exc)}, public=False)
            return
        except Exception as exc:
            self._json(500, {
                "ok": False,
                "error": "MeterGuard could not read this capture. Check that it is a classic pcap file with Modbus TCP traffic and try again.",
                "detail": str(exc),
            }, public=False)
            return

        self._json(200, {
            "ok": True,
            "trial": True,
            "pack": pack,
            "pdf_base64": base64.b64encode(pdf).decode("ascii"),
            "pdf_bytes": len(pdf),
        }, public=False)

    def _verify(self):
        try:
            service, _ = _core()
            from mgcore import engine
        except Exception as exc:
            self._json(500, {"ok": False, "error": "MeterGuard is not ready on this server.", "detail": str(exc)}, public=False)
            return

        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = 0
        if length <= 0:
            self._json(400, {"ok": False, "error": "Choose a MeterGuard JSON pack file and try again."}, public=False)
            return
        if length > 3 * 1024 * 1024:
            self._json(413, {"ok": False, "error": "The pack file is too large to check here."}, public=False)
            return

        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"ok": False, "error": "This file is not valid JSON. Choose the JSON pack that came with the PDF."}, public=False)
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
        self._json(200, verdict, public=False)
