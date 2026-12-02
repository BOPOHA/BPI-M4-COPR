// SPDX-License-Identifier: GPL-2.0-or-later
/* RTD1395 ACPU entry code and exception vectors.
 * Adapted from BPI-SINOVOIP/BPI-M4-bsp, commit
 * 25f5b88ec4ba34029f964693dc34028b26e6c67c,
 * u-boot-rtk/image/rtd1395/src/{a_entry,exc_redirect,exc_dispatch,ros_bootvector}.S.
 * Store each instruction in big-endian order in reserved RAM.
 * The retained boot stub jumps to 0xa0002000 after the secure handoff.
 */
#ifndef BPI_M4_ACPU_START_H
#define BPI_M4_ACPU_START_H

static const u32 acpu_entry_words[] = {
    0x40106000, /* mfc0 s0, Status */
    0x3c118000, /* lui s1, 0x8000 */
    0x36310001, /* ori s1, s1, 1 */
    0x02118025, /* or s0, s0, s1 */
    0x3c11ffbf, /* lui s1, 0xffbf */
    0x3631ffff, /* ori s1, s1, 0xffff */
    0x02118024, /* and s0, s0, s1 */
    0x40906000, /* mtc0 s0, Status */
    0x3c108000, /* lui s0, 0x8000 */
    0x36101900, /* ori s0, s0, 0x1900 */
    0x40f01000, /* mtlxc0 s0, INTVEC */
    0x00000000, /* nop */
    0x3c1000ff, /* lui s0, 0x00ff */
    0x40f00000, /* mtlxc0 s0, ESTATUS */
    0x00000000, /* nop */
    0x3c12d801, /* lui s2, 0xd801 */
    0x3652a000, /* ori s2, s2, 0xa000 */
    0x3c108f90, /* lui s0, 0x8f90: verified firmware address */
    0x0200f809, /* jalr s0 */
    0xae400000, /* sw zero, 0(s2): release the hardware semaphore */
    0x1000ffff, /* b .: stop if firmware returns */
    0x00000000, /* nop */
};

static const u32 acpu_redirect_words[] = {
    0x08000040, 0, 0, 0, 0, /* j 0xa0000100 and firmware slots */
    0x1000ffff, 0, 0, 0, /* audio exception at 0x94 */
    0x1000ffff, 0, 0, 0, /* video exception at 0xa4 */
    0x1000ffff, 0, 0, 0, /* video exception at 0xb4 */
};

static const u32 acpu_dispatch_words[] = {
    0x401a7800, /* mfc0 k0, PRId */
    0x3c1b025a, 0x377bc601, /* audio CPU ID */
    0x175b0003, 0, /* bne k0, k1, video */
    0x08000025, 0, /* j 0xa0000094 */
    0x3c1b01a5, 0x377bc601, /* first video CPU ID */
    0x175b0003, 0, /* bne k0, k1, video2 */
    0x08000029, 0, /* j 0xa00000a4 */
    0x0800002d, 0, /* j 0xa00000b4 */
};

static const u32 acpu_vector_words[] = {
    0x08000020, 0, 0x08000020, 0, /* j 0xa0000080 */
    0x08000020, 0, 0x08000020, 0,
    0x08000020, 0, 0x08000020, 0,
    0x08000020, 0, 0x08000020, 0,
};
#endif
