#!/usr/bin/env python3
"""Report which symbols of a local build appear byte-for-byte in an official image.

Unlike fuzzy_cmp.py this is position-sensitive: code containing absolute addresses only
matches when the whole layout matches. Useful for data tables (keymaps, LED maps,
descriptors) and for toolchain fingerprinting via libgcc/newlib routines that contain no
addresses (e.g. __udivmoddi4).

usage: exact_syms.py SYMS OURS.bin OFFICIAL.bin [--list-missing N]
"""
import argparse

FLASH = 0x08000000


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('syms')
    p.add_argument('ours')
    p.add_argument('official')
    p.add_argument('--list-missing', type=int, default=20)
    args = p.parse_args()
    ours, official = open(args.ours, 'rb').read(), open(args.official, 'rb').read()

    stats, missing = {}, []
    for line in open(args.syms):
        f = line.split()
        if len(f) != 4:
            continue
        addr, size, kind, name = int(f[0], 16) & ~1, int(f[1], 16), f[2], f[3]
        if not FLASH <= addr < FLASH + len(ours) or size < 8:
            continue
        group = 'code' if kind in 'TtWw' else 'data'
        found = official.find(ours[addr - FLASH:addr - FLASH + size]) >= 0
        s = stats.setdefault(group, [0, 0])
        s[0] += 1
        s[1] += found
        if not found:
            missing.append((group, size, name))
    for group, (count, found) in stats.items():
        print(f'{group}: {found}/{count} symbols found verbatim')
    for group, size, name in sorted(missing, key=lambda m: (m[0] != 'data', -m[1]))[:args.list_missing]:
        print(f'  missing {group}: {name} ({size} B)')


if __name__ == '__main__':
    main()
