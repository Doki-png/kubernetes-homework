"""
Kubernetes homework - Python backend + load generator (TH0EEQ)

One application, two operating modes, selected by the APP_MODE env variable:
  server          -> Flask HTTP API on port 5000 (served by waitress)
  load-generator  -> sends requests to the backend Service's /api/compute endpoint forever
"""
import logging
import math
import os
import signal
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from flask import Flask, jsonify, request

APP_VERSION = "2.0"
MESSAGE = "Hello from Python! (version 2.0)"
PORT = 5000
DEFAULT_COMPUTE_SECONDS = 5.0
MAX_COMPUTE_SECONDS = 15.0

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("app")

app = Flask(__name__)
app.json.sort_keys = False


# ---------------------------------------------------------------- server mode
def is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    limit = math.isqrt(n)
    d = 3
    while d <= limit:
        if n % d == 0:
            return False
        d += 2
    return True


@app.route("/api/message")
def api_message():
    return jsonify(message=MESSAGE, application="Kubernetes homework")


@app.route("/api/info")
def api_info():
    return jsonify(hostname=socket.gethostname(), version=APP_VERSION)


@app.route("/api/compute")
def api_compute():
    try:
        seconds = float(request.args.get("seconds", DEFAULT_COMPUTE_SECONDS))
    except ValueError:
        return jsonify(error="the 'seconds' parameter must be a number"), 400
    seconds = max(0.0, min(seconds, MAX_COMPUTE_SECONDS))

    start = time.monotonic()
    deadline = start + seconds
    primes = 0
    n = 2
    while time.monotonic() < deadline:
        if is_prime(n):
            primes += 1
        n += 1
    elapsed = time.monotonic() - start

    return jsonify(
        hostname=socket.gethostname(),
        execution_time=round(elapsed, 2),
        calculation="prime numbers",
        result=primes,
    )


@app.route("/health")
def health():
    return jsonify(status="ok"), 200


def run_server():
    from waitress import serve

    log.info("Starting in server mode on port %d (version %s)", PORT, APP_VERSION)
    serve(app, host="0.0.0.0", port=PORT, threads=16)


# -------------------------------------------------------- load-generator mode
def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        log.error("Missing required environment variable: %s", name)
        sys.exit(1)
    return value


def send_compute_request(url, duration, timeout):
    started = time.monotonic()
    try:
        resp = requests.get(url, params={"seconds": duration}, timeout=timeout)
        total = time.monotonic() - started
        if resp.ok:
            data = resp.json()
            return True, "OK host=%s exec=%ss total=%.2fs" % (
                data.get("hostname"), data.get("execution_time"), total)
        return False, "HTTP %d after %.2fs" % (resp.status_code, total)
    except requests.RequestException as exc:
        return False, "connection error (%s): %s" % (type(exc).__name__, str(exc)[:150])


def run_load_generator():
    try:
        backend_url = required_env("BACKEND_URL").rstrip("/")
        interval = float(required_env("REQUEST_INTERVAL"))
        duration = float(required_env("COMPUTE_DURATION"))
        concurrency = int(required_env("CONCURRENT_REQUESTS"))
    except ValueError as exc:
        log.error("Invalid load-generator configuration: %s", exc)
        sys.exit(1)
    if concurrency < 1 or interval < 0 or duration < 0:
        log.error("CONCURRENT_REQUESTS must be >= 1, the other values >= 0")
        sys.exit(1)

    url = backend_url + "/api/compute"
    timeout = duration + 30
    log.info(
        "Starting in load-generator mode: BACKEND_URL=%s REQUEST_INTERVAL=%s "
        "COMPUTE_DURATION=%s CONCURRENT_REQUESTS=%s",
        backend_url, interval, duration, concurrency,
    )

    pool = ThreadPoolExecutor(max_workers=concurrency)
    batch = 0
    while True:
        batch += 1
        started = time.monotonic()
        futures = [pool.submit(send_compute_request, url, duration, timeout)
                   for _ in range(concurrency)]
        ok = 0
        for future in as_completed(futures):
            success, text = future.result()
            ok += int(success)
            if success:
                log.info("batch=%d %s", batch, text)
            else:
                log.warning("batch=%d %s", batch, text)
        log.info("batch=%d done: %d/%d successful in %.2fs, sleeping %ss",
                 batch, ok, concurrency, time.monotonic() - started, interval)
        time.sleep(interval)


# ----------------------------------------------------------------------- main
def stop(signum, frame):
    log.info("Signal %d received, exiting", signum)
    os._exit(0)


def main():
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    mode = os.environ.get("APP_MODE", "server").strip().lower()
    if mode == "server":
        run_server()
    elif mode == "load-generator":
        run_load_generator()
    else:
        log.error("Unknown APP_MODE '%s' (expected: server or load-generator)", mode)
        sys.exit(1)


if __name__ == "__main__":
    main()
