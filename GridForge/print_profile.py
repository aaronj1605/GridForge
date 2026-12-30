"""Optional upper relief for horizontal clearance holes. Coordinates in mm."""
from math import cos, sin, radians, tan, atan2, hypot
from .profiles import Disc, shift, need
from . import standards as std

ROUND, SLIGHT, FULL, CUSTOM = MODES = ('Round', 'Slight teardrop', 'Full teardrop', 'Custom teardrop')
AXES = ('Automatic', '+Z', '-Z', '+X', '-X', '+Y', '-Y')


def roof(mode, up, diameter, angle=45, height=.4, slots=False, line=.45, bevel=.4):
    r = diameter / 2
    need(r > 0 and up in AXES[1:], 'Check hole size and print direction.')
    angle = angle if mode == CUSTOM else 45
    need(25 <= angle <= 65, 'Set roof angle between 25 and 65 degrees.')
    a = radians(angle)
    maximum = r * (1 / cos(a) - 1)
    rise = {SLIGHT: min(.4, maximum), FULL: maximum, CUSTOM: height}[mode]
    need(.02 <= rise <= maximum + 1e-7,
         f'Set roof rise between 0.02 and {int(maximum*100)/100:.2f} mm or increase the angle.')
    half = max(0., (maximum - rise) / tan(a))
    if half < .005:
        half, rise = 0., maximum
    return dict(up=up, r=r, a=a, rise=rise, half=half, slots=slots,
                wall=std.mounting_wall(line, bevel))


def direction(cfg, plane):
    """Return local (u, v) print up, or None for a vertical drill."""
    sign, axis = cfg['up']
    if axis not in plane:
        return None
    v = 1 if sign == '+' else -1
    return (v, 0) if plane[0] == axis else (0, v)


def path(cfg, up, length=0, x=0, y=0):
    """Exact circular sides and tangent slopes, optionally with a short bridge.
    x and y locate the center of the upper end of an upright slot.
    """
    r, a, w = cfg['r'], cfg['a'], cfg['half']
    b, h = r * sin(a), r * cos(a)
    peak = r + cfg['rise']
    left, right = (-b, h), (b, h)
    if length:
        edges = [(left, (-r*sin((a+radians(90))/2), r*cos((a+radians(90))/2)), (-r, 0)),
                 ((-r, 0), None, (-r, -length)),
                 ((-r, -length), (0, -length-r), (r, -length)),
                 ((r, -length), None, (r, 0)),
                 ((r, 0), (r*sin((a+radians(90))/2), r*cos((a+radians(90))/2)), right)]
    else:
        edges = [(left, (0, -r), right)]
    edges.append((right, None, (w, peak)))
    if w:
        edges.append(((w, peak), None, (-w, peak)))
    edges.append(((-w, peak), None, left))
    return shift(edges, x, y, atan2(-up[0], up[1]))


def stock(layout, s):
    cfg = s.get('roof')
    if not cfg:
        return layout
    def opening(f):
        up = direction(cfg, f.plane)
        if f.op != 'cut' or not up or ('faces' in cfg and f.plane not in cfg['faces'].values()):
            return f
        if f.shape == 'round' and abs(f.a.n-2*cfg['r']) < 1e-6:
            return f._replace(path=path(cfg, up))
        if cfg['slots'] and ((up[0] and f.shape == 'slot') or (up[1] and f.shape == 'vslot')):
            length = f.a.n
            return f._replace(path=path(cfg, up, length, max(0, up[0])*length, max(0, up[1])*length))
        return f
    return layout._replace(parts=[part._replace(features=[opening(f) for f in part.features])
                                  for part in layout.parts])


def tip_tests(cfg, up, x, y):
    r = cfg['r'] + cfg['rise']
    for d, solid in ((r-min(.06, cfg['rise']/2), False), (r+.06, True),
                     (r+cfg['wall']-.01, True)):
        yield x+up[0]*d, y+up[1]*d, solid


def wall_name(family,op):
    # Only clearance cuts enter this lookup. All distances are local to the wall.
    high=abs(op.z)>1e-6
    if family=='box':
        return ('Top' if high else 'Bottom') if op.plane=='XY' else ('Right' if high else 'Left')
    if family=='channel':
        return ('Return lips' if high else 'Web') if op.plane=='XY' else ('Right' if high else 'Left')
    if family=='step':
        return ('Upper flange' if high else 'Lower flange') if op.plane=='XY' else 'Web'
    if family=='brace':
        return {'XY':'Base','YZ':'Upright','XZ':'Support'}[op.plane]
    return 'Face'


def sections(plan, cfg, thickness, bearing_plate=False):
    """Copy changed sections so cached round plans remain reusable."""
    parts, count = [], 0
    for part in plan.parts:
        ops, probes = [], list(part.probes)
        pivots={(x,y) for x,y,z,solid,label in probes if label=='pivot'}
        if part.name in ('Pivot arm','Quadrant'):pivots.add((0.,0.))
        # Bearing plates also have round-rim probes. Move the upward ones
        # onto the raised roof while retaining all seat and housing probes.
        if bearing_plate and direction(cfg,'XY'):
            ux,uy=direction(cfg,'XY')
            moved=[]
            center=None
            for x,y,z,solid,label in probes:
                if label=='hole rim' and center:
                    dx,dy=x-center[0],y-center[1]
                    # A steeper custom roof can also reach the two 45 degree samples.
                    sideways=abs(ux*dy-uy*dx)
                    if ux*dx+uy*dy>0 and sideways<cfg['r']*sin(cfg['a'])-1e-6:
                        rise=min(cfg['r']+cfg['rise'],cfg['r']/cos(cfg['a'])-sideways*tan(cfg['a']))
                        clear=hypot(dx,dy)-cfg['r']
                        x+=ux*(rise+clear-ux*dx-uy*dy)
                        y+=uy*(rise+clear-ux*dx-uy*dy)
                if label=='mounting hole':
                    center=(x,y)
                moved.append((x,y,z,solid,label))
            probes=moved
        for op in part.ops:
            up = direction(cfg, op.plane)
            straight = op.label == 'Slots' or (bearing_plate and op.label == 'Arc slot')
            face=wall_name(cfg.get('family'),op)
            if ('faces' in cfg and face not in cfg['faces']) or op.role != 'cut' or (op.label != 'Holes' and not straight) or not up:
                ops.append(op)
                continue
            loops = []
            for loop in op.loops:
                length = 0.
                if isinstance(loop, Disc) and abs(loop.radius-cfg['r']) < 1e-6:
                    x, y = loop.x, loop.y
                    if (x,y) in pivots:
                        loops.append(loop)
                        continue
                elif (straight and cfg['slots'] and not isinstance(loop, Disc)
                      and len(loop) == 4 and loop[1][1] and loop[3][1]):
                    p, q = loop[0][0], loop[2][2]
                    a, b = loop[0][2], loop[2][0]
                    x, y = (p[0]+q[0])/2, (p[1]+q[1])/2
                    dx, dy = (a[0]+b[0])/2-x, (a[1]+b[1])/2-y
                    if abs(dx*up[1]-dy*up[0]) > 1e-6 or abs(hypot(p[0]-x, p[1]-y)-cfg['r']) > 1e-6:
                        loops.append(loop)
                        continue
                    length = hypot(dx, dy)
                    if dx*up[0]+dy*up[1] > 0:
                        x, y = x+dx, y+dy
                else:
                    loops.append(loop)
                    continue
                count += 1
                if 'counts' in cfg:
                    cfg['counts'][face]=cfg['counts'].get(face,0)+1
                loops.append(path(cfg, up, length, x, y))
                z = op.z + min(thickness, op.depth)/2
                for u, v, solid in tip_tests(cfg, up, x, y):
                    pt = {'XY': (u,v,z), 'XZ': (u,z,v), 'YZ': (z,u,v)}[op.plane]
                    probes.append((*pt, solid, 'teardrop roof. Reduce roof rise or choose Round'))
            ops.append(op._replace(loops=loops))
        parts.append(part._replace(ops=ops, probes=probes))
    return plan._replace(parts=parts), count
