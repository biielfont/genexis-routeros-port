#!/usr/bin/env python3
"""H58/H60: el driver serie ASC no puede colgarse ni quedarse mudo.

Sintoma: tras el ultimo initcall el kernel se queda mudo, sin red y sin
panico.  console_on_rootfs() abre /dev/console (5:1 -> UART) y eso llama a
lqasc_startup() + lqasc_set_termios().  Si clk_get_rate() devuelve 0 en ese
momento, uart_get_divisor() da 0, el divisor queda en -1 y el transmisor se
para; la siguiente linea de printk gira para siempre en lqasc_console_putchar.

Arreglos (idempotentes):
  1. lqasc_console_putchar: espera acotada a hueco en la FIFO.
  2. lqasc_startup / lqasc_console_setup: se conserva la primera tasa valida;
     una lectura posterior (0 o erratica) no pisa la que ya funcionaba.
  3. lqasc_set_termios: sin uartclk se sale ANTES de escribir CON.  El H58
     salia despues de CON y dejaba el UART medio configurado: la consola se
     quedaba muda aunque el kernel siguiera vivo.
"""
import sys

RUTA = sys.argv[1] if len(sys.argv) > 1 else \
    "/opt/ros-port/linux-5.6.3/drivers/tty/serial/lantiq.c"

s = open(RUTA).read()
cambios = 0

# 1) putchar acotado: nunca girar indefinidamente con el lock tomado.
VIEJO = """\tdo {
\t\tfifofree = (__raw_readl(port->membase + LTQ_ASC_FSTAT)
\t\t\t& ASCFSTAT_TXFREEMASK) >> ASCFSTAT_TXFREEOFF;
\t} while (fifofree == 0);
\twriteb(ch, port->membase + LTQ_ASC_TBUF);"""
NUEVO = """\t{
\t\tunsigned int guarda = 1000000;

\t\tdo {
\t\t\tfifofree = (__raw_readl(port->membase + LTQ_ASC_FSTAT)
\t\t\t\t& ASCFSTAT_TXFREEMASK) >> ASCFSTAT_TXFREEOFF;
\t\t\tif (fifofree)
\t\t\t\tbreak;
\t\t} while (--guarda);
\t\tif (!fifofree)
\t\t\treturn;
\t}
\twriteb(ch, port->membase + LTQ_ASC_TBUF);"""
if NUEVO not in s:
    if VIEJO not in s:
        print("serie-guard: no encuentro el bucle de putchar")
        sys.exit(1)
    s = s.replace(VIEJO, NUEVO, 1)
    cambios += 1

# 2) uartclk: conservar la primera tasa valida (hay dos sitios).
VIEJO2 = "\tport->uartclk = clk_get_rate(ltq_port->freqclk);"
NUEVO2 = """\t{
\t\tunsigned long tasa = clk_get_rate(ltq_port->freqclk);

\t\tif (tasa)
\t\t\tport->uartclk = tasa;
\t}"""
NUEVO2B = """\t{
\t\tunsigned long tasa;

\t\tif (!port->uartclk) {
\t\t\ttasa = clk_get_rate(ltq_port->freqclk);
\t\t\tif (tasa)
\t\t\t\tport->uartclk = tasa;
\t\t}
\t}"""
if NUEVO2B not in s:
    if NUEVO2 in s:
        n = s.count(NUEVO2)
        if n != 2:
            print("serie-guard: esperaba 2 bloques uartclk H58, hay %d" % n)
            sys.exit(1)
        s = s.replace(NUEVO2, NUEVO2B)
    elif VIEJO2 in s:
        n = s.count(VIEJO2)
        if n != 2:
            print("serie-guard: esperaba 2 asignaciones de uartclk, hay %d" % n)
            sys.exit(1)
        s = s.replace(VIEJO2, NUEVO2B)
    else:
        print("serie-guard: no encuentro la asignacion de uartclk")
        sys.exit(1)
    cambios += 1

# 3) set_termios: sin uartclk el divisor sale -1 y el TX se queda parado.
#    El guard va ANTES de tocar CON; escribir CON y salir deja el UART mudo.
VIEJO3 = """\t/* set up CON */
\tasc_update_bits(0, con, port->membase + LTQ_ASC_CON);

\t/* Set baud rate - take a divider of 2 into account */"""
NUEVO3 = """\t/* set up CON */
\tasc_update_bits(0, con, port->membase + LTQ_ASC_CON);

\t/* H58: sin reloj de puerto el divisor sale -1 y el transmisor se
\t * queda parado; se conserva el divisor que fijo la consola.
\t */
\tif (!port->uartclk) {
\t\tspin_unlock_irqrestore(&ltq_port->lock, flags);
\t\treturn;
\t}

\t/* Set baud rate - take a divider of 2 into account */"""
NUEVO3B = """\t/* H60: sin reloj de puerto no se toca CON ni el divisor; se conserva
\t * tal cual lo dejo el bootloader/consola.  Escribir CON antes de salir
\t * dejaba el UART medio configurado y la consola muda.
\t */
\tif (!port->uartclk) {
\t\tspin_unlock_irqrestore(&ltq_port->lock, flags);
\t\treturn;
\t}

\t/* set up CON */
\tasc_update_bits(0, con, port->membase + LTQ_ASC_CON);

\t/* Set baud rate - take a divider of 2 into account */"""
if NUEVO3B not in s:
    if NUEVO3 in s:
        s = s.replace(NUEVO3, NUEVO3B, 1)
    elif VIEJO3 in s:
        s = s.replace(VIEJO3, NUEVO3B, 1)
    else:
        print("serie-guard: no encuentro el bloque de set_termios")
        sys.exit(1)
    cambios += 1

if cambios:
    open(RUTA, "w").write(s)
print("serie-guard: %d parche(s) aplicados en %s" % (cambios, RUTA))
