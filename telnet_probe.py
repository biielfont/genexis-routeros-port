"""Sonda telnet 2323 de la ED500: shell root del netup, sin password."""

import socket
import time

HOST, PORT = "192.168.1.2", 2323
IAC, DONT, DO, WONT, WILL = 255, 254, 253, 252, 251


def leer(s, seg=1.0):
    s.settimeout(0.2)
    fin = time.time() + seg
    out = b""
    while time.time() < fin:
        try:
            d = s.recv(4096)
            if not d:
                break
            out += d
            # responder a negociaciones telnet
            i = 0
            resp = b""
            while i < len(d):
                if d[i] == IAC and i + 2 < len(d):
                    cmd, opt = d[i + 1], d[i + 2]
                    if cmd == DO:
                        resp += bytes([IAC, WONT, opt])
                    elif cmd == WILL:
                        resp += bytes([IAC, DONT, opt])
                    i += 3
                else:
                    i += 1
            if resp:
                try:
                    s.sendall(resp)
                except OSError:
                    pass
        except socket.timeout:
            pass
    return out


def main():
    s = socket.create_connection((HOST, PORT), 6)
    print("=== banner ===")
    print(leer(s, 1.5).decode("utf-8", "replace"), flush=True)

    for cmd in (
        "echo READY",
        "/bin/busybox cat /flash/rw/autorun.scr",
        "/bin/busybox cat /flash/autorun.scr",
        "/bin/busybox ls -l /flash/rw",
        "/bin/busybox ls -l /nova/bin",
        "/bin/busybox cat /flash/rw/user.log",
        "/bin/busybox cat /flash/rw/netup.log",
    ):
        print(f"\n=== {cmd} ===")
        s.sendall((cmd + "\n").encode())
        print(leer(s, 1.8).decode("utf-8", "replace"), flush=True)

    s.close()


if __name__ == "__main__":
    main()
