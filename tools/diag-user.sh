#!/bin/busybox sh
B=/bin/busybox
exec >/dev/ttyS1 2>&1
echo "=== DIAG-USER esperando 40 s ==="
$B sleep 40
echo "=== DIAG-USER up=$($B cat /proc/uptime) ==="
$B sleep 30
echo "--- ps ---"
$B ps
echo "--- tcp ---"
$B cat /proc/net/tcp
echo "--- bins ---"
$B ls -l /nova/bin/user /nova/bin/www /nova/bin/api /nova/bin/ssh 2>&1
echo "--- www.log ---"
$B cat /flash/rw/www.log 2>&1 | $B tail -40
echo "--- user.log ---"
$B cat /flash/rw/user.log 2>&1 | $B tail -40
echo "--- user set argv ---"
$B timeout 6 /nova/bin/user set user admin password=ed500 2>&1
echo "USER_RC=$?"
echo "--- user set stdin ---"
echo 'set user admin password=ed500' | $B timeout 6 /nova/bin/user 2>&1
echo "USER2_RC=$?"
echo "--- store/user ---"
$B ls -l /flash/rw/store/user 2>&1
$B cat /flash/rw/store/user/cfg 2>&1 | $B head -30
echo "--- parser ---"
P=$($B pidof parser)
echo "P=$P"
if [ -n "$P" ]; then $B ls -l /proc/$P/fd; fi
echo "=== END ==="
