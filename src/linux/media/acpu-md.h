// SPDX-License-Identifier: GPL-2.0-or-later
/* RTD1395 MD copies reach DDR below the ARM boot ROM mapping.
 * Protocol reference: pinned BPI-SINOVOIP md.c and md_reg.h.
 * Check RAM copies before writing reserved ACPU instructions.
 */
#ifndef BPI_M4_ACPU_MD_H
#define BPI_M4_ACPU_MD_H

#define ACPU_MD_DATA_BYTES 256
#define ACPU_MD_QUEUE_OFFSET (2 * ACPU_MD_DATA_BYTES)
#define ACPU_MD_BYTES (ACPU_MD_QUEUE_OFFSET + 32)
#define ACPU_MD_ERROR 0x26

struct acpu_md {
	void __iomem *regs;
	void __iomem *counter;
	void *buffer;
	dma_addr_t dma;
};

static void acpu_md_clock_disable(void *clock)
{
	clk_disable_unprepare(clock);
}

static int acpu_md_prepare(struct rtd_acpu *acpu, struct regmap *crt,
			   struct acpu_md *md)
{
	struct platform_device *pdev = to_platform_device(acpu->dev);
	struct resource *res;
	/* Media 23 maps the queue registers. Claim the adjacent counter too. */
	struct resource counter = { .start = 0x9800b020, .end = 0x9800b023,
		.flags = IORESOURCE_MEM, .name = "acpu-md-counter" };
	struct clk *clock;
	unsigned int reset;
	int ret;

	res = platform_get_resource(pdev, IORESOURCE_MEM, 1);
	if (!res || res->start != 0x9800b000 || resource_size(res) != 0x20)
		return -EINVAL;
	md->regs = devm_ioremap_resource(acpu->dev, res);
	if (IS_ERR(md->regs)) return PTR_ERR(md->regs);
	md->counter = devm_ioremap_resource(acpu->dev, &counter);
	if (IS_ERR(md->counter)) return PTR_ERR(md->counter);
	clock = devm_clk_get(acpu->dev, "md");
	if (IS_ERR(clock)) return PTR_ERR(clock);
	ret = clk_prepare_enable(clock);
	if (ret) return ret;
	ret = devm_add_action_or_reset(acpu->dev, acpu_md_clock_disable, clock);
	if (ret) return ret;
	ret = regmap_update_bits(crt, 0x0, BIT(26), BIT(26));
	if (ret) return ret;
	ret = regmap_read(crt, 0x0, &reset);
	if (ret || !(reset & BIT(26))) return ret ?: -EIO;
	/* Do not replace a queue which another user started. */
	if (readl(md->regs) & BIT(1)) return -EBUSY;
	ret = dma_set_mask_and_coherent(acpu->dev, DMA_BIT_MASK(32));
	if (ret) return ret;
	md->buffer = dmam_alloc_coherent(acpu->dev, ACPU_MD_BYTES, &md->dma, GFP_KERNEL);
	if (!md->buffer) return -ENOMEM;
	if (md->dma > U32_MAX - ACPU_MD_BYTES || (md->dma & 15)) return -ERANGE;
	return 0;
}

static int acpu_md_copy(struct rtd_acpu *acpu, struct acpu_md *md,
			u32 destination, u32 source, size_t bytes)
{
	u32 *queue = md->buffer + ACPU_MD_QUEUE_OFFSET;
	u32 address = md->dma + ACPU_MD_QUEUE_OFFSET;
	u32 end = address + 16, control, status, before, completed, fifo;
	int ret;

	if (readl(md->regs) & BIT(1)) return -EBUSY;
	/* One native little-endian command. Payload byte order is unchanged. */
	queue[0] = 5; queue[1] = destination; queue[2] = source; queue[3] = bytes;
	dma_wmb();
	writel(6, md->regs);
	if (readl(md->regs) & BIT(1)) return -EIO;
	writel(0x3e, md->regs + 4);
	writel(address, md->regs + 0xc);
	writel(end + 16, md->regs + 0x10);
	writel(address, md->regs + 0x14);
	writel(end, md->regs + 0x18);
	before = readl(md->counter) & 0xffff;
	/* A timeout does not prove that DMA stopped. Keep all resources. */
	if (!acpu->resources_retained) {
		__module_get(THIS_MODULE);
		acpu->resources_retained = true;
	}
	writel(7, md->regs);
	ret = read_poll_timeout(readl, control,
		((control & BIT(3)) && readl(md->regs + 0x14) == end &&
		 !(readl(md->regs + 0x1c) & 0x1f) &&
		 (((readl(md->counter) - before) & 0xffff) == 1)) ||
		(readl(md->regs + 4) & ACPU_MD_ERROR),
		10, 100000, false, md->regs);
	status = readl(md->regs + 4);
	completed = (readl(md->counter) - before) & 0xffff;
	fifo = readl(md->regs + 0x1c) & 0x1f;
	if (ret || (status & ACPU_MD_ERROR) || completed != 1 || fifo ||
	    readl(md->regs + 0x14) != end) {
		dev_err(acpu->dev, "MD copy failed: src=%08x dst=%08x control=%08x status=%08x completed=%u fifo=%u\n",
			source, destination, control, status, completed, fifo);
		return ret ?: -EIO;
	}
	writel(6, md->regs);
	if (readl(md->regs) & BIT(1)) return -EIO;
	dma_rmb();
	return 0;
}

static int acpu_md_selftest(struct rtd_acpu *acpu, struct acpu_md *md)
{
	u32 *data = md->buffer;
	u32 *verify = md->buffer + ACPU_MD_DATA_BYTES;
	size_t i;
	int ret;

	for (i = 0; i < ACPU_MD_DATA_BYTES / sizeof(*data); i++)
		data[i] = 0x13579bdf ^ (u32)i * 0x01020408;
	memset(verify, 0, ACPU_MD_DATA_BYTES);
	ret = acpu_md_copy(acpu, md, md->dma + ACPU_MD_DATA_BYTES,
			   md->dma, ACPU_MD_DATA_BYTES);
	if (ret) return ret;
	for (i = 0; i < ACPU_MD_DATA_BYTES / sizeof(*data); i++) {
		if (verify[i] == data[i]) continue;
		dev_err(acpu->dev, "MD RAM check failed: word=%zu expected=%08x actual=%08x\n",
			i, data[i], verify[i]);
		return -EIO;
	}
	dev_info(acpu->dev, "MD RAM copy and completion check passed\n");
	return 0;
}

static int acpu_write_code(struct rtd_acpu *acpu, struct acpu_md *md,
			   u32 offset, const u32 *words, size_t count)
{
	__be32 *data = md->buffer;
	__be32 *verify = md->buffer + ACPU_MD_DATA_BYTES;
	size_t bytes, i;
	int ret;

	if (!count || count > ACPU_MD_DATA_BYTES / sizeof(*words) ||
	    offset < 0x80 || (offset & 3)) return -EINVAL;
	bytes = count * sizeof(*words);
	if (offset > 0x3000 - bytes) return -EINVAL;
	for (i = 0; i < count; i++) data[i] = cpu_to_be32(words[i]);
	memset(verify, 0, bytes);
	/* Finish the write before submitting its separate readback command. */
	ret = acpu_md_copy(acpu, md, offset, md->dma, bytes);
	if (ret) return ret;
	ret = acpu_md_copy(acpu, md, md->dma + ACPU_MD_DATA_BYTES, offset, bytes);
	if (ret) return ret;
	for (i = 0; i < count; i++) {
		if (be32_to_cpu(verify[i]) == words[i]) continue;
		dev_err(acpu->dev, "ACPU code mismatch at %x: expected=%08x actual=%08x\n",
			offset + (u32)i * 4, words[i], be32_to_cpu(verify[i]));
		return -EIO;
	}
	return 0;
}
#endif
