"""Ejecuta comandos de inspeccion en el shell root 2323 de la H74."""

import socket
import time

HOST, PORT = "192.168.1.2", 2323
IAC, DONT, DO, WONT, WILL = 255, 254, 253, 252, 251
CMDS = [
    "/bin/busybox ls -la /rw/store",
    "/bin/busybox ls -la /nova/store",
    "/bin/busybox ls -la /rw/store/user",
    "/bin/busybox cat /nova/etc/user/system.x3",
    "/bin/busybox cat /flash/rw/user.log",
]


def leer(s, seg=1.5):
    s.settimeout(0.2)
    fin = time.time() + seg
    out = b""
    while time.time() < fin:
        try:
            d = s.recv(4096)
            if not d:
                break
            out += d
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
                s.sendall(resp)
        except socket.timeout:
            pass
    return out


def enviar(s, txt):
    for c in txt.encode():
        s.sendall(bytes([c]))
        time.sleep(0.03)


def main():
    s = socket.create_connection((HOST, PORT), 6)
    try:
        print("=== banner ===")
        print(leer(s, 1.5).decode("utf-8", "replace"))
        for cmd in CMDS:
            print(f"\n=== {cmd} ===")
            enviar(s, cmd + "\r")
            print(leer(s, 3).decode("utf-8", "replace"))
    finally:
        s.close()


if __name__ == "__main__":
    main()
