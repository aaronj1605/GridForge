"""Wide and mixed-pattern bracket regression checks."""
from check_models import build,g,mesh_check,verify,cq
from math import pi,isclose
cases=[
 ('Mixed',dict(width=3,base_positions=5,upright_positions=4,base_pattern=g.SLOTTED)),
 ('Both',dict(width=4,base_positions=5,upright_positions=4,base_pattern=g.SLOTTED,upright_pattern=g.SLOTTED)),
 ('Cross',dict(width=5,base_positions=4,upright_positions=3,base_direction=g.ACROSS,
             base_pattern=g.SLOT_ONLY,upright_pattern=g.SLOTTED,upright_direction=g.ACROSS)),
 ('Short',dict(width=3,base_positions=10,upright_positions=2,base_first=2,upright_first=1,mount=g.OUTER,
             base_pattern=g.SLOTTED,upright_pattern=g.SLOT_ONLY)),
 ('Single',dict(width=1,base_positions=5,base_first=2,upright_positions=4,upright_pattern=g.SLOTTED)),
 ('Start',dict(width=3,base_positions=5,upright_positions=5,base_first=3,upright_first=2,
              upright_pattern=g.SLOTTED,saving=g.OFFSET)),
 ('Wide',dict(width=4,base_positions=3,upright_positions=4,base_first=2,saving=g.OFFSET)),
 ('Rows',dict(width=3,base_first=3,upright_first=3,saving=g.OFFSET)),
 ('Between',dict(width=2,base_positions=4,upright_first=2,saving=g.BETWEEN)),
 ('Skips',dict(width=2,base_positions=4,base_first=2,upright_first=2,saving=g.BLANKS)),
 ('Across',dict(width=3,base_positions=4,base_direction=g.ACROSS,base_pattern=g.SLOTTED,
                upright_direction=g.ACROSS,upright_pattern=g.SLOT_ONLY,pitch=14,bore=5.2,slot_gap=2.5))]
def check(out=None):
    for name,cfg in cases:
        s=dict(g.DEFAULTS,kind=g.ANGLE,**cfg)
        layout=g.plan(s,start_mm=31.6)
        part=layout.parts[0]
        m,=build(layout)
        p,t,d=s['pitch'],s['thickness'],s['bore']
        dims=(p*s['width'],p*s['base_positions']+g.shift_mm(s,'base'),p*s['upright_positions']+g.shift_mm(s,'upright'))
        verify(m,dims,m.Volume())
        holes=slots=0
        origin=part.features[0].x.n
        for leg in ('base','upright'):
            nx=s['width']
            ny=s[leg+'_positions']-s[leg+'_first']+1
            pat=s[leg+'_pattern']
            across=s[leg+'_direction']==g.ACROSS
            repeats=ny if across else nx
            if pat==g.ALL:
                holes+=nx*ny
            else:
                slots+=repeats
                if pat==g.SLOTTED:holes+=2*repeats
            for i in range(nx):
                for j in range(ny):
                    x=origin+(i+.5)*p
                    y=(s[leg+'_first']+j-.5)*p+g.shift_mm(s,leg)
                    point=(x,y,t/2) if leg=='base' else (x,t/2,y)
                    assert not m.isInside(point)
        assert g.inspect_rims(part,p,s,m.isInside)==holes
        assert g.inspect_slots(part,p,s,m.isInside)==slots
        assert len(m.Solids())==1 and m.isValid()
        if out:
            out.mkdir(exist_ok=True,parents=True)
            path=out/('bracket-'+name)
            step=path.with_suffix('.step')
            mesh=path.with_suffix('.stl')
            # Move the outside of the bend to the origin.
            m=m.translate((-origin,0,0))
            m.exportStep(str(step))
            verify(cq.importers.importStep(str(step)).val(),dims,m.Volume())
            m.exportStl(str(mesh),tolerance=.005,angularTolerance=.06,relative=False)
            mesh_check(mesh,m.Volume())
        print(name,holes,'holes,',slots,'slots verified')
    for opt in [dict(width=0),dict(width=41),dict(base_positions=2,base_pattern=g.SLOTTED),
                dict(base_first=3,base_pattern=g.SLOT_ONLY),dict(upright_pattern=g.SLOT_ONLY,upright_direction=g.ACROSS),
                dict(width=2,upright_pattern=g.SLOTTED,upright_direction=g.ACROSS),
                dict(base_pattern=g.SLOTTED,slot_gap=18),dict(base_pattern=g.SLOT_ONLY,upright_pattern=g.SLOT_ONLY,saving=g.BETWEEN)]:
        try:g.plan(dict(opt,kind=g.ANGLE))
        except ValueError:continue
        raise AssertionError(opt)
    g.plan(dict(kind=g.ANGLE,width=40,base_positions=17,upright_positions=17))
if __name__=='__main__':
    check()
