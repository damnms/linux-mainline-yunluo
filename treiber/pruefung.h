/* SPDX-License-Identifier: GPL-2.0-only */
/* Nur fuer den Bau gegen out-qemu: Register der ConnSys-Treiber liegen in bau/pruefung/connsys-test.c. */
#include <linux/io.h>
#include <linux/of_address.h>
void __iomem *pruef_ioremap(phys_addr_t a, size_t n);
void __iomem *pruef_iomap(struct device_node *n, int i);
void pruef_iounmap(void __iomem *a);
#undef ioremap
#undef iounmap
#define ioremap(a, n)	pruef_ioremap(a, n)
#define of_iomap(n, i)	pruef_iomap(n, i)
#define iounmap(a)	pruef_iounmap(a)
