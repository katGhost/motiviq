#!/bin/sh
# Start the MotivIQ stack on the QNX target (run as root: RT priorities need it).
#   ./run_demo.sh          start everything
#   ./run_demo.sh stop     stop everything
D=$(cd "$(dirname "$0")" && pwd)

dwstop() {
    for p in monitord sensord loadgen; do slay -Q "$p" 2>/dev/null; done
    [ -f /tmp/dw_gateway.pid ] && kill "$(cat /tmp/dw_gateway.pid)" 2>/dev/null
    rm -f /tmp/dw_state.json* /tmp/dw_events.ndjson /tmp/dw_gateway.pid
}

if [ "$1" = "stop" ]; then dwstop; exit 0; fi
dwstop

# monitord first: sensord looks it up by name (name_open) and retries until it exists.
"$D/monitord" 2>/tmp/monitord.log &
sleep 1
"$D/sensord"  2>/tmp/sensord.log &

# The gateway is deliberately LOW priority (10): UI traffic must never delay the safety path.
# No python3 on the target? Skip it: the host streams /tmp/dw_state.json over SSH instead (DW_SOURCE=qnx-ssh).
if command -v python3 >/dev/null 2>&1; then
    on -p 10 python3 "$D/gateway.py" --port 8080 --bin-dir "$D" 2>/tmp/gateway.log &
else
    echo "python3 not found: use DW_SOURCE=qnx-ssh on the host"
fi

sleep 1
echo "MotivIQ up. Target IP: $(ifconfig 2>/dev/null | grep -m1 'inet ' | awk '{print $2}')  -> http://<target-ip>:8080/api/state"
pidin -f "anp" 2>/dev/null | grep -E 'monitord|sensord|python' || true
