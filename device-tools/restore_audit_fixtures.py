"""Rebuild the tested patches and four public fixtures in a new folder, offline."""
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = '32311196625f9ae7b0115266aa8f937b79ae5696b2349ca89a44cca03dcba4cd'
BASE = '9daa3f92017b82c43df4c361eaca6b7ccad94d10'
TEMPLATE = 'dist/loon/loon-jiakuan.conf'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check(condition, label):
    if not condition:
        raise ValueError(label)


def main(archive, dest):
    raw = archive.read_bytes()
    check(digest(raw) == SOURCE, "Incorrect source archive")
    with ZipFile(io.BytesIO(raw)) as z:
        name, = [n for n in z.namelist() if n.partition('/')[2] == TEMPLATE]
        ref = z.read(name)
    lines = ref.decode().splitlines(keepends=True)
    resolver, = [s for s in ref.decode().splitlines() if s.startswith('doh-server = ')]
    expected = 'self.assertIn("' + resolver + '", text)'
    masked = 'self.assertIn("' + digest(resolver.encode()) + '", [__import__("hashlib").sha256(s.encode()).hexdigest() for s in text.splitlines()])'
    index = json.loads((ROOT / 'results/continue_public_patch_index.json').read_bytes())
    check(index['base'] == BASE, 'Incorrect baseline')
    patches = {}
    for name, item in index['patches_in_order'].items():
        check(Path(name).name == name and name.endswith('.patch'), 'Unexpected patch name')
        data = (ROOT / 'fix' / name).read_bytes()
        check(digest(data) == item['distributed_sha256'], name)
        check(data.count(masked.encode()) == int(item['public_resolver_fixture_as_digest']), name)
        data = data.replace(masked.encode(), expected.encode())
        check(digest(data) == item['upstream_tested_sha256'], name)
        patches[name] = data
    configs = {}
    for p in sorted((ROOT / 'fix').glob('loon-jiakuan-9daa3f9-*.conf.delta.json')):
        delta = json.loads(p.read_bytes())
        name = delta['output']
        check(p.name == name + '.delta.json' and Path(name).name == name, 'Unexpected config name')
        check(delta['base'] == BASE and delta['base_path'] == TEMPLATE, name)
        check(digest(ref) == delta['base_sha256'], name)
        result = list(lines)
        for start, end, replacement in reversed(delta['replace_lines_zero_based_end_exclusive']):
            check(0 <= start <= end <= len(lines), name)
            result[start:end] = [replacement]
        data = ''.join(result).encode()
        check(digest(data) == delta['sha256'], name)
        configs[name] = data
    check(len(patches) == 8 and len(configs) == 4, 'Incomplete export')
    dest = dest.resolve()
    check(not dest.exists() and ROOT not in dest.parents, 'Choose a new folder outside this checkout')
    dest.mkdir(mode=0o700)
    (dest / 'fix').mkdir()
    for name, data in {**patches, **configs}.items():
        with (dest / 'fix' / name).open('xb') as stream:
            stream.write(data)
    for folder, pattern in [('device-tools', '*.py'), ('results', '*.json'),
                            ('docs/evidence', 'Loon-Stash-20261219.md'), ('screenshots', '*.png')]:
        (dest / folder).mkdir(parents=True, exist_ok=True)
        for p in (ROOT / folder).glob(pattern):
            check(p.is_file() and not p.is_symlink(), 'Expected regular file')
            shutil.copyfile(p, dest / folder / p.name)
    print('Verified and restored eight patches and four public test configurations.')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: restore_audit_fixtures.py SOURCE.zip NEW_DIRECTORY')
    main(Path(sys.argv[1]), Path(sys.argv[2]))

