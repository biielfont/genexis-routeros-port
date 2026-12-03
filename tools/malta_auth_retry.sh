#!/bin/bash
# Sondea /rest/system/identity con varias claves durante el arranque.
# Uso: bash tools/malta_auth_retry.sh [puerto]
PORT="${1:-18080}"

for i in $(seq 1 26); do
  web=$(curl -s -o /dev/null -w "%{http_code}" --max-time 2 "http://127.0.0.1:${PORT}/" 2>/dev/null)
  vacio=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 -u admin: "http://127.0.0.1:${PORT}/rest/system/identity" 2>/dev/null)
  ed500=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 -u admin:ed500 "http://127.0.0.1:${PORT}/rest/system/identity" 2>/dev/null)
  echo "$(date +%T) web=${web:-000} admin_vacio=${vacio:-000} admin_ed500=${ed500:-000}"
  sleep 5
done
