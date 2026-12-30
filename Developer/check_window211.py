"""Check tangent fillets, material, beveled solids and optional STEP/STL exports."""
from check_edges import g,extras as e,gear_solid,check_extras,bevel,save,sys,Path
from math import hypot, isclose
from GridForge import window_fillet
from types import SimpleNamespace as NS
out=Path(sys.argv[1]) if len(sys.argv)>1 else None

def inspect(loop,expected=None):
    edges=gear_solid.wire(loop).Edges()
    assert len(edges)==len(loop)
    # Wires can return reordered edges. Construct ordered individual edge checks.
    cq=gear_solid.cq
    previous=None
    for i,(a,b,c) in enumerate(loop+[loop[0]]):
        if b is None:
            edge=cq.Edge.makeLine((*a,0.),(*c,0.))
        else:
            edge=cq.Edge.makeThreePointArc((*a,0.),(*b,0.),(*c,0.))
        if i and previous is not None:
            assert (previous.endPoint()-edge.startPoint()).Length<1.e-6
            assert previous.tangentAt(1.).dot(edge.tangentAt(0.))>.9999999
        if i%2 and expected is not None:
            assert isclose(edge.radius(),expected,abs_tol=1e-6),(i,edge.radius(),expected)
        previous=edge

def checks():
    for style in (g.SPOKES,g.SWEPT,g.HONEY):
        for count in (3,4,6,10):
            for width in (1.6,7.,21.):
                opts=dict(g.DEFAULTS,web=style,windows=count,spoke=4.5)
                s=NS(**opts)
                a,b=12.,12.+width
                rules=NS(wall=1.35,line=.45)
                s.window_fillet=0.
                raw=g.windows(s,rules,a,b)[0]
                area=g.area(raw)
                for rad in (.25,2.,50.):
                    s.window_fillet=rad
                    new=g.windows(s,rules,a,b)[0]
                    assert 0<g.area(new)<area
                    inspect(new)
                    area=g.area(new)+1e-7
    print('Corner tangencies and retained material passed.',flush=True)

def model(name,kind,expected,export=False,**kw):
    def plan(extra):
        settings=dict(kind=kind,thickness=3.175,bore=5.3,pitch=12.7)
        if kind==g.PART:
            settings['gear']={**kw,**extra}
            layout=g.plan(settings['gear'])
        else:
            settings.update(spoked=True,**kw)
            settings.update(extra)
            layout=e.plan(kind,settings)
        settings['plan']=layout
        return settings,layout
    s,layout=plan({})
    _,plain=plan(dict(window_fillet=0.))
    part=layout.parts[0]
    print(name,layout.text,flush=True)
    def openings(piece):
        return next(o.loops for o in piece.ops if o.label=='Web windows')
    def rest(piece):return [o for o in piece.ops if o.label!='Web windows']
    assert rest(part)==rest(plain.parts[0])
    win,sharp=openings(part),openings(plain.parts[0])
    assert len(win)==len(sharp) and len(win[0])==2*len(sharp[0])
    for loop,before in zip(win,sharp):
        assert 0<g.area(loop)<g.area(before)
        inspect(loop,expected)
    solid=gear_solid.make(part) if kind==g.PART else check_extras.build(part)
    g.inspect(part,solid.isInside)
    body=bevel(solid,part,s,['windows'])
    assert body.isValid() and len(body.Solids())==1
    g.inspect(part,body.isInside)
    if out and export:save(body,out,name)
    print('Passed',name,flush=True)

if __name__=='__main__':
    checks()
    model('Wheel-R2',e.WHEEL,2.,True,make_tire=False,wheel_od=63.5,circles=1,spokes=5)
    model('Wheel-Radial',e.WHEEL,.57,make_tire=False,ring_pattern1=g.SLOTS)
    model('Disk-R2',e.PLATE,2.,True)
    model('Pulley-R1',e.PULLEY,1.,drum=51.,window_fillet=1.)
    model('GT2-R2',e.GT2,2.,gt_make=e.timing.ONE,gt_a='64')
    model('Gear-R2',g.PART,2.,True,web=g.SPOKES,teeth=40)
    model('Swept-R2',g.PART,2.,web=g.SWEPT,teeth=40)
    model('Hex-R1',g.PART,1.,web=g.HONEY,teeth=36,window_fillet=1.)
    print('8 filleted solids passed.')
