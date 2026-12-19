"""Run inside an isolated app container with networking disabled."""
import json
import os
import runpy
import subprocess
import threading
import tomllib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from remote import Remote


def list_models():
    requests = [
        {"id": 1, "method": "initialize", "params": {
            "clientInfo": {"name": "ha_test", "version": "1"},
            "capabilities": {"experimentalApi": True},
        }},
        {"method": "initialized"},
        {"id": 2, "method": "model/list", "params": {}},
    ]
    with subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as server:
        for request in requests:
            print(json.dumps(request), file=server.stdin, flush=True)
            if "id" in request:
                for line in server.stdout:
                    response = json.loads(line)
                    if response.get("id") == request["id"]:
                        assert "error" not in response, response
                        break
                else:
                    raise AssertionError("App server exited before responding")
        return response["result"]["data"]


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
    configure[6] = "gpt-6.3-astra"
    subprocess.run(configure, check=True)
    result = subprocess.run(
        ["codex", "exec", "--ephemeral", "--skip-git-repo-check", "Respond OK"],
        capture_output=True, timeout=30,
    )
    if server.received != ["Bearer mock-provider"]:
        raise SystemExit("Expected only the provider credential at /v1/responses")
    print("Provider authentication isolated: PASS")

    models = list_models()
    assert [m["id"] for m in models] == ["gpt-6.3-astra"], models
    assert models[0]["isDefault"] and models[0]["supportedReasoningEfforts"]
    extra = json.dumps([" my-alias ", "", "gpt-6.3-astra", "gpt-6.2-sol"])
    subprocess.run([*configure, extra], check=True)
    models = list_models()
    print("model/list:", [m["id"] for m in models])
    assert [m["id"] for m in models] == ["gpt-6.3-astra", "my-alias", "gpt-6.2-sol"]
    assert models[0]["isDefault"]
    configure[6] = ""
    subprocess.run(configure, check=True)
    assert "model_catalog_json" not in tomllib.loads(path.read_text())
    subprocess.run([*configure, extra], check=True)
    config = tomllib.loads(path.read_text())
    assert config["model"] == "my-alias"
    assert Path(config["model_catalog_json"]).is_file()
    configure[3] = "openai"
    subprocess.run([*configure, extra], check=True)
    assert "model_catalog_json" not in tomllib.loads(path.read_text())

    configure[3] = "custom"
    path.write_text("[broken\n")
    subprocess.run(configure, check=True)
    assert "[broken" in path.read_text()
    path.write_text('model = "gpt-6.2-sol"\n')
    extra = json.dumps(["my-alias", "gpt-6.3-astra"])
    for _ in range(2):
        subprocess.run([*configure, extra], check=True)
        assert tomllib.loads(path.read_text())["model"] == "gpt-6.2-sol"
    models = list_models()
    assert [m["id"] for m in models] == ["gpt-6.2-sol", "my-alias", "gpt-6.3-astra"]
    assert models[0]["isDefault"]

    configure[6] = "gpt-6.3-astra"
    conflict = subprocess.run(configure, capture_output=True, text=True, check=True)
    assert "overrides codex_model" in conflict.stderr
    assert tomllib.loads(path.read_text())["model"] == "gpt-6.2-sol"
    configure[6] = ""

    for failure in (
        subprocess.CalledProcessError(1, "codex"),
        subprocess.TimeoutExpired("codex", 30),
        b"bad JSON",
        b'{"models":[{}]}',
    ):
        path.with_name("ha-models.json").unlink()
        with patch("sys.argv", [*configure[1:], extra]), patch("subprocess.check_output") as debug:
            if isinstance(failure, bytes):
                debug.return_value = failure
            else:
                debug.side_effect = failure
            runpy.run_path("/configure.py")
        catalog = Path(tomllib.loads(path.read_text())["model_catalog_json"])
        entries = json.loads(catalog.read_text())["models"]
        assert entries[0]["slug"] == "gpt-6.2-sol" and not entries[0]["supported_reasoning_levels"]
    assert list_models()[0]["id"] == "gpt-6.2-sol"

    # No daemon was started. Exercise the real CLI's notRunning stop response.
    host = Remote({})
    host.state = "retry"
    assert host.action("logout")["state"] == "signed_out"
    assert not path.with_name("auth.json").exists()
    print("Logout without a running daemon: PASS")
