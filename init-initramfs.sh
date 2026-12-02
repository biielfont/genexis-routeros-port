#!/bin/sh
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH

# 0 = arrancar /sbin/sysinit (el arranque real de RouterOS).
# 1 = shell de inspeccion, para mirar interfaces/modulos sin reiniciar.
# Se puede pedir el shell con ros.shell=1 en los bootargs.
ROS_SHELL=0
# sstore real de sysinit (sin stub) + user esperando el store.
# 1 = postdiag a los 45 s: procesos, montajes, sockets y shell en /dev/console.
# Se activa por defecto para diagnosticar por que `user` no arranca;
# `ros.post=0` en los bootargs lo desactiva.
ROS_POST=0
ROS_TTYSHELL=0
ROS_LOGINWRAP=0
# H52: shell de trabajo en el puerto serie + reinicio por software.
# Arranca DESPUES de que RouterOS haya pintado su login (up 170), se queda
# el tty y permite depurar login/parser en vivo y reiniciar por RCU sin
# cortar la corriente. `ros.liveshell=0` en los bootargs lo desactiva.
# only = shell ANTES de sysinit (el tty aun es del init, nadie lo ha tocado)
# 1    = shell DESPUES de que RouterOS falle el login (up 170)
# 0    = sin shell
ROS_LIVESHELL=0
# Let sysinit start the real sstore with its normal arguments. /dev/jiffies
# is backed before switch_root, so its mmap has valid storage.
ROS_STARTSTORE=0
# user auxiliar para el camino de login, configurable para pruebas A/B.
ROS_STARTUSER=1
# Diagnosticos por bootarg. Los valores por defecto son los de HEAD.
ROS_NONETMODS=0
ROS_TICKWATCH=0
ROS_AUTORUN=full
ROS_REALLOGIN=0
ROS_PANICDUMP=0
# H69: flash.ko se deja DESACTIVADO por defecto. Cargarlo a mano antes de
# sysinit puede bloquear el arranque (AGENTS 4.4) y el arranque actual
# funciona sin /dev/flash. Para probarlo: ros.flashko=1 en bootargs.
ROS_FLASHKO=0
case " $(cat /proc/cmdline 2>/dev/null) " in
	*" ros.shell=0 "*) ROS_SHELL=0 ;;
	*" ros.shell=1 "*) ROS_SHELL=1 ;;
	*" ros.post=0 "*) ROS_POST=0 ;;
	*" ros.nonetmods=1 "*) ROS_NONETMODS=1 ;;
	*" ros.tickwatch=1 "*) ROS_TICKWATCH=1 ;;
	*" ros.startuser=0 "*) ROS_STARTUSER=0 ;;
	*" ros.autorun=min "*) ROS_AUTORUN=min ;;
	*" ros.liveshell=0 "*) ROS_LIVESHELL=0 ;;
	*" ros.flashko=1 "*) ROS_FLASHKO=1 ;;
esac

mount -t proc     proc     /proc
mount -t sysfs    sysfs    /sys
mount -t devtmpfs devtmpfs /dev 2>/dev/null
[ -c /dev/console ] || mknod /dev/console c 5 1 2>/dev/null
# H69: el devtmpfs del initramfs no siempre crea los nodos loop. Sin
# /dev/loop0, `losetup` falla y el squashfs no monta: el arranque cae al
# initramfs y se queda sin parser ni login. El nodo es volatil.
[ -e /dev/loop0 ] || mknod /dev/loop0 b 7 0 2>/dev/null || true

# --- RouterOS: si el squashfs va en el initramfs, arrancarlo ---
# El rootfs sale del npk oficial mipsbe (mismo 5.6.3 y mismo vermagic que
# este kernel). Se monta por loop y se cede el testigo a /sbin/sysinit.
if [ -f /ros.squashfs ]; then
	echo "--- RouterOS: montando rootfs ---"
	# RouterOS escribe en / y en /flash/rw (config, logs, ident). El squashfs
	# es de solo lectura, asi que va debajo de un overlay con tmpfs encima.
	mkdir -p /newroot
	# H69: loop libre, no /dev/loop0 fijo. En un arranque real loop0
	# suele estar libre, pero si otro montaje lo ocupa el squashfs no
	# monta y el arranque cae al initramfs sin parser ni login.
	LOOP=$(losetup -f 2>/dev/null)
	if mount -t tmpfs tmpfs /newroot 2>/dev/null \
	   && mkdir -p /newroot/rom /newroot/upper /newroot/work /newroot/merged \
	   && [ -n "$LOOP" ] \
	   && losetup "$LOOP" /ros.squashfs 2>/dev/null \
	   && mount -t squashfs -o ro "$LOOP" /newroot/rom 2>/dev/null \
	   && mount -t overlay overlay \
		-o lowerdir=/newroot/rom,upperdir=/newroot/upper,workdir=/newroot/work \
		/newroot/merged 2>/dev/null; then
		echo "  overlay listo en $LOOP, arrancando /sbin/sysinit"
		R=/newroot/merged
		# H69: /flash/rw tiene que existir ANTES del primer log
		# (parserbind.log, linea ~109) y antes de montar /flash como tmpfs.
		# En el rootfs /rw y /tmp son symlinks absolutos a /flash/rw y
		# /rw/tmp; crear los destinos reales evita el "No such file or
		# directory" que dejaba el arranque sin /tmp.
		mkdir -p $R/flash $R/flash/rw $R/flash/rw/tmp $R/flash/rw/logs \
			$R/flash/rw/store 2>/dev/null || true
		# H69: el rootfs de RouterOS NO trae /bin/busybox. /bin/sh apunta a
		# /pckg/option/bin/bash, que no existe en el rootfs base. Copiar el
		# busybox estatico del initramfs ANTES de cualquier chroot: el bind
		# del parser y flash.ko dependen de el. Sin esto el chroot falla al
		# instante y el error quedaba oculto por >/dev/null 2>&1.
		if cp /bin/busybox $R/bin/busybox 2>/dev/null; then
			chmod 755 $R/bin/busybox 2>/dev/null || true
			echo "  H69: busybox en $R/bin/busybox ($(wc -c < $R/bin/busybox 2>/dev/null) bytes)"
		else
			echo "  H69: AVISO, no se pudo copiar /bin/busybox al newroot"
		fi
		# El /bin/sh del rootfs apunta a un bash ausente; el CGI de
		# diagnostico y telnetd necesitan un shell. busybox ash basta.
		ln -sf busybox $R/bin/sh 2>/dev/null || true
		# H62: el parser parcheado no puede arrancar en el "Starting
		# services" de sysinit: espera a sermgr/sstore y bloquea el arranque
		# (broken path, user espera /ram/storereg).  Se deja el parser
		# original para que sysinit aborte rapido como en H55 y se monta el
		# parche a los 60 s, cuando sstore/sermgr ya estan arriba y antes
		# de que login lance su parser.
		if [ -f /parser.fix ]; then
			cp /parser.fix $R/parser.fix 2>/dev/null \
				&& chmod 755 $R/parser.fix 2>/dev/null \
				&& echo "  H69: parser parcheado copiado; bind a los 60 s (tras servicios, antes de login)"
			# 60 s: sstore/sermgr ya estan arriba y login aun no ha pintado
			# el prompt (~100 s). El chroot usa el busybox copiado arriba.
			# H71: el redirect exterior NO puede apuntar a $R/flash/rw: ese
			# directorio aun no existe aqui y el shell no abre el redirect,
			# por lo que el subshell entero muere sin ejecutar el bind. Se
			# redirige a /dev/null y el log se escribe dentro del chroot, con
			# mkdir previo, cuando /flash/rw ya existe.
			( chroot $R /bin/busybox sh -c '
				/bin/busybox sleep 60
				/bin/busybox mkdir -p /flash/rw
				echo "H69 parser bind: up=$(/bin/busybox cat /proc/uptime)" >> /flash/rw/parserbind.log
				/bin/busybox mount -o bind /parser.fix /nova/bin/parser
				rc=$?
				echo "H69 parser bind rc=$rc" >> /flash/rw/parserbind.log
				exit $rc
			' ) >/dev/null 2>&1 &
		fi
		# Contrasena inicial de admin. Se puede cambiar sin recompilar con
		# ros.pass=... en los bootargs de U-Boot. El valor por defecto es
		# el del laboratorio y queda documentado; no es un secreto.
		ROSPASS=ed500
		for a in $(cat /proc/cmdline 2>/dev/null); do
			case "$a" in ros.pass=*) ROSPASS=${a#ros.pass=} ;; esac
		done
		mount -t proc   proc   $R/proc
		mount -t sysfs  sysfs  $R/sys
		mount -t devtmpfs devtmpfs $R/dev 2>/dev/null
		# H69: en el rootfs /rw es un symlink a /flash/rw y /tmp a
		# /flash/rw/tmp. Si /flash no existe, mkdir -p $R/rw falla con
		# "No such file or directory" y el init sigue sin /tmp: devlog y
		# login no pueden crear sus sockets. Crear la cadena primero.
		mkdir -p $R/flash $R/flash/rw $R/flash/rw/tmp $R/flash/rw/logs \
			$R/flash/rw/store 2>/dev/null || true
		# H69: /rw y /tmp del rootfs son symlinks ABSOLUTOS a /flash/rw y
		# /rw/tmp. En el initramfs no existe /flash, asi que mkdir -p sobre
		# el symlink falla. Se crean los destinos reales dentro del newroot.
		# H69: devtmpfs no siempre monta (WSL/QEMU user-mode). El directorio
		# $R/dev debe existir igualmente: jiffies, ttyLTQ0 y ptmx viven ahi.
		mkdir -p $R/dev $R/dev/pts $R/dev/shm $R/ram $R/flash/rw $R/flash/rw/tmp
		# ROSMode::save() abre /dev/jiffies en O_WRONLY y hace pwrite() de 88
		# bytes; si el nodo no existe, save() falla y el loader lo registra
		# como "ERROR: ROSMode::save failed". El enlace a /ram/jiffies se
		# crea mas abajo, cuando /ram ya es tmpfs; aqui /ram aun no existe.
		# No crear /dev/flash a mano. flash.ko lo registra con la
		# identidad RouterBoot; si se habilita (ros.flashko=1) se carga
		# tras UBI, antes de sysinit. Por defecto queda desactivado.
		mount -t devpts devpts $R/dev/pts 2>/dev/null
		mount -t tmpfs  tmpfs  $R/ram 2>/dev/null
		mount -t tmpfs  tmpfs  $R/tmp 2>/dev/null

		# Adjunta UBI antes de montar /flash/rw. En un arranque desde
		# NAND el bootargs de U-Boot es ubi.mtd=ubi,0,30 y este kernel
		# (BCH-4 por pasos de 512 B) espera el VID header en 512; la UBI
		# stock lo tiene en 2048. Se adjunta a mano y, si el kernel ya
		# creo ubi0 sin rootfs_0, se vuelve a adjuntar con -O 2048.
		ubi_attach_ed500() {
			MTDNUM=$(sed -n 's/^\(mtd[0-9][0-9]*\):.*"ubi"$/\1/p' /proc/mtd 2>/dev/null | head -1 | sed 's/mtd//')
			[ -n "$MTDNUM" ] || MTDNUM=1
			if [ -e /dev/ubi0 ]; then
				HAVE_ROOTFS=0
				for d in /sys/class/ubi/ubi0_*; do
					[ -r "$d/name" ] || continue
					case "$(cat "$d/name")" in rootfs_*) HAVE_ROOTFS=1 ;; esac
				done
				if [ "$HAVE_ROOTFS" = 0 ]; then
					/bin/busybox ubidetach -d 0 2>/dev/null || true
				fi
			fi
			if [ ! -e /dev/ubi0 ]; then
				/bin/busybox ubiattach -m "$MTDNUM" -d 0 -O 2048 /dev/ubi_ctrl 2>&1 | sed 's/^/  /'
				[ -e /dev/ubi0 ] || ubiattach -m "$MTDNUM" -d 0 -O 2048 2>&1 | sed 's/^/  /'
			fi
		}
		ubi_attach_ed500

		# /flash volatil: diskd intenta mount("none","/flash",NULL,...) y
		# el kernel rechaza el fstype nulo; con este tmpfs /flash queda
		# montado y writable antes de sysinit.
		mount -t tmpfs  tmpfs  $R/flash 2>/dev/null
		mkdir -p $R/flash/rw
		# Persistencia: si rootfs_0 (el volumen que instala el .y3) esta
		# en NAND, /flash/rw vive ahi y la config/logs de RouterOS
		# sobreviven al reinicio. Si no, se queda en tmpfs como antes.
		mkdir -p $R/nand
		# Instalacion de un solo banco: run update_image escribe rootfs_0
		# y fija root_vol=rootfs_0. No se sigue root= del cmdline para no
		# acabar montando el banco stock si U-Boot hiciera un fallback.
		ROOTVOL=rootfs_0
		# La rootfs_0 actual de esta placa es la stock de Genexis, no la
		# RouterOS del .y3. Montarla como /flash/rw mezcla su /rw con el
		# userland de RouterOS y el login se queda colgado. Hasta flashear
		# el .y3, /flash/rw va en tmpfs (volatil).
		NAND_PERSIST=0
		if [ "$NAND_PERSIST" = 1 ] && mount -t ubifs -o rw "ubi0:$ROOTVOL" $R/nand 2>/tmp/nand.err; then
			echo "  NAND: $ROOTVOL montado rw en $R/nand"
			mkdir -p $R/nand/rw/tmp $R/nand/rw/logs $R/nand/rw/store \
				$R/nand/rw/cm $R/nand/rw/pckg $R/nand/rw/vstore
			rm -f $R/nand/pad $R/nand/log.sock 2>/dev/null
			rmdir $R/flash/rw 2>/dev/null
			# Enlace relativo: el init accede a $R/flash/rw ANTES de
			# switch_root. Un destino absoluto (/nand/rw) se resolveria
			# contra el initramfs, no contra $R, y dejaria /flash/rw
			# colgando hasta el switch_root.
			ln -s ../nand/rw $R/flash/rw
		else
			echo "  NAND: persistencia desactivada (rootfs_0 stock); /flash/rw en tmpfs"
			mount -t tmpfs  tmpfs  $R/flash/rw 2>/dev/null
		fi
		# /tmp y /rw son enlaces a /flash/rw/tmp y /flash/rw. El tmpfs de
		# /flash/rw se monta despues de crear los enlaces, asi que hay que
		# crear el destino ya con el tmpfs puesto o /tmp queda colgando y
		# login/devlog no pueden abrir sus sockets.
		# /var/run apunta a /rw/run; sin este destino sysinit registra
		# "broken path" y los servicios no pueden publicar sus sockets.
		mkdir -p $R/ram/run $R/ram/shm $R/ram/netns/main \
			$R/flash/rw/tmp $R/flash/rw/logs $R/flash/rw/store \
			$R/flash/rw/run $R/flash/rw/cm $R/flash/rw/pckg \
			$R/flash/rw/vstore 2>/dev/null || true
		# /dude es un enlace del rootfs a esta ruta; puede estar ausente en
		# builds sin el paquete, pero no debe quedar como enlace colgante.
		mkdir -p $R/flash/dude 2>/dev/null || true
		# En un RouterBOARD real /flash es una copia writable del rootfs.
		# sysinit espera /flash/nova, /flash/etc y /flash/home; sin ellos
		# los servicios fallan con "broken path". La copia es volatil.
		for d in nova etc home; do
			if [ -d "$R/$d" ]; then
				cp -a "$R/$d" "$R/flash/$d" 2>/dev/null && echo "  /flash/$d: copiado"
			fi
		done
		# /dev/jiffies: libumsg lo mmap-ea y lee un uint32 para calcular
		# todos sus timeouts. El modulo jiffies.ko del rootfs mapea la
		# pagina con un PFN incorrecto y provoca Bus error; por eso no se
		# usa. En su lugar hay un fichero regular de 8 KiB en /ram y el
		# helper tickfile escribe jiffies a 250 Hz (CONFIG_HZ=250).
		rm -f $R/dev/jiffies 2>/dev/null || true
		/bin/busybox dd if=/dev/zero of=$R/ram/jiffies bs=4096 count=2 2>/dev/null || true
		/bin/busybox ln -s /ram/jiffies $R/dev/jiffies 2>/dev/null || true
		cp /bin/tickfile $R/bin/tickfile 2>/dev/null || true
		chmod 755 $R/bin/tickfile 2>/dev/null || true
		if [ -x $R/bin/tickfile ]; then
			if [ "$ROS_TICKWATCH" = 1 ]; then
				# Vigilante opcional: si tickfile muere, relanzarlo y dejar el rc.
				( cd $R && chroot $R /bin/busybox sh -c 'while :; do /bin/tickfile; echo "tickfile rc=$? at $(/bin/busybox cat /proc/uptime)" >>/flash/rw/tick.log; /bin/busybox sleep 1; done' >/dev/null 2>&1 ) &
				echo "  jiffies: tickfile 100 Hz + vigilante (ros.tickwatch=1)"
			else
				chroot $R /bin/tickfile >/dev/null 2>&1 &
				echo "  jiffies: tickfile 100 Hz sobre /ram/jiffies (8 KiB)"
			fi
		else
			echo "  jiffies: AVISO, falta /bin/tickfile"
		fi
		# loader lee un MBR y el ID de /dev/mtdblock71 antes de arrancar
		# los servicios. En este kernel no existe ese nodo; el loader
		# parcheado no exige el ID, pero si el fichero para readMBR.
		$R/bin/busybox dd if=/dev/zero of=$R/dev/mtdblock71 bs=512 count=1 2>/dev/null || true
		# No crear /ram/userseq.console vacio: sysinit/loader se cuelgan
		# antes de arrancar los servicios. Parser lo crea cuando hace falta.
		rm -f $R/ram/userseq.console 2>/dev/null || true
		# /rw es un enlace a /flash/rw en el rootfs. sysinit y /nova
		# esperan logs/store; sin ellos el logger falla con broken path.
		# /pckg es un enlace a /ram/pckg; /rw a /flash/rw. Hay que crear
		# los destinos, no el enlace, o mkdir falla y set -e mata al init.
		mkdir -p $R/ram/pckg/branding/rw $R/flash/pckg/branding/rw \
			$R/flash/rw/tmp $R/flash/rw/logs $R/flash/rw/store 2>/dev/null || true
		# H69b: login NO ejecuta /bin/sh. Tras autenticar hace
		# chdir("/var/pckg") y execv("/pckg/option/bin/bash", argv)
		# (login 0x41d2f8; cadenas 0x425ca8/0x425cb4). /pckg es un
		# symlink a /ram/pckg y el rootfs base solo trae /bin/bash:
		# sin esta copia la autenticacion termina pero la sesion no
		# abre shell y el login vuelve al prompt. Debe ir DESPUES del
		# tmpfs de /ram (linea ~129), o el montaje tapa la copia.
		mkdir -p $R/ram/pckg/option/bin 2>/dev/null || true
		# /bin/bash del rootfs es un symlink roto a /pckg/option/bin/bash:
		# no hay bash real en el rootfs base. Se crea un lanzador que
		# ejecuta el busybox estatico ya copiado en /bin/busybox.
		if [ -x $R/bin/busybox ]; then
			printf '#!/bin/busybox sh\nexec /bin/busybox sh "$@"\n' > $R/ram/pckg/option/bin/bash 2>/dev/null \
				&& chmod 755 $R/ram/pckg/option/bin/bash 2>/dev/null \
				&& echo "  H69b: /pckg/option/bin/bash -> busybox sh"
		else
			echo "  H69b: AVISO, falta /bin/busybox"
		fi
		# `user` recorre /flash/rw/pckg/<pkg>/skins con inotify al cargar
		# (SkinMap::refresh). Si la ruta no existe, inotify_add_watch falla
		# y el daemon aborta con "SCRIPT ERROR: interrupted": eso es lo que
		# dejaba el login de consola sin servicio. En un equipo real las
		# crea el gestor de paquetes; aqui /flash/rw es tmpfs y nace vacio.
		mkdir -p $R/flash/rw/pckg/flash/skins \
			$R/pckg/branding/rw/disk/skins $R/flash/skins $R/skins 2>/dev/null || true
		# El grupo de usuarios por defecto lleva skin=default.  Si el mapa
		# de skins no encuentra "default", user aborta la sesion de consola
		# con "SCRIPT ERROR: interrupted".  Un default.json con { } es el
		# skin vacio que usa RouterOS cuando no hay branding instalado.
		for d in $R/flash/rw/pckg/flash/skins $R/pckg/branding/rw/disk/skins \
		         $R/flash/skins $R/skins; do
			[ -d "$d" ] && printf '{ }\n' > "$d/default.json" 2>/dev/null || true
		done
		# La clave va en la imagen, nunca al repositorio; se copia al
		# almacenamiento volatil para que el autorun la importe.
		cp /license.key $R/flash/rw/license.key 2>/dev/null || true
		cp /license.key $R/flash/license.key 2>/dev/null || true
		: > $R/ram/pckg/branding/rw/autorun.scr 2>/dev/null || true
		: > $R/flash/pckg/branding/rw/autorun.scr 2>/dev/null || true
		# Autorun de RouterOS: se ejecuta en el arranque de sysinit. Deja la
		# red usable sin consola (bridge, IP, DHCP) y fija la contrasena de
		# admin. Si bridge2 no carga, las ordenes fallan pero el fallback de
		# netup crea un bridge Linux; por eso el autorun no es la unica red.
		if [ -e $R/flash/rw/autorun.scr ]; then
			# Ya hay un autorun persistente en NAND: se respeta tal
			# cual. La contrasena solo se fija en el primer arranque;
			# el bootok borra esa linea despues para no pisar cambios.
			cp $R/flash/rw/autorun.scr $R/flash/autorun.scr 2>/dev/null || true
			echo "  autorun: usando el persistente de /flash/rw"
		else
			if [ "$ROS_AUTORUN" = "min" ]; then
				cat > $R/flash/autorun.scr <<'AUTORUN'
# ED500: autorun minimo para diagnostico (ros.autorun=min).
/user set admin password="__ROSPASS__"
AUTORUN
			else
				cat > $R/flash/autorun.scr <<'AUTORUN'
# ED500: configuracion inicial minima (solo primer arranque).
# RouterOS compila el script entero; una sola linea invalida impide que
# se ejecute cualquier orden. Solo se fija la contrasena; www ya viene
# habilitado en el rootfs.
# Sin /system license import: RouterOS no ve license.key en su lista de
# ficheros y el script entero muere con "input does not match any value
# of file-name". La licencia se importa a mano por consola.
#
# Diagnostico H25: la consola serie no acepta entrada (user aborta con
# "SCRIPT ERROR: interrupted"), asi que los tres print se piden desde
# aqui. Van con :do/on-error porque RouterOS aborta el script entero en
# la primera orden que falla; sin las guardas, un fallo en license se
# llevaria por delante resource e interface. El :delay deja que los
# servicios (loader, log, parser, licman) esten arriba antes de pedir.
# H35: el autorun es un shell con privilegios en el arranque.  Aqui se
# pide la salida a fichero (file=) y el postdiag la vuelca al serie.
# Nada de :do ni :delay (no se sabe si el parser del autorun los admite)
# y nada de /user set: era la linea que abortaba el script entero.
/user set admin password="__ROSPASS__"

AUTORUN
			fi
			sed -i "s/__ROSPASS__/$ROSPASS/" $R/flash/autorun.scr 2>/dev/null || true
			cp $R/flash/autorun.scr $R/flash/rw/autorun.scr 2>/dev/null || true
			cp $R/flash/autorun.scr $R/flash/rw/store/autorun.scr 2>/dev/null || true
			echo "  autorun: generado (primer arranque)"
		fi
		# sysinit consulta varias rutas de autorun; se copia el mismo
		# script a las copias volatiles para no depender del orden.
		for f in $R/ram/pckg/branding/rw/autorun.scr \
		         $R/flash/pckg/branding/rw/autorun.scr; do
			cp $R/flash/autorun.scr "$f" 2>/dev/null || true
		done
		# H73: sin autorun.  Tanto /user set como /system scheduler add se
		# ejecutan dentro del RPC de 12 s de sysinit, antes de que el
		# servicio user/scheduler este listo, y caducan.  Sin autorun el
		# arranque es limpio; la credencial se fija por telnet root 2323
		# cuando user ya esta cargado (user.log: "user loaded").
		rm -f $R/flash/autorun.scr $R/flash/rw/autorun.scr \
		      $R/flash/rw/store/autorun.scr \
		      $R/ram/pckg/branding/rw/autorun.scr \
		      $R/pckg/branding/rw/autorun.scr \
		      $R/flash/pckg/branding/rw/autorun.scr 2>/dev/null || true
		echo "  autorun: eliminado (H73: credencial por telnet root)"
		# postlog es el script de logging que sysinit busca en /flash;
		# sin el, el motor de scripts da broken path.
		: > $R/flash/postlog 2>/dev/null || true
		# sysinit busca /flash/boot/VERSION, /flash/boot y lost+found.
		# Son rutas de arranque, no de licencia.
		mkdir -p $R/flash/boot $R/flash/lost+found $R/flash/var/pdb 2>/dev/null || true
		echo "7.17" > $R/flash/boot/VERSION 2>/dev/null || true
		# Stubs de scripts/estado que sysinit busca en /flash. El de
		# SHOW_LICENSE es solo el display; la licencia ya la valida el
		# sistema con la identidad RouterBoot y no se modifica.
		: > $R/flash/DFSTEST 2>/dev/null || true
		: > $R/flash/RESET 2>/dev/null || true
		: > $R/flash/SHOW_LICENSE 2>/dev/null || true
					# No truncar el estado persistente en NAND: si ya existe, se
			# conserva entre reinicios. En tmpfs da igual, pero con rootfs_0
			# en NAND estos ficheros son la configuracion de RouterOS.
			echo "  /flash/rw -> $(readlink $R/flash/rw 2>/dev/null) (nand=$( [ -d $R/nand/rw ] && echo si || echo no))"
			[ -e $R/flash/rw/rnd_seed ] || : > $R/flash/rw/rnd_seed 2>/dev/null || true
			[ -e $R/flash/rw/rosmode.msg ] || : > $R/flash/rw/rosmode.msg 2>/dev/null || true
			[ -e $R/flash/rw/startcount ] || echo 0 > $R/flash/rw/startcount 2>/dev/null || true
			echo "  /flash/rw: estado persistente comprobado"
		# Dirs de servicios que sysinit comprueba. No se crean los
		# marcadores UPGRADED/PCKGS_CHANGED/BRANDING_INSTALLED ni bbup:
		# vacíos hacen que sysinit reanude una instalación y falle con
		# "Resuming upgrade... ERROR: router installation failed".
		mkdir -p $R/flash/nova/lib/wireless $R/flash/rw/tmp/restoreBackup 2>/dev/null || true
		: > $R/flash/nova/etc/url 2>/dev/null || true
		: > $R/flash/logo.bmp 2>/dev/null || true
		: > $R/flash/boot/logo.bmp 2>/dev/null || true
		echo "  /flash: dirs, scripts y estado listos"
		ls -la $R/flash 2>/dev/null | sed 's/^/  /'
		FLASHMOUNT=$(mount | grep "on $R/flash type" | head -1)
		echo "  /flash: ${FLASHMOUNT:-NO-MONTADO}"
		if echo ok > $R/flash/.mount-test 2>/dev/null; then
			echo "  /flash: escritura OK"
		else
			echo "  /flash: escritura FALLO"
		fi
		# No crear /dev/flash a mano: flash.ko lo registra como misc
		# (char device) y un symlink previo a /dev/mtdblock0 impide que
		# devtmpfs cree el nodo correcto. mtdblock0 es el MTD RAM
		# RouterBoot, no el /dev/flash que espera RouterOS.
		echo "--- MTD del kernel ---"
		if [ -r /proc/mtd ]; then sed 's/^/  /' /proc/mtd; else echo "  sin /proc/mtd"; fi
		ls -l /dev/mtd* /dev/mtdblock* /dev/flash 2>&1 | sed 's/^/  /'
		# flash.ko lee la identidad RouterBoot (product ID, MAC, serial)
		# del bloque "Hard" del MTD RouterBoot. El mtdram arranca en
		# 0xFF: sin este bloque, hard_size=0xFFFFFFFF y vmalloc falla.
		# Es una identidad sintetica y volatil; no toca la NAND ni la
		# licencia.
		if [ -f /rb_hardconfig.bin ] && [ -e /dev/mtdblock0 ]; then
			echo "--- RouterBoot: hard config sintetico en el MTD RAM ---"
			if dd if=/rb_hardconfig.bin of=/dev/mtdblock0 bs=4096 conv=notrunc 2>/tmp/rbcfg.err; then
				echo "  escrito: $(wc -c < /rb_hardconfig.bin) bytes"
				MH=$(dd if=/dev/mtdblock0 bs=1 skip=4096 count=4 2>/dev/null | od -An -tx1 | tr -d ' \n')
				MS=$(dd if=/dev/mtdblock0 bs=1 skip=32768 count=4 2>/dev/null | od -An -tx1 | tr -d ' \n')
				echo "  magics: hard=$MH soft=$MS"
			else
				echo "  fallo: $(cat /tmp/rbcfg.err 2>/dev/null)"
			fi
		fi
		# H69: flash.ko NO se fuerza por defecto (ROS_FLASHKO=0): cargarlo
		# antes de sysinit puede bloquear el arranque. Si se pide por
		# bootarg, el chroot ya tiene busybox y el insmod es real.
		echo "--- UBI ---"
		ubi_attach_ed500
		# Con UBI/mtdram listos, flash.ko puede registrar /dev/flash
		# (misc 10:248) y sstore lo abre sin bloquearse.
		if [ "$ROS_FLASHKO" = 1 ] && [ -f $R/lib/modules/5.6.3/misc/flash.ko ]; then
			echo "  H69: flash.ko solicitado (ros.flashko=1)"
			chroot $R /bin/busybox insmod /lib/modules/5.6.3/misc/flash.ko 2>&1 | sed 's/^/  flash.ko: /'
		else
			echo "  H69: flash.ko DESACTIVADO (ROS_FLASHKO=0); no habra /dev/flash"
		fi
		ls -l /dev/ubi* 2>&1 | sed 's/^/  /'
		for d in /sys/class/ubi/ubi0_*; do
			[ -r "$d/name" ] || continue
			echo "  $(basename "$d"): $(cat "$d/name")"
		done
		# rootfs_0 es el unico volumen del sistema. rootfs_1 no se
		# monta ni se usa: si existe, es la copia stock para recuperar
		# manualmente desde U-Boot, no un segundo banco de arranque.
		if mount | grep -q "on $R/nand type ubifs"; then
			echo "  UBI: rootfs_0 montado rw en $R/nand (persistencia)"
		else
			echo "  UBI: rootfs_0 no esta montado rw"
		fi
		# RouterOS calcula la validez de su licencia demo con el reloj del
		# sistema. El GRX350 arranca sin RTC util y el kernel cae en 2010,
		# con lo que RouterOS dice "Demo license expired!" y se para. Se
		# fija una fecha moderna antes de cederle el control.
		date -s "2026-11-19 12:00:00" >/dev/null 2>&1
		hwclock -w >/dev/null 2>&1
		echo "  fecha: $(date)"
		# El bootargs de NAND no trae panic=20; si el kernel hace panic,
		# que reinicie solo. El flag de arranque del U-Boot se queda como
		# este; no hay un segundo banco activo.
		echo 20 > /proc/sys/kernel/panic 2>/dev/null || true
		# RouterOS abre la consola por el nombre generico ttyS*; en este
		# SoC el puerto es el ASC de Lantiq (ttyLTQ0). El devtmpfs del
		# chroot puede no tener el nodo; sin el, ttyS0 -> ttyLTQ0 queda
		# roto y sermgr no puede abrir la consola.
		# El numero de dispositivo se toma del kernel (/sys/class/tty): el ASC
		# de Lantiq no tiene por que usar el 4:64 fijo de ttyS0, y un nodo
		# con major/minor equivocado falla con ENODEV al abrirlo (peor que
		# no tener nodo, porque el enlace ttyS0 queda apuntando a el).
		TTYDEV=$(cat /sys/class/tty/ttyLTQ0/dev 2>/dev/null)
		case "$TTYDEV" in
			[0-9]*:[0-9]*) ;;
			*) TTYDEV=4:64 ;;
		esac
		TTYMAJ=${TTYDEV%:*}
		TTYMIN=${TTYDEV#*:}
		echo "  consola: ttyLTQ0 dev=$TTYDEV"
		if [ ! -e $R/dev/ttyLTQ0 ]; then
			mknod $R/dev/ttyLTQ0 c "$TTYMAJ" "$TTYMIN" 2>/dev/null \
				&& echo "  consola: nodo ttyLTQ0 creado ($TTYDEV)" \
				|| echo "  consola: AVISO, no he podido crear ttyLTQ0"
		else
			echo "  consola: nodo ttyLTQ0 ya presente ($(readlink -f $R/dev/ttyLTQ0 2>/dev/null))"
		fi
		for n in 0 1 2 3; do
			[ -e $R/dev/ttyS$n ] || ln -sf ttyLTQ0 $R/dev/ttyS$n 2>/dev/null
		done
		# /dev/ptmx: la sesion de consola de RouterOS (login/parser/mepty) y
		# telnetd necesitan un pty.  devtmpfs deberia crearlo, pero si falta
		# la sesion no arranca y el RPC de sysinit caduca a los 12 s.
		[ -e $R/dev/ptmx ] || mknod $R/dev/ptmx c 5 2 2>/dev/null || true
		chmod 666 $R/dev/ptmx 2>/dev/null || true
		# Los modulos de red los carga sysinit en su orden. No se hace
		# insmod aqui: packet_hook.ko engancha el datapath y, si se carga
		# antes de que RouterOS este listo, puede dejar sin red al propio
		# initramfs. Solo se lista lo que hay.
		echo "--- modulos de red de RouterOS (los carga sysinit) ---"
		for m in drivers/net/packet_hook.ko drivers/net/phy_helper.ko \
		         drivers/net/switch.ko net/bridge/bridge2.ko; do
			f=$R/lib/modules/5.6.3/$m
			if [ -f "$f" ]; then
				if [ "$ROS_NONETMODS" = 1 ]; then
					mv "$f" "$f.off" 2>/dev/null || true
					echo "  $m: DESACTIVADO (prueba de datapath)"
				else
					echo "  $m: $(wc -c < "$f") bytes"
				fi
			else
				echo "  $m: no existe"
			fi
		done
		# RouterOS usa /dev/log antes de que su propio log service cree el
		# socket. En este devtmpfs un bind() no deja el nodo visible, asi
		# que el socket real vive en /flash/rw (tmpfs) y /dev/log es un
		# enlace. El logger minimo lo mantiene y vuelca a messages.
		cp /bin/devlog $R/bin/devlog 2>/dev/null || true
		chmod 755 $R/bin/devlog 2>/dev/null || true
		# El socket vive en /tmp (tmpfs): UBIFS no tiene por que soportar
		# sockets y un bind() sobre un socket viejo falla. Los mensajes
		# siguen yendo a /flash/rw/logs/messages (NAND si esta montado).
		rm -f $R/dev/log $R/flash/rw/log.sock $R/tmp/log.sock
		ln -s /tmp/log.sock $R/dev/log 2>/dev/null || true
		chroot $R /bin/devlog /tmp/log.sock 2>/dev/console &
		sleep 1
		ls -l $R/dev/log $R/tmp/log.sock 2>&1 | sed 's/^/  devlog: /'
		# Modo inspeccion: arrancar un shell dentro del rootfs de
		# RouterOS (trae bash) para ver estado, interfaces y licencia
		# sin necesidad de reiniciar a ciegas.
		# El bash de RouterOS vive en /pckg/option, que solo existe cuando
		# sus paquetes estan montados; en el rootfs base no esta. Se copia
		# el busybox estatico del initramfs al overlay y se arranca ese,
		# con / como root de RouterOS.
		if [ "$ROS_SHELL" = 1 ]; then
			# Tiene que llamarse "busybox": el binario elige el applet por
			# el nombre con el que se invoca; con otro nombre responde
			# "applet not found".
			cp /bin/busybox $R/bin/busybox 2>/dev/null
			chmod 755 $R/bin/busybox 2>/dev/null
			cp /bin/sysopen $R/bin/sysopen 2>/dev/null
			chmod 755 $R/bin/sysopen 2>/dev/null
			if [ -x $R/bin/busybox ]; then
				echo "--- shell dentro de RouterOS ---"
				# chroot y no switch_root: si el shell sale, el init sigue
				# vivo (con switch_root, salir del shell mata al PID 1 y el
				# kernel hace panic). La consola se abre a mano porque el
				# stdin del init no siempre llega al proceso.
				chroot $R /bin/busybox sh -i \
					0</dev/console 1>/dev/console 2>&1
				echo "  shell terminado, sigue el arranque normal"
			else
				echo "  no he podido copiar busybox, sigo con sysinit"
			fi
		fi
		# Red de gestion tras sysinit: sysinit deja cbm0/lan* abajo y sin
		# IP. Un ayudante volatil (busybox copiado al overlay) las levanta
		# cuando RouterOS ya ha arrancado, para poder validar web/API sin
		# depender de un shell en la consola. No toca NAND.
		cp /bin/busybox $R/bin/busybox 2>/dev/null || true
		chmod 755 $R/bin/busybox 2>/dev/null || true
		# H74: el /bin/sh del rootfs apunta a un bash ausente.  El telnet
		# root usa este wrapper, no /bin/sh.  En H73 el script solo tenia
		# el shebang y terminaba al instante; ahora queda una shell -i
		# interactiva sobre el pty de telnetd.
		printf '#!/bin/busybox sh\nexec /bin/busybox sh -i\n' > $R/bin/rootshell 2>/dev/null || true
		chmod 755 $R/bin/rootshell 2>/dev/null || true
		cat > $R/bin/netup <<'NETUP'
#!/bin/sh
# Red de gestion de ultimo recurso. No toca la NAND ni la config de RouterOS.
# - si RouterOS ya creo un bridge con IP, no hace nada;
# - si hay bridge sin IP, le pone 192.168.1.2;
# - si no hay bridge, crea br0 con ether1..4 o lan1..4, IP y DHCP.
# - mgmt.vlan=NN en los bootargs crea br0.NN y pone la IP ahi.
B=/bin/busybox
LOG=/flash/rw/netup.log
IP=192.168.1.2
MASK=255.255.255.0
VLAN=""
for a in $($B cat /proc/cmdline 2>/dev/null); do
	case "$a" in mgmt.vlan=*) VLAN=${a#mgmt.vlan=} ;; esac
done
log() { echo "$($B date '+%H:%M:%S' 2>/dev/null) $*" >> "$LOG"; }
$B sleep 5
i=0
while [ "$i" -lt 30 ]; do
	$B ifconfig cbm0 up 2>/dev/null
	for n in ether1 ether2 ether3 ether4 lan1 lan2 lan3 lan4; do
		$B ifconfig "$n" up 2>/dev/null
	done

	# Bridge creado por RouterOS (bridge, bridge1, ...).
	BR=""
	for d in /sys/class/net/*; do
		[ -d "$d/bridge" ] || continue
		n=${d##*/}
		# br0 es el bridge del fallback, no uno de RouterOS; si se cuela,
		# el script se cree que RouterOS ya tiene red y no configura la VLAN.
		[ "$n" = "br0" ] && continue
		BR=$n
	done
	if [ -n "$BR" ]; then
		if $B ifconfig "$BR" 2>/dev/null | $B grep -q 'inet addr'; then
			log "RouterOS ya tiene $BR con IP; no toco la red"
		else
			$B ifconfig "$BR" "$IP" netmask "$MASK" up 2>/dev/null \
				&& log "bridge de RouterOS $BR sin IP: puesta $IP"
		fi
		exit 0
	fi

	# Sin bridge de RouterOS: intentar br0; si el kernel no trae bridge
	# (bridge2.ko no carga y br_init es stub), IP directa en el puerto con
	# carrier. El cable del ED500 esta en lan1 (port@5, liberado en el DTS)
	# y net ya no se lo lleva.
	IF=""
	if [ ! -d /sys/class/net/br0 ]; then
		$B brctl addbr br0 2>/dev/null
		if [ -d /sys/class/net/br0 ]; then
			for n in ether1 ether2 ether3 ether4 lan1 lan2 lan3 lan4; do
				$B brctl addif br0 "$n" 2>/dev/null
			done
			$B ifconfig br0 up 2>/dev/null
			IF=br0
			log "br0 creado con ether1..4/lan1..4"
		else
			for n in lan1 ether1 lan2 ether2 lan3 ether3 lan4 ether4; do
				[ -d /sys/class/net/$n ] || continue
				[ "$($B cat /sys/class/net/$n/carrier 2>/dev/null)" = 1 ] || continue
				IF=$n
				break
			done
			[ -n "$IF" ] || IF=lan1
			log "br0 no se pudo crear; IP directa en $IF (sin bridge)"
		fi
	fi
	[ -n "$IF" ] || IF=br0

	if [ -n "$VLAN" ] && [ "$IF" = br0 ]; then
		$B vconfig add br0 "$VLAN" 2>/dev/null
		IF="br0.$VLAN"
	fi
	# H72: si br0 no acepta la IP (bridge2.ko roto), ponerla directamente
	# en lan1.  El cable de gestion esta en lan1 (port@5) y asi www/httpd
	# son alcanzables aunque el bridge Linux no funcione.
	if $B ifconfig "$IF" "$IP" netmask "$MASK" up 2>/dev/null; then
		log "IP $IP/$MASK en $IF"
	else
		$B ifconfig lan1 "$IP" netmask "$MASK" up 2>/dev/null \
			&& { IF=lan1; log "IP directa en lan1 (br0 sin IP)"; }
	fi

	# Diagnostico HTTP de ultimo recurso: sirve /flash/rw (logs de sysinit,
	# sermgr, www, loader.trace). No sustituye a www; solo permite leer los
	# logs cuando la GUI no arranca. Se queda en 8080.
	if [ ! -e /flash/rw/httpd.started ]; then
		: > /flash/rw/httpd.started 2>/dev/null || true
		$B httpd -p 8080 -h /flash/rw 2>/dev/null \
			&& log "httpd diag en 8080 (/flash/rw)"
	fi

	# Telnet de recuperacion (root, sin password) en 2323. /bin/sh es el
	# busybox copiado arriba; el del rootfs apunta a un bash ausente.
	if ! $B pidof telnetd >/dev/null 2>&1; then
		$B telnetd -l /bin/rootshell -p 2323 >>/flash/rw/telnetd.log 2>&1 \
			&& log "telnetd en 2323 (root, busybox sh)"
	fi

	# DHCP solo en el fallback Linux; si RouterOS manda, no se arranca.
	if [ ! -s /flash/rw/udhcpd.pid ]; then
		cat > /flash/rw/udhcpd.conf <<DHCP
start 192.168.1.100
end 192.168.1.199
interface $IF
opt router $IP
opt dns $IP
option subnet $MASK
lease_file /flash/rw/udhcpd.leases
pidfile /flash/rw/udhcpd.pid
DHCP
		$B udhcpd -f /flash/rw/udhcpd.conf >/dev/null 2>&1 &
		log "dhcp en $IF (192.168.1.100-199)"
	fi

	i=$((i + 1))
	$B sleep 20
done
NETUP
		chmod 755 $R/bin/netup 2>/dev/null || true
		# netup corre antes que sysinit; sin el modulo bridge, brctl falla
		# con "Package not installed" y no hay red de gestion.
		BRKO=$R/lib/modules/5.6.3/net/bridge/bridge2.ko
		if [ -f "$BRKO" ]; then
			/bin/busybox insmod "$BRKO" >/tmp/bridge.err 2>&1 \
				&& echo "  bridge2.ko cargado para netup" \
				|| echo "  bridge2.ko: $(cat /tmp/bridge.err 2>/dev/null)"
		fi
		# CGI de diagnostico para ejecutar ordenes desde el puerto 8080
		# mientras www/login estan bloqueados. Solo existe en este
		# arranque de desarrollo; no forma parte de la GUI.
		mkdir -p $R/flash/rw/cgi-bin 2>/dev/null || true
		cat > $R/flash/rw/cgi-bin/run <<'CGI'
#!/bin/sh
echo "Content-Type: text/plain"
echo
cd /
if [ "$REQUEST_METHOD" = POST ]; then
	CMD=$(cat)
else
	CMD=${QUERY_STRING#cmd=}
fi
eval "$CMD" 2>&1
CGI
		chmod 755 $R/flash/rw/cgi-bin/run 2>/dev/null || true
		chroot $R /bin/busybox sh /bin/netup >/dev/null 2>&1 &
		echo "  red de gestion: ayudante netup armado"
		# Flag de arranque del U-Boot: el firmware stock lo resetea
		# desde /etc/init.d/bootcount con fw_setenv. Sin ese reset,
		# iboot acabaria intentando el banco de recuperacion.
		# Las herramientas se compilan estaticas en el initramfs y se
		# copian al overlay; el contador solo se toca si sysinit ha
		# levantado la web/API.
		if [ -x /usr/sbin/fw_printenv ]; then
			cp /usr/sbin/fw_printenv $R/bin/fw_printenv 2>/dev/null || true
			cp /usr/sbin/fw_setenv   $R/bin/fw_setenv   2>/dev/null || true
			chmod 755 $R/bin/fw_printenv $R/bin/fw_setenv 2>/dev/null || true
			cat > $R/flash/rw/fw_env.config <<'FWENV'
/dev/ubi0:env1 0x0 0x1f000
/dev/ubi0:env2 0x0 0x1f000
FWENV
			cat > $R/bin/bootok <<'BOOTOK'
#!/bin/sh
# Flag de arranque del U-Boot, equivalente a /etc/init.d/bootcount del
# stock. Solo actua con rootfs_0 y si sysinit responde; si no, deja el
# flag para que iboot pueda intentar la recuperacion.
B=/bin/busybox
LOG=/flash/rw/bootok.log
CUR=""
for a in $($B cat /proc/cmdline 2>/dev/null); do
	case "$a" in root=*) CUR=${a#root=}; CUR=${CUR#ubi0:} ;; esac
done
case "$CUR" in
	rootfs_0) ;;
	*) echo "$($B date '+%Y-%m-%d %H:%M:%S') actual=$CUR no es rootfs_0; flag intacto" >> "$LOG"; exit 0 ;;
esac
svc_up() {
	for f in /proc/net/tcp /proc/net/tcp6; do
		[ -r "$f" ] || continue
		$B grep -q ':0050 ' "$f" 2>/dev/null && return 0
		$B grep -q ':0017 ' "$f" 2>/dev/null && return 0
		$B grep -q ':200B ' "$f" 2>/dev/null && return 0
	done
	return 1
}
i=0
while [ "$i" -lt 12 ]; do
	$B sleep 10
	if svc_up; then break; fi
	i=$((i + 1))
done
if ! svc_up; then
	echo "$($B date '+%Y-%m-%d %H:%M:%S') sysinit no responde; flag de arranque intacto" >> "$LOG"
	exit 0
fi
# La contrasena de admin solo se fija en el primer arranque. Se borra
# la linea del autorun persistente para que un cambio posterior en
# RouterOS no se pierda en el siguiente reinicio.
$B sed -i '/user set admin password/d' /flash/rw/autorun.scr \
	/flash/rw/store/autorun.scr 2>/dev/null || true
ROOTVOL=$(/bin/fw_printenv -c /flash/rw/fw_env.config -n root_vol 2>/dev/null)
if [ -z "$ROOTVOL" ]; then
	echo "$($B date '+%Y-%m-%d %H:%M:%S') fw_printenv no lee root_vol; flag intacto" >> "$LOG"
	exit 0
fi
if [ "$ROOTVOL" != "rootfs_0" ]; then
	echo "$($B date '+%Y-%m-%d %H:%M:%S') root_vol=$ROOTVOL no es rootfs_0; flag intacto" >> "$LOG"
	exit 0
fi
if /bin/fw_setenv -c /flash/rw/fw_env.config boot_cnt_primary 0 2>>"$LOG"; then
	echo "$($B date '+%Y-%m-%d %H:%M:%S') boot_cnt_primary=0 (rootfs_0)" >> "$LOG"
else
	echo "$($B date '+%Y-%m-%d %H:%M:%S') fallo al escribir boot_cnt_primary" >> "$LOG"
fi
BOOTOK
			chmod 755 $R/bin/bootok 2>/dev/null || true
			chroot $R /bin/busybox sh /bin/bootok >/dev/null 2>&1 &
			echo "  flag de arranque U-Boot: ayudante bootok armado"
		fi
					echo "  sysinit: $(ls -l $R/sbin/sysinit 2>&1)"
			if [ "$ROS_POST" = 1 ]; then
				cat > $R/bin/postdiag <<'POST'
#!/bin/sh
cd /
exec >/dev/ttyS0 2>&1
trap '' 1 2 15
up() { set -- $(/bin/busybox cat /proc/uptime); echo "${1%%.*}"; }
u0=$(up)
echo "=== H41: observador (sin tocar userseq) up=$u0 ==="
# Nada de : > /ram/userseq.console (H28: aborta el login).
# El login lo intenta el cazador a los ~45 s de bootm.  Este volcado
# espera a up>=150 s: si user ha muerto, /dev/ttyS0 sigue siendo el
# unico camino al serie y aqui se vera si aun transmite.
while [ "$(up)" -lt "$((u0+150))" ]; do /bin/busybox usleep 200000; done
echo "=== H41 up=$(up) ==="
echo "--- user.log ---"
for f in /flash/rw/logs/user.log /flash/rw/user.log /flash/nova/logs/messages; do
	[ -e "$f" ] && { echo "== $f ($(/bin/busybox wc -c < $f) B) =="; /bin/busybox tail -n 80 "$f" 2>&1; }
done
echo "--- panics / logs ---"
/bin/busybox ls -l /flash/nova/logs /flash/rw/logs /flash/rw 2>&1
for f in /flash/nova/logs/panic0.log /flash/nova/logs/panic1.log; do
	[ -s "$f" ] && { echo "=== $f ==="; /bin/busybox tail -n 80 "$f"; }
done
echo "--- procesos ---"
/bin/busybox ps
echo "--- estado/wchan de user/parser/login ---"
for p in /proc/[0-9]*; do
	c=$(/bin/busybox tr -d '\0' < $p/cmdline 2>/dev/null)
	case "$c" in
	*user*|*parser*|*login*|*console*)
		echo "PID ${p#/proc/} [$c]"
		/bin/busybox grep -E 'State|SigQ|SigPnd|ShdPnd' $p/status 2>/dev/null
		echo "  wchan: $(/bin/busybox cat $p/wchan 2>/dev/null)"
		echo "  fds: $(/bin/busybox ls -l $p/fd 2>/dev/null | /bin/busybox tr '\n' ' ')"
		;;
	esac
done
echo "--- sockets unix ---"
/bin/busybox cat /proc/net/unix 2>&1 | /bin/busybox grep -E 'userseq|conssock|novasock|logsocket'
echo "=== H41 fin ==="
exit 0
POST
				chmod 755 $R/bin/postdiag 2>/dev/null || true
				# H31: el printk del kernel va a logring0, no a ttyS0: /dev/console
				# no llega al serie.  El volcado se fuerza a /dev/ttyS0, que es
				# lo unico que sale por COM4 cuando user ya no escribe.
				( cd $R && chroot $R /bin/busybox setsid /bin/busybox sh /bin/postdiag ) >/dev/ttyS0 2>&1 &
				echo "  postdiag: armado (H23, observador anclado a uptime)"
			fi
			if [ "$ROS_LOGINWRAP" = 1 ] && [ -x $R/nova/bin/login ]; then
				cp -a $R/nova/bin/login $R/nova/bin/login.real 2>/dev/null || true
				cat > $R/nova/bin/login <<'LOGINWRAP'
#!/bin/sh
echo "$(date) argv:$*" >> /flash/rw/login.log 2>/dev/null
exec /nova/bin/login.real "$@"
LOGINWRAP
				chmod 755 $R/nova/bin/login 2>/dev/null || true
				echo "  loginwrap: /nova/bin/login -> shell (real en login.real)"
			fi
			if [ "$ROS_STARTSTORE" = 1 ]; then
				echo "  sstore real: lo inicia sysinit con sus argumentos normales"
			fi
			if [ "$ROS_PANICDUMP" = 1 ]; then
				( sleep 55; echo "===PANIC0==="; /bin/busybox cat $R/flash/nova/logs/panic0.log 2>/dev/null; echo "===PANIC1==="; /bin/busybox cat $R/flash/nova/logs/panic1.log 2>/dev/null; echo "===PS==="; /bin/busybox chroot $R /bin/busybox ps; echo "===PANIC_END===" ) >/dev/console 2>&1 &
				echo "  panic dump: 55 s"
			fi
			if [ "$ROS_STARTUSER" = 1 ]; then
				( cd $R && chroot $R /bin/busybox setsid /bin/busybox sh -c 'while :; do while [ ! -S /ram/novasock ] || [ ! -S /ram/storereg ] || [ ! -S /ram/logsocket ]; do /bin/busybox sleep 1; done; /bin/busybox sleep 2; /nova/bin/user; echo "user exit=$?" >> /flash/rw/user.log; /bin/busybox sleep 10; done' >$R/flash/rw/user.log 2>&1 ) &
				echo "  user: espera a /ram/storereg (desde 20 s)"
			fi
			# H29: NO crear /ram/userseq.console.  Probado en H28: un fichero
			# vacio hace que login aborte en el acto con "SCRIPT ERROR:
			# interrupted" al imprimir "MikroTik Login:".  Sin el, la sesion
			# llega limpia hasta "Password:".  Lo crea login cuando toca.
			if [ "$ROS_REALLOGIN" = 1 ]; then
				( cd $R && chroot $R /bin/busybox setsid /bin/busybox sh -c 'sleep 55; exec /nova/bin/login console' </dev/console >/dev/console 2>&1 ) &
				echo "  login modo console a 55 s"
			fi
			if [ "$ROS_TTYSHELL" = 1 ]; then
				cat > $R/bin/ttyshell <<'TTY'
#!/bin/sh
sleep 95
ps_tree() {
	for d in /proc/[0-9]*; do
		[ -r "$d/stat" ] || continue
		p=${d##*/}
		set -- $(/bin/busybox cat "$d/stat" 2>/dev/null)
		c=$(/bin/busybox cat "$d/comm" 2>/dev/null)
		a=$(/bin/busybox tr '\000' ' ' < "$d/cmdline" 2>/dev/null)
		[ -n "$a" ] || a="[$c]"
		echo "$p $4 $a"
	done
}
# sysinit/loader ya inicia sermgr y www; no duplicarlos fuera del loader.
/bin/busybox ifconfig lan4 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null || true
(
	while :; do
		{
			echo "=== WebFig diagnostics ==="
			/bin/busybox cat /proc/uptime
			echo "--- processes (pid ppid cmd) ---"
			ps_tree
			echo "--- objetivos ---"
			ps_tree | /bin/busybox grep -E '/nova/bin/(loader|user|tickfile|sermgr|www|parser)|/bin/tickfile|^[0-9]+ [0-9]+ \[login\]'
			echo "--- sockets de user/parser ---"
			ps_tree | /bin/busybox grep -E '/nova/bin/(user|parser)( |$)' | while read p ppid cmd; do
				echo "pid $p ppid $ppid $cmd"
				/bin/busybox ls -l /proc/$p/fd 2>/dev/null | /bin/busybox grep socket
			done
			echo "--- memoria ---"
			/bin/busybox cat /proc/meminfo
			echo "--- dmesg (tail) ---"
			/bin/busybox dmesg | /bin/busybox tail -n 80
			echo "--- oom / killed ---"
			/bin/busybox dmesg | /bin/busybox grep -E 'Killed process|Out of memory|oom-kill' | /bin/busybox tail -n 20
					echo "--- process executable links ---"
					for d in /proc/[0-9]*; do
						[ -r "$d/cmdline" ] || continue
						echo "PID ${d##*/}: $(/bin/busybox readlink "$d/exe" 2>/dev/null)"
						/bin/busybox tr '\000' ' ' < "$d/cmdline" 2>/dev/null
						echo
					done
			echo "--- jiffies / tick ---"
			/bin/busybox od -An -tx4 -N8 /ram/jiffies 2>&1
			/bin/busybox tail -n 20 /flash/rw/tick.log 2>/dev/null
			echo "--- store paths ---"
			for p in /ram/storereg /ram/novasock /ram/run /rw/store /nova/store/sermgr /flash/rw/loader.trace; do
				if [ -e "$p" ]; then /bin/busybox ls -ld "$p"; else echo "missing: $p"; fi
			done
			echo "--- store files (names/sizes only) ---"
			/bin/busybox ls -ln /rw/store 2>&1
					echo "--- cfg.0000 printable strings ---"
					/bin/busybox strings /rw/store/cfg.0000 2>/dev/null | /bin/busybox head -n 160
					for f in /flash/rw/sermgr.log /flash/rw/www.log /flash/rw/user.log /flash/rw/sstore.log /flash/nova/logs/messages /flash/nova/logs/log; do
						if [ -r "$f" ]; then echo "--- $f ---"; /bin/busybox tail -n 100 "$f"; fi
					done
			echo "--- related unix sockets ---"
			/bin/busybox grep -E 'storereg|sermgr|www|user' /proc/net/unix 2>/dev/null
			echo "--- loader trace (service negotiation, filtered) ---"
			/bin/busybox grep -aE 'no settings, asking sermgr|set www enabled=|connect failed' /flash/rw/loader.trace 2>/dev/null | /bin/busybox tail -n 60
		} > /home/web/diag.txt.tmp 2>&1
		/bin/busybox mv /home/web/diag.txt.tmp /home/web/diag.txt 2>/dev/null || true
		/bin/busybox sleep 5
	done
) >/dev/null 2>&1 &
exec /bin/busybox sh -i 0</dev/ttyS0 1>/dev/ttyS0 2>/dev/ttyS0
TTY
				chmod 755 $R/bin/ttyshell 2>/dev/null || true
				( cd $R && chroot $R /bin/busybox setsid /bin/busybox sh /bin/ttyshell ) &
				echo "  ttyshell: armado (90 s, ttyS0)"
			fi
			if [ "$ROS_TTYSHELL" = 0 ]; then
				cat > $R/bin/webdiag <<'WEBDIAG'
#!/bin/sh
B=/bin/busybox
ps_tree() {
	for d in /proc/[0-9]*; do
		[ -r "$d/stat" ] || continue
		p=${d##*/}
		set -- $($B cat "$d/stat" 2>/dev/null)
		c=$($B cat "$d/comm" 2>/dev/null)
		a=$($B tr '\000' ' ' < "$d/cmdline" 2>/dev/null)
		[ -n "$a" ] || a="[$c]"
		echo "$p $4 $a"
	done
}
$B sleep 95
$B ifconfig lan4 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null || true
while :; do
	{
		echo "=== RouterOS diagnostic ==="
		$B cat /proc/uptime
		echo "--- red ---"
		$B ifconfig -a 2>&1
		echo "--- bridge ---"
		$B brctl show 2>&1
		echo "--- /proc/net/dev ---"
		$B cat /proc/net/dev 2>&1
		echo "--- bridge members ---"
		for d in /sys/class/net/*/brif; do
			[ -d "$d" ] || continue
			echo "${d%/brif}:"
			$B ls "$d" 2>/dev/null
		done
		echo "--- tty ---"
		$B ls -l /dev/tty* /dev/console 2>&1
		echo "--- sermgr / messages ---"
		$B tail -n 40 /flash/rw/sermgr.log 2>&1
		$B grep -i -E 'console|login|tty' /flash/rw/logs/messages 2>/dev/null | $B tail -n 40
		echo "--- procesos (pid ppid cmd) ---"
		ps_tree
		echo "--- objetivos ---"
		ps_tree | $B grep -E '/nova/bin/(loader|user|tickfile|sermgr|www|parser)|/bin/tickfile|^[0-9]+ [0-9]+ \[login\]'
		echo "--- sockets de user/parser ---"
		ps_tree | $B grep -E '/nova/bin/(user|parser)( |$)' | while read p ppid cmd; do
			echo "pid $p ppid $ppid $cmd"
			$B ls -l /proc/$p/fd 2>/dev/null | $B grep socket
		done
		echo "--- memoria ---"
		$B cat /proc/meminfo
		echo "--- dmesg (tail) ---"
		$B dmesg | $B tail -n 80
		echo "--- dmesg: Oops/segfault/BadVA ---"
		$B dmesg | $B grep -E 'Oops|segfault|BadVA' | $B tail -n 40
		echo "--- oom / killed ---"
		$B dmesg | $B grep -E 'Killed process|Out of memory|oom-kill' | $B tail -n 20
		echo "--- jiffies / tick ---"
		$B od -An -tx4 -N8 /ram/jiffies 2>&1
		$B tail -n 20 /flash/rw/tick.log 2>/dev/null
		echo "--- jiffies rate (esperado 100 Hz) ---"
		J1=$($B od -An -tx4 -N4 /ram/jiffies 2>/dev/null | $B sed 's/ //g')
		U1=$($B sed 's/\..*//' /proc/uptime 2>/dev/null)
		$B sleep 2
		J2=$($B od -An -tx4 -N4 /ram/jiffies 2>/dev/null | $B sed 's/ //g')
		U2=$($B sed 's/\..*//' /proc/uptime 2>/dev/null)
		[ -n "$U1" ] || U1=0
		[ -n "$U2" ] || U2=0
		if [ -n "$J1" ] && [ -n "$J2" ]; then
			echo "jiffies: 0x$J1 -> 0x$J2 (delta $(( (0x$J2 - 0x$J1) & 0xffffffff )) ticks)"
		else
			echo "jiffies: sin lectura"
		fi
		echo "uptime: ${U1}s -> ${U2}s (delta $((U2 - U1)) s)"
		$B ls -ln /rw/store 2>&1
		$B strings /rw/store/cfg.0000 2>/dev/null | $B head -n 160
		for f in /flash/rw/sstore.log /flash/rw/sermgr.log /flash/rw/www.log /flash/rw/user.log /flash/rw/netup.log /flash/rw/logs/messages; do
			if [ -r "$f" ]; then echo "--- $f ---"; $B tail -n 120 "$f"; fi
		done
		$B cat /proc/net/unix
		} > /flash/rw/diag.txt.tmp 2>&1
		$B mv /flash/rw/diag.txt.tmp /flash/rw/diag.txt 2>/dev/null || true
		$B sleep 5
done
WEBDIAG
				chmod 755 $R/bin/webdiag 2>/dev/null || true
				( cd $R && chroot $R /bin/busybox setsid /bin/busybox sh /bin/webdiag ) >/dev/null 2>&1 &
				echo "  webdiag: IP 192.168.1.2 y diagnostico HTTP a 95 s, sin consola"
			fi
			# H52: consola de trabajo.  El login de RouterOS muere a los ~12 s
			# de pintar el prompt (el RPC de sysinit caduca) y deja el tty sin
			# nadie que lo lea: por eso teclear no hace eco.  Un shell root en
			# /dev/ttyLTQ0 permite ver el estado real y probar parser/login sin
			# reiniciar a ciegas.  `nreset` reinicia el SoC por RCU_RST_REQ
			# (0x16000010, bit 30) via /dev/mem, sin cortar la corriente.
			if [ "$ROS_LIVESHELL" != 0 ]; then
				cat > $R/bin/nreset <<'NRESET'
#!/bin/busybox sh
# Reinicio del SoC por RCU_RST_REQ (0x16000010, bit 30).  Es el mismo bit
# que pide syscon-reboot, pero por /dev/mem para no depender del restart
# handler del kernel.  Todo en RAM: no toca la NAND.
B=/bin/busybox
V=$($B devmem 0x16000010 32 2>/dev/null)
V=${V#0x}
[ -n "$V" ] || { echo "nreset: no puedo leer RCU_RST_REQ"; exit 1; }
N=$(( (0x$V | 0x40000000) & 0xffffffff ))
echo "nreset: RCU_RST_REQ=0x$V -> $(printf '0x%08x' $N)"
$B devmem 0x16000010 32 $(printf '0x%08x' $N)
NRESET
				chmod 755 $R/bin/nreset 2>/dev/null || true
				cp /bin/ttyset $R/bin/ttyset 2>/dev/null || true
				chmod 755 $R/bin/ttyset 2>/dev/null || true
				# Red de ultimo recurso + telnet + beacon, comun a los dos modos.
				cat > $R/bin/netdiag <<'NETDIAG'
#!/bin/busybox sh
B=/bin/busybox
(
  while :; do
    $B ifconfig cbm0 up 2>/dev/null
    for n in lan1 lan2 lan3 lan4 ether1 ether2 ether3 ether4; do
        [ -d /sys/class/net/$n ] || continue
        $B ifconfig $n up 2>/dev/null
        $B ifconfig $n 0.0.0.0 2>/dev/null
    done
    for n in lan4 ether4; do
        [ -d /sys/class/net/$n ] || continue
        $B ifconfig $n 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null
    done
    $B sleep 10
  done
) >/dev/null 2>&1 &
( while :; do
    $B telnetd -l /bin/sh -p 2323 >>/flash/rw/telnetd.log 2>&1
    $B sleep 5
  done ) >/dev/null 2>&1 &
( while :; do
    { echo "ED500 up=$($B cat /proc/uptime)"; $B ifconfig -a; } \
      | $B nc -u -w1 192.168.1.161 9999 2>/dev/null
    $B sleep 15
  done ) >/dev/null 2>&1 &
wait
NETDIAG
				chmod 755 $R/bin/netdiag 2>/dev/null || true
				cat > $R/bin/liveshell <<'LIVE'
#!/bin/busybox sh
B=/bin/busybox
L=/dev/ttyLTQ0
# Esperar a que RouterOS arranque y falle su login.  A esa altura no queda
# ningun lector del tty (login murio por el timeout de sysinit).
$B sleep 170
for p in $($B pidof login) $($B pidof mepty); do
    kill -9 "$p" 2>/dev/null
done
# Volcado automatico: lo importante es lanzar parser aqui mismo y ver su
# salida y su codigo de salida, mas el segfault en dmesg.  No se toca el
# termios: con PuTTY (RTS alto) la consola funciona tal cual.
{
  echo
  echo "=== H56 diagnostico parser up=$($B cat /proc/uptime | $B cut -d' ' -f1) ==="
  echo "--- ps ---"; $B ps
  echo "--- /ram ---"; $B ls -l /ram
  echo "--- consola (unix) ---"; $B grep -E "conssock|novasock|xcon" /proc/net/unix
  echo "--- /dev consola ---"; $B ls -l /dev/ptmx /dev/pts /dev/xcon* 2>&1
  echo "--- misc ---"; $B cat /proc/misc
  echo "--- parser en primer plano (5 s) ---"
  $B timeout 5 /nova/bin/parser
  echo "parser rc=$?"
  echo "--- ps parser/login ---"; $B ps | $B grep -E "parser|login"
  echo "--- dmesg (30 lineas) ---"; $B dmesg | $B tail -n 30
  echo "=== fin del diagnostico; shell root ==="
} > $L 2>&1
# Si sysinit relanza login/mepty, se quedarian el tty y partirian las
# pulsaciones con el shell.  Se matan mientras viva este shell; parser no
# se toca para poder probarlo a mano.
( while :; do
    for p in $($B pidof login) $($B pidof mepty); do kill -9 "$p" 2>/dev/null; done
    $B sleep 3
  done ) >/dev/null 2>&1 &
exec $B sh -i <$L >$L 2>&1
LIVE
				chmod 755 $R/bin/liveshell 2>/dev/null || true
				# H58: red y telnetd ANTES del shell pre-sysinit.  Asi hay via
				# de acceso por red aunque la consola serie se quede muda.
				$B brctl addbr br0 2>/dev/null
				for n in lan1 lan2 lan3 lan4; do
					$B ifconfig $n up 2>/dev/null
					$B brctl addif br0 $n 2>/dev/null
				done
				$B ifconfig br0 192.168.1.2 netmask 255.255.255.0 up 2>/dev/null
				[ -x "$R/bin/busybox" ] && ln -sf busybox "$R/bin/sh" 2>/dev/null
				( while : ; do
					chroot "$R" /bin/busybox telnetd -l /bin/sh -p 23 \
						>"$R/flash/rw/telnetd.log" 2>&1
					$B sleep 5
				  done ) >/dev/null 2>&1 &
				if [ "$ROS_LIVESHELL" = only ]; then
					chroot $R /bin/busybox setsid /bin/busybox sh /bin/netdiag >/dev/null 2>&1 &
					# Shell ANTES de sysinit: el tty es todavia del init y nadie
					# lo ha reconfigurado.  Al salir, el init sigue con sysinit.
					echo
					echo "=== H54: shell previo a sysinit (el tty es del init) ==="
					echo "=== nreset = reinicia por RCU; exit = seguir con sysinit ==="
					$B timeout 60 chroot $R /bin/busybox sh -i </dev/console >/dev/console 2>&1
					echo "  H54: shell terminado, sigue el arranque normal"
				else
					( chroot $R /bin/busybox setsid /bin/busybox sh /bin/liveshell ) >/dev/null 2>&1 &
					echo "  H52: shell root en el serie a up=170 (nreset por RCU incluido)"
				fi
			fi
			# El reloj es sospechoso: sleep() vuelve al instante. Se mide antes
			# de arrancar sysinit: si el temporizador esta roto, los timeouts
			# de RouterOS (login, www, parser) caducan solos al empezar.
			# H47: la red se monta AQUI, antes de sysinit, cuando RouterOS aun
			# no ha tomado los puertos DSA.  netup la monta 60 s despues y
			# para entonces br0 se queda sin miembros (ver AGENTS.md 4.2).
			# Ademas se levanta un telnetd: una shell root por red permite
			# depurar el login de RouterOS en vivo en vez de a ciegas.
			# H58: br0 y telnetd ya se levantaron antes del shell pre-sysinit.
			$B sleep 2
			echo "  H47: ifconfig br0 = $($B ifconfig br0 2>&1 | tr '\n' ' ')"
			echo "  H47: brif = $($B ls /sys/class/net/br0/brif 2>&1 | tr '\n' ' ')"
			echo "  H47: listen = $($B netstat -ltn 2>&1 | tr '\n' ' ')"
			/bin/timediag 2>&1 | while read -r L; do echo "  $L"; done
			# H48: CAUSA RAIZ del "SCRIPT ERROR: interrupted".
			# /sbin/sysinit ejecuta los scripts de configuracion por defecto
			# (defconf) con un RPC nv::message cuyo timeout es 12000 ms
			# (addiu $a3,$zero,0x2ee0 en 0x4047c0).  get-custom-defconf espera
			# en bucle hasta 30 s a que aparezca una interfaz "loopback", y
			# defconf-caps / defconf-wps-sync esperan igual a "ethernet".
			# En este arranque esas interfaces no llegan a existir, el script
			# pasa del timeout, sysinit lo interrumpe y el motor de scripts
			# devuelve el error "interrupted": sysinit imprime
			# "SCRIPT ERROR: interrupted" (unico sitio del rootfs que tiene
			# ese literal, 0x404854) y la sesion de consola se queda sin
			# arrancar.  La configuracion la ponemos nosotros (autorun y
			# netup), no defconf: se vacian los scripts para que terminen al
			# instante y el RPC responda sin error.
			for f in $R/nova/lib/defconf/defconf \
				 $R/nova/lib/defconf/get-custom-defconf \
				 $R/nova/lib/defconf/defconf-caps \
				 $R/nova/lib/defconf/defconf-wps-sync; do
				if [ -f "$f" ]; then
					echo "  H48: defconf neutralizado (${f#$R} $(wc -c <"$f" 2>/dev/null) B -> 0 B)"
					: > "$f" 2>/dev/null || true
				fi
			done
			# H49: espia de estado de RouterOS por el serie. Con H48 el
			# error ya no es "interrupted" sino "std failure: timeout (13)":
			# el RPC de sysinit al servicio que ejecuta scripts/consola no
			# contesta en 12 s. Para saber QUE falta (procesos y sockets)
			# hace falta ver /proc en vivo. Este espia vive dentro de $R
			# (sobrevive al switch_root), lee /proc y /ram, y escribe en
			# /dev/ttyS0 limpiando antes el flujo: si RouterOS deja
			# CRTSCTS puesto, las escrituras se quedan bloqueadas y por eso
			# los observadores anteriores nunca imprimian la segunda marca.
			cat > $R/bin/spy <<'SPY'
#!/bin/busybox sh
B=/bin/busybox
L=/dev/ttyS0
volcado() {
  { echo; echo "### $1 up=$($B cat /proc/uptime | $B cut -d' ' -f1)"
    echo "--- ps ---"; $B ps
    echo "--- sockets ---"; $B grep -E "conssock|novasock" /proc/net/unix
    echo "--- /ram ---"; $B ls -l /ram
    echo "--- catlog (cola) ---"; $B tail -c 900 /ram/startup.catlog
  } > $L 2>&1
}
$B sleep 75
volcado P1
$B sleep 10
volcado P2
{ echo; echo "### P3 arrancando parser a mano"; } > $L 2>&1
/nova/bin/parser </dev/ttyLTQ0 >$L 2>&1 &
$B sleep 6
volcado P4
$B sleep 20
volcado P5

SPY
			chmod 755 $R/bin/spy 2>/dev/null || true
			# H63: el espia escribe en el mismo tty a up=102 y tapa el
			# login/prompt.  Solo se arranca en modo depuracion (only).
			if [ "$ROS_LIVESHELL" = only ]; then
				( chroot $R /bin/busybox sh /bin/spy ) >/dev/null 2>&1 &
				echo "  H51: espia probado (ps/unix/ram/catlog) + parser a mano a up=85"
			fi
			echo "  lanzando /sbin/sysinit (switch_root)"
			# sysinit y el login que cuelga de el tienen que recibir la
			# consola como stdin/stdout/stderr. Si heredan un fd que no es
			# un TTY, /nova/bin/login arranca en modo headLess y el prompt
			# de la consola se queda sin proceso que lo atienda.
			exec switch_root $R /sbin/sysinit start </dev/console >/dev/console 2>&1
	fi
	echo "  no se pudo montar el rootfs de RouterOS, sigo con el initramfs"
fi

[ -f /etc/network.conf ] && . /etc/network.conf
HOSTNAME=${HOSTNAME:-ed500}
STATIC_IP=${STATIC_IP:-192.168.1.2}
STATIC_MASK=${STATIC_MASK:-24}
STATIC_GW=${STATIC_GW:-192.168.1.1}
HTTP_PORT=${HTTP_PORT:-80}
hostname "$HOSTNAME"

mkdir -p /run /var/log
echo
echo "=================================================="
echo " $HOSTNAME - initramfs viva (kernel $(uname -r))"
echo "=================================================="
head -12 /proc/cpuinfo
echo

# --- esperar al switch ---
# El driver gswip va por detras: necesita el conduit y el reset del RCU, asi
# que la primera vez queda en probe diferido. Sin esta espera, el init corre
# antes de que existan los lan* y se queda sin red.
ifaces() {
	sed -n 's/^ *\([a-z0-9]*\):.*/\1/p' /proc/net/dev | grep -v '^lo$'
}

ESPERA=0
while [ "$ESPERA" -lt 30 ]; do
	HAY=0
	for n in $(ifaces); do
		case "$n" in lan*) HAY=1 ;; esac
	done
	[ "$HAY" = 1 ] && break
	ESPERA=$((ESPERA + 1))
	sleep 1
done
echo "espera de interfaces: ${ESPERA}s"

# --- red: puertos del switch en un bridge ---
# eth0/cbm0 es el maestro de DSA; puentearlo con sus propios puertos rompe el
# datapath. Por eso se prefieren los lan* y solo se cae en eth*/cbm* cuando no
# hay puertos DSA.
echo "interfaces:"
for n in $(ifaces); do
	echo "  $n $(cat /sys/class/net/$n/operstate 2>/dev/null)"
done

BRPORTS=""
for n in $(ifaces); do
	case "$n" in lan*) BRPORTS="$BRPORTS $n" ;; esac
done
if [ -z "$BRPORTS" ]; then
	for n in $(ifaces); do
		case "$n" in eth*|cbm*) BRPORTS="$BRPORTS $n" ;; esac
	done
fi

COUNT=0
for n in $BRPORTS; do COUNT=$((COUNT + 1)); done

if [ "$COUNT" -eq 0 ]; then
	echo "red: no hay interfaces (el driver Ethernet no ha creado ninguna)"
	echo "--- dmesg: switch / conduit / phy ---"
	dmesg 2>/dev/null | grep -iE "gswip|cbm|xrx|conduit|mdio|phy|dsa" | tail -25
	echo "--- dmesg: ultimas lineas ---"
	dmesg 2>/dev/null | tail -20
	iface=""
else
	echo "red: puertos:$BRPORTS"
	# El maestro de DSA (el conduit del SoC) tiene que estar arriba ANTES de
	# abrir los puertos: dsa_slave_open() devuelve -ENETDOWN si el maestro
	# esta down, y el ifconfig del puerto falla con "Network is down". El
	# maestro no se puentea con sus propios puertos.
	for m in cbm0 eth0; do
		if [ -d /sys/class/net/$m ]; then
			ifconfig "$m" up && echo "red: maestro $m up"
		fi
	done
	for n in $BRPORTS; do
		ifconfig "$n" up || echo "red: no he podido abrir $n"
	done

	# un solo puerto -> directo; varios -> bridge (asi da igual la boca)
	if [ "$COUNT" -ge 2 ] && command -v brctl >/dev/null 2>&1; then
		brctl addbr br0 2>/dev/null
		for n in $BRPORTS; do
			brctl addif br0 "$n" 2>/dev/null
		done
		ifconfig br0 up 2>/dev/null
		iface=br0
	else
		for n in $BRPORTS; do iface=$n; break; done
	fi

	echo "red: usando $iface"
	if command -v udhcpc >/dev/null 2>&1; then
		udhcpc -i "$iface" -t 3 -T 2 -n -q >/tmp/dhcp.log 2>&1
	fi

	CUR_IP=""
	if ifconfig "$iface" 2>/dev/null | grep -q "inet addr"; then
		CUR_IP=$(ifconfig "$iface" | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p' | head -1)
	fi

	if [ -z "$CUR_IP" ]; then
		echo "red: sin DHCP, IP fija $STATIC_IP/$STATIC_MASK"
		ifconfig "$iface" "$STATIC_IP" netmask 255.255.255.0 up 2>/dev/null
		[ -n "$STATIC_GW" ] && route add default gw "$STATIC_GW" 2>/dev/null
		CUR_IP=$STATIC_IP
	fi

	echo "red: $CUR_IP en $iface"
fi

# --- diagnostico del enlace -------------------------------------------
# Una foto del estado de los PHY y del switch. Va a la consola y a
# /www/enlace.txt: sin ella, un puerto caido no distingue entre "el PHY no
# ve cable" y "el driver no se entera del link".
diag_enlace() {
	echo "--- puertos ---"
	for m in cbm0 eth0; do
		[ -d /sys/class/net/$m ] || continue
		printf '  %-4s %-8s carrier=%-6s (maestro)\n' "$m" \
			"$(cat /sys/class/net/$m/operstate 2>/dev/null)" \
			"$(cat /sys/class/net/$m/carrier 2>/dev/null)"
	done
	for n in lan1 lan2 lan3 lan4; do
		[ -d /sys/class/net/$n ] || continue
		phy=$(readlink /sys/class/net/$n/phydev 2>/dev/null)
		printf '  %-4s %-8s carrier=%-6s phy=%s\n' "$n" \
			"$(cat /sys/class/net/$n/operstate 2>/dev/null)" \
			"$(cat /sys/class/net/$n/carrier 2>/dev/null)" \
			"${phy##*/}"
	done
	if [ -x /bin/phyreg ]; then
		for n in lan1 lan2 lan3 lan4; do
			[ -d /sys/class/net/$n ] || continue
			echo "  -- $n (BMCR BMSR ANAR 1000C 1000S) --"
			phyreg "$n" 0 1 4 9 10 2>&1 | sed 's/^/    /'
		done
	fi
	if [ -x /bin/swstats ] && [ -d /sys/class/net/lan1 ]; then
		echo "--- contadores del switch (lan1) ---"
		swstats lan1 2>&1 | sed 's/^/    /'
	fi
	echo "--- nand ---"
	if [ -r /proc/mtd ]; then
		sed 's/^/    /' /proc/mtd
	else
		echo "    sin /proc/mtd"
	fi
	ls -l /dev/mtd* 2>/dev/null | sed 's/^/    /'
	if [ -d /sys/class/net/lan1 ]; then
		echo "--- prueba de datapath: 3 pings al PC ---"
		[ -c /dev/mem ] || mknod /dev/mem c 1 1 2>/dev/null
		echo -n "    phyaddr lan1: "
		devmem 0x1c003d50 2>/dev/null
		if [ -x /bin/swstats ]; then
			swstats lan1 2>/dev/null | grep -E 'tx_packets|rx_packets|TxGoodPkts|TxDroppedPkts|RxGoodPkts' | sed 's/^/    antes: /'
		fi
		ping -c 3 -W 1 192.168.1.161 >/dev/null 2>&1
		if [ -x /bin/swstats ]; then
			swstats lan1 2>/dev/null | grep -E 'tx_packets|rx_packets|TxGoodPkts|TxDroppedPkts|RxGoodPkts' | sed 's/^/    despues: /'
		fi
	fi
	echo "--- dmesg: gswip / phy ---"
	dmesg 2>/dev/null | grep -iE 'gswip|xway|phy[0-9]|mii|link is|link up' | tail -20
}

sleep 6
{ echo "=== enlace tras 6 s ==="; diag_enlace; } > /www/enlace.txt 2>&1
cat /www/enlace.txt
(
	sleep 10
	echo
	echo "=== enlace tras 16 s ==="
	diag_enlace
) >> /www/enlace.txt 2>&1 &
(
	sleep 10
	diag_enlace
) &
[ -z "${CUR_IP:-}" ] && CUR_IP=$STATIC_IP

# --- servidores ---
mkdir -p /www/cgi-bin
if [ -x /bin/busybox ] || command -v httpd >/dev/null 2>&1; then
	httpd -p "$HTTP_PORT" -h /www 2>/dev/null && echo "web: http://$CUR_IP/"
fi
if command -v telnetd >/dev/null 2>&1; then
	telnetd -l /bin/sh 2>/dev/null && echo "telnet: puerto 23 (root, sin password)"
fi
if [ -x /usr/sbin/dropbear ]; then
	[ -f /etc/dropbear/dropbear_rsa_host_key ] || \
		/usr/sbin/dropbearkey -t rsa -f /etc/dropbear/dropbear_rsa_host_key >/dev/null 2>&1
	/usr/sbin/dropbear -R -p 22 2>/dev/null && echo "ssh: puerto 22 (root, sin password)"
fi

# --- log accesible por web (para cuando no hay consola) ---
dmesg > /www/dmesg.txt 2>/dev/null
{
	echo "hostname: $HOSTNAME"
	echo "kernel:   $(uname -a)"
	echo "ip:       $CUR_IP en $iface"
	echo
	echo "== interfaces =="
	ifconfig -a 2>/dev/null
	echo
	echo "== rutas =="
	route -n 2>/dev/null
	echo
	echo "== bridge =="
	brctl show 2>/dev/null
} > /www/estado.txt 2>/dev/null
(
	while true; do
		sleep 30
		dmesg > /www/dmesg.txt 2>/dev/null
	done
) &

echo
echo "estado: http://$CUR_IP/   ·   consola: ttyLTQ0"
echo "log del arranque: http://$CUR_IP/dmesg.txt"
echo "escribe 'exit' para reiniciar."
echo
setsid cttyhack /bin/sh 2>/dev/null || exec /bin/sh
