"""Execute the source-defined MIPS entry and exception paths."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def program(name):
    source = (ROOT/'src/linux/media/acpu-start.h').read_text()
    body = re.search(r'\b'+name+r'\[\] = \{(.*?)\};', source, re.S)[1]
    body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
    return [int(word.strip(), 0) for word in body.split(',') if word.strip()]


class Mips:
    def __init__(self, pc, code, prid=0):
        self.pc = pc
        self.code = {pc+i*4: word for i, word in enumerate(code)}
        self.reg = [0]*32
        self.cp0 = {12: 0x00400000, 15: prid}
        self.ext = {}
        self.stores = []
        self.pending = None

    def step(self):
        word = self.code[self.pc]
        op = word >> 26
        rs, rt, rd = (word >> 21)&31, (word >> 16)&31, (word >> 11)&31
        imm = word & 0xffff
        signed = imm if imm < 0x8000 else imm-0x10000
        target = self.pending
        self.pending = None
        if op == 15:
            self.reg[rt] = imm << 16
        elif op == 13:
            self.reg[rt] = self.reg[rs] | imm
        elif op == 0 and word:
            fn = word & 63
            if fn == 37:
                self.reg[rd] = self.reg[rs] | self.reg[rt]
            elif fn == 36:
                self.reg[rd] = self.reg[rs] & self.reg[rt]
            elif fn == 9:
                self.reg[rd] = self.pc+8
                self.pending = self.reg[rs]
            else:
                raise AssertionError(hex(word))
        elif op == 16:
            if rs == 0:
                self.reg[rt] = self.cp0.get(rd, 0)
            elif rs == 4:
                self.cp0[rd] = self.reg[rt]
            elif rs == 7:
                self.ext[rd] = self.reg[rt]
            else:
                raise AssertionError(hex(word))
        elif op == 43:
            self.stores.append(((self.reg[rs]+signed)&0xffffffff, self.reg[rt]))
        elif op in (4, 5):
            equal = self.reg[rs] == self.reg[rt]
            if equal == (op == 4):
                self.pending = self.pc+4+signed*4
        elif op == 2:
            self.pending = ((self.pc+4)&0xf0000000) | ((word&0x3ffffff)<<2)
        elif word:
            raise AssertionError(hex(word))
        self.reg[0] = 0
        self.pc = target if target is not None else self.pc+4

    def leave(self):
        for _ in range(80):
            if self.pc not in self.code:
                return self.pc
            self.step()
        raise AssertionError('MIPS code did not leave its entry area')


class AcpuStartup(unittest.TestCase):
    def test_entry_prepares_cpu_and_releases_semaphore_before_firmware(self):
        cpu = Mips(0xa0002000, program('acpu_entry_words'))
        self.assertEqual(cpu.leave(), 0x8f900000)
        self.assertEqual(cpu.cp0[12], 0x80000001)
        self.assertEqual(cpu.ext[2], 0x80001900)
        self.assertEqual(cpu.ext[0], 0x00ff0000)
        self.assertEqual(cpu.stores, [(0xd801a000, 0)])
        self.assertEqual(cpu.reg[31], 0xa0002050)

    def test_exception_vectors_route_each_remote_cpu(self):
        vectors = program('acpu_vector_words')
        self.assertEqual(len(vectors), 16)
        for offset in range(0, 64, 8):
            cpu = Mips(0xa0001900+offset, vectors[offset//4:])
            self.assertEqual(cpu.leave(), 0xa0000080)
        cpu = Mips(0xa0000080, program('acpu_redirect_words'))
        self.assertEqual(cpu.leave(), 0xa0000100)
        for prid, target in ((0x025ac601, 0xa0000094),
                             (0x01a5c601, 0xa00000a4),
                             (0x01a6c601, 0xa00000b4)):
            cpu = Mips(0xa0000100, program('acpu_dispatch_words'), prid)
            self.assertEqual(cpu.leave(), target)

    def test_board_patch_accepts_the_kernel_source_dts(self):
        relative = 'arch/arm64/boot/dts/realtek/bpi-m4-fc.dts'
        patch = (ROOT/'patches/linux/40-board-integration.patch').read_text()
        marker = '--- a/'+relative
        patch = marker+patch.split(marker, 1)[1]
        with tempfile.TemporaryDirectory() as directory:
            board = Path(directory)/relative
            board.parent.mkdir(parents=True)
            board.write_bytes((ROOT/'src/linux/board.dts').read_bytes())
            subprocess.run(['patch', '--batch', '--fuzz=0', '-p1'],
                           cwd=directory, input=patch, text=True, check=True,
                           stdout=subprocess.DEVNULL)
            self.assertIn('fc_audio_fw:', board.read_text())

    def test_code_fits_each_reserved_slot(self):
        for name, capacity in (('acpu_redirect_words', 0x80),
                               ('acpu_dispatch_words', 0x1400),
                               ('acpu_vector_words', 0x700),
                               ('acpu_entry_words', 0x1000)):
            words = program(name)
            self.assertLessEqual(len(words)*4, capacity)
            self.assertTrue(all(0 <= word <= 0xffffffff for word in words))

    def test_rom_jump_is_armed_only_after_valid_code_readback(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            shutil.copytree(ROOT/'src/linux/peripherals/drivers/sound', work/'sound')
            subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i',
                            ROOT/'src/linux/media/firmware-display.patch'],
                           cwd=work, check=True, stdout=subprocess.DEVNULL)
            source = (work/'sound/realtek-rtd129x-acpu/acpu-rpc.c').read_text()
            actual = source[source.index('#include "acpu-md.h"'):
                            source.index('/* Explicit Linux startup:')]
            actual = actual.replace('#include "acpu-md.h"',
                                    (ROOT/'src/linux/media/acpu-md.h').read_text())
            header = (ROOT/'src/linux/media/acpu-start.h').read_text()
            harness = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
typedef uint32_t __be32;
typedef uint64_t dma_addr_t;
#define __iomem
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define cpu_to_be32(x) __builtin_bswap32(x)
#define be32_to_cpu(x) __builtin_bswap32(x)
#define BIT(x) (1u << (x))
#define U32_MAX UINT32_MAX
#define IS_ERR(p) ((intptr_t)(p) < 0)
#define PTR_ERR(p) ((int)(intptr_t)(p))
#define IORESOURCE_MEM 1
#define GFP_KERNEL 0
#define DMA_BIT_MASK(x) UINT32_MAX
#define THIS_MODULE 0
#define dev_info(...) ((void)0)
#define dev_err(...) ((void)0)
#define dev_err_probe(device, error, ...) (error)
struct resource { uintptr_t start, end; unsigned long flags; const char *name; };
struct device { void *of_node; };
struct platform_device { struct device dev; };
struct clk { int unused; };
struct rtd_acpu { struct device *dev; bool resources_retained; };
struct regmap { u32 value; };
static struct resource reserved = {0, 0x2fff}, md_resource = {0x9800b000, 0x9800b01f};
static struct regmap iso, crt;
static struct clk clock;
static unsigned char ddr[0x3000], buffer[4096];
static u32 regs[9];
static int region_error, lookup_error, map_error, corrupt_ram, write_error, read_error, corrupt_jump;
static int md_busy, md_timeout, md_status_error, bad_pointer, stop_error, allocation_error, bad_dma, reset_error, clock_error;
static int missing_completion, fifo_stuck, dma_no_data, counter_map_error;
static unsigned int writes, reads, io_writes, transfers, pins;
#define resource_size(r) ((r)->end - (r)->start + 1)
static void dma_wmb(void) {}
static void dma_rmb(void) {}
static void __module_get(void *module) { ++pins; }
static int acpu_region(struct rtd_acpu *acpu, const char *name, struct resource *r) {
 assert(!strcmp(name, "vectors")); *r = reserved; return region_error;
}
static struct regmap *syscon_regmap_lookup_by_phandle(void *node, const char *name) {
 assert(!strcmp(name, "realtek,iso")); return lookup_error ? (void *)(intptr_t)-ENODEV : &iso;
}
static struct platform_device *to_platform_device(struct device *dev) { return (void *)dev; }
static struct resource *platform_get_resource(struct platform_device *pdev, int type, unsigned int index) {
 assert(type == IORESOURCE_MEM && index == 1); return &md_resource;
}
static void *devm_ioremap_resource(struct device *dev, struct resource *res) {
 if (res == &md_resource) return map_error ? (void *)(intptr_t)-EBUSY : regs;
 assert(res->start == 0x9800b020 && res->end == 0x9800b023 && res->flags == IORESOURCE_MEM);
 return counter_map_error ? (void *)(intptr_t)-EBUSY : regs+8;
}
static struct clk *devm_clk_get(struct device *dev, const char *name) {
 assert(!strcmp(name, "md")); return &clock;
}
static int clk_prepare_enable(struct clk *c) { return clock_error ? -EIO : 0; }
static void clk_disable_unprepare(struct clk *c) {}
static int devm_add_action_or_reset(struct device *dev, void (*action)(void *), void *data) { return 0; }
static int dma_set_mask_and_coherent(struct device *dev, uint64_t mask) { assert(mask == UINT32_MAX); return 0; }
static void *dmam_alloc_coherent(struct device *dev, size_t size, dma_addr_t *address, int flags) {
 assert(size <= sizeof(buffer)); *address = bad_dma ? UINT32_MAX-100 : 0x100000; return allocation_error ? 0 : buffer;
}
static int regmap_write(struct regmap *map, unsigned int reg, u32 value) {
 assert(map == &iso && reg == 0x1c && value == 0xa0002000);
 ++writes; if (write_error) return -EACCES; map->value = value; return 0;
}
static int regmap_read(struct regmap *map, unsigned int reg, unsigned int *value) {
 if (map == &crt) { assert(reg == 0); *value = reset_error ? 0 : BIT(26); return 0; }
 assert(map == &iso && reg == 0x1c);
 ++reads; if (read_error) return -EACCES; *value = map->value ^ (corrupt_jump ? 1 : 0); return 0;
}
static int regmap_update_bits(struct regmap *map, unsigned int reg, u32 mask, u32 value) {
 assert(map == &crt && reg == 0 && mask == BIT(26) && value == BIT(26)); return 0;
}
static void *dma_pointer(u32 address, u32 bytes) {
 if (address < sizeof(ddr)) { assert(address+bytes <= sizeof(ddr)); return ddr+address; }
 assert(address >= 0x100000 && address+bytes <= 0x100000+sizeof(buffer)); return buffer+address-0x100000;
}
static u32 readl(void *address) { u32 value; memcpy(&value,address,4); return value; }
static void writel(u32 value, void *address) {
 uintptr_t offset=(unsigned char *)address-(unsigned char *)regs;
 assert(offset <= 0x18 && !(offset & 3)); ++io_writes;
 if (offset == 4) { regs[1] &= ~value; return; }
 if (offset != 0) { memcpy(address,&value,4); return; }
 if (value == 6) { if (!stop_error) regs[0] &= ~6u; return; }
 assert(value == 7); regs[0] |= 6;
 if (md_timeout) return;
 if (md_status_error) { regs[1] |= 2; return; }
 for (u32 q=regs[3]; q<regs[6]; q+=16) {
  u32 *cmd=dma_pointer(q,16);
  assert(cmd[0] == 5 && cmd[3] && cmd[3] <= 256);
  if (!dma_no_data) memcpy(dma_pointer(cmd[1],cmd[3]),dma_pointer(cmd[2],cmd[3]),cmd[3]);
  ++transfers; if (!missing_completion) regs[8] = (regs[8]+1) & 0xffff;
 }
 if (corrupt_ram) buffer[256] ^= 1;
 regs[7] = fifo_stuck ? 1 : 0;
 regs[5] = bad_pointer ? regs[6]-16 : regs[6]; regs[0] |= BIT(3);
}
#define read_poll_timeout(op, val, condition, sleep_us, timeout_us, sleep_before, address) \
 ({ val=op(address); (condition) ? 0 : -ETIMEDOUT; })
'''
            cases = r'''
static void reset_all(struct rtd_acpu *acpu) {
 memset(ddr,0,sizeof(ddr)); memset(buffer,0,sizeof(buffer)); memset(regs,0,sizeof(regs));
 iso.value=writes=reads=io_writes=transfers=pins=0; acpu->resources_retained=false;
 reserved=(struct resource){0,0x2fff}; md_resource=(struct resource){0x9800b000,0x9800b01f};
 region_error=lookup_error=map_error=corrupt_ram=write_error=read_error=corrupt_jump=0;
 md_busy=md_timeout=md_status_error=bad_pointer=stop_error=allocation_error=bad_dma=reset_error=clock_error=0;
 missing_completion=fifo_stuck=dma_no_data=counter_map_error=0;
}
int main(void) {
 struct platform_device pdev={0}; struct rtd_acpu acpu={&pdev.dev}; struct acpu_md md;
 reset_all(&acpu);
 assert(acpu_prepare_entry(&acpu,&crt) == 0);
 assert(writes == 1 && reads == 1 && iso.value == 0xa0002000);
 assert(ddr[0x2000] == 0x40 && ddr[0x2001] == 0x10 && ddr[0x2002] == 0x60 && ddr[0x2003] == 0);
 assert(transfers == 9 && pins == 1 && acpu.resources_retained);
 for (int fault=0; fault<16; ++fault) {
  reset_all(&acpu);
  if (fault == 0) region_error=-ENOENT;
  if (fault == 1) reserved.end=0x1fff;
  if (fault == 2) lookup_error=1;
  if (fault == 3) map_error=1;
  if (fault == 4) clock_error=1;
  if (fault == 5) reset_error=1;
  if (fault == 6) regs[0]=BIT(1);
  if (fault == 7) allocation_error=1;
  if (fault == 8) bad_dma=1;
  if (fault == 9) md_timeout=1;
  if (fault == 10) md_status_error=1;
  if (fault == 11) bad_pointer=1;
  if (fault == 12) stop_error=1;
  if (fault == 13) corrupt_ram=1;
  if (fault == 14) write_error=1;
  if (fault == 15) corrupt_jump=1;
  assert(acpu_prepare_entry(&acpu,&crt) < 0);
  if (fault <= 13) assert(writes == 0 && iso.value == 0);
  if (fault <= 8) assert(transfers == 0 && pins == 0 && !acpu.resources_retained);
  if (fault >= 9) assert(pins == 1 && acpu.resources_retained);
 }
 /* A consumed queue does not prove that its copy completed. */
 reset_all(&acpu); missing_completion=1;
 assert(acpu_prepare_entry(&acpu,&crt) == -ETIMEDOUT);
 assert(writes == 0 && transfers == 1 && pins == 1);
 assert(ddr[0x80] == 0);
 reset_all(&acpu); fifo_stuck=1;
 assert(acpu_prepare_entry(&acpu,&crt) == -ETIMEDOUT && writes == 0);
 reset_all(&acpu); dma_no_data=1;
 assert(acpu_prepare_entry(&acpu,&crt) == -EIO && writes == 0);
 assert(transfers == 1 && ddr[0x80] == 0);
 reset_all(&acpu); counter_map_error=1;
 assert(acpu_prepare_entry(&acpu,&crt) == -EBUSY && pins == 0);
 /* The completed counter wraps at 16 bits. */
 reset_all(&acpu); regs[8]=0xffff;
 assert(acpu_prepare_entry(&acpu,&crt) == 0 && regs[8] == 8);
 reset_all(&acpu); assert(acpu_md_prepare(&acpu,&crt,&md) == 0);
 assert(acpu_write_code(&acpu,&md,0x2000,acpu_entry_words,0) == -EINVAL);
 assert(acpu_write_code(&acpu,&md,0x2000,acpu_entry_words,65) == -EINVAL);
 assert(acpu_write_code(&acpu,&md,0x20,acpu_entry_words,1) == -EINVAL);
 assert(acpu_write_code(&acpu,&md,0x2001,acpu_entry_words,1) == -EINVAL);
 assert(acpu_write_code(&acpu,&md,0x2ffc,acpu_entry_words,2) == -EINVAL);
 assert(io_writes == 0 && pins == 0);
 return 0;
}
'''
            c = work/'rom-test.c'
            c.write_text(harness+header+actual+cases)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-o', work/'rom-test', c], check=True)
            subprocess.run([work/'rom-test'], check=True)
