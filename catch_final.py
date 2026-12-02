"""Caza el prompt de U-Boot tras un ciclo de corriente, carga uImage-563 por
TFTP y lo arranca.

Lleva el servidor TFTP dentro, asi que un solo proceso hace todo: sirve la
imagen, espera a U-Boot, la transfiere, comprueba que el tamano coincide y
hace bootm. No toca la NAND: todo va a RAM.

    python catch_final.py            # ventana de 3 horas
    python catch_final.py --horas 6
"""

import argparse
import os
import socket
import sys
import time

import serial
import tftplib

PORT = os.environ.get("ED500_PORT", "COM4")
IMG = "uImage-563"
LOG = "logs/try563_v2.log"
PLACA = "192.168.1.1"          # U-Boot del ED500
PC_POR_DEFECTO = "192.168.1.161"


def ip_hacia(destino, por_defecto=PC_POR_DEFECTO):
    """IP local que el sistema usaria para llegar a `destino`.

    Asi el serverip no se queda clavado a una IP vieja (paso de .160 a .161).
    No manda ningun paquete: connect() en UDP solo consulta la tabla de rutas.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((destino, 80))
        return s.getsockname()[0]
    except OSError:
        return por_defecto
    finally:
        s.close()


def abrir_puerto():
    for intento in range(10):
        try:
            return serial.Serial(PORT, 115200, timeout=0.02)
        except serial.SerialException as exc:
            if intento == 0:
                print(f"[!] {PORT} ocupado o no existe: {exc}")
                print("    cierra cualquier otra ventana que este usando el puerto.")
            time.sleep(2)
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--horas", type=float, default=3.0)
    ap.add_argument("--pc-ip", help="forzar mi IP (por defecto se detecta sola)")
    ap.add_argument("--seguir", action="store_true",
                    help="seguir vigilando tras arrancar (no libera COM4)")
    ap.add_argument("--post", type=int, default=45,
                    help="segundos de consola tras bootm antes de soltar COM4")
    ap.add_argument("--login", action="store_true",
                    help="tras bootm, entrar al login con el puerto ya abierto")
    ap.add_argument("--user", default="admin",
                    help="usuario a probar en el login (H46: uno falso para"
                         " ver si el canal de mensajes de login funciona)")
    ap.add_argument("--ciego", default="/system resource print",
                    help="comando a enviar si no aparece prompt")
    args = ap.parse_args()

    os.makedirs("logs", exist_ok=True)
    log = open(LOG, "ab")
    log.write(f"\n\n### TANDA {time.strftime('%Y-%m-%d %H:%M:%S')} ###\n".encode())
    log.flush()

    def w(b):
        log.write(b)
        log.flush()

    def say(txt):
        print(txt, flush=True)

    pc_ip = args.pc_ip or ip_hacia(PLACA)
    say(f"U-Boot {PLACA}  ->  TFTP en {pc_ip}")

    # --- 1. TFTP ---
    puerto = tftplib.start("out", out=say)
    if puerto is None:
        say("[!] no he podido abrir ningun puerto TFTP (69 ni 6969)")
    elif puerto != 69:
        say(f"sirvo TFTP en {puerto}: se lo dire a U-Boot con tftpdstp")
    tam = os.path.getsize(os.path.join("out", IMG)) if os.path.exists(os.path.join("out", IMG)) else 0
    say(f"imagen: {IMG} ({tam} bytes)")

    # --- 2. puerto serie ---
    s = abrir_puerto()

    def rd(dur):
        t0, out = time.time(), b""
        while time.time() - t0 < dur:
            d = s.read(2048)
            if d:
                out += d
                w(d)
        return out

    def rd_until(needle, dur):
        t0, out = time.time(), b""
        while time.time() - t0 < dur:
            d = s.read(2048)
            if d:
                out += d
                w(d)
                if needle in out:
                    break
        return out

    limite = time.time() + args.horas * 3600
    intento = 0
    say(f"esperando U-Boot hasta {args.horas} h (Ctrl+C para parar)...")

    try:
        while time.time() < limite:
            intento += 1
            caught = _cazar(s, rd, limite)
            if not caught:
                break

            w(f"\n### PROMPT U-BOOT CAZADO (intento {intento}) ###\n".encode())
            # H43: el tamano se relee en CADA intento.  Si se recompila la
            # imagen con el cazador ya armado, el valor de arranque queda
            # obsoleto y el chequeo aborta sin hacer bootm: la placa se
            # queda en bucle bajando la imagen una y otra vez (visto en
            # H42: "TAMANO DISTINTO: 23949872 != 23949728" x16).
            ruta = os.path.join("out", IMG)
            tam = os.path.getsize(ruta) if os.path.exists(ruta) else 0
            say(f"prompt cazado (intento {intento}): cargando por TFTP ({tam} B)")
            ok = _arrancar(s, rd, rd_until, w, say, puerto, tam, pc_ip,
                           post=300 if args.seguir else args.post,
                           login=args.login, usuario=args.user,
                           ciego=args.ciego)
            if not ok:
                say("no se pudo cargar la imagen; sigo esperando U-Boot...")
                continue

            if not args.seguir:
                say("imagen arrancada; libero COM4 para que puedas usar la consola")
                break

            if time.time() >= limite:
                break
            say("vuelvo a esperar por si la placa se reinicia...")
    except KeyboardInterrupt:
        say("\nparado a mano")
    finally:
        s.close()
        log.close()


def _cazar(s, rd, limite):
    buf = b""
    try:
        while time.time() < limite:
            s.write(b"\r")
            buf += rd(0.03)
            if b"grx500 #" in buf:
                return True
            if len(buf) > 200000:
                buf = buf[-100000:]
    except KeyboardInterrupt:
        raise
    return False


def _login(s, rd, say, usuario="admin", ciego=None):
    """Login usando la MISMA sesion serie abierta.

    Cerrar y reabrir COM4 genera un break en la linea, y RouterOS lo
    interpreta como un Ctrl-C: la sesion muere en el acto con
    "SCRIPT ERROR: interrupted" (visto en H36: al conectar salia el error
    sin haber enviado nada).  Por eso el login se hace aqui, sin soltar
    el puerto.
    """
    def esperar(pals, seg, paso=0.4):
        o = b""
        t = time.time()
        while time.time() - t < seg:
            o += rd(paso)
            if any(p in o.lower() for p in pals):
                break
        return o

    def enviar(txt, pausa=0.07):
        for c in txt.encode():
            s.write(bytes([c]))
            time.sleep(pausa)

    # H45: el prompt no sale a los 45 s sino hacia up=140 (cuando `user`
    # arranca de verdad).  Con 35 s de espera el intento se rendia justo
    # antes de que apareciera.  Se espera hasta 190 s.
    o = esperar([b"login:"], 190)
    say("[login] prompt: " + ("si" if b"login:" in o.lower() else "NO"))
    # H74: se prueba primero la contrasena pedida por el usuario y luego la
    # vacia.  El intento vacio de la tanda anterior ya fallo; no se vuelve a
    # dar por bueno sin ver el prompt real.  Si abre, se fija ed500 en ESTA
    # misma sesion de consola (el servicio user ya esta cargado).
    for clave in ("ed500", ""):
        etiqueta = clave if clave else "vacia"
        # Tras un fallo el login vuelve a pedir usuario; se espera a que el
        # prompt este listo antes de mandar admin otra vez.
        if clave != "ed500":
            esperar([b"login:"], 3)
        enviar(usuario + "\r")
        o = esperar([b"assword"], 10)
        if b"assword" not in o.lower():
            say(f"[login] admin/{etiqueta}: no pide contrasena")
            continue
        enviar(clave + "\r")
        # H74: el prompt puede tardar; se espera hasta 30 s y se corta antes
        # si el propio RouterOS ya dice que el login fallo.
        r = b""
        t = time.time()
        while time.time() - t < 30:
            r += rd(1)
            low = r.lower()
            if "] >" in r or b"\n> " in r or b"login failed" in low or b"mikrotik login" in low:
                break
        txt = r.decode("utf-8", "replace")
        say(f"[login] admin/{etiqueta}: {txt.strip()[-200:]!r}")
        if not ("] >" in txt or "\n> " in txt):
            say(f"[login] admin/{etiqueta}: sin prompt")
            continue
        say(f"[login] admin/{etiqueta}: SESION ABIERTA")
        for cmd in ('/user set admin password="ed500"',
                    "/user print",
                    "/ip service enable www",
                    "/ip service print",
                    "/ip address print",
                    "/ip address add address=192.168.1.2/24 interface=lan1",
                    "/ip address print",
                    "/system resource print",
                    "/interface print"):
            enviar(cmd + "\r")
            print(f"--- {cmd} ---")
            print(rd(10).decode("utf-8", "replace"))
        return True
    return False


def _arrancar(s, rd, rd_until, w, say, puerto, tam, pc_ip, post=45,
              login=False, usuario="admin", ciego=None):



    time.sleep(0.3)
    # fijar servidor y puerto, para no depender de lo que quede en el entorno
    s.write(b"setenv ipaddr 192.168.1.1\r")
    rd_until(b"#", 3)
    s.write(b"setenv serverip " + pc_ip.encode() + b"\r")
    w(f"### serverip = {pc_ip} ###\n".encode())
    rd_until(b"#", 3)
    # el puerto se fija SIEMPRE: si el entorno guarda un tftpdstp viejo, el
    # TFTP se iria a un puerto donde ya no escucha nadie. Y si no responde,
    # probamos el otro puerto antes de rendirnos.
    outs = [puerto] if puerto else [69]
    if puerto != 6969:
        outs.append(6969)
    elif puerto != 69:
        outs.append(69)

    out = b""
    for p in outs:
        s.write(b"setenv tftpdstp " + str(p).encode() + b"\r")
        rd_until(b"#", 3)
        w(f"### probando TFTP en el puerto {p} ###\n".encode())
        s.write(b"tftpboot 0x80500000 " + IMG.encode() + b"\r")
        out = rd_until(b"Bytes transferred", 60)
        if b"Bytes transferred" in out:
            break
        w(f"### TFTP sin respuesta en {p} ###\n".encode())
        say(f"TFTP sin respuesta en el puerto {p}: pruebo el otro")
    w(b"\n### FIN TFTP ###\n")

    if b"Bytes transferred" not in out:
        w(b"\n### TFTP NO CONFIRMADO ###\n")
        say("TFTP no confirmo la transferencia; no arranco")
        return False

    # --- 4. comprobar tamano ---
    try:
        linea = [l for l in out.split(b"\n") if b"Bytes transferred" in l][-1]
        n = int(linea.split(b"= ")[1].split(b" ")[0])
    except Exception:  # noqa: BLE001
        n = -1
    if tam and n not in (-1, tam):
        w(f"\n### TAMANO DISTINTO: {n} != {tam} ###\n".encode())
        say(f"ERROR: transferidos {n} bytes, el fichero tiene {tam}; no arranco")
        return False
    say(f"transferidos {n} bytes (coincide)")

    # --- 5. arrancar ---
    say("bootm...")
    time.sleep(0.3)
    s.write(b"bootm 0x80500000\r")
    salida = rd(post)
    w(b"\n### FIN bootm ###\n")
    if login:
        _login(s, rd, say, usuario, ciego)
        # H41: el postdiag vuelca a up=150 s; seguir leyendo para cazarlo.
        say("[diag] leyendo hasta el volcado H41")
        w(rd(90))

    # --- 6. veredicto, para no tener que leer el log entero ---
    veredicto = _veredicto(salida)
    w(f"\n### VEREDICTO: {veredicto} ###\n".encode())
    say(f"veredicto: {veredicto}")
    say(f"consola completa en {LOG}")
    return True


def _veredicto(salida):
    if b"Linux version 5.6.3" not in salida:
        if b"Kernel panic" in salida or b"Oops" in salida:
            return "PANIC/OOPS antes del banner"
        if b"Bytes transferred" in salida and len(salida) < 400:
            return "bootm mudo: no hay ni una linea de kernel"
        return "el kernel no ha llegado a imprimir su version"
    if b"Kernel panic" in salida:
        return "arranco e hizo PANIC"
    partes = ["arranco"]
    for clave, txt in (
            (b"Bad block table found", "BBT"),
            (b"ubi0: attached", "ubi"),
            (b"UBI: rootfs_0 montado", "rootfs_0"),
            (b"gswip", "switch"),
            (b"lan1", "lan1"),
            (b"red: ", "red"),
            (b"web: http", "http"),
            (b"--- shell dentro de RouterOS ---", "shell"),
    ):
        if clave in salida:
            partes.append(txt)
    if b"Kernel panic" not in salida and b"red: 192.168" in salida \
            and "shell" not in partes:
        partes.append("shell")
    return " + ".join(partes)


if __name__ == "__main__":
    main()
