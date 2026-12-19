"""Offline tests for the Ingress controller. No real account or daemon."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "codex-cli/rootfs/usr/local/bin"))
import remote


class RemoteTests(unittest.TestCase):
    @patch("remote.cli")
    def test_disabled_and_missing_key(self, cli):
        for options, state in [
            ({}, "disabled"),
            ({"remote_control_enabled": True, "codex_provider": "custom"}, "missing_key"),
        ]:
            host = remote.Remote(options)
            for command in ("login", "pair", "logout"):
                self.assertEqual(host.action(command)["state"], state)
        cli.assert_not_called()

    @patch.dict(os.environ)
    @patch("remote.cli")
    def test_retry_pair_and_logout(self, cli):
        login = "Logged in using ChatGPT"
        cli.side_effect = [
            login, None, login, "started",
            'info\n{"pairingCode":"private","manualPairingCode":"12345678"}',
            "stopped", "signed out",
        ]
        host = remote.Remote({
            "remote_control_enabled": True, "codex_provider": "custom", "codex_api_key": "test",
        })
        self.assertEqual(os.environ["HA_PROVIDER_API_KEY"], "test")
        host.refresh()
        self.assertEqual(host.state, "retry")
        host.retry_at = 0
        host.refresh()
        self.assertEqual(host.action("pair"), {"state": "paired_code", "code": "12345678"})
        self.assertEqual(host.action("status"), {"state": "online", "code": ""})
        self.assertEqual(host.action("logout")["state"], "signed_out")

    @patch("remote.cli", return_value=None)
    def test_no_pair_before_login(self, cli):
        host = remote.Remote({"remote_control_enabled": True})
        self.assertEqual(host.action("pair")["state"], "signed_out")
        cli.assert_called_once_with("login", "status", timeout=10)


if __name__ == "__main__":
    unittest.main()
