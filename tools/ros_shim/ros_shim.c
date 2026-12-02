// SPDX-License-Identifier: GPL-2.0
/*
 * Shim de simbolos RouterBOARD para el kernel Malta del port.
 *
 * flash.ko se compilo contra el kernel de MikroTik y da por hechas estas
 * funciones. En Malta no hay EBU SPI ni placa "music": devolver "no hay
 * nada" permite que flash.ko cargue y registre /dev/flash sobre el MTD
 * estandar (mtdram), que es lo que sysinit necesita para validar el
 * arranque.
 */
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/spi/spi.h>
#include <linux/types.h>

/* La define arch/mips/rb/prom.c en el kernel del vendor. */
unsigned long mips_machgroup __read_mostly = 0;
EXPORT_SYMBOL(mips_machgroup);

struct spi_device *rb400_spi_get(void)
{
	return NULL;
}
EXPORT_SYMBOL(rb400_spi_get);

int is_music_lite(void)
{
	return 0;
}
EXPORT_SYMBOL(is_music_lite);

int rb400_spi_sync(struct spi_message *message)
{
	return -ENODEV;
}
EXPORT_SYMBOL(rb400_spi_sync);

int rb400_spiflash_read_verify(unsigned addr, u8 *rdata,
			       const u8 *vdata, unsigned cnt,
			       unsigned addr_size)
{
	return -ENODEV;
}
EXPORT_SYMBOL(rb400_spiflash_read_verify);

/*
 * lib/lzo/lzo1x_compress.c no se compila en este kernel (solo el
 * decompressor), asi que el simbolo no existe. flash.ko lo usa para
 * comprimir configuracion; sin escrituras de configuracion no se llama.
 */
int lzorle1x_1_compress(const unsigned char *src, size_t src_len,
			unsigned char *dst, size_t *dst_len, void *wrkmem)
{
	return -ENOSYS;
}
EXPORT_SYMBOL(lzorle1x_1_compress);

MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Simbolos RouterBOARD para flash.ko en Malta");
