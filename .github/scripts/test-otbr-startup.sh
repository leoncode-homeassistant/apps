#!/usr/bin/env bash
set -eu
# Run from the repository root.
docker build -t otbr-startup-test otbr-secondary
docker run --rm -i --entrypoint bash otbr-startup-test -se <<'TEST'
cd /etc/s6-overlay
function bashio::log.info { echo "$*"; }
function bashio::log.warning { echo "$*"; }
function bashio::config.true { [[ "$1" == request_router_on_start && "$enabled" == yes ]]; }
function bashio::config.has_value { [[ -n "$label" ]]; }
function bashio::config { echo "$label"; }
function sleep { :; }
function timeout {
    shift
    [[ "$1 $2 $3" == "ot-ctl -I wpan1" ]] || exit 9
    echo "$*" >> /tmp/calls
    if [[ "$5" == router ]]; then
        if [[ "$scenario" == reject ]]; then echo "Error 7: InvalidArgs"; else echo router > /tmp/scenario; printf 'Done\r\n'; fi
    else
        printf '%s\r\nDone\r\n' "$(cat /tmp/scenario)"
    fi
}
sed '/^exec s6-pause/d' s6-rc.d/otbr-router-request/run >/tmp/run
for scenario in router leader child reject disabled; do
    enabled=yes
    expected=0
    case "$scenario" in
      child|reject) echo child >/tmp/scenario; expected=1;;
      disabled) echo child >/tmp/scenario; enabled=no;;
      *) echo "$scenario" >/tmp/scenario;;
    esac
    : >/tmp/calls
    source /tmp/run
    [[ $(grep -c 'state router' /tmp/calls || true) == "$expected" ]]
done
function ot-ctl { echo "$*" >> /tmp/mdns; echo Done; }
for label in kueche-slzb-otbr '' bad.name; do
    : >/tmp/mdns
    source scripts/otbr-agent-configure.sh
    expected="$(hostname)-otbr2"
    if [[ "$label" == kueche-slzb-otbr ]]; then expected="$label"; fi
    grep -Fx -- "-I wpan1 mdns localhostname $expected" /tmp/mdns
done
echo PASS
TEST
