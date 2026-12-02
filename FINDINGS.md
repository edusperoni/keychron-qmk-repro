# Findings

## Toolchains

Official builds are not all made with the same compiler:

| Official build | Built (embedded `QMK_BUILDDATE`) | Toolchain |
|---|---|---|
| C3 Pro 8K ANSI 1.1.1 | 2025-12-11 11:23:11 | Arm GNU Toolchain 13.2.rel1 |
| C3 Pro 8K ISO 1.1.1 | 2025-12-11 11:28:56 | Arm GNU Toolchain 13.2.rel1 |
| C3 Pro 8K JIS 1.0.1 | 2025-12-02 15:31:12 | Arm GNU Toolchain 13.3.rel1 |
| C3 Pro 8K ABNT2 1.0.0 | 2026-05-26 15:11:50 | Arm GNU Toolchain 13.2.rel1 |

### How they were identified

1. The ANSI, ISO and JIS builds were rebuilt from the closest public commit with Arm GNU Toolchain 10.3, 12.2, 12.3, 13.2, 13.3, 14.2 and 14.3, plus QMK's own GCC 15.2.
2. Position-sensitive matching (`exact_syms.py`) narrowed it to GCC 13. `__udivmoddi4`, a libgcc routine with no absolute addresses, only appears verbatim in the official images with 13.2 or 13.3.
3. Address-insensitive matching (`fuzzy_cmp.py`) separated 13.2 from 13.3:

| Toolchain | ISO 1.1.1 functions matching | JIS 1.0.1 functions matching |
|---|---|---|
| 12.3.rel1 | 76.8% | 73.9% |
| 13.2.rel1 | **99.3%** | 96.2% |
| 13.3.rel1 | 96.2% | **99.3%** |
| 14.2.rel1 | 59.6% | 61.1% |

4. The remaining 0.7% (five functions) was configuration, not toolchain. See below.

## Settings not in the public tree

### Every official build

- `device_version` is set to the release version. The public `keyboard.json` files say `1.0.0`; the official ANSI and ISO 1.1.1 report `bcdDevice` `0x0111`.
- The build date is part of the binary. VIA computes its EEPROM magic from `QMK_BUILDDATE`, so `via_eeprom_is_valid`, `via_eeprom_set_valid` and `eeconfig_init_via` only match with the exact timestamp.

### C3 Pro 8K ANSI / ISO / JIS (December 2025)

- `#define KEYCOMBO_OS_TOGGLE_HOLD_TIME 3000` in `c3_pro_8k/config.h`. `OS_TOGGL` (Fn+Caps) switches Mac/Windows only after a 3-second hold. Without it, `process_record_keychron_common` and `keychron_common_task` differ. The disassembly of the official `keychron_common_task` shows the `movw r3, #3000` hold check.
- JIS 1.0.1 was built on 2025-12-02 at 15:31. It already contains the hold-to-toggle code, which was only pushed publicly at 15:40 that day (`c383720c`). So official builds come from an internal tree that runs ahead of the public one.

### C3 Pro 8K ABNT2 1.0.0 (May 2026)

The ABNT2 board itself is not in the public tree. It is ISO plus one key:

- `KC_INT1` at matrix (4,12) with a 1.75u right Shift.
- `KC_BSLS` instead of `KC_NUHS` at (3,13).
- LED 75 (`CB1_CA13`) at (163,49). Later LED indices shift by one, and right Shift moves to x=176.

Its config also differs from ISO in ways that were only visible in the binary:

| Setting | ISO | Official ABNT2 | How it showed up |
|---|---|---|---|
| `WINLOCK_LED_LIST` | `{ 78, 82 }` (both Win keys) | `{ 79 }` (left Win only) | the unrolled loop in `suspend_power_down_kb` runs once, with index 79 |
| `WIN_LOCK_HOLD_TIME` | unset | `3000` | `keychron_common_task` checks a 3000 ms timer: `GU_TOGG` (Fn+Left Win) must be held for 3 s to lock; unlocking is immediate |
| `KEYCOMBO_OS_TOGGLE_HOLD_TIME` | unset | unset | `os_toggle()` is called directly from `process_record_keychron_common` |
| `SNLED27351_CURRENT_TUNE` | `0x28` × 12 | `0x25` × 12 | the last 12 differing data bytes |

With these settings, `92a83b6` plus the board builds byte-identical to the official ABNT2 1.0.0. The trailing 4 bytes are the CRC32 of the DFU suffix, and they match once everything else does.

## Per-key RGB brightness

Keychron's per-key effects replace each key's V with the global brightness instead of scaling it (`hsv.v = rgb_matrix_config.hsv.v;` in `keyboards/keychron/common/rgb/per_key_rgb.c`). Host software such as OpenRGB therefore can't show dim or black keys. [Keychron/qmk_firmware#492](https://github.com/Keychron/qmk_firmware/pull/492) by CalcProgrammer1 fixes it ([#480](https://github.com/Keychron/qmk_firmware/issues/480)); it was still unmerged at the time of writing.
