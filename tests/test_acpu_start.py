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
            actual = source[source.index('static int acpu_write_code('):
                            source.index('/* Explicit Linux startup:')]
            header = (ROOT/'src/linux/media/acpu-start.h').read_text()
            harness = r'''

#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t u32;
#define __iomem
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define cpu_to_be32(x) __builtin_bswap32(x)
#define be32_to_cpu(x) __builtin_bswap32(x)
#define IS_ERR(p) ((intptr_t)(p) < 0)
#define PTR_ERR(p) ((int)(intptr_t)(p))
struct resource { uintptr_t start, end; };
struct device { void *of_node; };
struct rtd_acpu { struct device *dev; };
struct regmap { u32 value; };
static struct resource reserved = {0, 0x2fff};
static struct regmap iso;
static unsigned char ram[0x3000];
static int region_error, lookup_error, map_error, corrupt_ram, write_error, read_error, corrupt_jump;
static unsigned int writes, reads, io_writes;
#define resource_size(r) ((r)->end - (r)->start + 1)
#define dev_info(...) ((void)0)
#define dev_err_probe(device, error, ...) (error)
static void wmb(void) {}
static int acpu_region(struct rtd_acpu *acpu, const char *name, struct resource *r) {
    assert(!strcmp(name, "vectors")); *r = reserved; return region_error;
}
static struct regmap *syscon_regmap_lookup_by_phandle(void *node, const char *name) {
    assert(!strcmp(name, "realtek,iso"));
    return lookup_error ? (void *)(intptr_t)-ENODEV : &iso;
}
static void *devm_ioremap(struct device *dev, uintptr_t start, size_t size) {
    assert(start == 0 && size == sizeof(ram));
    return map_error ? 0 : ram;
}
static void writel(u32 value, void *address) {
    assert((unsigned char *)address >= ram && (unsigned char *)address+4 <= ram+sizeof(ram));
    ++io_writes; memcpy(address, &value, 4);
}
static u32 readl(void *address) {
    u32 value; memcpy(&value, address, 4); return corrupt_ram ? value^1 : value;
}
static int regmap_write(struct regmap *map, unsigned int reg, u32 value) {
    assert(map == &iso && reg == 0x1c && value == 0xa0002000);
    ++writes; if (write_error) return -EACCES; map->value = value; return 0;
}
static int regmap_read(struct regmap *map, unsigned int reg, unsigned int *value) {
    assert(map == &iso && reg == 0x1c);
    ++reads; if (read_error) return -EACCES;
    *value = map->value ^ (corrupt_jump ? 1 : 0); return 0;
}
'''
            cases = r'''

int main(void) {
    struct device dev = {0}; struct rtd_acpu acpu = {&dev};
    assert(acpu_prepare_entry(&acpu) == 0);
    assert(writes == 1 && reads == 1 && iso.value == 0xa0002000);
    assert(ram[0x2000] == 0x40 && ram[0x2001] == 0x10 && ram[0x2002] == 0x60 && ram[0x2003] == 0);
    for (int fault = 0; fault < 8; ++fault) {
        memset(ram, 0, sizeof(ram)); iso.value = writes = reads = io_writes = 0;
        reserved = (struct resource){0, 0x2fff};
        region_error = lookup_error = map_error = corrupt_ram = write_error = read_error = corrupt_jump = 0;
        if (fault == 0) region_error = -ENOENT;
        if (fault == 1) reserved.end = 0x1fff;
        if (fault == 2) lookup_error = 1;
        if (fault == 3) map_error = 1;
        if (fault == 4) corrupt_ram = 1;
        if (fault == 5) write_error = 1;
        if (fault == 6) read_error = 1;
        if (fault == 7) corrupt_jump = 1;
        assert(acpu_prepare_entry(&acpu) < 0);
        if (fault <= 4) assert(writes == 0 && iso.value == 0);
        if (fault <= 3) assert(io_writes == 0);
    }
    return 0;
}
'''
            c = work/'rom-test.c'
            c.write_text(harness+header+actual+cases)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-o', work/'rom-test', c], check=True)
            subprocess.run([work/'rom-test'], check=True)

