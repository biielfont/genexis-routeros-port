#!/bin/busybox sh
B=/bin/busybox
L=/dev/ttyS0
sal() { $B stty -F $L -crtscts -ixon -ixoff 2>/dev/null; }
procs() {
  for p in /proc/[0-9]*; do
    pid=${p#/proc/}
    cmd=$($B tr '\0' ' ' < $p/cmdline 2>/dev/null)
    [ -n "$cmd" ] || continue
    case "$cmd" in *busybox*|*/bin/sh*) continue ;; esac
    echo "  $pid $($B awk '{print $3}' $p/stat 2>/dev/null) $cmd"
  done
}
cons() {
  sal
  { echo "--- parser vivo? ---"; procs | $B grep -i parser || echo "  (ninguno)"
    echo "--- conssock en /proc/net/unix ---"
    $B grep conssock /proc/net/unix 2>/dev/null || echo "  (sin listener)"
  } > $L 2>&1
}
$B sleep 70
sal
{ echo; echo "### SPY3-A up=$($B cat /proc/uptime | $B cut -d' ' -f1)"
  echo "--- procesos ---"; procs
  echo "--- startup.catlog (ultimos 60 strings) ---"
  $B strings /ram/startup.catlog 2>/dev/null | $B tail -n 60 \
    || $B tail -c 1500 /ram/startup.catlog 2>/dev/null
  echo "--- /ram ---"; $B ls -la /ram 2>&1
  echo "--- ficheros en /flash/rw ---"; $B ls -la /flash/rw 2>&1
} > $L 2>&1
$B sleep 8
# H50: parser a mano. login lo lanza para abrir la sesion de consola; en
# placa no queda vivo, asi que se arranca aqui con la salida a fichero para
# ver su propio mensaje de error.
$B setsid /nova/bin/parser </dev/ttyLTQ0 >/flash/rw/parser.out 2>&1 &
$B sleep 6
sal
{ echo; echo "### SPY3-B (parser a mano) up=$($B cat /proc/uptime | $B cut -d' ' -f1)"
  echo "--- /flash/rw/parser.out ---"
  $B cat /flash/rw/parser.out 2>&1 | $B tail -n 40
  echo "--- parser en ps ---"; procs | $B grep -i parser || echo "  (no arranco o murio)"
} > $L 2>&1
cons
$B sleep 15
sal
{ echo; echo "### SPY3-C up=$($B cat /proc/uptime | $B cut -d' ' -f1)"
  echo "--- procesos ---"; procs
  echo "--- parser.out otra vez ---"; $B cat /flash/rw/parser.out 2>&1 | $B tail -n 20
} > $L 2>&1
cons