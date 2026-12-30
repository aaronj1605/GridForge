"""Build one verified GridForge ZIP with the runtime, models and checks."""
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from GridForge import standards

def write(dest, name, files):
    path = dest / name
    with ZipFile(path, 'w', ZIP_DEFLATED) as output:
        for key, data in sorted(files.items()):
            if key.endswith('.py'):
                compile(data, key, 'exec')
            output.writestr(key, data)
    with ZipFile(path) as check:
        if set(files) != set(check.namelist()) or any(check.read(k) != v for k, v in files.items()):
            raise ValueError(f'Archive verification failed for {path}')
    print(path.name, len(files), 'files', path.stat().st_size, 'bytes', flush=True)


def package(dest):
    if dest == ROOT or ROOT in dest.parents:
        raise ValueError('Choose an output directory outside the source folder.')
    dest.mkdir(parents=True, exist_ok=True)
    runtime = {}
    for path in (ROOT / 'GridForge').rglob('*'):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if len(rel.parts) == 2 and path.suffix in {'.py', '.manifest'} or (
                rel.parent == Path('GridForge/resources') and path.suffix == '.svg'):
            runtime[rel.as_posix()] = path.read_bytes()
    for item in ['GridForge.py', 'articulated.py', 'end_slots.py', 'preview_solids.py', 'resources/16x16.svg', 'resources/32x32.svg']:
        if 'GridForge/' + item not in runtime:
            raise ValueError(f'Missing runtime file {item}')
    manifest = json.loads(runtime['GridForge/GridForge.manifest'])
    if manifest['version'] != standards.MANIFEST_VERSION:
        raise ValueError('Update the manifest and standards together.')
    name = f'GridForge-{standards.VERSION}-Beta{standards.BETA}'
    full = runtime.copy()
    for path in ROOT.rglob('*'):
        rel = path.relative_to(ROOT)
        if not path.is_file() or any(p in ('.git', '.vscode', '__pycache__', '.venv') for p in rel.parts):
            continue
        if rel.parts[0] == 'GridForge' or path.name in ('.DS_Store', 'Thumbs.db'):
            continue
        if len(rel.parts) == 1 and path.suffix in ('.md', '.txt') or (
                rel.parts[0] in ('Developer', 'Guides', 'Models', 'Print-check') and
                path.suffix.lower() in {'.py', '.txt', '.md', '.yml', '.step', '.stl', '.png', '.svg', '.csv'}
                or rel.as_posix() == 'Developer/fixtures/wheel-pairs.zip'):
            full[rel.as_posix()] = path.read_bytes()
    for doc in ('README.md', 'CHANGELOG.md'):
        for link in re.findall(r'\]\(([^)]+)\)', full[doc].decode()):
            if '://' not in link and link not in full:
                raise ValueError(f'Missing {link} from {doc}')
    write(dest, name + '.zip', full)


if __name__ == '__main__':
    package(Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else ROOT.parent)
