// SPDX-License-Identifier: GPL-2.0-or-later
/* Copy and verify ACPU instructions through the MIPS uncached DDR mapping.
 * Keep this program in reserved firmware RAM until Linux acknowledges it.
 */
#ifndef BPI_M4_ACPU_BOOTSTRAP_H
#define BPI_M4_ACPU_BOOTSTRAP_H

#define ACPU_BOOT_ADDRESS 0x0fdfe000
#define ACPU_BOOT_STATUS 0x1000
#define ACPU_BOOT_ACK 0x1004
#define ACPU_BOOT_STEP 0x1008
#define ACPU_BOOT_STARTED 0x53544152
#define ACPU_BOOT_DONE 0x4d495053
#define ACPU_BOOT_FAILED 0x4641494c
#define ACPU_BOOT_WORDS 128

/* The vendor RAM entry jumps to the checked program at 0xafdfe000. */
static const u32 acpu_boot_jump_words[] = {
 0x3c08afdf, 0x3508e000, 0x01000008, 0,
};

struct acpu_boot_slot {
 u32 destination, source;
 const u32 *words;
 size_t count;
};
static const struct acpu_boot_slot acpu_boot_slots[] = {
 {0x80, 0x400, acpu_redirect_words, ARRAY_SIZE(acpu_redirect_words)},
 {0x100, 0x500, acpu_dispatch_words, ARRAY_SIZE(acpu_dispatch_words)},
 {0x1900, 0x600, acpu_vector_words, ARRAY_SIZE(acpu_vector_words)},
 {0x2000, 0x700, acpu_entry_words, ARRAY_SIZE(acpu_entry_words)},
};

static size_t acpu_boot_program(u32 *code)
{
 size_t n = 0, i, branches[ARRAY_SIZE(acpu_boot_slots)], fail, loop;
 /* Publish START before accessing the low DDR instruction area. */
 code[n++] = 0x3c08afdf;
 code[n++] = 0x3508f000;
 code[n++] = 0x3c0b5354;
 code[n++] = 0x356b4152;
 code[n++] = 0xad0b0000;
 /* Use uncached readback and a load delay. Keep the vendor load delay. */
 code[n++] = 0x8d0c0000;
 code[n++] = 0;
 code[n++] = 0x01006825; /* t5 = status address. */
 code[n++] = 0x340e0001;
 code[n++] = 0xadae0008; /* Step 1: high RAM readback completed. */
 for (i = 0; i < ARRAY_SIZE(acpu_boot_slots); i++) {
  u32 source = (ACPU_BOOT_ADDRESS + acpu_boot_slots[i].source) | 0xa0000000;
  /* t0 = source, t1 = destination, t2 = bytes. */
  code[n++] = 0x3c080000 | (source >> 16);
  code[n++] = 0x35080000 | (source & 0xffff);
  code[n++] = 0x3c09a000;
  code[n++] = 0x35290000 | acpu_boot_slots[i].destination;
  code[n++] = 0x340a0000 | acpu_boot_slots[i].count * 4;
  /* Record the destination, then copy and read it through KSEG1.
   * Keep a delay instruction after each load before using its value.
   */
  loop = n;
  code[n++] = 0xada90008; /* current destination to status + 8 */
  code[n++] = 0x8d0b0000;
  code[n++] = 0;
  code[n++] = 0xad2b0000;
  code[n++] = 0x8d2c0000;
  code[n++] = 0;
  branches[i] = n;
  code[n++] = 0x156c0000;
  code[n++] = 0;
  code[n++] = 0x25080004;
  code[n++] = 0x25290004;
  code[n++] = 0x254afffc;
  code[n] = 0x15400000 | ((u32)(loop - n - 1) & 0xffff);
  n++;
  code[n++] = 0;
 }
 /* t0 = status; publish DONE, then wait for the Linux acknowledgement. */
 code[n++] = 0x3c08afdf;
 code[n++] = 0x3508f000;
 code[n++] = 0x3c0b4d49;
 code[n++] = 0x356b5053;
 code[n++] = 0xad0b0000;
 code[n++] = 0x8d0c0000;
 code[n++] = 0;
 code[n++] = 0x8d0c0004;
 code[n++] = 0;
 code[n++] = 0x156cfffd;
 code[n++] = 0;
 code[n++] = 0x3c08a000;
 code[n++] = 0x35082000;
 code[n++] = 0x01000008; /* jr t0; nop. */
 code[n++] = 0;
 fail = n;
 /* Publish FAILED and stop. Do not enter firmware after a bad copy. */
 code[n++] = 0x3c08afdf;
 code[n++] = 0x3508f000;
 code[n++] = 0x3c0b4641;
 code[n++] = 0x356b494c;
 code[n++] = 0xad0b0000;
 code[n++] = 0x8d0c0000;
 code[n++] = 0;
 code[n++] = 0x1000ffff;
 code[n++] = 0;
 for (i = 0; i < ARRAY_SIZE(branches); i++)
  code[branches[i]] |= (u32)(fail - branches[i] - 1) & 0xffff;
 return n;
}
#endif
