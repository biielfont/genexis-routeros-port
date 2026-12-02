# Consola real de RouterOS CHR 7.17 en QEMU

Misma instancia que sirve WebFig (imagen `chr-7.17.img`, KVM, hostfwd), con
credenciales de laboratorio **admin / ed500** (la contraseña se fijó en el
primer login de WebFig y persiste en el disco de la CHR).

## Un único comando

```
tools/run_chr_webfig.sh
```

Levanta la CHR con las dos vías activas:

| Via | Direccion |
|---|---|
| WebFig | `http://127.0.0.1:18080` |
| SSH | `ssh -p 1822 admin@127.0.0.1` |
| Telnet | `telnet 127.0.0.1 1823` |
| Consola serie | socket unix `/opt/ros-port/chr-serial.sock` |

## Consola serie (login real)

QEMU expone la UART de la CHR en un socket unix. `tools/chr_cli.py` se conecta,
pulsa Enter, responde al login y ejecuta los comandos:

```
python3 tools/chr_cli.py serial evidence/chr-console/serial-session.txt
```

Transcripcion real (`serial-session.txt`): arranque con `MikroTik 7.17
(stable)`, `MikroTik Login:`, `Password:`, pregunta de licencia `[Y/n]` y
prompt `[admin@MikroTik] >`; despues la salida de `/system/resource/print`,
`/ip/address/print` (10.0.2.15/24 en ether1) y `/system/identity/print`
(`name: MikroTik`). Si la consola ya estaba logueada de una prueba anterior, el
cliente envia `/quit` primero para capturar el login de esta sesion.

## Consola remota por red (telnet)

```
python3 tools/chr_cli.py telnet evidence/chr-console/telnet-session.txt
```

Mismo login (`Login: admin`, `Password:`) y mismos tres comandos con salida
real (`telnet-session.txt`). El cliente responde a la negociacion telnet
(IAC) y descarta sus bytes de la transcripcion final.

SSH queda reenviado en `127.0.0.1:1822` (servicio `ssh` activo, verificado en
`/rest/ip/service`); el entorno no trae cliente SSH con password no
interactivo, por eso la evidencia de CLI remota se toma por telnet, que es una
de las vias pedidas.

## WebFig (misma instancia)

`webfig-http.txt` recoge las respuestas reales por HTTP:

- `GET /` -> `200 OK`, HTML de login de WebFig;
- `GET /webfig/` -> `200 OK`, SPA de WebFig;
- `GET /rest/system/resource` sin credenciales -> `401 Unauthorized`;
- la misma peticion con `admin:ed500` -> `200 OK` y JSON real.

Los volcados HTML de los cuatro menus estan en `../chr-webfig/`.
