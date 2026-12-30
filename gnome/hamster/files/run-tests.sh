#!/bin/sh
# Run hamster's unittest suite on a private D-Bus session bus.
#
# MacPorts' dbus-daemon cannot autolaunch a bus on macOS, and
# dbus-run-session does not work with its launchd-based session
# configuration.  Start a plain bus on an explicit socket instead, and
# isolate XDG dirs so tests do not touch the build user's config/data.
set -eu

if [ "$#" -eq 0 ]; then
    echo "usage: $0 command [args...]" >&2
    exit 2
fi

workdir=$(mktemp -d "${TMPDIR:-/tmp}/hamster-test.XXXXXX")
bus="$workdir/bus"
pid=""

cleanup() {
    if [ -n "$pid" ]; then
        kill "$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
    fi
    rm -rf "$workdir"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir -p "$workdir/data" "$workdir/config" "$workdir/cache" "$workdir/run"
chmod 700 "$workdir/run"

export XDG_DATA_HOME="$workdir/data"
export XDG_CONFIG_HOME="$workdir/config"
export XDG_CACHE_HOME="$workdir/cache"
export XDG_RUNTIME_DIR="$workdir/run"

dbus-daemon --session --nofork --nopidfile --address="unix:path=$bus" &
pid=$!

i=0
while [ ! -S "$bus" ]; do
    i=$((i + 1))
    if [ "$i" -gt 100 ]; then
        echo "D-Bus session bus did not start" >&2
        exit 1
    fi
    sleep 0.1
done

export DBUS_SESSION_BUS_ADDRESS="unix:path=$bus"

status=0
"$@" || status=$?
exit "$status"
