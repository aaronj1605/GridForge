"""Verify concentric fit and rotation interference directly on exported STEP examples."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import cadquery as cq


def read_pair(archive, folder, label, side):
    # Only materialize known fixture names in an isolated directory.
    name = f'Pair-{label}-{side}.step'
    path = Path(folder) / name
    path.write_bytes(archive.read(name))
    return cq.importers.importStep(str(path)).val()


fixtures = Path(__file__).resolve().parent / 'fixtures' / 'wheel-pairs.zip'
with ZipFile(fixtures) as archive, TemporaryDirectory() as folder:
    for label, height in [('Rounded', 0), ('Trapezoidal', 1.2), ('Triangular', 1.2)]:
        wheel = read_pair(archive, folder, label, 'Wheel')
        tire = read_pair(archive, folder, label, 'Tire').translate((0, 0, height))
        aligned = wheel.intersect(tire).Volume()
        rotated = wheel.intersect(tire.rotate((0, 0, 0), (0, 0, 1), 180/16)).Volume()
        print(label, 'overlap mm3 at 0 and 11.25 degrees', round(aligned, 6), round(rotated, 2))
        assert aligned < .001 and rotated > 1
