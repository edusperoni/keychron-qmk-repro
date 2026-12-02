# keychron-qmk-repro

Byte-identical rebuilds of official Keychron QMK firmware from public source.

Keychron publishes QMK source for its keyboards, but not always for every variant it ships, and its official binaries are built with settings that are not in the published tree. This repository pins everything needed to rebuild official binaries exactly: source commit, toolchain, build date, and the few configuration changes that never made it into the public repository. CI rebuilds every target and checks the result against the official file's SHA-256.

No Keychron binaries are distributed here. Each target records the official file's name, size and SHA-256; if you have the official file, you can check it against the record yourself.

## Results

| Target | Official file | SHA-256 | Toolchain | Source |
|---|---|---|---|---|
| C3 Pro 8K ANSI 1.1.1 | `c3_pro_8k_ansi_v1.1.1_2512111123.bin` | `ddf86e1e…a06a3fa2` | Arm GNU 13.2.rel1 | `fb79f8f` + OS-toggle hold patch |
| C3 Pro 8K ISO 1.1.1 | `c3_pro_8k_iso_v1.1.1_2512111129.bin` | `93aac561…0578a1e3` | Arm GNU 13.2.rel1 | `fb79f8f` + OS-toggle hold patch |
| C3 Pro 8K JIS 1.0.1 | (JIS 1.0.1) | `08d326f1…7f01b833` | Arm GNU 13.3.rel1 | `fb79f8f` + OS-toggle hold patch |
| C3 Pro 8K ABNT2 1.0.0 | `c3_pro_8k_br_v1.0.0_2605261511.bin` | `dc2a22c6…401ac2` | Arm GNU 13.2.rel1 | `92a83b6` + ABNT2 board (not in the public tree) |

Full hashes, build dates and versions are in [`targets/`](targets/). What each build needed and how it was worked out is in [FINDINGS.md](FINDINGS.md).

## Reproducing

Requirements: Linux or WSL2, Docker, git, Python 3.9+.

```sh
tools/repro.py list
tools/repro.py verify                          # every target
tools/repro.py verify c3_pro_8k-abnt2-1.0.0    # one target
```

For each target, `repro.py`:

1. Downloads the pinned Arm GNU toolchain and checks its SHA-256.
2. Clones `Keychron/qmk_firmware`, checks out the recorded commit in its own worktree and applies the target's patches from [`patches/`](patches/).
3. Builds in the pinned `qmk_cli` container image, with the toolchain mounted in front of the image's own compiler and `QMK_BUILDDATE` set to the timestamp embedded in the official binary.
4. Compares the output's size and SHA-256 with the record.

Outputs, plus `nm` symbol listings for analysis, are written to `.work/out/`.

`patches/qmk-builddate-override.patch` adds a `QMK_BUILDDATE_OVERRIDE` environment variable to QMK's `generate-version-h`. The build date is embedded in the binary, and VIA derives its EEPROM magic from it, so it has to match exactly.

## Analysis tools

[`tools/analysis/`](tools/analysis/) has the tools used to find the toolchains and the missing settings:

- `fuzzy_cmp.py`: function-level comparison that ignores absolute addresses and branch targets. It shows whether the same compiler produced the same code, even when the layout differs.
- `exact_syms.py`: position-sensitive comparison per symbol, for data tables and toolchain fingerprinting.
- `bytediff.py`: raw diff with build dates masked.
- `c3_pro_8k_tables.py`: extracts and diffs the keymap and `g_led_config` of C3 Pro 8K images.
- `disasm.sh`: disassembles a range of a raw image.

## Related

- [Keychron/qmk_firmware#552](https://github.com/Keychron/qmk_firmware/pull/552): adds the C3 Pro 8K ABNT2 source upstream.
- [edusperoni/qmk_firmware](https://github.com/edusperoni/qmk_firmware) branches:
  - `abnt2`: the ABNT2 board on `92a83b6`, the tree that reproduces the official binary.
  - `c3_pro_8k_abnt2`: the same board on current `2025q3` (the PR branch).
  - `abnt2-openrgb`: `c3_pro_8k_abnt2` plus [Keychron/qmk_firmware#492](https://github.com/Keychron/qmk_firmware/pull/492) by CalcProgrammer1, which fixes per-key brightness for OpenRGB/SignalRGB ([#480](https://github.com/Keychron/qmk_firmware/issues/480)).

## Disclaimer

Not affiliated with Keychron. Flashing firmware is at your own risk. The C3 Pro 8K uses an AT32F405 with a ROM bootloader, but make sure you can enter DFU mode before flashing anything.

## License

GPL-2.0-or-later, the same as QMK. See [LICENSE](LICENSE).
