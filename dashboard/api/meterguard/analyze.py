"""Run MeterGuard on an uploaded pcap capture for the public test page.

The request body is the raw capture file. Nothing is written to disk, and the
file is not logged or kept after the request ends.
"""
from http.server import BaseHTTPRequestHandler
import base64
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse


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


def _clean_meter(value: str | None) -> str:
    text = re.sub(r"[^A-Za-z0-9_-]", "", value or "")[:24]
    return text or "FLOW-01"


def _clean_label(value: str | None) -> str:
    text = (value or "").replace("\\", "/").split("/")[-1]
    text = "".join(ch for ch in text if ch.isprintable())[:80].strip()
    return text or "Uploaded capture"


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
        self._json(405, {"ok": False, "error": "Send a pcap capture file with POST to run MeterGuard."})

    def do_POST(self):
        try:
            service, report = _core()
        except Exception as exc:
            self._json(500, {"ok": False, "error": "MeterGuard is not ready on this server.", "detail": str(exc)})
            return

        query = parse_qs(urlparse(self.path).query)
        meter_id = _clean_meter((query.get("meter") or [None])[0])
        label = _clean_label((query.get("label") or [None])[0])

        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = 0
        if length <= 0:
            self._json(400, {"ok": False, "error": "Choose a pcap capture file and try again."})
            return
        if length > service.MAX_BYTES:
            self._json(413, {
                "ok": False,
                "error": f"The file is larger than {service.MAX_BYTES // (1024 * 1024)} MB. Trim the capture to a few minutes of polling and try again.",
            })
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
            self._json(422, {"ok": False, "error": str(exc)})
            return
        except Exception as exc:
            self._json(500, {
                "ok": False,
                "error": "MeterGuard could not read this capture. Check that it is a classic pcap file with Modbus TCP traffic and try again.",
                "detail": str(exc),
            })
            return

        self._json(200, {
            "ok": True,
            "trial": True,
            "pack": pack,
            "pdf_base64": base64.b64encode(pdf).decode("ascii"),
            "pdf_bytes": len(pdf),
        })
