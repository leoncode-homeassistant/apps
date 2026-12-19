"""Home Assistant Ingress only. Do not publish this port."""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def cli(*args, timeout=45):
    try:
        result = subprocess.run(
            ["codex", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=timeout, stdin=subprocess.DEVNULL,
        )
        if result.returncode == 0:
            return result.stdout
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


class Remote:
    def __init__(self, options):
        self.state = "disabled"
        self.code = ""
        self.lock = threading.Lock()
        self.retry_at = 0
        if not options.get("remote_control_enabled"):
            return
        if options.get("codex_provider") == "custom":
            key = options.get("codex_api_key")
            if not key:
                self.state = "missing_key"
                return
            os.environ["HA_PROVIDER_API_KEY"] = key
        self.state = "starting"
        self.refresh()

    def refresh(self):
        with self.lock:
            if self.state == "online":
                if cli("app-server", "daemon", "version", timeout=5) is not None:
                    return
                self.state = "starting"
            if self.state not in ("starting", "retry") or time.monotonic() < self.retry_at:
                return
            status = cli("login", "status", timeout=10)
            if not status or "ChatGPT" not in status:
                self.state = "signed_out"
            elif cli("remote-control", "start", "--json") is not None:
                self.state = "online"
            else:
                self.state = "retry"
                self.retry_at = time.monotonic() + 30

    def login(self):
        # Capture only the device code; never forward CLI output to Ingress or logs.
        try:
            with subprocess.Popen(
                ["codex", "login", "--device-auth"], stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                start_new_session=True,
            ) as process:
                timer = threading.Timer(600, os.killpg, args=(process.pid, signal.SIGKILL))
                timer.start()
                try:
                    for line in process.stdout:
                        value = re.sub(r"\x1b\[[0-9;]*m", "", line).strip()
                        if re.fullmatch(r"[A-Z0-9]{4,6}-[A-Z0-9]{4,6}", value):
                            with self.lock:
                                self.code = value
                    success = process.wait() == 0
                finally:
                    timer.cancel()
        except OSError:
            success = False
        with self.lock:
            self.code = ""
            self.state = "starting" if success else "login_failed"
        self.refresh()

    def action(self, command):
        with self.lock:
            if command == "login" and self.state in ("signed_out", "login_failed"):
                self.state = "signing_in"
                threading.Thread(target=self.login, daemon=True).start()
            elif command == "pair" and self.state == "online":
                output = cli("remote-control", "pair", "--json") or ""
                for line in reversed(output.splitlines()):
                    try:
                        data = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(data, dict) and data.get("manualPairingCode"):
                        return {"state": "paired_code", "code": data["manualPairingCode"]}
                return {"state": "pair_failed"}
            elif command == "logout" and self.state in ("online", "retry", "logout_failed"):
                if (cli("remote-control", "stop", "--json") is not None
                        and cli("logout") is not None):
                    self.state = "signed_out"
                else:
                    self.state = "logout_failed"
            return {"state": self.state, "code": self.code}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_one_request(self):
        self.connection.settimeout(10)
        super().handle_one_request()

    def respond(self, content_type, body):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.client_address[0] != "172.30.32.2":
            return self.send_error(403)
        self.respond("text/html; charset=utf-8", Path(__file__).with_suffix(".html").read_bytes())

    def do_POST(self):
        # No CORS: a foreign page cannot set this custom header via a form.
        if self.client_address[0] != "172.30.32.2" or self.headers.get("X-Remote-UI") != "1":
            return self.send_error(403)
        if self.path not in ("/status", "/login", "/pair", "/logout"):
            return self.send_error(404)
        self.respond("application/json", json.dumps(self.server.remote.action(self.path[1:])).encode())


def shutdown(*_):
    raise SystemExit


if __name__ == "__main__":
    with HTTPServer(("0.0.0.0", 8099), Handler) as server:
        server.remote = Remote(json.load(sys.stdin))
        server.timeout = 1
        signal.signal(signal.SIGTERM, shutdown)
        next_check = 0
        try:
            while True:
                server.handle_request()
                if time.monotonic() >= next_check:
                    server.remote.refresh()
                    next_check = time.monotonic() + 30
        finally:
            if server.remote.state in ("online", "retry"):
                cli("remote-control", "stop", "--json", timeout=5)
