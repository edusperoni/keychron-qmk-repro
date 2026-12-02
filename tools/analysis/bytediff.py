#!/usr/bin/env python3
"""Byte-level comparison of two images with QMK build-date strings masked.

usage: bytediff.py A.bin B.bin
"""
import re
import sys


def masked(path):
    data = bytearray(open(path, 'rb').read())
    for m in re.finditer(rb'20\d\d-\d\d-\d\d-\d\d:\d\d:\d\d', data):
        data[m.start():m.end()] = b'#' * (m.end() - m.start())
    return data


def main():
    a, b = masked(sys.argv[1]), masked(sys.argv[2])
    diffs = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
    print(f'sizes {len(a)} / {len(b)}, differing bytes (date masked): {len(diffs) + abs(len(a) - len(b))}')
    for i in sorted({d & ~0xF for d in diffs})[:20]:
        print(f'  0x{i:06x}  {a[i:i + 16].hex(" ")}')
        print(f'            {b[i:i + 16].hex(" ")}')


if __name__ == '__main__':
    main()
