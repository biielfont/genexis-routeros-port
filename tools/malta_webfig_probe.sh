#!/bin/bash
# Espera a que WebFig del invitado Malta responda y prueba el login real.
# Uso: bash tools/malta_webfig_probe.sh [puerto] [usuario] [clave]
PORT="${1:-18080}"
USER="${2:-admin}"
PASS="${3:-ed500}"

for i in $(seq 1 130); do
  code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 2 "http://127.0.0.1:${PORT}/" 2>/dev/null)
  if [ "$code" = "200" ]; then
    echo "WEB UP at attempt $i ($(date +%T))"
    echo "--- jsproxy login ---"
    curl -s -D /tmp/mw-h.txt --max-time 6 -H "Content-Type: application/json" \
      -d "{\"command\":\"login\",\"username\":\"${USER}\",\"password\":\"${PASS}\"}" \
      "http://127.0.0.1:${PORT}/jsproxy" -o /tmp/mw-js.txt
    head -6 /tmp/mw-h.txt
    echo "BODY: $(cat /tmp/mw-js.txt 2>/dev/null)"
    echo "--- rest basic ---"
    curl -s --max-time 6 -u "${USER}:${PASS}" "http://127.0.0.1:${PORT}/rest/system/identity"
    echo
    exit 0
  fi
  sleep 2
done
echo "NO WEB"
exit 1
