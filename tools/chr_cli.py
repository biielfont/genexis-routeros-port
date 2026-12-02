#!/usr/bin/env python3
"""Entra en RouterOS CHR por consola serie (socket de QEMU) o por telnet.

Uso:
  chr_cli.py serial <transcripcion.txt> [comandos...]
  chr_cli.py telnet <transcripcion.txt> [comandos...]
  chr_cli.py ssh    <transcripcion.txt> [comandos...]   (requiere paramiko)

Sin comandos usa /system/resource/print, /ip/address/print y
/system/identity/print. La transcripcion es la salida real, con las
secuencias ANSI y los CR eliminados.
"""
import re
import socket
import sys
import time

USER = "admin"
PASS = "ed500"
SERIAL_SOCK = "/opt/ros-port/chr-serial.sock"
TELNET = ("127.0.0.1", 1823)

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240


class Session:
    def __init__(self, sock):
        self.s = sock
        self.raw = bytearray()

    def send(self, data):
        self.s.sendall(data)

    def _recv(self, timeout):
        self.s.settimeout(timeout)
        try:
            d = self.s.recv(4096)
        except socket.timeout:
            return b""
        if d:
            self.raw += d
        return d

    def read_until(self, needles, timeout=20.0):
        buf = b""
        end = time.time() + timeout
        while time.time() < end:
            d = self._recv(0.35)
            if d:
                buf += d
                if any(n in buf for n in needles):
                    break
        return buf

    def drain(self, seconds=0.6):
        end = time.time() + seconds
        while time.time() < end:
            self._recv(0.2)


def telnet_handshake(s, session):
    """Responde a la negociacion telnet del servidor RouterOS."""
    s.settimeout(0.4)
    try:
        data = s.recv(4096)
    except socket.timeout:
        return
    if data:
        session.raw += data
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b != IAC:
            i += 1
            continue
        if i + 1 >= len(data):
            break
        cmd = data[i + 1]
        if cmd in (DO, DONT, WILL, WONT) and i + 2 < len(data):
            opt = data[i + 2]
            if cmd == DO:
                out += bytes([IAC, WONT, opt])
            elif cmd == WILL:
                out += bytes([IAC, DONT, opt])
            i += 3
        elif cmd == SB:
            j = data.find(bytes([IAC, SE]), i + 2)
            i = (j + 2) if j != -1 else len(data)
        else:
            i += 2
    if out:
        s.sendall(bytes(out))


def login(session, first_press=False):
    """Login real. La serie necesita un Enter para pintar el banner; el
    servidor telnet ya esta en 'Login:' al conectar."""
    if first_press:
        session.send(b"\r")
    buf = session.read_until([b"ogin:", b"assword:", b"] >"], 20)
    if b"] >" in buf:
        # Consola ya autenticada de una sesion anterior: salir para que la
        # transcripcion incluya el login real de esta sesion.
        session.send(b"/quit\r")
        buf = session.read_until([b"ogin:", b"assword:"], 10)
    for _ in range(2):
        if b"ogin:" in buf:
            # Caracter a caracter: el eco del ultimo byte se pierde si se
            # escribe el usuario y el Enter en el mismo envio.
            for ch in USER + "\r":
                session.send(ch.encode())
                time.sleep(0.06)
            buf = session.read_until([b"assword:", b"ogin:"], 10)
        if b"assword:" in buf:
            session.send((PASS + "\r").encode())
            buf = session.read_until([b"] >", b"[Y/n]", b"ogin:", b"ailed"], 15)
            if b"[Y/n]" in buf:
                session.send(b"n\r")
                buf = session.read_until([b"] >"], 10)
            if b"] >" in buf:
                return
        if b"ailed" not in buf:
            break
    raise SystemExit("login fallido: " + clean(buf)[-200:])


def ssh_run(commands):
    """Login SSH con contrasena (paramiko) y ejecucion real de comandos."""
    import paramiko

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        "127.0.0.1",
        port=1822,
        username=USER,
        password=PASS,
        look_for_keys=False,
        allow_agent=False,
        timeout=15,
        banner_timeout=15,
        auth_timeout=15,
    )
    parts = [
        "# SSH %s@127.0.0.1:1822 (%s)"
        % (USER, c.get_transport().remote_version),
        "",
    ]
    for cmd in commands:
        _, stdout, stderr = c.exec_command(cmd, timeout=20)
        out = stdout.read().decode("utf-8", "replace").replace("\r", "")
        err = stderr.read().decode("utf-8", "replace").replace("\r", "")
        parts.append("$ " + cmd)
        parts.append(out.rstrip())
        if err.strip():
            parts.append("[stderr] " + err.rstrip())
        parts.append("")
    c.close()
    return "\n".join(parts)


def run(session, commands):
    out = session.read_until([b"] >"], 5)
    for cmd in commands:
        session.send((cmd + "\r").encode())
        out += session.read_until([b"] >", b"bad command", b"syntax error"], 12)
    session.drain(0.5)
    return out


def clean(raw):
    """Quita la negociacion telnet (IAC) y las secuencias ANSI."""
    out = bytearray()
    i = 0
    while i < len(raw):
        b = raw[i]
        if b == IAC and i + 1 < len(raw):
            c = raw[i + 1]
            if c == SB:
                j = raw.find(bytes([IAC, SE]), i + 2)
                i = len(raw) if j == -1 else j + 2
                continue
            if c in (DO, DONT, WILL, WONT) and i + 2 < len(raw):
                i += 3
                continue
            if c == IAC:
                out.append(IAC)
            i += 2
            continue
        if b:
            out.append(b)
        i += 1
    t = bytes(out).decode("utf-8", "replace").replace("\r", "")
    t = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", t)
    t = re.sub(r"\x1b[()][A-Za-z0-9]", "", t)
    t = re.sub(r"\x1b[^[]", "", t)
    return t


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    mode, path = sys.argv[1], sys.argv[2]
    commands = sys.argv[3:] or [
        "/system/resource/print",
        "/ip/address/print",
        "/system/identity/print",
    ]
    if mode == "ssh":
        text = ssh_run(commands)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(text)
        return 0

    if mode == "serial":
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(5)
        s.connect(SERIAL_SOCK)
        session = Session(s)
    elif mode == "telnet":
        s = socket.create_connection(TELNET, 5)
        session = Session(s)
        telnet_handshake(s, session)
    else:
        print("modo desconocido:", mode)
        return 2

    login(session, first_press=(mode == "serial"))
    run(session, commands)
    text = clean(bytes(session.raw))
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(text)
    s.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
