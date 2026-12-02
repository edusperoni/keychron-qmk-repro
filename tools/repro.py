#!/usr/bin/env python3
"""Rebuild official Keychron QMK firmware from public source and check it against recorded hashes.

usage:
    tools/repro.py list
    tools/repro.py verify [TARGET ...]     # all targets when none given
    tools/repro.py build TARGET            # build without asserting the hash

Requires Linux (or WSL2), git, Docker and Python 3.9+.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


CONFIG = load_json(ROOT / 'build.json')


def load_targets():
    targets = {}
    for path in sorted((ROOT / 'targets').glob('*.json')):
        for t in load_json(path):
            if t['id'] in targets:
                sys.exit(f'duplicate target id {t["id"]} in {path}')
            targets[t['id']] = t
    return targets


def run(cmd, **kwargs):
    print('+', ' '.join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, **kwargs)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def ensure_toolchain(name, work):
    tc = CONFIG['toolchains'][name]
    dest = work / 'toolchains' / name
    if (dest / 'bin' / 'arm-none-eabi-gcc').exists():
        return dest
    downloads = work / 'downloads'
    downloads.mkdir(parents=True, exist_ok=True)
    tarball = downloads / tc['url'].rsplit('/', 1)[1]
    if not tarball.exists() or sha256_file(tarball) != tc['sha256']:
        print(f'downloading {tc["url"]}', flush=True)
        tmp = tarball.with_suffix('.part')
        with urllib.request.urlopen(tc['url']) as r, open(tmp, 'wb') as f:
            shutil.copyfileobj(r, f)
        tmp.rename(tarball)
    actual = sha256_file(tarball)
    if actual != tc['sha256']:
        sys.exit(f'{tarball.name}: sha256 {actual} != expected {tc["sha256"]}')
    staging = dest.with_name(dest.name + '.tmp')
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    run(['tar', '-xf', tarball, '-C', staging, '--strip-components=1'])
    staging.rename(dest)
    return dest


def ensure_source(work):
    src = work / 'qmk_firmware'
    if not (src / '.git').exists():
        run(['git', 'clone', '--filter=blob:none', '--no-checkout', CONFIG['source_repo'], src])
    return src


def prepare_tree(target, work):
    src = ensure_source(work)
    commit = target['commit']
    if subprocess.run(['git', '-C', src, 'cat-file', '-e', f'{commit}^{{commit}}'], capture_output=True).returncode:
        run(['git', '-C', src, 'fetch', '--filter=blob:none', 'origin', commit])
    tree = work / 'trees' / target['id']
    if tree.exists():
        run(['git', '-C', src, 'worktree', 'remove', '--force', tree])
    run(['git', '-C', src, 'worktree', 'prune'])
    tree.parent.mkdir(parents=True, exist_ok=True)
    run(['git', '-C', src, 'worktree', 'add', '--detach', tree, commit])
    run(['git', '-C', tree, 'submodule', 'update', '--init', '--recursive', '--depth', '1'])
    for patch in CONFIG['common_patches'] + target.get('patches', []):
        run(['git', '-C', tree, 'apply', ROOT / 'patches' / patch])
    if 'device_version' in target:
        kb_json = tree / 'keyboards' / target['keyboard'] / 'keyboard.json'
        text = kb_json.read_text(encoding='utf-8')
        new, n = re.subn(r'("device_version"\s*:\s*")[^"]*(")', rf'\g<1>{target["device_version"]}\g<2>', text)
        if n != 1:
            sys.exit(f'{kb_json}: expected exactly one device_version, found {n}')
        kb_json.write_text(new, encoding='utf-8')
    return tree


def image_path(image):
    out = subprocess.run(['docker', 'run', '--rm', '--entrypoint', 'printenv', image, 'PATH'],
                         check=True, capture_output=True, text=True)
    return out.stdout.strip()


def build(target, work):
    tree = prepare_tree(target, work)
    tc = ensure_toolchain(target['toolchain'], work)
    image = CONFIG['image']
    docker = ['docker', 'run', '--rm', '-u', f'{os.getuid()}:{os.getgid()}',
              '-e', 'HOME=/tmp',
              '-e', f'QMK_BUILDDATE_OVERRIDE={target["builddate"]}',
              '-e', f'PATH=/toolchain/bin:{image_path(image)}',
              '-v', f'{tc}:/toolchain:ro',
              '-v', f'{tree}:/qmk_firmware', '-w', '/qmk_firmware', image]
    run(docker + ['arm-none-eabi-gcc', '--version'])
    run(docker + ['make', f'-j{os.cpu_count() or 2}', f'{target["keyboard"]}:{target["keymap"]}'])
    stem = f'{target["keyboard"].replace("/", "_")}_{target["keymap"]}'
    out = work / 'out'
    out.mkdir(parents=True, exist_ok=True)
    binary = out / f'{target["id"]}.bin'
    shutil.copyfile(tree / '.build' / f'{stem}.bin', binary)
    with open(out / f'{target["id"]}.syms', 'w', encoding='utf-8') as f:
        subprocess.run(docker + ['arm-none-eabi-nm', '-S', '--defined-only', f'.build/{stem}.elf'], check=True, stdout=f)
    return binary


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--work-dir', type=Path, default=ROOT / '.work', help='cache for source, toolchains and outputs')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('list')
    v = sub.add_parser('verify')
    v.add_argument('targets', nargs='*')
    b = sub.add_parser('build')
    b.add_argument('target')
    args = p.parse_args()

    targets = load_targets()
    work = args.work_dir.resolve()

    if args.cmd == 'list':
        for t in targets.values():
            print(f'{t["id"]:28} {t["official_file"]:44} {t["toolchain"]:10} {t["commit"][:10]}')
        return 0

    names = [args.target] if args.cmd == 'build' else (args.targets or list(targets))
    unknown = [n for n in names if n not in targets]
    if unknown:
        sys.exit(f'unknown target(s): {", ".join(unknown)}; see "repro.py list"')

    results = []
    for name in names:
        t = targets[name]
        binary = build(t, work)
        size, digest = binary.stat().st_size, sha256_file(binary)
        ok = size == t['size'] and digest == t['sha256']
        results.append((name, ok, size, digest))
        print(f'{name}: {binary} size={size} sha256={digest}', flush=True)

    if args.cmd == 'build':
        return 0
    print()
    for name, ok, size, digest in results:
        t = targets[name]
        status = 'MATCH' if ok else f'MISMATCH (expected size={t["size"]} sha256={t["sha256"]})'
        print(f'{name:28} {status}')
    return 0 if all(ok for _, ok, _, _ in results) else 1


if __name__ == '__main__':
    sys.exit(main())
