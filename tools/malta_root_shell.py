#!/usr/bin/env python3
"""Shell root del invitado Malta por el telnetd de netup (127.0.0.1:1323).

netup levanta `busybox telnetd -l /bin/rootshell -p 2323` dentro del
invitado y QEMU lo reenvia a 1323.  El PATH de ese shell esta vacio: los
comandos tienen que ir con ruta absoluta (/bin/busybox ...).

    python3 tools/malta_root_shell.py --cmd "..." --cmd "..."
"""
import argparse
import socket
import sys
import time

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240


class Telnet:
    def __init__(self, host="127.0.0.1", port=1323, timeout=8.0):
        self.s = socket.create_connection((host, port), timeout=timeout)
        self.s.settimeout(0.4)
        self.buf = b""

    def _recv(self, seconds=0.4):
        end = time.time() + seconds
        out = b""
        while time.time() < end:
            try:
                d = self.s.recv(4096)
            except socket.timeout:
                continue
            if not d:
                break
            out += d
        self.buf += out
        return out

    def _strip(self, data):
        """Quita la negociacion telnet y responde WONT a todo."""
        out = bytearray()
        i = 0
        reply = bytearray()
        while i < len(data):
            b = data[i]
            if b != IAC:
                out.append(b)
                i += 1
                continue
            if i + 1 >= len(data):
                break
            cmd = data[i + 1]
            if cmd in (DO, DONT, WILL, WONT):
                if i + 2 >= len(data):
                    break
                opt = data[i + 2]
                if cmd == DO:
                    reply += bytes((IAC, WONT, opt))
                elif cmd == WILL:
                    reply += bytes((IAC, DONT, opt))
                i += 3
                continue
            if cmd == SB:
                j = data.find(bytes((IAC, SE)), i + 2)
                i = len(data) if j < 0 else j + 2
                continue
            i += 2
        if reply:
            self.s.sendall(bytes(reply))
        return bytes(out)

    def drain(self, seconds=0.6):
        return self._strip(self._recv(seconds))

    def send(self, text):
        self.s.sendall(text.encode() + b"\r")
        time.sleep(0.15)

    def run(self, cmd, wait=1.5):
        self.send(cmd)
        return self.drain(wait)

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1323)
    ap.add_argument("--cmd", action="append", default=[])
    ap.add_argument("--wait", type=float, default=1.5)
    args = ap.parse_args()

    t = Telnet(args.host, args.port)
    try:
        t.drain(0.8)
        for cmd in args.cmd:
            print(f"\n>>> {cmd}", flush=True)
            print(t.run(cmd, args.wait).decode("utf-8", "replace").rstrip("\x00"), flush=True)
    finally:
        t.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
