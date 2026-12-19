"""Run inside an isolated app container with networking disabled."""
import os
import subprocess
import threading
import tomllib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from remote import Remote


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
    configure = [
        "python3", "/configure.py", "", "custom", "Test",
        f"http://127.0.0.1:{server.server_port}/v1", "gpt-5",
        "on-request", "read-only", *(["default"] * 4), "true", "true",
    ]
    path = Path("/data/remote/config.toml")
    path.write_text('check_for_update_on_startup = false\n')
    subprocess.run(configure, check=True)
    with path.open("a") as stream:
        stream.write('[mcp_servers.extra]\ncommand = "echo"\nenabled = false\n')
    for _ in range(2):
        subprocess.run(configure, check=True)
        config = tomllib.loads(path.read_text())
        assert config["model_provider"] == "custom"
        assert config["model"] == "gpt-5"
        assert config["sandbox_mode"] == "read-only"
        assert config["approval_policy"] == "on-request"
        assert config["check_for_update_on_startup"] is False
        assert config["mcp_servers"]["extra"]["command"] == "echo"
    for home in ("", "/data/remote"):
        actual = subprocess.check_output(
            ["bash", "-lc", "printenv CODEX_HOME"], text=True,
            env=dict(os.environ, CODEX_HOME=home),
        )
        assert actual.strip() == (home or "/data/codex")
    result = subprocess.run(
        ["codex", "exec", "--ephemeral", "--skip-git-repo-check", "Respond OK"],
        capture_output=True, timeout=30,
    )
    if server.received != ["Bearer mock-provider"]:
        raise SystemExit("Expected only the provider credential at /v1/responses")
    print("Provider authentication isolated: PASS")

    # No daemon was started. Exercise the real CLI's notRunning stop response.
    host = Remote({})
    host.state = "retry"
    assert host.action("logout")["state"] == "signed_out"
    assert not path.with_name("auth.json").exists()
    print("Logout without a running daemon: PASS")
