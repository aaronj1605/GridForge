"""Tangent in-plane fillets for the openings between spokes. Dimensions are mm."""
from math import atan2, cos, floor, hypot, isfinite, pi, sin, sqrt, tan

DEFAULT = 2.0
# Avoid nearly zero length sketch edges between adjacent fillets.
MIN_LAND = 0.2
MIN_RADIUS = 0.05


def _arc(a, b, center, radius):
    """Three points on the minor arc, preserving the supplied winding."""
    x = a[0] + b[0] - 2 * center[0]
    y = a[1] + b[1] - 2 * center[1]
    k = radius / hypot(x, y)
    return a, (center[0] + k * x, center[1] + k * y), b


def _rail(start, end, side, inner, outer, radius):
    """Find fillet centers on the parallel line one radius into the cutout."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = hypot(dx, dy)
    ux, uy = dx / length, dy / length
    nx, ny = -side * uy, side * ux
    along = start[0] * ux + start[1] * uy
    normal = start[0] * nx + start[1] * ny + radius
    contacts = []
    for rail, offset in ((inner, inner + radius), (outer, outer - radius)):
        if offset <= abs(normal):
            return None
        # The positive root follows the outward segment from the hub to the rim.
        run = sqrt(offset * offset - normal * normal) - along
        if not 0 < run < length:
            return None
        line_pt = start[0] + run * ux, start[1] + run * uy
        center = line_pt[0] + radius * nx, line_pt[1] + radius * ny
        arc_pt = center[0] * rail / offset, center[1] * rail / offset
        contacts.append((line_pt, center, arc_pt, run))
    if contacts[1][3] - contacts[0][3] < MIN_LAND:
        return None
    return contacts


def _sector(profile, inner, outer, radius):
    """Clip the four corners of a straight or swept annular window."""
    if 2 * radius >= outer - inner:
        return None
    a, _, b = profile[0]
    c, _, d = profile[2]
    low = _rail(a, b, 1, inner, outer, radius)
    high = _rail(d, c, -1, inner, outer, radius)
    if low is None or high is None:
        return None
    for i, rail in enumerate((inner, outer)):
        start = low[i][2]
        end = high[i][2]
        angle = atan2(end[1], end[0]) - atan2(start[1], start[0])
        if rail * angle < MIN_LAND:
            return None
    (al, ac, ar, _), (bl, bc, br, _) = low
    (dl, dc, dr, _), (cl, cc, cr, _) = high
    return [(al, None, bl), _arc(bl, br, bc, radius),
            _arc(br, cr, (0, 0), outer), _arc(cr, cl, cc, radius),
            (cl, None, dl), _arc(dl, dr, dc, radius),
            _arc(dr, ar, (0, 0), inner), _arc(ar, al, ac, radius)]


def _hexagon(profile, radius):
    """Round an equilateral hexagonal window, retaining a flat on each side."""
    trim = radius * tan(pi / 6)
    contacts = []
    for i, (v, _, nxt) in enumerate(profile):
        prev = profile[i - 1][0]
        length = hypot(nxt[0] - v[0], nxt[1] - v[1])
        if length - 2 * trim < MIN_LAND:
            return None
        def towards(pt, fraction):
            return tuple(a + fraction * (b - a) for a, b in zip(v, pt))
        # The sum of unit vectors to adjacent vertices points to the hex center.
        inward = (prev[0] + nxt[0] - v[0], prev[1] + nxt[1] - v[1])
        center = towards(inward, radius / (length * cos(pi / 6)))
        contacts.append((towards(prev, trim / length), towards(nxt, trim / length), center))
    rounded = []
    for i, (a, b, center) in enumerate(contacts):
        rounded.append((contacts[i - 1][1], None, a))
        rounded.append(_arc(a, b, center, radius))
    return rounded


def round_window(profile, inner, outer, requested, hexagonal=False):
    """Return the cut path and the applied radius without moving the spoke sides."""
    if not isfinite(requested) or requested < 0 or 0 < requested < MIN_RADIUS:
        raise ValueError('Use a window fillet of at least 0.05 mm or 0 to turn it off.')
    if requested == 0:
        return profile, 0.
    def candidate(r):
        if hexagonal:
            return _hexagon(profile, r)
        return _sector(profile, inner, outer, r)
    path = candidate(requested)
    if path is not None:
        return path, requested
    # Fit all corners at the same radius. Only the opening is reduced.
    lo, hi = 0., min(requested, outer - inner)
    for _ in range(36):
        mid = (lo + hi) / 2
        if candidate(mid) is None:
            hi = mid
        else:
            lo = mid
    applied = floor(lo * 100 + 1e-7) / 100
    if applied < MIN_RADIUS:
        return profile, 0.
    path = candidate(applied)
    if path is None:
        applied = round(applied - .01, 2)
        if applied < MIN_RADIUS:
            return profile, 0.
        path = candidate(applied)
    return path, applied
