#!/usr/bin/env bash
# Interactive preflight only. Never run this script in CI or record its output.
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 -B .github/scripts/test-remote-ui.py
image=ghcr.io/leoncode-homeassistant/codex-cli:0.3.9
config="$PWD/codex-cli/rootfs/usr/local/bin/configure-codex.py"
docker run --rm --network none -w /workspace -e CODEX_HOME=/data/codex \
    -v "$config:/configure.py:ro" \
    -v "$PWD/codex-cli/rootfs/usr/local/bin/remote.py:/remote.py:ro" \
    -v "$PWD/codex-cli/rootfs/etc/profile.d/codex.sh:/etc/profile.d/codex.sh:ro" \
    -v "$PWD/.github/scripts/test-remote-provider.py:/test.py:ro" \
    --entrypoint sh "$image" -ec 'mkdir -p /data/codex; python3 /test.py'
if [[ ${1:-} == --offline ]]; then exit 0; fi
if [[ ! -t 0 || ! -t 1 ]]; then
    echo "Use a private interactive terminal for device login." >&2
    exit 1
fi

# No host workspace, SSH server, Docker socket or published port.
name=""
volume=$(docker volume create)
cleanup() {
    if [[ -n "$name" ]]; then docker rm -f "$name" >/dev/null; fi
    docker volume rm "$volume" >/dev/null
}
trap cleanup EXIT
name=$(docker run -d --hostname ha-remote-test \
    -w /workspace -e CODEX_HOME=/data/codex -v "$volume:/data" \
    --entrypoint sleep "$image" infinity)
cli() {
    docker exec -it "$name" codex "$@"
}
docker exec "$name" mkdir -m 700 /data/codex
cli login --device-auth
cli remote-control start --json
cli remote-control pair
read -rp "Pair ha-remote-test in the desktop app. Press Enter to restart the container. "
docker restart -t 3 "$name" >/dev/null
cli login status
cli remote-control start --json
read -rp "Check reconnection. Press Enter to stop and remove the test container and volume. "
cli remote-control stop --json
cli logout
