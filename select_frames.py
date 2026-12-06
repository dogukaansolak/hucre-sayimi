"""Select the assignment frames. Optionally check filenames against the extracted archive.

python select_frames.py --data-root path/to/Fluo-N2DH-GOWT1
Without --data-root, use the published archive inventory (t000 through t091).
"""
import argparse
import csv
import random
from pathlib import Path

SEED = 29034 + 2026
FRAMES = tuple(range(92))


def select_frames(seed=SEED):
    rng = random.Random(seed)
    while True:
        validation = sorted(rng.sample(FRAMES, 5))
        available = [i for i in FRAMES if all(abs(i - v) >= 6 for v in validation)]
        if len(available) >= 10:
            development = sorted(rng.sample(available, 10))
            break

    while True:
        starts = sorted(rng.sample(range(len(FRAMES) - 4), 3))
        if all(b - a >= 10 for a, b in zip(starts, starts[1:])):
            break

    rows = []
    for group, indices in [('validation', validation), ('development', development)]:
        for i in indices:
            rows.append(('01', group, '', i, f't{i:03d}.tif', seed))
    for block, start in enumerate(starts, 1):
        for i in range(start, start + 5):
            rows.append(('02', 'test', block, i, f't{i:03d}.tif', seed))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path)
    parser.add_argument('--output', type=Path, default=Path('selected_frames.csv'))
    args = parser.parse_args()
    if args.data_root:
        expected = {f't{i:03d}.tif' for i in FRAMES}
        for sequence in ('01', '02'):
            actual = {p.name for p in (args.data_root / sequence).glob('t*.tif')}
            if actual != expected:
                parser.error(f'Frame inventory mismatch in {args.data_root / sequence}')
    with args.output.open('w', encoding='utf-8', newline='') as output:
        writer = csv.writer(output)
        writer.writerow(['sequence', 'group', 'block', 'frame', 'filename', 'seed'])
        writer.writerows(select_frames())


if __name__ == '__main__':
    main()
