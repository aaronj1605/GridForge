"""Regression tests for windows and round-ended slots, in mm."""
from check_models import build, mesh_check, verify, cq, g
from math import pi

def check(out=None):
    p,d,t = 12.7,5.3,3.175
    if out:
        out.mkdir(exist_ok=True,parents=True)
    def compare(name, settings, plain, area):
        obj, = build(g.plan(settings))
        ref, = build(g.plan(dict(settings,**plain)))
        bb = ref.BoundingBox()
        dims = (bb.xlen,bb.ylen,bb.zlen)
        vol = ref.Volume()-area*t
        verify(obj,dims,vol)
        if out:
            step, mesh = out/(name+'.step'), out/(name+'.stl')
            obj.exportStep(str(step))
            verify(cq.importers.importStep(str(step)).val(),dims,vol)
            obj.exportStl(str(mesh),tolerance=.005,angularTolerance=.06,relative=False)
            mesh_check(mesh,vol)
        return obj.translate((-bb.xmin,-bb.ymin,-bb.zmin))

    solid = dict(saving=g.SOLID)
    for m in (2,3,10):
        compare('frame'+str(m),dict(kind=g.PLATE,columns=5,rows=4,plate_pattern=g.OUTSIDE,
            saving=g.CENTER,margin=m),solid,(4*p-d-2*m)*(3*p-d-2*m))
    w = p-d-4
    for mode,area in [(g.COLS,3*w*(5*p-4)),(g.ROWS,4*w*(4*p-4)),(g.GRID,12*w*w)]:
        compare(mode,dict(kind=g.PLATE,columns=4,rows=5,saving=mode,margin=2),solid,area)
    compare('beam-windows',dict(kind=g.BEAM,saving=g.BETWEEN,holes=6),solid,5*w*(p-4))
    compare('angle',dict(kind=g.ANGLE,saving=g.BETWEEN,base_positions=10,upright_positions=2,
            base_first=2),solid,8*w*(p-4))
    compare('angle-skips',dict(kind=g.ANGLE,saving=g.BLANKS,base_positions=6,upright_positions=4,
            base_first=4,upright_first=3),solid,(6*p-d-2*t-8)*(p-4))
    for seat,diam,relief in [(g.PLAIN,d,d),(g.HEAD,5.2,10.5),(g.NUT,5,8.2*2/3**.5)]:
        length=9*p-relief-6
        area=(length-diam)*diam+pi*(diam/2)**2
        s=compare('slot-'+seat,dict(kind=g.BEAM,holes=10,beam_pattern=g.SLOTTED,pocket=seat,
            bore=diam),dict(beam_pattern=g.END_ONLY),area)
        for x,y,inside in [(p/2,p/2,False),(9.5*p,p/2,False),(5*p,(p+diam)/2-.01,False),
                           (5*p,(p+diam)/2+.01,True),((p+relief)/2+1.5,p/2,True)]:
            assert s.isInside((x,y,t/2))==inside
    build(g.plan(dict(kind=g.PLATE,plate_pattern=g.SLOTTED,columns=8,rows=4,first_row=2)))
    for cfg in [dict(kind=g.PLATE,saving=g.COLS,margin=10),dict(kind=g.PLATE,saving=g.CENTER),
                dict(kind=g.ANGLE,saving=g.BLANKS,mount=g.OUTER,base_first=1,upright_first=1),dict(kind=g.BEAM,beam_pattern=g.SLOTTED,holes=2),
                dict(kind=g.BEAM,beam_pattern=g.SLOTTED,slot_gap=0),
                dict(kind=g.PLATE,saving=g.COLS,pocket=g.HEAD,margin=2)]:
        try:
            g.plan(cfg)
        except ValueError:
            continue
        raise AssertionError('Invalid layout allowed '+repr(cfg))

if __name__=='__main__':
    check()
