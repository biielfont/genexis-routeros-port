#!/usr/bin/env python3
"""H81: tras admin/ed500 en 7.10, ver login, parser, userseq y dmesg."""
import subprocess
import sys
import time

from qemu_malta_710_diag import T0, T1, KERNEL, BB


def main():
    q = subprocess.Popen(
        ["qemu-system-mips", "-M", "malta", "-cpu", "24Kf", "-m", "256M",
         "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
         "-serial", "telnet:127.0.0.1:4444,server,nowait",
         "-monitor", "none", "-no-reboot",
         "-append", "console=ttyS0 panic=1"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, bufsize=0)
    t0 = T0(q); t1 = None
    try:
        t1 = T1(); t1.s.sendall(b"\n"); time.sleep(2)
        print("[ttyS1]", t1.read(2).decode("utf-8", "replace")[-200:], flush=True)
        print("[login]", t0.wait("MikroTik Login:", 180), flush=True)
        t0.send("admin")
        print("[Password]", t0.wait("Password:", 15), flush=True)
        t0.buf.clear()
        t0.send("ed500")
        time.sleep(15)
        print("[ttyS0]", t0.get().decode("utf-8", "replace")[-900:], flush=True)
        for c in (f"{BB} ps",
                  f"{BB} ls -l /ram /ram/userseq.console /ram/history.console 2>&1",
                  f"{BB} dmesg | {BB} tail -n 40",
                  f"P=$({BB} pidof parser); echo P=$P; {BB} cat /proc/$P/wchan 2>&1; echo",
                  f"L=$({BB} pidof login); echo L=$L; {BB} ls -l /proc/$L/fd 2>&1; {BB} cat /proc/$L/wchan 2>&1; echo",
                  f"{BB} cat /proc/net/unix | {BB} grep -E 'novasock|conssock|userseq|storereg'",
                  f"{BB} cat /flash/rw/user.log 2>&1 | {BB} tail -n 40",
                  f"{BB} cat /flash/rw/sermgr.log 2>&1 | {BB} tail -n 40",
                  f"{BB} grep -aE 'SCRIPT ERROR|parser|userseq|user' /ram/startup.catlog 2>&1 | {BB} tail -n 50",
                  f"for p in $({BB} pidof user); do echo P=$p; {BB} cat /proc/$p/status 2>/dev/null | {BB} grep -E 'PPid|State'; {BB} cat /proc/$p/wchan 2>&1; echo; done",
                  f"P=$({BB} pidof parser); {BB} cat /proc/$P/syscall 2>&1; {BB} cat /proc/$P/stack 2>&1",
                  f"L=$({BB} pidof login); {BB} cat /proc/$L/syscall 2>&1; {BB} cat /proc/$L/stack 2>&1",
                  f"U=$({BB} pidof user); {BB} cat /proc/$U/syscall 2>&1; {BB} cat /proc/$U/stack 2>&1"):
            print(f"\n$ {c}\n{t1.cmd(c, 10)}", flush=True)
        return 0
    finally:
        try:
            q.terminate(); q.wait(timeout=5)
        except Exception:
            q.kill()
        if t1:
            try: t1.s.close()
            except Exception: pass


if __name__ == "__main__":
    sys.exit(main())
