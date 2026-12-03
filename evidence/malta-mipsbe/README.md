# RouterOS mipsbe en QEMU Malta — estado 2026-12-03

## Lo que sí funciona

- El kernel Malta arranca el rootfs **mipsbe** de RouterOS 7.17 con el
  initramfs `shim-h75.cpio.gz`: `board name = PureED500`, servicios de
  RouterOS en marcha (`www`, `user`, `sstore`, `parser`) y consola serie con
  el prompt `MikroTik Login:`.
- **WebFig responde HTTP 200** en `/` y `/webfig/` (21.902 bytes de HTML,
  `http.txt` y `webfig-index.html`). La página se sirve, pero **el login no
  se completa**.
- La red del invitado se mantiene con `pcnet` + `192.168.1.2/24` y `netkeep`;
  hostfwd `18080 -> 80`, `1323 -> 2323`, `18081 -> 8080`.

## Lo que NO funciona (bloqueo actual)

- **Ningún login es válido en mipsbe**: ni `admin/ed500`, ni `admin` vacío,
  ni el store limpio generado en la CHR. REST devuelve 401 y la consola
  responde `Login failed, incorrect username or password`.
- Causa: RouterOS 7 crea el usuario `admin` por defecto con una **contraseña
  aleatoria** leída de `/dev/urandom` (cadenas `system default user`,
  `/dev/urandom`, `%x` en `/nova/bin/user`). El store `cfg.0000` confirma que
  `admin` existe, pero su contraseña no se conoce. El store importado de la
  CHR (misma versión, otra arquitectura) no autentica: `sstore` lo reescribe
  (`cfg.0001`, 8.129 B) pero `user` no lo acepta.
- El **reset + defconf** ya se dispara (`Resetting system configuration...`),
  pero tras el reset `sysinit` se queda en `SETUP timeout to:1000` sin volver
  a pintar el prompt ni levantar la red; no llega a ejecutarse
  `/rw/defconf-custom`.

## Hallazgos de esta sesión (H75–H82)

- H75: el `case` de bootargs leía `/proc/cmdline` antes de montar `/proc`.
- **H82 (clave):** en `sh`, `case` ejecuta solo la **primera** rama que
  coincide. Pasar `ros.zerorand=1` o `ros.parserfix=0` impedía que se
  aplicaran `ros.reallogin=1` y `ros.reset=1`. Ahora se recorre cada
  argumento por separado; `H81` deja la cmdline en el log serie.
- H77: marcadores `/flash/RESET` + `/rw/RESET` antes de `switch_root`.
- H79: `/dev/urandom` de ceros mientras arranca `user` (la contraseña
  generada sigue sin ser un hex simple; no autenticó).
- H80: `/rw/defconf-custom` con `/user set admin password=ed500` para que el
  reset fije la contraseña con el motor nativo (no llega a ejecutarse por el
  cuelgue post-reset).
- Los parches son idempotentes: `tools/patch_h78..h82_*.py`.

## Siguiente vía recomendada

1. **Store real del ED500**: volcar la partición `/rw` (UBI) del ED500 o un
   `backup` restaurable y arrancarlo en Malta; ese store sí es mipsbe y trae
   `admin/ed500`. Es el paso natural antes de devolver la imagen al ED500.
2. Si no hay dump: parchear en laboratorio la generación de la contraseña
   por defecto en `/nova/bin/user` (cambio explícito, no un bypass de
   licencia) o resolver el cuelgue de `sysinit` tras el reset para que corra
   el defconf de H80.
