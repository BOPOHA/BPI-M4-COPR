"""Execute the source-defined MIPS entry and exception paths."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def program(name):
    source = (ROOT/'src/linux/media/acpu-start.h').read_text() + (ROOT/'src/linux/media/acpu-bootstrap.h').read_text()
    body = re.search(r'\b'+name+r'\[\] = \{(.*?)\};', source, re.S)[1]
    body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
    return [int(word.strip(), 0) for word in body.split(',') if word.strip()]


class Mips:
    def __init__(self, pc, code, prid=0, load_delay=False):
        self.pc = pc
        self.code = {pc+i*4: word for i, word in enumerate(code)}
        self.reg = [0]*32
        self.cp0 = {12: 0x00400000, 15: prid}
        self.ext = {}
        self.stores = []
        self.memory = {}
        self.bad_store = False
        self.pending = None
        self.load_delay = load_delay
        self.loaded = None

    def step(self):
        loaded = self.loaded
        self.loaded = None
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
            elif fn == 15:
                pass
            elif fn == 8:
                self.pending = self.reg[rs]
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
        elif op == 9:
            self.reg[rt] = (self.reg[rs]+signed)&0xffffffff
        elif op == 35:
            value = self.memory.get((self.reg[rs]+signed)&0xffffffff, 0)
            if self.load_delay:
                self.loaded = (rt, value)
            else:
                self.reg[rt] = value
        elif op == 43:
            address = (self.reg[rs]+signed)&0xffffffff
            self.stores.append((address, self.reg[rt]))
            self.memory[address] = self.reg[rt] ^ (1 if self.bad_store and address < 0xa0003000 else 0)
        elif op in (4, 5):
            equal = self.reg[rs] == self.reg[rt]
            if equal == (op == 4):
                self.pending = self.pc+4+signed*4
        elif op == 2:
            self.pending = ((self.pc+4)&0xf0000000) | ((word&0x3ffffff)<<2)
        elif word:
            raise AssertionError(hex(word))
        if loaded is not None:
            self.reg[loaded[0]] = loaded[1]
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

    def test_md_ram_copy_requires_completion_and_correct_data(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            shutil.copytree(ROOT/'src/linux/peripherals/drivers/sound', work/'sound')
            subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i',
                            ROOT/'src/linux/media/firmware-display.patch'],
                           cwd=work, check=True, stdout=subprocess.DEVNULL)
            source = (work/'sound/realtek-rtd129x-acpu/acpu-rpc.c').read_text()
            actual = (ROOT/'src/linux/media/acpu-md.h').read_text()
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
#define DMA_BIT_MASK(x) ((1ull << (x))-1)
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
static int md_timeout, md_status_error, bad_pointer, stop_error, allocation_error, bad_dma, reset_error, clock_error;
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
static int dma_set_mask_and_coherent(struct device *dev, uint64_t mask) { assert(mask == 0x7fffffff); return 0; }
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
 memset(buffer,0,sizeof(buffer)); memset(regs,0,sizeof(regs));
 transfers=pins=io_writes=0; acpu->resources_retained=false;
 map_error=corrupt_ram=md_timeout=md_status_error=bad_pointer=stop_error=allocation_error=bad_dma=reset_error=clock_error=0;
 missing_completion=fifo_stuck=dma_no_data=counter_map_error=0;
}
int main(void) {
 struct platform_device pdev={0}; struct rtd_acpu acpu={&pdev.dev}; struct acpu_md md;
 reset_all(&acpu);
 assert(acpu_md_prepare(&acpu,&crt,&md) == 0 && acpu_md_selftest(&acpu,&md) == 0);
 assert(transfers == 1 && pins == 1 && acpu.resources_retained);
 for (int fault=0; fault<13; ++fault) {
  reset_all(&acpu);
  if (fault == 0) map_error=1;
  if (fault == 1) clock_error=1;
  if (fault == 2) reset_error=1;
  if (fault == 3) regs[0]=BIT(1);
  if (fault == 4) allocation_error=1;
  if (fault == 5) bad_dma=1;
  if (fault == 6) counter_map_error=1;
  if (fault == 7) md_timeout=1;
  if (fault == 8) md_status_error=1;
  if (fault == 9) bad_pointer=1;
  if (fault == 10) stop_error=1;
  if (fault == 11) corrupt_ram=1;
  if (fault == 12) dma_no_data=1;
  int ret=acpu_md_prepare(&acpu,&crt,&md);
  if (!ret) ret=acpu_md_selftest(&acpu,&md);
  assert(ret < 0);
  if (fault <= 6) assert(pins == 0 && transfers == 0);
  else assert(pins == 1 && acpu.resources_retained);
 }
 reset_all(&acpu); missing_completion=1;
 assert(acpu_md_prepare(&acpu,&crt,&md) == 0 && acpu_md_selftest(&acpu,&md) == -ETIMEDOUT);
 reset_all(&acpu); fifo_stuck=1;
 assert(acpu_md_prepare(&acpu,&crt,&md) == 0 && acpu_md_selftest(&acpu,&md) == -ETIMEDOUT);
 reset_all(&acpu); regs[8]=0xffff;
 assert(acpu_md_prepare(&acpu,&crt,&md) == 0 && acpu_md_selftest(&acpu,&md) == 0);
 assert(regs[8] == 0);
 return 0;
}
'''
            c = work/'rom-test.c'
            c.write_text(harness+actual+cases)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', '-o', work/'rom-test', c], check=True)
            subprocess.run([work/'rom-test'], check=True)

    def test_fixed_vendor_entry_reaches_the_checked_startup_program(self):
        cpu = Mips(0xa0002000, program('acpu_boot_jump_words'))
        self.assertEqual(cpu.leave(), 0xafdfe000)
        self.assertLessEqual(len(program('acpu_boot_jump_words'))*4, 0x1000)

    def test_mips_bootstrap_verifies_copies_and_waits_for_linux(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            c = work/'bootstrap.c'
            c.write_text('#include <stdint.h>\n#include <stddef.h>\n#include <stdio.h>\n'
                         'typedef uint32_t u32;\n#define ARRAY_SIZE(a) (sizeof(a)/sizeof(a[0]))\n'
                         +(ROOT/'src/linux/media/acpu-start.h').read_text()
                         +(ROOT/'src/linux/media/acpu-bootstrap.h').read_text()
                         +'int main(void) { u32 words[128]; size_t n=acpu_boot_program(words); (void)acpu_boot_jump_words; '
                         'for(size_t i=0;i<n;i++) printf("%08x\\n",words[i]); return 0; }\n')
            subprocess.run(['cc','-Wall','-Werror','-o',work/'bootstrap',c],check=True)
            result = subprocess.check_output([work/'bootstrap'],text=True)
            words = [int(line,16) for line in result.splitlines()]
            self.assertLessEqual(len(words),128)
            for corrupt in (False,True):
                cpu = Mips(0xafdfe000,words,load_delay=True)
                cpu.bad_store = corrupt
                for source, name in ((0x400,'acpu_redirect_words'),(0x500,'acpu_dispatch_words'),
                                     (0x600,'acpu_vector_words'),(0x700,'acpu_entry_words')):
                    for i,word in enumerate(program(name)):
                        cpu.memory[0xafdfe000+source+i*4]=word
                for _ in range(5000):
                    cpu.step()
                    if cpu.memory.get(0xafdff000) in (0x4641494c,0x4d495053): break
                self.assertEqual(cpu.memory.get(0xafdff000),0x4641494c if corrupt else 0x4d495053)
                self.assertEqual(cpu.memory.get(0xafdff008),0xa0000080 if corrupt else 0xa0002054)
                for _ in range(30): cpu.step()
                self.assertIn(cpu.pc,cpu.code)
                cpu.memory[0xafdff004]=0x4d495053
                for _ in range(30):
                    if cpu.pc not in cpu.code: break
                    cpu.step()
                if corrupt:
                    self.assertIn(cpu.pc,cpu.code)
                else:
                    self.assertEqual(cpu.pc,0xa0002000)
                    for dest,name in ((0x80,'acpu_redirect_words'),(0x100,'acpu_dispatch_words'),
                                      (0x1900,'acpu_vector_words'),(0x2000,'acpu_entry_words')):
                        self.assertEqual([cpu.memory[0xa0000000+dest+i*4] for i in range(len(program(name)))],program(name))

    def test_vendor_clock_startup_preserves_reset_and_stops_on_clock_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            shutil.copytree(ROOT/'src/linux/peripherals/drivers/sound', work/'sound')
            subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',
                            ROOT/'src/linux/media/firmware-display.patch'],
                           cwd=work,check=True,stdout=subprocess.DEVNULL)
            source = (work/'sound/realtek-rtd129x-acpu/acpu-rpc.c').read_text()
            actual = source[source.index('static int acpu_release_clock('):source.index('/* Explicit Linux startup:')]
            harness = r'''
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#define BIT(n) (1u << (n))
#define dev_info(...) ((void)0)
#define dev_err_probe(dev, error, ...) (error)
struct rtd_acpu { void *dev; };
struct regmap { uint32_t reset, clock; };
static int read_fail, write_fail, drop_clock, reads, writes;
static int regmap_read(struct regmap *map, unsigned int offset, unsigned int *value) {
 if (reads++ == read_fail) return -EACCES;
 assert(offset == 0x10);
 *value = map->clock; return 0;
}
static int regmap_update_bits(struct regmap *map, unsigned int offset, unsigned int mask, unsigned int value) {
 if (writes++ == write_fail) return -EACCES;
 assert(offset == 0x10 && mask == BIT(4) && value == BIT(4));
 if (!drop_clock) map->clock |= mask;
 return 0;
}
'''
            cases = r'''
static void reset(struct regmap *map) {
 *map=(struct regmap){0xfeedbeee,0xababcd80};
 reads=writes=drop_clock=0; read_fail=write_fail=-1;
}
int main(void) {
 struct regmap map; struct rtd_acpu acpu={0};
 reset(&map); assert(acpu_release_clock(&acpu,&map) == 0);
 assert(map.reset == 0xfeedbeee && map.clock == 0xababcd90 && writes == 1);
 reset(&map); map.reset |= 1;
 assert(acpu_release_clock(&acpu,&map) == 0 && writes == 1 && map.reset == 0xfeedbeef);
 reset(&map); map.clock |= BIT(4);
 assert(acpu_release_clock(&acpu,&map) == -EBUSY && writes == 0);
 reset(&map); drop_clock=1; assert(acpu_release_clock(&acpu,&map) == -EIO);
 for (int i=0;i<2;i++) { reset(&map); read_fail=i; assert(acpu_release_clock(&acpu,&map) == -EACCES); }
 for (int i=0;i<1;i++) { reset(&map); write_fail=i; assert(acpu_release_clock(&acpu,&map) == -EACCES); }
 return 0;
}
'''
            c=work/'reset-test.c'; c.write_text(harness+actual+cases)
            subprocess.run(['cc','-std=gnu11','-Wall','-Werror','-o',work/'reset-test',c],check=True)
            subprocess.run([work/'reset-test'],check=True)
