"""Optional standalone geometry and export checks. Python 3.12 + CadQuery 2.7.
No Fusion installation needed. Does not exercise the Fusion UI or solver.
Run 'python check_models.py' to test or pass '--out NEW_FOLDER' for exports.
"""
import argparse
from collections import Counter
from math import isclose, pi, sqrt
from pathlib import Path
import struct
import sys
import cadquery as cq
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from GridForge import geometry as g

def tool(f, dx, dy):
    x, y = f.x.n + dx, f.y.n + dy
    a, z = f.a.n, f.distance.n
    w = cq.Workplane(f.plane)
    if f.path:
        def pt(a):
            return (x+a[0],y+a[1])
        w=w.moveTo(*pt(f.path[0][0]))
        for a,mid,b in f.path:
            w=w.threePointArc(pt(mid),pt(b)) if mid else w.lineTo(*pt(b))
        return w.close().extrude(z if f.plane=='XY' else -z).val()
    if f.shape == 'round':
        return w.center(x, y).circle(a/2).extrude(z if f.plane == 'XY' else -z).val()
    if f.shape == 'hex':
        points = [(u.n+dx, v.n+dy) for u, v in g.hex_points(f)]
        return w.polyline(points).close().extrude(z).val()
    b = f.b.n
    if f.shape in ('slot','vslot'):
        profile=(w.center(x+a/2,y).slot2D(a+b,b) if f.shape=='slot' else
                 w.center(x,y+a/2).slot2D(a+b,b,90))
        return profile.extrude(z if f.plane=='XY' else -z).val()
    if f.shape == 'box':
        return w.center(x+a/2, y+b/2).rect(a,b).extrude(z if f.plane=='XY' else -z).val()
    raise ValueError(f.shape)

def build(plan):
    solids = []
    p = plan.pitch.n
    for part in plan.parts:
        body = None
        finished = False
        for f in part.features:
            if f.op == 'cut' and not finished:
                finished = True
                for rounding, size in [(True, part.radius.n), (False, part.chamfer.n)]:
                    if not size: continue
                    solid = body.Solids()[0]
                    edges = [e for e in solid.Edges() if g.use_edge(part, e.startPoint().toTuple(), e.endPoint().toTuple(), rounding)]
                    if rounding:
                        assert len(edges)==4
                        body = solid.fillet(size,edges)
                    else:
                        assert len(edges) >= 2
                        body = solid.chamfer(size,None,edges)
                    assert body.isValid() and body.Volume() < solid.Volume()
            tools = [tool(f, i*p, j*p) for i in range(int(f.nx.n)) for j in range(int(f.ny.n))]
            if f.op == 'new':
                body = tools[0]
            elif f.op == 'join':
                body = body.fuse(*tools).clean()
            else:
                body = body.cut(*tools).clean()
        assert body.isValid() and len(body.Solids()) == 1
        solids.append(body.Solids()[0])
    return solids

def verify(solid, dims, vol):
    assert solid.isValid()
    bb = solid.BoundingBox()
    assert all(isclose(u,v,abs_tol=0.00001) for u,v in zip((bb.xlen,bb.ylen,bb.zlen),dims))
    assert isclose(solid.Volume(), vol, rel_tol=1e-7)

def mesh_check(path, expected):
    data = path.read_bytes()
    n, = struct.unpack_from('<I',data,80)
    assert len(data)==84 + 50*n and n > 0
    edges = Counter()
    vol = 0.0
    for tri in struct.iter_unpack('<12fH',data[84:]):
        u, v, w = tri[3:6], tri[6:9], tri[9:12]
        assert len({u,v,w}) == 3
        edges.update([(u,v),(v,w),(w,u)])
        vol += cq.Vector(*u).dot(cq.Vector(*v).cross(cq.Vector(*w)))/6
    assert all(count==1 and edges[b,a]==1 for (a,b),count in edges.items())
    assert isclose(vol,expected,rel_tol=0.001)

def bevel_loss(length, width, r, c):
    perimeter = 2*(length+width) - (8-2*pi)*r
    return perimeter*c*c - (2*pi if r else 8)*c**3/3

def variations():
    for seat in g.SEATS:
        for kind in [g.BEAM,g.PLATE]:
            opts = dict(kind=kind, pocket=seat, thickness=6.35, depth=3, pitch=13,
                        holes=7, columns=3, rows=3)
            shape, = build(g.plan(opts, start_mm=97))
            bore=pi*(5.3/2)**2
            area = {g.HEAD:pi*(10.5/2)**2,g.NUT:sqrt(3)*8.2**2/2,g.PLAIN:bore}[seat]
            count, outline, dims = ((7,(6+pi/4)*13**2,(91,13,6.35)) if kind==g.BEAM
                                      else (9,39**2,(39,39,6.35)))
            if kind==g.PLATE: outline -= (4-pi)*4
            loss = bevel_loss(*dims[:2],6.5 if kind==g.BEAM else 2,.4)
            verify(shape,dims,(outline-count*bore)*6.35-count*(area-bore)*3-loss)
    for kind in (g.SPACER,g.ANGLE):
        build(g.plan(dict(kind=kind, bore=5.3)))
    for kind in (g.BEAM, g.PLATE):
        for end in g.ENDS:
            for c in (0,.3):
                obj,=build(g.plan(dict(kind=kind,ends=end,rows=1,columns=5,chamfer=c)))
                r={g.FULL:6.35, g.CUSTOM:2, g.SQUARE:0}[end]
                vol=(63.5*12.7 - (4-pi)*r*r - 5*pi*2.65**2)*3.175
                verify(obj,(63.5,12.7,3.175),vol-bevel_loss(63.5,12.7,r,c))
    build(g.plan(dict(kind=g.ANGLE,corners=g.SQUARE)))
    for opt in (dict(pitch=5), dict(chamfer=-.1), dict(chamfer=1.6),
                dict(kind=g.BEAM,ends=g.CUSTOM,radius=6.35), dict(kind=g.PLATE,radius=.29),
                dict(kind=g.PLATE, pocket=g.HEAD, chamfer=1.15),dict(kind=g.BEAM,pocket=g.NUT,depth=3.1),
                dict(kind=g.PLATE,pocket=g.HEAD,head=12.0),
                dict(kind=g.SPACER,diameter=6.0),dict(kind=g.BEAM,holes=1)):
        try:
            g.plan(opt)
        except ValueError:
            continue
        raise AssertionError('Invalid option was allowed: '+repr(opt))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out',type=Path)
    args = parser.parse_args()
    variations()
    from check_patterns import run
    run()
    from check_cutouts import check
    check(args.out)
    import check_offsets
    check_offsets.check(args.out)
    import check_brackets
    check_brackets.check(args.out)
    print("Geometry and option checks passed.")
