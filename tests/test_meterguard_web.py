"""Tests for the MeterGuard live trial service, API handlers and page wiring."""
from __future__ import annotations

import copy
import importlib.util
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from meterguard import engine, report, service

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "dashboard"
TAMPERED = DASH / "meterguard-sample-tampered.pcap"
CLEAN = DASH / "meterguard-sample-clean.pcap"


@pytest.fixture(scope="module")
def api_server():
    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    health = load("mg_health", DASH / "api" / "health.py")

    class Router(health.handler):
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Router)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _post(base, path, body, headers=None):
    request = urllib.request.Request(base + path, data=body, method="POST", headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_runtime_core_copy_matches_source():
    for name in ("__init__.py", "modbus.py", "sensor.py", "engine.py", "report.py", "service.py"):
        assert (ROOT / "src" / "meterguard" / name).read_text() == (DASH / "mgcore" / name).read_text(), name


def test_service_runs_tampered_sample_in_memory():
    raw = TAMPERED.read_bytes()
    key = b"test-key"
    pack = service.analyse_capture_bytes(raw, key, meter_id="FLOW-01", source_label="tampered.pcap", trial=True)
    assert pack["trial"] is True
    assert pack["meter_id"] == "FLOW-01"
    assert pack["source"]["sha256"] == __import__("hashlib").sha256(raw).hexdigest()
    assert pack["summary"]["alerts"] == 7
    codes = [alert["code"] for alert in pack["alerts"]]
    assert "METER_FACTOR_WRITE" in codes and "METER_OFFLINE" in codes
    assert pack["chain"]["intact"] is True
    assert engine.verify_pack(pack, key)["ok"] is True

    # A browser round trip turns 1.0 into 1. The pack must still verify.
    def js_numbers(value):
        if isinstance(value, bool):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        if isinstance(value, dict):
            return {k: js_numbers(v) for k, v in value.items()}
        if isinstance(value, list):
            return [js_numbers(v) for v in value]
        return value

    round_tripped = js_numbers(json.loads(json.dumps(pack)))
    assert engine.verify_pack(round_tripped, key)["ok"] is True
    pdf = report.build_pdf(pack)
    assert pdf[:5] == b"%PDF-"
    text = __import__("pdfplumber").open(__import__("io").BytesIO(pdf)).pages[0].extract_text()
    assert "trial key" in text.lower()


def test_service_clean_sample_raises_no_alert():
    pack = service.analyse_capture_bytes(CLEAN.read_bytes(), b"test-key", meter_id="FLOW-CLEAN", trial=True)
    assert pack["summary"]["alerts"] == 0
    assert pack["summary"]["polls"] == 30
    assert pack["chain"]["intact"] is True
    assert engine.verify_pack(pack, b"test-key")["ok"] is True


def test_service_rejects_bad_input_with_plain_messages():
    with pytest.raises(service.CaptureError, match="empty"):
        service.analyse_capture_bytes(b"", b"k")
    with pytest.raises(service.CaptureError, match="pcapng"):
        service.analyse_capture_bytes(b"\x0a\x0d\x0d\x0a" + b"0" * 40, b"k")
    with pytest.raises(service.CaptureError, match="classic pcap"):
        service.analyse_capture_bytes(b"not a pcap file at all", b"k")
    with pytest.raises(service.CaptureError, match="larger than"):
        service.analyse_capture_bytes(TAMPERED.read_bytes(), b"k", max_bytes=100)
    with pytest.raises(service.CaptureError, match="Modbus exchanges"):
        service.analyse_capture_bytes(TAMPERED.read_bytes(), b"k", max_exchanges=5)
    # A valid pcap with only TCP port 80 traffic has no Modbus frames.
    empty_pcap = b"\xd4\xc3\xb2\xa1\x02\x00\x04\x00\x00\x00\x00\x00\x00\x00\x00\x00\xff\xff\x00\x00\x01\x00\x00\x00"
    with pytest.raises(service.CaptureError, match="No Modbus TCP polls"):
        service.analyse_capture_bytes(empty_pcap, b"k")


def test_api_analyzes_samples_and_verifies(api_server):
    status, body = _post(api_server, "/api/health?action=analyze", TAMPERED.read_bytes(), {"X-Meter-Id": "FLOW-01", "X-Source-Label": "rig.pcap"})
    assert status == 200 and body["ok"] is True
    pack = body["pack"]
    assert pack["trial"] is True and pack["summary"]["alerts"] == 7
    assert body["pdf_base64"].startswith("JVBERi")  # base64 of "%PDF-"
    assert body["pdf_bytes"] > 10_000

    status, verdict = _post(api_server, "/api/health?action=verify", json.dumps({"pack": pack}).encode())
    assert status == 200 and verdict["ok"] is True and verdict["chain_ok"] is True

    status, body = _post(api_server, "/api/health?action=analyze", CLEAN.read_bytes(), {"X-Meter-Id": "FLOW-CLEAN"})
    assert status == 200 and body["pack"]["summary"]["alerts"] == 0 and body["pack"]["meter_id"] == "FLOW-CLEAN"

    status, verdict = _post(api_server, "/api/health?action=verify", json.dumps({"pack": body["pack"]}).encode())
    assert status == 200 and verdict["ok"] is True


def test_api_rejects_tampered_pack_and_bad_files(api_server):
    _, body = _post(api_server, "/api/health?action=analyze", TAMPERED.read_bytes(), {"X-Meter-Id": "FLOW-01"})
    pack = body["pack"]

    tampered = copy.deepcopy(pack)
    for entry in tampered["entries"]:
        if entry["kind"] == "alert":
            entry["message"] = "changed after signing"
            break
    status, verdict = _post(api_server, "/api/health?action=verify", json.dumps({"pack": tampered}).encode())
    assert status == 200 and verdict["ok"] is False and verdict["chain_ok"] is False

    changed_sig = copy.deepcopy(pack)
    changed_sig["signature"] = "0" * 64
    status, verdict = _post(api_server, "/api/health?action=verify", json.dumps({"pack": changed_sig}).encode())
    assert status == 200 and verdict["ok"] is False and verdict["signature_ok"] is False
    assert "trial key" in verdict["detail"]

    status, body = _post(api_server, "/api/health?action=analyze", b"not a capture")
    assert status == 422 and body["ok"] is False and "pcap" in body["error"].lower()
    status, body = _post(api_server, "/api/health?action=analyze", b"")
    assert status == 400 and body["ok"] is False
    status, body = _post(api_server, "/api/health?action=verify", b"{not json")
    assert status == 400 and body["ok"] is False
    status, body = _post(api_server, "/api/health?action=verify", json.dumps({"hello": 1}).encode())
    assert status == 200 and body["ok"] is False

    status, body = _post(api_server, "/api/health?action=analyze", TAMPERED.read_bytes(), {"X-Meter-Id": "%3Cscript%3E"})
    assert status == 200 and body["pack"]["meter_id"] == "script"


def test_trial_page_has_the_live_controls_and_links():
    html = (DASH / "meterguard-try.html").read_text()
    for token in [
        'id="dropzone"', 'id="file-input"', 'id="run-upload"', 'id="results-body"',
        'id="dl-pdf"', 'id="dl-json"', 'id="verify-current"', 'id="verify-tamper"',
        'id="verify-file"', '/api/meterguard/analyze', '/api/meterguard/verify',
        'meterguard-sample-tampered.pcap', 'meterguard-sample-clean.pcap',
    ]:
        assert token in html, token
    overview = (DASH / "meterguard.html").read_text()
    assert "meterguard-try.html" in overview
    vercel = json.loads((DASH / "vercel.json").read_text())
    destinations = {item["source"]: item["destination"] for item in vercel.get("rewrites", [])}
    assert destinations["/api/meterguard/analyze"] == "/api/health?action=analyze"
    assert destinations["/api/meterguard/verify"] == "/api/health?action=verify"
    assert "mgcore/*.py" in vercel["functions"]["api/*.py"]["includeFiles"]
