#!/usr/bin/env python3
"""Start the candidate image, wait for readiness, run external HTTP regression tests.

Cleans up on success or failure and dumps container logs when a check fails.
Standard library only, so no test dependency leaks into the runtime image.

  python3 scripts/container_regression.py             # normal run, expected PASS
  python3 scripts/container_regression.py --no-model  # deliberate failure
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

IMAGE = os.environ.get("IMAGE", "insurance-api:task1-candidate")
PORT = int(os.environ.get("PORT", "8400"))
NAME = "w6-regression"
FIXTURES = Path("tests/fixtures")
DOCKER = ["docker"] if os.geteuid() == 0 else ["sudo", "docker"]
NO_MODEL = "--no-model" in sys.argv
READY_TIMEOUT = 8 if NO_MODEL else 40
FAILS = []


def request(path, body=None):
    url = f"http://localhost:{PORT}{path}"
    data = FIXTURES.joinpath(body).read_bytes() if body else None
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"},
        method="POST" if body else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")
    except OSError:
        return 0, {}


def check(label, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def wait_ready():
    deadline = time.time() + READY_TIMEOUT
    while time.time() < deadline:
        status, body = request("/ready")
        if status == 200 and body.get("model_loaded") is True:
            return True
        time.sleep(0.5)
    return False


def run_checks():
    status, body = request("/ready")
    check("/ready returns 200 and model loaded",
          status == 200 and body.get("model_loaded") is True, f"got {status}")

    s1, b1 = request("/v1/predict", "v1_valid.json")
    check("v1 valid returns 200", s1 == 200, f"got {s1}")
    check("v1 claim_id correlated", b1.get("claim_id") == "CLM-1001",
          f"got {b1.get('claim_id')}")
    check("v1 probability in range",
          isinstance(b1.get("review_probability"), float)
          and 0 <= b1["review_probability"] <= 1)

    s2, b2 = request("/v2/predict", "v2_valid.json")
    check("v2 valid returns 200", s2 == 200, f"got {s2}")
    check("v2 claimId correlated", b2.get("claimId") == "CLM-2001",
          f"got {b2.get('claimId')}")

    if s1 == 200 and s2 == 200:
        p1, p2 = b1.get("review_probability"), b2.get("reviewProbability")
        check("v1 and v2 agree on probability",
              p1 is not None and p2 is not None and abs(p1 - p2) <= 1e-9,
              f"{p1} vs {p2}")

    for fixture, path in (("v1_invalid_amount_zero.json", "/v1/predict"),
                          ("v1_invalid_claim_id.json", "/v1/predict"),
                          ("v2_invalid_extra_field.json", "/v2/predict"),
                          ("v2_invalid_missing_field.json", "/v2/predict")):
        status, _ = request(path, fixture)
        check(f"{fixture} rejected with 422", status == 422, f"got {status}")


def main():
    subprocess.run([*DOCKER, "rm", "-f", NAME], capture_output=True)
    cmd = [*DOCKER, "run", "-d", "--name", NAME, "-p", f"{PORT}:8000"]
    if NO_MODEL:
        cmd += ["--mount", "type=tmpfs,destination=/srv/artifacts"]
    cid = subprocess.run([*cmd, IMAGE], capture_output=True, text=True,
                         check=True).stdout.strip()[:12]
    print(f"started {NAME} ({cid}) from {IMAGE} on port {PORT}")
    try:
        ready = wait_ready()
        check("container became ready", ready, f"within {READY_TIMEOUT}s")
        if ready:
            run_checks()
    finally:
        if FAILS:
            print("--- container logs ---")
            logs = subprocess.run([*DOCKER, "logs", "--tail", "20", NAME],
                                  capture_output=True, text=True)
            print((logs.stdout + logs.stderr).strip())
        subprocess.run([*DOCKER, "rm", "-f", NAME], capture_output=True)
        print(f"removed {NAME}")
    print("RESULT", "FAIL" if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
