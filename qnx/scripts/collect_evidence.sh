#!/bin/sh
# Collect proof that MotivIQ really runs on QNX 8.0 (for the Devpost "evidence of QNX use" field).
# Run on the target while the demo is running, then copy /tmp/dw_evidence back:  make evidence TARGET_IP=...
OUT=/tmp/dw_evidence
mkdir -p "$OUT"
{ echo "== uname =="; uname -a; echo; echo "== SDP / OS release =="; cat /etc/qnx-release 2>/dev/null; echo
  echo "== processes + priorities (pidin) =="; pidin -f "anpBt" 2>/dev/null | grep -E 'monitord|sensord|python|loadgen|PID'
  echo; echo "== name service entry =="; ls -l /dev/name/local/ 2>/dev/null
  echo; echo "== live state =="; cat /tmp/dw_state.json
  echo; echo "== last events =="; tail -n 20 /tmp/dw_events.ndjson
} > "$OUT/summary.txt" 2>&1
# Kernel trace (needs an instrumented kernel image; harmless if unavailable). Open the .kev in Momentics/VS Code.
tracelogger -s 10 -f "$OUT/dw_10s.kev" >"$OUT/tracelogger.log" 2>&1 || echo "tracelogger unavailable on this image" >> "$OUT/summary.txt"
echo "evidence in $OUT"
