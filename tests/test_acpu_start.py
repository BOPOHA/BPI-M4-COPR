"""Execute the source-defined MIPS entry and exception paths."""
from pathlib import Path
import re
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
