#!/usr/bin/env python3
"""Run a real HTTP smoke test against the API and its PostgreSQL readiness probe."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE_URL = "http://127.0.0.1:8765"
API_KEY = os.environ["APP_API_KEY"]


def request(path: str, *, api_key: str | None = None) -> tuple[int, dict, dict[str, str]]:
    headers = {"Accept": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    req = urllib.request.Request(f"{BASE_URL}{path}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, json.loads(response.read() or b"{}"), dict(response.headers)
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}"), dict(error.headers)


def main() -> int:
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8765"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if process.poll() is not None:
                output = process.stdout.read() if process.stdout else ""
                raise RuntimeError(f"API exited before startup:\n{output}")
            try:
                status, payload, headers = request("/health")
                if status == 200:
                    break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(1)
        else:
            raise RuntimeError("API did not become healthy within 45 seconds")

        assert payload.get("status") == "healthy"
        assert headers.get("X-Request-ID"), "API response is missing X-Request-ID"

        status, ready, _ = request("/ready")
        assert status == 200 and ready.get("status") == "ready", (status, ready)

        status, _, _ = request("/diagnostics")
        assert status == 401, "Diagnostics must require authentication"

        status, diagnostics, _ = request("/diagnostics", api_key=API_KEY)
        assert status == 200, (status, diagnostics)
        assert diagnostics.get("allow_real_upgrades") is False
        assert diagnostics.get("default_dry_run") is True

        print("API E2E smoke test passed: liveness, request correlation, PostgreSQL readiness, diagnostics authorization, and safe upgrade defaults.")
        return 0
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
