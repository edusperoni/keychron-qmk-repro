#!/usr/bin/env python3
"""Extract the keymap and g_led_config from a Keychron C3 Pro 8K image (6x17 matrix, 4 layers).

The keymap is located through the Windows base layer's first row (KC_ESC, KC_NO, KC_F1);
g_led_config through the first LED coordinates (0,0),(26,0),(39,0),(52,0),(65,0). Both
anchors are specific to this board's tables; adapt them for other boards.

usage: c3_pro_8k_tables.py IMAGE.bin [OTHER.bin]   # with two images, prints differences only
"""
import struct
import sys

ROWS, COLS, LAYERS = 6, 17, 4
LAYER_NAMES = ['MAC_BASE', 'MAC_FN', 'WIN_BASE', 'WIN_FN']


def keymap(data):
    win_base = data.find(struct.pack('<HHH', 0x29, 0x00, 0x3A))
    if win_base < 0:
        sys.exit('keymap anchor not found')
    base = win_base - 2 * ROWS * COLS * 2
    return [struct.unpack_from(f'<{ROWS * COLS}H', data, base + l * ROWS * COLS * 2) for l in range(LAYERS)]


def led_config(data):
    p = data.find(bytes([0, 0, 26, 0, 39, 0, 52, 0, 65, 0]))
    if p < 0:
        sys.exit('g_led_config anchor not found')
    matrix_co = data[p - ROWS * COLS:p]
    keys = max(b for b in matrix_co if b != 255) + 1
    for count in range(keys, keys + 32):
        flags = data[p + 2 * count:p + 3 * count]
        if all(f in (1, 2, 4, 8) for f in flags) and data[p + 3 * count] not in (1, 2, 4, 8):
            break
    else:
        sys.exit('could not determine LED count')
    pos = {v: (i // COLS, i % COLS) for i, v in enumerate(matrix_co) if v != 255}
    return [(i, pos.get(i), (data[p + 2 * i], data[p + 2 * i + 1]), flags[i]) for i in range(count)]


def main():
    images = [open(path, 'rb').read() for path in sys.argv[1:3]]
    if len(images) == 1:
        for name, layer in zip(LAYER_NAMES, keymap(images[0])):
            print(name)
            for r in range(ROWS):
                print('  ' + ' '.join(f'{k:04x}' for k in layer[r * COLS:(r + 1) * COLS]))
        for led in led_config(images[0]):
            print(f'led {led[0]:3} matrix={led[1]} xy={led[2]} flags={led[3]}')
        return
    a, b = images
    for name, la, lb in zip(LAYER_NAMES, keymap(a), keymap(b)):
        for i, (ka, kb) in enumerate(zip(la, lb)):
            if ka != kb:
                print(f'keymap {name} ({i // COLS},{i % COLS}): {ka:#06x} -> {kb:#06x}')
    ca, cb = led_config(a), led_config(b)
    if ca != cb:
        print(f'g_led_config differs ({len(ca)} vs {len(cb)} LEDs)')
        for x, y in zip(ca, cb):
            if x != y:
                print(f'  {x} -> {y}')
    else:
        print(f'g_led_config identical ({len(ca)} LEDs)')


if __name__ == '__main__':
    main()
