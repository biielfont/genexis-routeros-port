#!/bin/bash
# Reintenta el login de WebFig (jsproxy) cada 5 s durante ~2 min.
# Uso: bash tools/malta_webfig_retry.sh [puerto] [usuario] [clave]
PORT="${1:-18080}"
USER="${2:-admin}"
PASS="${3:-ed500}"

for i in $(seq 1 26); do
  code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 2 "http://127.0.0.1:${PORT}/" 2>/dev/null)
  rm -f /tmp/mr-h.txt /tmp/mr-b.txt
  curl -s -D /tmp/mr-h.txt --max-time 4 -H "Content-Type: application/json" \
    -d "{\"command\":\"login\",\"username\":\"${USER}\",\"password\":\"${PASS}\"}" \
    "http://127.0.0.1:${PORT}/jsproxy" -o /tmp/mr-b.txt 2>/dev/null
  body=$(tr -d '\r\n' < /tmp/mr-b.txt 2>/dev/null | head -c 120)
  ck=$(grep -i '^set-cookie' /tmp/mr-h.txt 2>/dev/null | head -1 | tr -d '\r')
  echo "$(date +%T) web=${code:-000} body=${body:-<vacio>} ${ck}"
  sleep 5
done
