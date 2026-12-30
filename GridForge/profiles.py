"""Plain profiles and build instructions shared by all rotary parts.

Coordinates are in mm. A path consists of (start, point on arc or None, end)
tuples. These types hold no references to the Fusion application.
"""
from collections import namedtuple
from math import atan2, cos, hypot, pi, sin, tau

EPS = 1e-7
SOLID, SPOKES, SWEPT, LIGHT, HONEY = WEBS = ("Solid", "Straight spokes", "Swept spokes",
                                           "Circular windows", "Hex windows")
HOLES, SLOTS, ARC = PATTERNS = ("Round holes", "Radial slots", "Curved slots")
PLAIN, HEAD, NUT = RECESSES = ("Through", "Round head", "Hex nut")

Disc=namedtuple("Disc","x y radius")
Op=namedtuple("Op","role label z depth loops overlap",defaults=(0.,))
Part=namedtuple("Part","name x y ops probes")
Plan=namedtuple("Plan","parts text warnings module rules counts")
Section=namedtuple('Section','role label z depth loops plane end_radius',defaults=('XY',None))
Pad=namedtuple("Pad","pos radius keep hole angle index reach")

def need(condition,msg):
    if not condition:
        raise ValueError(msg)

def polar(r,a):
    return r*cos(a),r*sin(a)

def poly(points):
    return [(a,None,b) for a,b in zip(points,points[1:]+points[:1])]

def regular(n,r,phase=0):
    return poly([polar(r,phase+i*tau/n) for i in range(n)])

def shift(shape,dx=0,dy=0,angle=0):
    co,si=cos(angle),sin(angle)
    def rot(p):
        return (dx+co*p[0]-si*p[1],dy+si*p[0]+co*p[1])
    if isinstance(shape,Disc):
        return Disc(*rot((shape.x,shape.y)),shape.radius)
    return [(rot(a),rot(b) if b else None,rot(c)) for a,b,c in shape]

def capsule(x0,x1,r):
    a,b,c,d=(x0,-r),(x1,-r),(x1,r),(x0,r)
    return [(a,None,b),(b,(x1+r,0),c),(c,None,d),(d,(x0-r,0),a)]

def area(loop):
    if isinstance(loop,Disc):
        return pi*loop.radius**2
    total=0.
    for a,b,c in loop:
        total+=(a[0]*c[1]-a[1]*c[0])/2
        if b is not None:
            chord=hypot(c[0]-a[0],c[1]-a[1])
            ax,ay=b[0]-a[0],b[1]-a[1]
            bx,by=c[0]-b[0],c[1]-b[1]
            cross=ax*by-ay*bx
            angle=2*atan2(cross,ax*bx+ay*by)
            if abs(angle)>1e-7:
                radius=chord/(2*sin(angle/2))
                total+=.5*radius*radius*(angle-sin(angle))
    return abs(total)



class Sections:
    """Collect build operations and material probes for one accessory at a time."""

    def __init__(self, kind, hole_radius):
        self.kind = kind
        self.hole_radius = hole_radius
        self.ops = []
        self.probes = []
        self.notes = []
        self.parts = []

    def add(self, label, loops, z0, depth, plane='XY', role='cut', end_radius=None):
        need(depth > 0, 'A section has no thickness.')
        if loops:
            self.ops.append(Section(role, label, z0, depth, loops, plane, end_radius))

    def stock(self, path, depth, plane='XY'):
        self.add('Stock', [path], 0, depth, plane, 'new')

    def holes(self, points, start, depth, plane='XY'):
        self.add('Holes', [Disc(x, y, self.hole_radius) for x, y in points], start, depth, plane)

    def finish(self, label, dx=0, dy=0):
        self.parts.append(Part(label, dx, dy, self.ops, self.probes))
        self.ops, self.probes = [], []

    def plan(self):
        if self.ops:
            self.finish(self.kind)
        return Plan(self.parts, self.kind + '. ' + ' '.join(self.notes), [], 0, None, [])
