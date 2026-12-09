#!/usr/bin/env python3
"""Check /health and /ready, track consecutive failures, exit with a meaningful code.
Exit codes: 0 all ok, 1 failure (below threshold), 2 failure threshold reached.
Never restarts anything; it only reports."""
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request

BASE_URL = os.getenv("MONITOR_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = float(os.getenv("MONITOR_TIMEOUT_SEC", "5"))
LATENCY_WARN_MS = float(os.getenv("MONITOR_LATENCY_WARN_MS", "500"))
THRESHOLD = int(os.getenv("MONITOR_FAILURE_THRESHOLD", "3"))
STATE_FILE = os.getenv("MONITOR_STATE_FILE", "/tmp/health_monitor_state.json")
INFERENCE = os.getenv("MONITOR_INFERENCE", "0") == "1"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("monitor")

SYNTHETIC = {
    "claim_id": "MONITOR-1", "claim_amount": 25000, "policy_tenure_days": 365,
    "previous_claims": 2, "incident_delay_days": 5,
}


def request(path, body=None):
    """Return (status, latency_ms, error). status is None if no HTTP response."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        BASE_URL + path, data=data,
        method="POST" if data else "GET",
        headers={"Content-Type": "application/json"} if data else {},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            status = resp.status
    except urllib.error.HTTPError as exc:   # server answered with 4xx/5xx
        status = exc.code
    except urllib.error.URLError as exc:    # no HTTP answer
        reason = exc.reason
        if isinstance(reason, ConnectionRefusedError):
            return None, None, "connection_refused"
        if isinstance(reason, TimeoutError):
            return None, None, "timeout"
        return None, None, f"error:{reason}"
    except TimeoutError:
        return None, None, "timeout"
    return status, (time.perf_counter() - started) * 1000, None


def load_failures():
    try:
        with open(STATE_FILE) as fh:
            return int(json.load(fh).get("consecutive_failures", 0))
    except (FileNotFoundError, ValueError, json.JSONDecodeError):
        return 0


def save_failures(count):
    with open(STATE_FILE, "w") as fh:
        json.dump({"consecutive_failures": count}, fh)


def main():
    checks = [("health", "/health", None), ("readiness", "/ready", None)]
    if INFERENCE:
        checks.append(("inference", "/v1/predict", SYNTHETIC))

    failed = False
    for name, path, body in checks:
        status, latency, error = request(path, body)
        if error:
            log.error("%s %s", name, error)
            failed = True
            continue
        if status != 200:
            log.error("%s=%s latency_ms=%.0f", name, status, latency)
            failed = True
            continue
        level = logging.WARNING if latency > LATENCY_WARN_MS else logging.INFO
        log.log(level, "%s=%s latency_ms=%.0f", name, status, latency)

    if not failed:
        if load_failures():
            log.info("recovered: consecutive_failures reset")
        save_failures(0)
        return 0

    count = load_failures() + 1
    save_failures(count)
    log.warning("consecutive_failures=%d", count)
    if count >= THRESHOLD:
        log.error("failure_threshold_reached=%d (no automatic restart performed)", THRESHOLD)
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
