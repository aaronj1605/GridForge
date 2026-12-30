"""Build the new solids in OpenCascade and optionally export checked STEP and STL files."""
from pathlib import Path
import sys
import traceback
from check_edges import geo, g, extras as e, save, bevel, check_extras
from GridForge import structures as f, bearings as b, timing as t

def cases():
    yield 'FS90-C',e.MOTOR,dict(mount=e.SERVO,servo='FEETECH FS90-C')
    yield 'Crank-grid',e.CRANK,dict(arm=e.GRID)
    yield 'GT2-24T-through',e.GT2,dict(gt_make=t.ONE)
    yield 'Spacers-grid',geo.SPACER,dict(spacer_layout=f.GRID,sp_y=2,sp_x=3)
    yield 'Spacers-circle',geo.SPACER,dict(spacer_layout=f.RING)
    yield 'Spacers-6',geo.SPACER,dict(spacer_layout=f.RING,sp_grid=e.patterns.CUSTOM,sp_count=6)
    yield 'U-internal',e.CHANNEL,dict(bend=f.INNER,rise=3,span=4,face_edit=True,main_layout=geo.SLOT_ONLY)
    yield 'C-mixed',e.CCHANNEL,dict(bend=f.INNER,bend_b=f.OUTER,rise=4,span=4,face_edit=True,
                                 pair_faces=False,a_layout=geo.SLOTTED,b_layout=geo.MANUAL,b_rows='1,2-4,5 | odd')
    yield 'C-lips',e.CCHANNEL,dict(lip=12.7,face_edit=True,lip_layout=geo.SLOT_ONLY)
    yield 'Z-external',e.STEP,dict(z_low=2,z_high=3,rise=4,bend=f.OUTER,mate_a=4.,face_edit=True,main_layout=geo.SLOTTED)
    yield 'Z-internal',e.STEP,dict(z_low=2,z_high=3,rise=5,bend=f.INNER,face_edit=True,a_layout=geo.SLOT_ONLY)
    yield 'Angle-plate',e.ANGLE,dict(angle_size=f.LARGE,arc_n=2)
    yield 'Gusset-brace',e.GUSSET,dict(gusset_shape=f.BRACE)
    yield 'Gusset-60',e.GUSSET,dict(gusset_shape=f.FREE,span=5)
    yield 'Gusset-bearing',e.GUSSET,dict(gusset_entries=[dict(seat='608')],span=5)
    yield 'Gusset-608-default',e.GUSSET,dict(gusset_entries=[dict(seat='608')])
    yield 'Gusset-double',e.GUSSET,dict(gusset_entries=[dict(seat='625'),dict(seat='625')],span=9)
    yield 'Coupler-5-8',e.COUPLER,dict(direct_sizes=True)
    yield 'Auto-spread',e.PLATE,dict(circles=2,ring_steps2=1)

def main():
    target=Path(sys.argv[1]) if len(sys.argv)>1 else None
    fail=[]
    for name,k,kw in cases():
        try:
            s=dict(kind=k,pitch=12.7,thickness=3.175,bore=5.3,**kw)
            if k==geo.SPACER:
                s=dict(geo.DEFAULTS,**s)
                s.update(height=3.175,diameter=10.)
                plan=f.spacers(s,kw)
            else:plan=e.plan(k,s)
            if name=='Auto-spread':assert 'moved' in plan.text,plan.text
            s['plan']=plan
            for index,part in enumerate(plan.parts):
                body=check_extras.build(part)
                g.inspect(part,body.isInside)
                tags=['slots'] if any(op.label in ('Slots','Arc slot') for op in part.ops) else []
                if name=='FS90-C':
                    assert not body.isInside((0,0,1.5))
                    tags=['windows','holes']
                if name=='U-internal':
                    assert body.isInside((9.525,6.35,1.5))
                    assert not body.isInside((22.225,18,1.5))
                obj=bevel(body,part,s,tags)
                g.inspect(part,obj.isInside)
                save(obj,target,name if not index else name+'-arm')
            print('PASS',name,flush=True)
        except Exception:
            fail.append(name)
            traceback.print_exc()
            print('FAIL',name,flush=True)
    assert not fail,fail
if __name__=='__main__':main()
