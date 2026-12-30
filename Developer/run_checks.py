"""Run each suite in its own process so mocked Fusion events stay isolated."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
QUICK = ('beta12','beta11','events222','grid222','channels222','preview222', 'controls218', 'bearings217', 'controls216', 'controls215', 'controls214', 'options213', 'preview213', 'release212', 'dialog', 'feedback29', 'preview210', 'settings211',
         'timing_rules', 'gear_rules', 'gear_fit')
CAD = ('pivots222','end_slots222','meshing222', 'parts218', 'parts216', 'parts215', 'parts214', 'defaults213','parts213','timing', '28', 'edges', 'models', 'gears', 'bearings', 'window211',
       'solids212', 'radial29', 'holder210', 'pairs28', 'options24', 'extras', 'joints')
# check_models exercises four other modules (patterns, cutouts, offsets, brackets).


def run(name, examples):
    args = [sys.executable, '-Bu', f'check_{name}.py']
    if name == 'solids212' and examples:
        args.extend(['--export', str(examples)])
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONUTF8='1')
    env.pop('PYTHONOPTIMIZE', None)
    start = time.monotonic()
    result = subprocess.run(args, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
    return result.returncode, result.stdout, time.monotonic() - start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quick', action='store_true', help='Only Python checks, no CAD installation required')
    parser.add_argument('--jobs', type=int, default=1, help='Maximum simultaneous test processes')
    parser.add_argument('--examples', type=Path, help='Export the five 2.12 STL and STEP pairs here')
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    if args.quick and args.examples:
        parser.error('Exporting examples requires the CAD tests')
    examples = args.examples.resolve() if args.examples else None
    names = QUICK if args.quick else CAD + QUICK
    failed = []
    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        futures = {workers.submit(run, name, examples): name for name in names}
        for future in as_completed(futures):
            name = futures[future]
            try:
                code, log, elapsed = future.result()
            except Exception as exc:
                code, log, elapsed = 1, str(exc), 0
            print('FAIL' if code else 'PASS', name, f'{elapsed:.1f}s', flush=True)
            if code:
                failed.append(name)
                print(log, flush=True)
    print(f'{len(names)-len(failed)}/{len(names)} suites passed in {time.monotonic()-start:.1f}s.')
    if failed:
        print('Failed suites', ', '.join(failed))
    return bool(failed)


if __name__ == '__main__':
    sys.exit(main())
