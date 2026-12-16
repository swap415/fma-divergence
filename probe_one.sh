#!/bin/bash
# Run fma_probe.py with one Python build. Reads PLAT, PROV, VER, PY, SETUP from the environment.
# Writes results/<platform>-<provider>-<version>.json, or a "not available" record.
out="results/${PLAT}-${PROV}-${VER}.json"
if [ "$SETUP" = "success" ] && $PY -c "import sys; sys.exit('.'.join(map(str, sys.version_info[:2])) != '$VER')"; then
  $PY fma_probe.py "$out" "$PROV" "$PLAT" "$VER"
else
  echo "Python $VER from $PROV not available on $PLAT (setup outcome: $SETUP)"
  printf '{"meta": {"provider": "%s", "platform": "%s", "requested_python": "%s", "status": "not available"}, "results": []}\n' \
    "$PROV" "$PLAT" "$VER" > "$out"
fi
$PY -c "import sys; print(sys.version)" || true
cat "$out"
