#!/bin/busybox sh
B=/bin/busybox
exec >/dev/ttyS1 2>&1
echo "=== DIAG esperando 40 s de arranque ==="
$B sleep 40
echo "=== DIAG up=$($B cat /proc/uptime) ==="
$B ps
echo "--- parser ---"
P=$($B pidof parser)
echo "P=$P"
if [ -n "$P" ]; then
  $B ls -l /proc/$P/fd
  $B cat /proc/$P/status | $B head -10
  $B cat /proc/$P/wchan; echo
fi
echo "--- store tree ---"
$B ls -lR /flash/rw/store 2>&1 | $B head -80
echo "--- user cfg ---"
$B cat /flash/rw/store/user/cfg 2>&1 | $B head -80
echo "--- user aaa (hex) ---"
$B hexdump -C /flash/rw/store/user/aaa 2>&1 | $B head -50
echo "--- parser manual tras bind ---"
$B sleep 10
/nova/bin/parser </dev/null >/flash/rw/parser.out 2>&1 &
PM=$!
$B sleep 5
if $B kill -0 $PM 2>/dev/null; then echo "PARSER_VIVO pid=$PM"; $B kill -9 $PM 2>/dev/null; fi
wait $PM; echo "parser rc=$?"
$B cat /flash/rw/parser.out 2>&1
$B ps | $B grep parser
echo "--- dmesg ---"
$B dmesg 2>&1 | $B tail -40
echo "--- catlog parser/login ---"
$B grep -i -E 'console socket|cannot|parser|login|userseq' /ram/startup.catlog 2>&1 | $B tail -40
echo "=== END ==="
