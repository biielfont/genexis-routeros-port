#!/usr/bin/env python3
"""H75: shell de diagnostico por ttyS1 (user/www/api), sin tocar ttyS0."""
import socket
import subprocess
import sys
import time

KERNEL = "/opt/ros-port/linux-5.6.3/vmlinux"
CMDS = [
    "echo SHELL_START",
    "ps",
    "cat /proc/net/tcp",
    "ls -l /nova/bin/user /nova/bin/www /nova/bin/api /nova/bin/ssh 2>&1",
    "cat /flash/rw/www.log 2>&1",
    "cat /flash/rw/user.log 2>&1",
    "timeout 5 /nova/bin/user set user admin password=ed500 2>&1",
    "echo USER_RC=$?",
    "echo 'set user admin password=ed500' | timeout 5 /nova/bin/user 2>&1",
    "echo USER2_RC=$?",
    "ls -l /flash/rw/store/user 2>&1",
    "cat /flash/rw/store/user/cfg 2>&1",
    "echo SHELL_END",
]


def strip_telnet(data):
    out = bytearray()
    i = 0
    while i < len(data):
        if data[i] == 0xFF and i + 1 < len(data):
            i += 3 if data[i + 1] in (251, 252, 253, 254) else 2
            continue
        out.append(data[i])
        i += 1
    return bytes(out)


def main():
    q = subprocess.Popen(
        ["qemu-system-mips", "-M", "malta", "-cpu", "24Kf", "-m", "256M",
         "-kernel", KERNEL, "-display", "none", "-serial", "stdio",
         "-serial", "telnet:127.0.0.1:4444,server,nowait",
         "-monitor", "none", "-no-reboot",
         "-append", "console=ttyS0 panic=1"],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT, bufsize=0)
    s = None
    try:
        for _ in range(60):
            try:
                s = socket.create_connection(("127.0.0.1", 4444), 1)
                break
            except OSError:
                time.sleep(0.5)
        if s is None:
            print("[!] no conecte a ttyS1")
            return 2
        s.settimeout(0.3)
        buf = b""
        t0 = time.time()
        while time.time() - t0 < 120:
            try:
                d = s.recv(4096)
                if d:
                    buf += strip_telnet(d)
                    if b"#" in buf:
                        break
            except socket.timeout:
                pass
        print("[i] shell listo; esperando 30 s a user/www", flush=True)
        s.sendall(b"sleep 30\n")
        time.sleep(31)
        for c in CMDS:
            s.sendall(c.encode() + b"\n")
            time.sleep(1.2)
        t0 = time.time()
        while time.time() - t0 < 40:
            try:
                d = s.recv(4096)
                if d:
                    buf += strip_telnet(d)
                    if b"SHELL_END" in buf:
                        break
            except socket.timeout:
                pass
        print(buf.decode("utf-8", "replace")[-16000:])
        return 0
    finally:
        try:
            q.terminate()
            q.wait(timeout=5)
        except Exception:
            q.kill()
        if s:
            s.close()


if __name__ == "__main__":
    sys.exit(main())
