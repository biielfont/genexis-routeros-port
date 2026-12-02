"""Habla con la consola ttyS1 de QEMU (telnet 127.0.0.1:4444).

QEMU negocia opciones telnet al conectar; aqui se descartan los bytes IAC
para quedarse solo con la salida del shell del initramfs.

    python3 tools/qemu_console.py "ifconfig eth0 192.168.1.2 netmask 255.255.255.0 up" "ifconfig eth0"
"""

import socket
import sys
import time


def strip(d):
    o = bytearray()
    i = 0
    while i < len(d):
        if d[i] == 0xFF and i + 1 < len(d):
            cmd = d[i + 1]
            if cmd in (251, 252, 253, 254):
                i += 3
            elif cmd == 250:
                j = d.find(b"\xff\xf0", i)
                i = (j + 2) if j != -1 else len(d)
            else:
                i += 2
            continue
        o.append(d[i])
        i += 1
    return bytes(o)


def main(cmds):
    s = socket.create_connection(("127.0.0.1", 4444), 5)
    s.settimeout(0.3)

    def read(t):
        end = time.time() + t
        out = b""
        while time.time() < end:
            try:
                d = s.recv(4096)
            except socket.timeout:
                continue
            if not d:
                break
            out += strip(d)
        return out

    print(read(2).decode("utf-8", "replace"), flush=True)
    for cmd in cmds:
        s.sendall((cmd + "\n").encode())
        print(read(3).decode("utf-8", "replace"), flush=True)
    s.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
