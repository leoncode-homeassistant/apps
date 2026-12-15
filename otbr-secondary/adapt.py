"""Install the pinned fork's s6 scripts with secondary-instance isolation."""
from pathlib import Path
import tarfile

root = Path("/etc/s6-overlay")
prefix = "/openthread_border_router/rootfs/etc/s6-overlay/"


def replace(text, old, new):
    if old not in text:
        raise ValueError(f"Upstream layout changed: {old!r}")
    return text.replace(old, new)


def adapt(path, data):
    text = data.replace("wpan0", "wpan1").replace("OTBR_FORWARD_", "OTBR2_FORWARD_")
    text = text.replace("0x1001", "0x1002").replace("otbr-ingress-", "otbr2-ingress-")
    text = text.replace("$(ot-ctl ", "$(ot-ctl -I wpan1 ")
    if path == "scripts/otbr-agent-configure.sh":
        # The primary instance owns the backbone TMF socket (UDP 61631).
        text = replace(text, "otctl trel enable", "otctl bbr disable\notctl trel enable")
        text = replace(text, "$(hostname)-otbr", "$(hostname)-otbr2")
    if path == "scripts/otbr-agent-rest-discovery.sh":
        text = replace(text, "^8081", "^8181")
        text = replace(text, "bashio::config 'device'", "bashio::config 'network_device'")
    if path == "scripts/enable-check.sh":
        start = text.index("if bashio::var.has_value")
        end = text.index("# Enable socat", start)
        text = text[:start] + "rm -f /etc/s6-overlay/user-bundles.d/user/contents.d/otbr-web\n\n" + text[end:]
    if path == "s6-rc.d/otbr-agent/run":
        text = replace(text, "device=$(bashio::config 'device')", "device=/tmp/ttyOTBR")
        start = text.index('otbr_rest_listen="::"')
        end = text.index('echo "${otbr_rest_listen}"', start)
        text = text[:start] + 'otbr_rest_listen="$(bashio::app.ip_address)"\notbr_rest_listen_port=8181\n' + text[end:]
        text = replace(text, '--rest-listen-address "${otbr_rest_listen}"',
                       '--rest-listen-address "${otbr_rest_listen}" --rest-listen-port "${otbr_rest_listen_port}"')
    return text


with tarfile.open("/tmp/otbr.tar.gz") as archive:
    required = {"scripts/otbr-agent-common", "scripts/otbr-agent-configure.sh",
                "scripts/otbr-agent-rest-discovery.sh", "scripts/enable-check.sh",
                "s6-rc.d/otbr-agent/run", "s6-rc.d/otbr-agent/finish",
                "s6-rc.d/otbr-agent/data/check"}
    for member in archive:
        if not member.isfile() or prefix not in member.name:
            continue
        path = member.name.split(prefix, 1)[1]
        target = root / path
        if not target.is_file() or not target.resolve().is_relative_to(root):
            raise ValueError(path)
        data = archive.extractfile(member).read().decode()
        if data.startswith("#"):
            modified = adapt(path, data)
            if path in required and modified == data:
                raise ValueError(f"No isolation applied to {path}")
            target.write_text(modified)
            required.discard(path)
    if required:
        raise ValueError(f"Missing upstream scripts: {required}")

# The native agent invokes ipset with fixed names. Translate only its four
# sets inside this container. The primary app retains its original names.
ipset = Path("/usr/sbin/ipset")
ipset.rename(ipset.with_name("ipset.real"))
ipset.write_text("""#!/bin/bash
set -eu
args=()
for arg in "$@"; do
    args+=("${arg/#otbr-ingress-/otbr2-ingress-}")
done
exec /usr/sbin/ipset.real "${args[@]}"
""")
ipset.chmod(0o755)
