// SPDX-License-Identifier: GPL-2.0-only
/*
 * Original Banana Pi BPI-M4 / RTD1395 boot NOR controller.
 * Protocol reference: BPI-SINOVOIP/BPI-M4-bsp, revision
 * 25f5b88ec4ba34029f964693dc34028b26e6c67c, rtk_sfc.c and rtk_sfc.h.
 * This is the SB2 SFC, not the DW SPI controller on the expansion header.
 * A window access starts a command; there is no generic SPI message FIFO.
 * Use the audited byte-program path, without the shared MD DMA engine or
 * hardware auto-program/polling, which can stall an MMIO access indefinitely.
 */
#include <linux/delay.h>
#include <linux/io.h>
#include <linux/jiffies.h>
#include <linux/mfd/syscon.h>
#include <linux/module.h>
#include <linux/mtd/mtd.h>
#include <linux/mtd/spi-nor.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/sizes.h>
#include <linux/unaligned.h>
#include "../core.h"

#define SFC_OPCODE       0x00
#define SFC_CTL          0x04
#define SFC_SCK          0x08
#define SFC_CE           0x0c
#define SFC_WP           0x10
#define SFC_POS_LATCH    0x14
#define SFC_WAIT_WR      0x18
#define SFC_EN_WR        0x1c
#define SFC_OPCODE2      0x28
#define SFC_CTL_DATA     BIT(4)
#define SFC_CTL_ADDR     BIT(3)
#define SB2_SYNC         0x020
#define SB2_MUXPAD5      0x914
#define SFC_PROGRAM_MS   1000
#define SFC_ERASE_MS     10000
#define SFC_READY_MS     1000

struct rtd1395_sfc {
	struct spi_nor nor;
	void __iomem *regs;
	void __iomem *window;
	struct regmap *sb2;
	struct mutex lock;
	resource_size_t window_size;
	u8 jedec_id[3];
	bool identified;
	bool failed;
};

static int sfc_sync(struct rtd1395_sfc *sfc)
{
	int ret;

	mb();
	ret = regmap_write(sfc->sb2, SB2_SYNC, 0);
	mb();
	if (ret)
		sfc->failed = true;
	return ret;
}

static int sfc_command(struct rtd1395_sfc *sfc, u8 opcode, u32 ctl)
{
	writel(opcode, sfc->regs + SFC_OPCODE);
	/* Required by the BSP's SFC_USE_DELAY path after changing opcode. */
	udelay(50);
	writel(ctl, sfc->regs + SFC_CTL);
	return sfc_sync(sfc);
}

static int sfc_read_mode(struct rtd1395_sfc *sfc)
{
	return sfc_command(sfc, SPINOR_OP_READ, SFC_CTL_DATA | SFC_CTL_ADDR);
}

static bool sfc_range(struct rtd1395_sfc *sfc, loff_t offset, size_t len)
{
	u64 limit = sfc->identified ? sfc->nor.mtd.size : sfc->window_size;

	return offset >= 0 && (u64)offset <= limit && len <= limit - offset;
}

static int sfc_status(struct rtd1395_sfc *sfc, u8 *status)
{
	int ret = sfc_command(sfc, SPINOR_OP_RDSR, SFC_CTL_DATA);

	if (!ret) {
		*status = readb(sfc->window);
		ret = sfc_read_mode(sfc);
	}
	return ret;
}

static int sfc_wait_ready(struct rtd1395_sfc *sfc, unsigned int timeout_ms)
{
	unsigned long deadline = jiffies + msecs_to_jiffies(timeout_ms);
	u8 status;
	int ret;

	for (;;) {
		ret = sfc_status(sfc, &status);
		if (ret)
			return ret;
		if (!(status & SR_WIP))
			return 0;
		if (time_after_eq(jiffies, deadline)) {
			sfc->failed = true;
			dev_err(sfc->nor.dev, "NOR busy timeout; further I/O disabled\n");
			return -ETIMEDOUT;
		}
		usleep_range(50, 100);
	}
}

static int sfc_prepare(struct spi_nor *nor)
{
	struct rtd1395_sfc *sfc = nor->priv;
	int ret;

	mutex_lock(&sfc->lock);
	ret = sfc->failed ? -EIO : sfc_wait_ready(sfc, SFC_READY_MS);
	if (ret)
		mutex_unlock(&sfc->lock);
	return ret;
}

static void sfc_unprepare(struct spi_nor *nor)
{
	struct rtd1395_sfc *sfc = nor->priv;

	/* No flash command is triggered by restoring these controller registers. */
	sfc_read_mode(sfc);
	mutex_unlock(&sfc->lock);
}

static int sfc_read_reg(struct spi_nor *nor, u8 opcode, u8 *buf, size_t len)
{
	struct rtd1395_sfc *sfc = nor->priv;
	u32 value;
	int ret;

	if (sfc->failed)
		return -EIO;
	if (nor->reg_proto != SNOR_PROTO_1_1_1)
		return -EOPNOTSUPP;
	if (opcode == SPINOR_OP_RDID) {
		if (len < 3 || len > SPI_NOR_MAX_ID_LEN)
			return -EINVAL;
	} else if ((opcode != SPINOR_OP_RDSR && opcode != SPINOR_OP_RDCR &&
		    opcode != 0x15) || len != 1) {
		return -EOPNOTSUPP;
	}
	ret = sfc_command(sfc, opcode, SFC_CTL_DATA);
	if (ret)
		return ret;
	if (opcode == SPINOR_OP_RDID) {
		/* One 32-bit access returns the JEDEC triplet. Further window
		 * accesses restart RDID, rather than continuing the same command.
		 * Only the prevalidated three-byte W25Q128 ID is supported; pad
		 * the core's maximum-ID buffer with ff, never repeated ID bytes.
		 */
		value = readl(sfc->window);
		memset(buf, 0xff, len);
		buf[0] = value;
		buf[1] = value >> 8;
		buf[2] = value >> 16;
	} else {
		buf[0] = readb(sfc->window);
	}
	return sfc_read_mode(sfc);
}

static int sfc_write_reg(struct spi_nor *nor, u8 opcode, const u8 *buf,
			 size_t len)
{
	struct rtd1395_sfc *sfc = nor->priv;
	u8 status;
	int ret;

	if (sfc->failed)
		return -EIO;
	/* Never modify protection, QE, address mode, OTP or security registers.
	 * Probe is read-only even if a future core tries to unlock the chip.
	 */
	if (!sfc->identified || len ||
	    (opcode != SPINOR_OP_WREN && opcode != SPINOR_OP_WRDI))
		return -EOPNOTSUPP;
	ret = sfc_command(sfc, opcode, 0);
	if (ret)
		return ret;
	(void)readb(sfc->window); /* Triggers the addressless command. */
	ret = sfc_status(sfc, &status);
	if (ret)
		return ret;
	if ((opcode == SPINOR_OP_WREN) != !!(status & SR_WEL))
		return -EACCES;
	return 0;
}

static ssize_t sfc_read(struct spi_nor *nor, loff_t from, size_t len, u8 *buf)
{
	struct rtd1395_sfc *sfc = nor->priv;
	size_t done = 0;
	u32 ctl = SFC_CTL_DATA | SFC_CTL_ADDR;
	int ret;

	if (sfc->failed)
		return -EIO;
	if (!sfc_range(sfc, from, len))
		return -EINVAL;
	if (nor->addr_nbytes != 3 || nor->read_proto != SNOR_PROTO_1_1_1)
		return -EOPNOTSUPP;
	if (nor->read_opcode == SPINOR_OP_RDSFDP ||
	    nor->read_opcode == SPINOR_OP_READ_FAST) {
		if (nor->read_dummy != 8)
			return -EOPNOTSUPP;
		ctl |= 1; /* One dummy byte, as in the BSP fast-read path. */
	} else if (nor->read_opcode != SPINOR_OP_READ || nor->read_dummy) {
		return -EOPNOTSUPP;
	}
	ret = sfc_command(sfc, nor->read_opcode, ctl);
	if (ret)
		return ret;
	/* Explicit 32-bit reads avoid unverified 64-bit bus transactions. */
	while (done < len && ((from + done) & 3)) {
		buf[done] = readb(sfc->window + from + done);
		done++;
	}
	while (len - done >= 4) {
		put_unaligned_le32(readl(sfc->window + from + done), buf + done);
		done += 4;
	}
	while (done < len) {
		buf[done] = readb(sfc->window + from + done);
		done++;
	}
	ret = sfc_read_mode(sfc);
	if (ret)
		return ret;
	return len;
}

static ssize_t sfc_write(struct spi_nor *nor, loff_t to, size_t len,
			 const u8 *buf)
{
	struct rtd1395_sfc *sfc = nor->priv;
	u8 status, actual;
	u32 wp;
	int ret, restore;

	if (sfc->failed)
		return -EIO;
	if (!sfc->identified || !len || !sfc_range(sfc, to, len))
		return -EINVAL;
	if (nor->program_opcode != SPINOR_OP_PP ||
	    nor->addr_nbytes != 3 || nor->write_proto != SNOR_PROTO_1_1_1)
		return -EOPNOTSUPP;
	ret = sfc_status(sfc, &status);
	if (ret)
		return ret;
	if ((status & (SR_WEL | SR_WIP)) != SR_WEL)
		return -EACCES;
	wp = readl(sfc->regs + SFC_WP);
	writel(0, sfc->regs + SFC_WP);
	ret = sfc_command(sfc, SPINOR_OP_PP, SFC_CTL_DATA | SFC_CTL_ADDR);
	if (!ret) {
		writeb(buf[0], sfc->window + to);
		ret = sfc_sync(sfc);
	}
	if (!ret)
		ret = sfc_wait_ready(sfc, SFC_PROGRAM_MS);
	/* Restore host WP even on failure; never clear chip protection bits. */
	writel(wp, sfc->regs + SFC_WP);
	restore = sfc_read_mode(sfc);
	if (ret || restore)
		return ret ? ret : restore;
	actual = readb(sfc->window + to);
	if (actual != buf[0])
		return -EIO;
	/* The core accepts short writes and issues WREN/polls for each chunk.
	 * A one-byte program cannot wrap a flash page, including its last byte.
	 */
	return 1;
}

static int sfc_erase(struct spi_nor *nor, loff_t offset)
{
	struct rtd1395_sfc *sfc = nor->priv;
	size_t size, i;
	u8 status;
	u32 wp;
	int ret, restore;

	if (sfc->failed)
		return -EIO;
	if (!sfc->identified || nor->addr_nbytes != 3 ||
	    nor->reg_proto != SNOR_PROTO_1_1_1)
		return -EOPNOTSUPP;
	switch (nor->erase_opcode) {
	case SPINOR_OP_BE_4K: size = SZ_4K; break;
	case SPINOR_OP_SE: size = SZ_64K; break;
	case 0x52: size = SZ_32K; break;
	default: return -EOPNOTSUPP;
	}
	if (!sfc_range(sfc, offset, size) || (offset & (size - 1)))
		return -EINVAL;
	ret = sfc_status(sfc, &status);
	if (ret)
		return ret;
	if ((status & (SR_WEL | SR_WIP)) != SR_WEL)
		return -EACCES;
	wp = readl(sfc->regs + SFC_WP);
	writel(0, sfc->regs + SFC_WP);
	ret = sfc_command(sfc, nor->erase_opcode, SFC_CTL_ADDR);
	if (!ret) {
		(void)readb(sfc->window + offset); /* Starts the addressed erase. */
		ret = sfc_wait_ready(sfc, SFC_ERASE_MS);
	}
	writel(wp, sfc->regs + SFC_WP);
	restore = sfc_read_mode(sfc);
	if (ret || restore)
		return ret ? ret : restore;
	for (i = 0; i < size; i++)
		if (readb(sfc->window + offset + i) != 0xff)
			return -EIO;
	return 0;
}

static const struct spi_nor_controller_ops sfc_ops = {
	.prepare = sfc_prepare,
	.unprepare = sfc_unprepare,
	.read_reg = sfc_read_reg,
	.write_reg = sfc_write_reg,
	.read = sfc_read,
	.write = sfc_write,
	.erase = sfc_erase,
};

static int rtd1395_sfc_probe(struct platform_device *pdev)
{
	static const char * const no_partitions[] = { NULL };
	const struct spi_nor_hwcaps hwcaps = {
		.mask = SNOR_HWCAPS_READ | SNOR_HWCAPS_PP,
	};
	struct device *dev = &pdev->dev;
	struct rtd1395_sfc *sfc;
	struct resource *res;
	u8 id[3];
	int ret;

	sfc = devm_kzalloc(dev, sizeof(*sfc), GFP_KERNEL);
	if (!sfc)
		return -ENOMEM;
	sfc->regs = devm_platform_get_and_ioremap_resource(pdev, 0, &res);
	if (IS_ERR(sfc->regs))
		return PTR_ERR(sfc->regs);
	if (resource_size(res) != 0x2c)
		return dev_err_probe(dev, -EINVAL, "invalid SFC register resource\n");
	sfc->window = devm_platform_get_and_ioremap_resource(pdev, 1, &res);
	if (IS_ERR(sfc->window))
		return PTR_ERR(sfc->window);
	sfc->window_size = resource_size(res);
	if (sfc->window_size != SZ_16M || readl(sfc->regs + SFC_OPCODE2))
		return dev_err_probe(dev, -EOPNOTSUPP, "requires a 16 MiB, 3-byte SFC window\n");
	sfc->sb2 = syscon_regmap_lookup_by_phandle(dev->of_node, "realtek,sb2");
	if (IS_ERR(sfc->sb2))
		return PTR_ERR(sfc->sb2);
	mutex_init(&sfc->lock);
	sfc->nor.dev = dev;
	sfc->nor.priv = sfc;
	sfc->nor.controller_ops = &sfc_ops;
	sfc->nor.reg_proto = SNOR_PROTO_1_1_1;
	sfc->nor.mtd.owner = THIS_MODULE;
	sfc->nor.mtd.name = "bpi-m4-boot-nor";
	spi_nor_set_flash_node(&sfc->nor, dev->of_node);
	platform_set_drvdata(pdev, sfc);
	ret = regmap_update_bits(sfc->sb2, SB2_MUXPAD5, BIT(0), BIT(0));
	if (ret)
		return ret;
	/* Same conservative timing as the pinned RTD1395 Linux probe. */
	writel(0x13, sfc->regs + SFC_SCK);
	writel(1, sfc->regs + SFC_POS_LATCH);
	writel(0x00090101, sfc->regs + SFC_CE);
	/* Bit 8 enables unbounded hardware polling/auto-program: leave it off. */
	writel(SPINOR_OP_RDSR, sfc->regs + SFC_WAIT_WR);
	writel(SPINOR_OP_WREN, sfc->regs + SFC_EN_WR);
	ret = sfc_wait_ready(sfc, SFC_READY_MS);
	if (ret)
		return ret;
	ret = sfc_read_reg(&sfc->nor, SPINOR_OP_RDID, id, sizeof(id));
	if (ret)
		return ret;
	if (id[0] != 0xef || id[1] != 0x40 || id[2] != 0x18)
		return dev_err_probe(dev, -ENODEV, "unsupported JEDEC ID %02x%02x%02x\n",
				     id[0], id[1], id[2]);
	memcpy(sfc->jedec_id, id, sizeof(id));
	ret = spi_nor_scan(&sfc->nor, NULL, &hwcaps);
	if (ret)
		return ret;
	if (sfc->nor.mtd.size != SZ_16M || sfc->nor.addr_nbytes != 3 ||
	    sfc->nor.mtd.erasesize != SZ_4K)
		return dev_err_probe(dev, -EOPNOTSUPP, "unsupported scanned NOR geometry\n");
	/* Whole-chip erase requests use bounded sector operations, not chip erase.
	 * The core selects sector opcodes from the detected SFDP/JEDEC map.
	 */
	sfc->nor.flags |= SNOR_F_NO_OP_CHIP_ERASE;
	sfc->identified = true;
	ret = mtd_device_parse_register(&sfc->nor.mtd, no_partitions, NULL, NULL, 0);
	if (ret)
		return ret;
	dev_info(dev, "JEDEC ef4018, %llu bytes, erase %u bytes, whole-chip MTD\n",
		 sfc->nor.mtd.size, sfc->nor.mtd.erasesize);
	return 0;
}

static ssize_t jedec_id_show(struct device *dev, struct device_attribute *attr,
			    char *buf)
{
	struct rtd1395_sfc *sfc = dev_get_drvdata(dev);

	return sysfs_emit(buf, "%02x%02x%02x\n", sfc->jedec_id[0],
			  sfc->jedec_id[1], sfc->jedec_id[2]);
}
static DEVICE_ATTR_RO(jedec_id);

static struct attribute *rtd1395_sfc_attrs[] = {
	&dev_attr_jedec_id.attr,
	NULL,
};
ATTRIBUTE_GROUPS(rtd1395_sfc);

static void rtd1395_sfc_remove(struct platform_device *pdev)
{
	struct rtd1395_sfc *sfc = platform_get_drvdata(pdev);

	mtd_device_unregister(&sfc->nor.mtd);
	sfc_read_mode(sfc);
}

static void rtd1395_sfc_shutdown(struct platform_device *pdev)
{
	struct rtd1395_sfc *sfc = platform_get_drvdata(pdev);

	mutex_lock(&sfc->lock);
	sfc_read_mode(sfc);
	mutex_unlock(&sfc->lock);
}

static const struct of_device_id rtd1395_sfc_match[] = {
	{ .compatible = "realtek,rtd1395-sfc" },
	{ }
};
MODULE_DEVICE_TABLE(of, rtd1395_sfc_match);

static struct platform_driver rtd1395_sfc_driver = {
	.probe = rtd1395_sfc_probe,
	.remove = rtd1395_sfc_remove,
	.shutdown = rtd1395_sfc_shutdown,
	.driver = {
		.name = "rtd1395-sfc",
		.of_match_table = rtd1395_sfc_match,
		.dev_groups = rtd1395_sfc_groups,
	},
};
module_platform_driver(rtd1395_sfc_driver);
MODULE_DESCRIPTION("RTD1395 boot NOR SFC using SPI-NOR and bounded PIO");
MODULE_AUTHOR("BPI-M4-COPR contributors");
MODULE_LICENSE("GPL");
