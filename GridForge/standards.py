"""Factory dimensions in mm. Profile controls can override these at run time."""
from typing import NamedTuple

VERSION = '2.22'
PARAMETRIC = 'Parametric'
FIXED = 'Fixed size'
BETA = 12
TITLE = f'GridForge {VERSION} Beta {BETA}'
MANIFEST_VERSION = f'{VERSION}.{BETA}'
PITCH = 12.7
STOCK = 3.175
M5 = 5.3
M5_FITS = (M5, 5.1, 5.5)
HEAD_OD = 10.
NUT_FLATS = 8.
HEAD_ALLOWANCE = .5
NUT_ALLOWANCE = .2
SHAFT_ALLOWANCE = .15
MIN_WALL = 1.35
DEFAULT_BEVEL = .4
BED = 256.
BEARINGS = {
    '625': (5, 16, 5), '626': (6, 19, 6),
    '678ZZ': (8, 12, 3.5), '688ZZ': (8, 16, 5), '608': (8, 22, 7),
    '6000': (10, 26, 8), '6001': (12, 28, 8),
}


class Printer(NamedTuple):
    nozzle: float = .4
    outer: float = .42
    inner: float = .45
    first: float = .5
    layer: float = .2
    initial: float = .2


X1C = Printer()


def min_wall(line=X1C.inner):
    """Retain at least three inner extrusion lines on the standard profile."""
    return max(MIN_WALL, 3 * line)


def mounting_wall(line, bevel):
    return max(min_wall(line), 2 * bevel + .3)
