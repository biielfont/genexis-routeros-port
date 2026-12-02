"""Barrido 8N1 de la consola ED500: baudios y estados DTR/RTS.

No deja ningun proceso ni puerto abierto al terminar.  Cada lectura se marca
con hora para demostrar si hubo o no bytes.
"""

import datetime
import time

import serial

PORT = "COM4"
BAUDS = (115200, 57600, 38400, 9600)
ESTADOS = (
    ("dtr_bajo_rts_bajo", False, False),
    ("dtr_alto_rts_bajo", True, False),
    ("dtr_bajo_rts_alto", False, True),
    ("dtr_alto_rts_alto", True, True),
)
CLAVES = (b"mikrotik login", b"iopsys", b"routeros", b"[admin@", b"login:")


def ahora():
    return datetime.datetime.now().isoformat(timespec="milliseconds")


def log(txt):
    print(f"[{ahora()}] {txt}", flush=True)


def probar(baud, nombre, dtr, rts, segundos):
    try:
        s = serial.Serial(PORT, baud, timeout=0.2, dsrdtr=False, rtscts=False)
    except Exception as e:
        log(f"{baud} {nombre}: NO SE PUDO ABRIR: {e!r}")
        return 0
    total = 0
    try:
        s.reset_input_buffer()
        s.dtr = dtr
        s.rts = rts
        time.sleep(0.4)
        log(f"{baud} {nombre}: abierto dtr={s.dtr} rts={s.rts} ventana={segundos}s")
        fin = time.time() + segundos
        ultimo_enter = 0.0
        while time.time() < fin:
            if time.time() - ultimo_enter >= 0.7:
                s.write(b"\r")
                ultimo_enter = time.time()
            datos = s.read(512)
            if datos:
                total += len(datos)
                log(f"{baud} {nombre}: RX {len(datos)} B {datos!r}")
                if any(k in datos.lower() for k in CLAVES):
                    log(f"{baud} {nombre}: PROMPT/CONSOLA DETECTADA")
        log(f"{baud} {nombre}: total {total} B")
    except Exception as e:
        log(f"{baud} {nombre}: ERROR: {e!r}")
    finally:
        try:
            s.close()
        except Exception:
            pass
    return total


def main():
    log(f"INICIO barrido {PORT} {BAUDS} 8N1")
    resumen = {}
    for baud in BAUDS:
        for nombre, dtr, rts in ESTADOS:
            # 115200 es el baud documentado de U-Boot/RouterOS: ventana larga
            # para cubrir un arranque completo.  Los demas, ventana corta.
            segundos = 25 if baud == 115200 else 8
            resumen[(baud, nombre)] = probar(baud, nombre, dtr, rts, segundos)
    log("RESUMEN")
    for (baud, nombre), n in resumen.items():
        log(f"  {baud:6d} {nombre:18s} {n} B")
    log("FIN barrido; puerto cerrado")


if __name__ == "__main__":
    main()
