"""Independent solid, volume, clearance, connectivity and failure checks."""
from check_models import build,g,mesh_check,verify,cq
from math import isclose, hypot, cos, sin, tau
cases=[
 ('Frame',dict(kind=g.PLATE,plate_pattern=g.OUTSIDE,columns=5,rows=5,offset=2)),
 ('Grid',dict(kind=g.PLATE,columns=4,rows=5,offset=2)),
 ('Beam',dict(kind=g.BEAM,holes=10,offset=2)),
 ('Angle',dict(kind=g.ANGLE,base_positions=10,upright_positions=3,base_first=2,offset=3)),
 ('Center10',dict(kind=g.PLATE,plate_pattern=g.OUTSIDE,offset=10)),
 ('Hex',dict(kind=g.PLATE,pocket=g.NUT,offset=2)),
 ('Head',dict(kind=g.PLATE,pocket=g.HEAD,offset=2)),
 ('Corners',dict(kind=g.PLATE,plate_pattern=g.CORNER_ONLY,offset=3,first_row=2,first_col=2)),
 ('Ends',dict(kind=g.BEAM,holes=8,offset=10,beam_pattern=g.END_ONLY)),
 ('OneCol',dict(kind=g.PLATE,first_col=5,rows=4,offset=2)),
 ('OneRow',dict(kind=g.PLATE,rows=1,offset=2,rib=3))]
def check(out=None):
    for name,config in cases:
        s=dict(g.DEFAULTS,**config)
        s['saving']=g.OFFSET
        plan=g.plan(s,start_mm=70.3)
        part=plan.parts[0]
        m,=build(plan)
        ref,=build(g.plan(dict(s,saving=g.SOLID),start_mm=70.3))
        windows=[f for f in part.features if f.shape=='scallop']
        removed=sum(f.area*f.nx.n*f.ny.n*s['thickness'] for f in windows)
        assert removed>0 and isclose(ref.Volume()-m.Volume(),removed,rel_tol=1e-7)
        assert m.isValid() and len(m.Solids())==1
        holes=[(f.x.n+i*s['pitch'],f.y.n+j*s['pitch'],f.plane) for f in part.features
               if f.op=='cut' and f.shape=='round' and f.distance.n==s['thickness']
               for i in range(int(f.nx.n)) for j in range(int(f.ny.n))]
        assert g.inspect_rims(part,s['pitch'],s,m.isInside)==len(holes)
        # Independently check offset arcs relative to the actual drill pattern.
        radius=g.opening_specs(s)/2+s['offset']
        for f in windows:
            for i in range(int(f.nx.n)):
                for j in range(int(f.ny.n)):
                    x,y=f.x.n+i*s['pitch'],f.y.n+j*s['pitch']
                    for a,mid,c in f.path:
                        if mid:
                            for pt in (a,mid,c):
                                dist=min(hypot(x+pt[0]-u,y+pt[1]-v) for u,v,pl in holes if pl==f.plane)
                                assert abs(dist-radius)<1e-5
        if name=='Grid':
            for simulate in (lambda v:False,lambda v:True):
                try:
                    g.inspect_rims(part,s['pitch'],s,simulate)
                except RuntimeError:
                    continue
                raise AssertionError("Broken rim or missing bore was accepted")
        if out:
            out.mkdir(exist_ok=True,parents=True)
            path=out/('offset-'+name)
            step=path.with_suffix('.step')
            mesh=path.with_suffix('.stl')
            m.exportStep(str(step))
            bb=ref.BoundingBox()
            verify(cq.importers.importStep(str(step)).val(),(bb.xlen,bb.ylen,bb.zlen),m.Volume())
            m.exportStl(str(mesh),tolerance=.005,angularTolerance=.06,relative=False)
            mesh_check(mesh,m.Volume())
        print('Offset',name,len(holes),'rims passed.')
    for cfg in (dict(kind=g.BEAM,offset=4), dict(kind=g.PLATE,offset=10),
                dict(kind=g.ANGLE,base_first=3,upright_first=3),
                dict(kind=g.BEAM,offset=0), dict(kind=g.PLATE,rib=0),
                dict(kind=g.PLATE,rib=7),dict(kind=g.BEAM,pocket=g.HEAD,offset=3)):
        try:
            g.plan(dict(cfg,saving=g.OFFSET))
        except ValueError:
            continue
        raise AssertionError('Invalid offset allowed: '+repr(cfg))

if __name__=='__main__':
    check()
