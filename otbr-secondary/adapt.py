"""Install the official image's s6 scripts with secondary-instance isolation."""
from pathlib import Path

root = Path("/etc/s6-overlay")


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
        text = replace(text, 'mdns_localhostname="$(hostname)-otbr"', """
mdns_localhostname="$(hostname)-otbr2"
if bashio::config.has_value 'mdns_hostname'; then
    candidate="$(bashio::config 'mdns_hostname')"
    if [[ "$candidate" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$ ]]; then
        mdns_localhostname="$candidate"
    else
        bashio::log.warning "Invalid mDNS host label. Using default."
    fi
fi""")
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


required = {
    "scripts/otbr-agent-common", "scripts/otbr-agent-configure.sh",
    "scripts/otbr-agent-rest-discovery.sh", "scripts/enable-check.sh",
    "s6-rc.d/otbr-agent/run", "s6-rc.d/otbr-agent/finish",
    "s6-rc.d/otbr-agent/data/check",
}
for target in root.rglob("*"):
    if not target.is_file() or target.is_symlink():
        continue
    path = target.relative_to(root).as_posix()
    if not path.startswith(("scripts/", "s6-rc.d/otbr-", "s6-rc.d/socat")):
        continue
    raw = target.read_bytes()
    if not raw.startswith(b"#"):
        continue
    data = raw.decode()
    modified = adapt(path, data)
    if modified != data:
        target.write_text(modified)
        required.discard(path)
if required:
    raise ValueError(f"Missing or unchanged upstream scripts: {sorted(required)}")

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
