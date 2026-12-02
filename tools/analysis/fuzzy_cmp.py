#!/usr/bin/env python3
"""Address-insensitive function matching between a local build and an official image.

Literal-pool words that look like absolute addresses and the targets of 32-bit Thumb-2
branches (BL, B.W, Bcc.W) are wildcarded, so a function matches whenever the compiler
emitted the same instruction stream, regardless of where the linker placed it. A high
match rate means the same compiler and source; the functions that differ point at the
source or configuration differences.

usage: fuzzy_cmp.py SYMS OURS.bin OFFICIAL.bin [--list-missing N]
  SYMS: output of `arm-none-eabi-nm -S --defined-only` for the local ELF
"""
import argparse
import re
import struct

FLASH = 0x08000000


def is_addr(w):
    return (0x08000000 <= w < 0x08100000 or 0x20000000 <= w < 0x20100000
            or 0x40000000 <= w < 0x50100000 or 0xE0000000 <= w < 0xE0100000)


def pattern(blob, start_addr):
    mask = [False] * len(blob)
    for i in range((-start_addr) % 4, len(blob) - 3, 4):
        if is_addr(struct.unpack_from('<I', blob, i)[0]):
            mask[i:i + 4] = [True] * 4
    i = 0
    while i < len(blob) - 3:
        h1 = struct.unpack_from('<H', blob, i)[0]
        if (h1 & 0xF800) in (0xE800, 0xF000, 0xF800):
            h2 = struct.unpack_from('<H', blob, i + 2)[0]
            if (h1 & 0xF800) == 0xF000 and (h2 & 0x8000):
                mask[i:i + 4] = [True] * 4
            i += 4
        else:
            i += 2
    return re.compile(b''.join(b'.' if m else re.escape(bytes([c])) for c, m in zip(blob, mask)), re.DOTALL)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('syms')
    p.add_argument('ours')
    p.add_argument('official')
    p.add_argument('--list-missing', type=int, default=10)
    args = p.parse_args()
    ours, official = open(args.ours, 'rb').read(), open(args.official, 'rb').read()

    total = hits = total_bytes = hit_bytes = 0
    missing = []
    for line in open(args.syms):
        f = line.split()
        if len(f) != 4 or f[2] not in 'TtWw':
            continue
        addr, size, name = int(f[0], 16) & ~1, int(f[1], 16), f[3]
        if not FLASH <= addr < FLASH + len(ours) or size < 12:
            continue
        total += 1
        total_bytes += size
        if pattern(ours[addr - FLASH:addr - FLASH + size], addr).search(official):
            hits += 1
            hit_bytes += size
        else:
            missing.append((size, name))
    print(f'functions matching: {hits}/{total} ({hit_bytes}/{total_bytes} bytes, {100 * hit_bytes / max(total_bytes, 1):.1f}%)')
    for size, name in sorted(missing, reverse=True)[:args.list_missing]:
        print(f'  differs: {name} ({size} B)')


if __name__ == '__main__':
    main()
