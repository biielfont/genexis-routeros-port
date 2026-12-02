"""Barrido restante: 115200 estable y 57600/38400/9600 en cuatro estados.

Ventana corta por estado; el unico estado con ventana larga es 115200 con
DTR/RTS altos, que es el que usaba el cazador que si habia visto U-Boot.
"""

import datetime
import time

import serial

PORT = "COM4"
ESTADOS = (
    ("dtr_bajo_rts_bajo", False, False),
    ("dtr_alto_rts_bajo", True, False),
    ("dtr_bajo_rts_alto", False, True),
    ("dtr_alto_rts_alto", True, True),
)
CLAVES = (b"mikrotik login", b"iopsys", b"routeros", b"[admin@", b"login:")


def log(txt):
    print(f"[{datetime.datetime.now().isoformat(timespec='milliseconds')}] {txt}", flush=True)


def probar(baud, nombre, dtr, rts, segundos):
    try:
        s = serial.Serial(PORT, baud, timeout=0.2, write_timeout=2,
                          dsrdtr=False, rtscts=False)
    except Exception as e:
        log(f"{baud} {nombre}: NO SE PUDO ABRIR: {e!r}")
        return 0
    total = 0
    try:
        s.reset_input_buffer()
        s.dtr = dtr
        s.rts = rts
        time.sleep(0.3)
        log(f"{baud} {nombre}: abierto dtr={s.dtr} rts={s.rts} ventana={segundos}s")
        fin = time.time() + segundos
        ultimo = 0.0
        while time.time() < fin:
            if time.time() - ultimo >= 0.7:
                try:
                    s.write(b"\r")
                except Exception as e:
                    log(f"{baud} {nombre}: write error {e!r}")
                ultimo = time.time()
            try:
                datos = s.read(512)
            except Exception as e:
                log(f"{baud} {nombre}: read error {e!r}")
                datos = b""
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
    log("INICIO barrido restante COM4 8N1")
    resumen = {}
    # 60 s en el estado del cazador: cubre U-Boot + parte del arranque.
    resumen[(115200, "dtr_alto_rts_alto")] = probar(
        115200, "dtr_alto_rts_alto", True, True, 60)
    resumen[(115200, "dtr_bajo_rts_alto")] = probar(
        115200, "dtr_bajo_rts_alto", False, True, 10)
    for baud in (57600, 38400, 9600):
        for nombre, dtr, rts in ESTADOS:
            resumen[(baud, nombre)] = probar(baud, nombre, dtr, rts, 6)
    log("RESUMEN")
    for (baud, nombre), n in resumen.items():
        log(f"  {baud:6d} {nombre:18s} {n} B")
    log("FIN barrido; puerto cerrado")


if __name__ == "__main__":
    main()
