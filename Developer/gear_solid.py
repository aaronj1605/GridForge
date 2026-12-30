"""Independent OpenCascade construction and export for geometry checks."""
from pathlib import Path
import sys
import cadquery as cq
from math import isclose
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from GridForge import gears as g

def wire(path,z=0):
    if isinstance(path,g.Disc):
        return cq.Wire.makeCircle(path.radius,(path.x,path.y,z),(0,0,1))
    def v(p):
        return cq.Vector(*p,z)
    edges=[cq.Edge.makeThreePointArc(v(a),v(b),v(c)) if b else cq.Edge.makeLine(v(a),v(c)) for a,b,c in path]
    curve=cq.Wire.assembleEdges(edges)
    assert curve.IsClosed() and curve.isValid()
    return curve

def make(part):
    body=None
    for op in part.ops:
        solids=[cq.Solid.extrudeLinear(wire(loop,op.z),[],cq.Vector(0,0,op.depth)) for loop in op.loops]
        if op.role=='new':
            body,=solids
        elif op.role=='join':
            body=body.fuse(*solids)
        else:
            body=body.cut(*solids)
    assert body.isValid() and len(body.Solids())==1
    solid=body.Solids()[0]
    assert isclose(solid.Volume(),g.volume(part),rel_tol=2e-6), (solid.Volume(),g.volume(part))
    return solid
