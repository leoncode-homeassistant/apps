"""Run inside an isolated app container with networking disabled."""
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class Probe(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path == "/v1/responses":
            self.server.received = self.headers.get_all("Authorization")
        self.send_error(400)


with HTTPServer(("127.0.0.1", 0), Probe) as server:
    server.received = None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["CODEX_HOME"] = "/data/remote"
    os.makedirs("/data/remote", exist_ok=True)
    os.environ["HA_PROVIDER_API_KEY"] = "mock-provider"
    subprocess.run(["codex", "login", "--with-api-key"], input=b"mock-account", check=True)
    subprocess.run([
        "python3", "/configure.py", "", "custom", "Test",
        f"http://127.0.0.1:{server.server_port}/v1", "gpt-5",
        *(["default"] * 6), "true", "true",
    ], check=True)
    result = subprocess.run(
        ["codex", "exec", "--ephemeral", "--skip-git-repo-check", "Respond OK"],
        capture_output=True, timeout=30,
    )
    if server.received != ["Bearer mock-provider"]:
        raise SystemExit("Expected only the provider credential at /v1/responses")
    print("Provider authentication isolated: PASS")
