"""Measure GridForge motor plates in solid geometry. Optional STEP/STL exports."""
import sys
import traceback
from pathlib import Path
from math import hypot,isclose
from check_edges import geo, g, extras as e, save, bevel, check_extras
from GridForge import motor_mount as m, print_profile as pp

BASE=dict(kind=e.MOTOR, pitch=12.7,bore=5.3,thickness=3.175)
CUSTOM=dict(mp_size=m.CUSTOM,mp_cols=9,mp_rows=7,mp_r=3.)
MOVE=dict(mp_slide=True,mp_axis=geo.HORIZONTAL,mp_travel=6.)


def cases():
    yield 'NEMA17-adjustable',dict(CUSTOM,**MOVE,mp_pattern=geo.OUTSIDE,mp_t=4.)
    yield 'NEMA17-slots',dict(CUSTOM,mp_pattern=geo.SLOT_ONLY,mp_dir=geo.VERTICAL,mp_distance=28.)
    yield 'NEMA17-grid',dict(CUSTOM,mp_pattern=geo.ALL,mp_at=m.GRID,mp_col=4,mp_row=4)
    yield 'NEMA11-custom-rows',dict(CUSTOM,stepper='NEMA 11',mp_custom='1,2-8,9 | odd',mp_pattern=geo.MANUAL)
    yield 'NEMA23-ends',dict(CUSTOM,stepper='NEMA 23',mp_pattern=geo.SLOTTED,mp_slide=True,mp_travel=5.)
    yield 'FS90C-vertical',dict(mount=e.SERVO,servo='FEETECH FS90-C',mp_size=m.CUSTOM,mp_cols=7,
                              mp_rows=5,mp_slide=True,mp_travel=8.,mp_pattern=geo.ALL,mp_r=3.)
    yield 'DC25-adjustable',dict(MOVE,mount=e.DC,mp_pattern=geo.SLOTTED,mp_r=2.)
    yield 'Square-offset',dict(CUSTOM,mount=e.GENERIC,mp_at=m.OFFSET,mp_corner=m.CORNERS[3],
                               mp_x=35.,mp_y=40.,mp_pattern=geo.CORNER_ONLY,mp_slide=True,mp_travel=4.)
    yield 'Teardrop-frame',dict(CUSTOM,mp_pattern=geo.SLOT_ONLY,mp_dir=geo.VERTICAL,mp_cols=7)


def check(name,opts):
    s=dict(BASE,**opts)
    s['thickness']=s.get('mp_t') or s['thickness']
    plan=e.plan(e.MOTOR,s)
    if name=='Teardrop-frame':
        plan,n=pp.sections(plan,pp.roof(pp.SLIGHT,'+Y',s['bore'],slots=True),s['thickness'])
        assert n>0
    s['plan']=plan
    part,=plan.parts
    ops={op.label: op for op in part.ops}
    typ=opts.get('mount',e.STEPPER)
    tags=['windows' if typ==e.SERVO else 'bore','holes','outside']
    if 'Slots' in ops:tags.append('slots')
    raw=check_extras.build(part)
    g.inspect(part,raw.isInside)
    obj=bevel(raw,part,s,tags)
    g.inspect(part,obj.isInside)
    assert len(obj.Solids())==1 and obj.isValid()
    box=obj.BoundingBox()
    assert isclose(box.zlen,s['thickness'],abs_tol=1e-5)
    if 'mp_cols' in opts:
        assert isclose(box.xlen,opts['mp_cols']*12.7,abs_tol=1e-5)
        assert isclose(box.ylen,opts['mp_rows']*12.7,abs_tol=1e-5)
    if name=='NEMA17-grid':
        pilot=ops['Center'].loops[0]
        assert isclose(pilot.x,-12.7) and isclose(pilot.y,0,abs_tol=1e-6)
        assert len(ops['Holes'].loops)==38
        assert all(max(abs(q.x-pilot.x),abs(q.y-pilot.y))>26.6 for q in ops['Holes'].loops)
    if name=='NEMA17-slots':
        assert 'Holes' not in ops and len(ops['Slots'].loops)==4
        for slot in ops['Slots'].loops:
            assert isclose(hypot(*(a-b for a,b in zip(slot[0][0],slot[0][2]))),28.)
    if name=='Square-offset':
        assert len(ops['Holes'].loops)==4
        assert not obj.isInside((9*12.7/2-35.,7*12.7/2-40.,1.5))
    if name=='NEMA17-adjustable':
        assert len(ops['Holes'].loops)==28
        for u,v,r in [(0.,0.,11.25)]+[(x,y,1.65) for x in (-15.5,15.5) for y in (-15.5,15.5)]:
            for sign in (-1,1):
                assert not obj.isInside((u+sign*(3+r-.03),v,2.))
                assert obj.isInside((u+sign*(3+r+.03),v,2.))
                assert not obj.isInside((u,v+sign*(r-.03),2.))
                assert obj.isInside((u,v+sign*(r+.03),2.))
    if name=='FS90C-vertical':
        for sign in (-1,1):
            assert not obj.isInside((0.,sign*10.45,1.6))
            assert obj.isInside((0.,sign*10.55,1.6))
            assert not obj.isInside((13.5,sign*4.91,1.6))
            assert obj.isInside((13.5,sign*4.99,1.6))
    return obj


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else None
    failed=[]
    for name,opts in cases():
        if len(sys.argv)>2 and name not in sys.argv[2:]:continue
        try:
            save(check(name,opts),folder,name)
            print('PASS',name,flush=True)
        except Exception:
            failed.append(name)
            traceback.print_exc()
    if failed:raise SystemExit(str(failed))
