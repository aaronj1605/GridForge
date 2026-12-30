"""2.14 geometry regressions. Optional first argument is the STEP/STL output directory."""
from pathlib import Path
import sys, traceback
from math import isclose, hypot
from check_edges import geo, g, extras as e, save, bevel, check_extras
from GridForge import structures as f, bearings as b, timing as t, profiles as pr

def cases():
    ring=dict(spacer_layout=f.WIDE)
    yield 'Smooth-4',geo.SPACER,ring
    yield 'Smooth-5',geo.SPACER,dict(ring,sp_count=5,sp_grid=e.patterns.CUSTOM,sp_rad1=20.)
    yield 'Web-6',geo.SPACER,dict(spacer_layout=f.RING,sp_count=6,sp_radius=3)
    yield 'Spacer-slots',geo.SPACER,dict(ring,sp_count=5,sp_style1=pr.SLOTS,sp_radius=2)
    yield 'Double-ring',geo.SPACER,dict(ring,sp_style2=pr.ARC,sp_rows=2,sp_steps2=3,sp_travel2=9.,sp_count2=6)
    yield 'Hub-spacer',geo.SPACER,dict(ring,sp_hub=f.ui.HUB[1],sp_radius=2,sp_hole=8.15)
    yield 'Square-tube',e.BOX,dict(box_form=f.ui.FILLET[1])
    yield 'Matching-608',e.BOX,dict(frame_entries=[dict(seat='608',place=b.CENTER)],face_edit=True,main_layout=geo.SLOT_ONLY)
    yield 'Split-tube',e.BOX,dict(box_square=False,rise=4,box_split=f.ui.SPLITS[1],box_form=f.ui.FILLET[2],face_edit=True,box_mirror=False,top_layout=geo.SLOTTED)
    yield 'Triangular-grid',e.GUSSET,dict(gusset_shape=f.BRACE,rise=4,span=2,bend=f.INNER)
    yield 'Triangular-slots',e.GUSSET,dict(gusset_shape=f.BRACE,rise=5,span=3,rib_layout=geo.SLOT_ONLY,rib_side='Both sides')
    yield 'Triangular-608',e.GUSSET,dict(gusset_shape=f.BRACE,rise=6,length=7,frame_entries=[dict(seat='608',place=b.AUTO)])
    yield 'Pivot',e.ANGLE,dict(angle_size=f.LARGE,arc_n=2,arc_delta=19.05,extra_out=4,extra_back=1,arm_cuts=geo.SLOTTED)
    yield 'Pivot-360',e.ANGLE,dict(angle_size=f.LARGE,arc_to=360,arc_brg=True,seat='608',extra_out=2,arm_cuts=geo.ALL)
    yield 'Beam-608',e.CRANK,dict(arm=e.GRID,arm_brg='Pivot',seat='608',pin_d=4.2)
    yield 'Collar-40',e.COLLAR,dict(shaft='40 mm')
    yield 'Coupler-20-8',e.COUPLER,dict(shaft='20 mm',second='8 mm')
    yield 'GT2-30T-45',e.GT2,dict(gt_make=t.ONE,gt_a='30',gt_slope=t.BOTH)
    yield 'Wheel-608',e.WHEEL,dict(pulley_center=t.SEAT,seat='608',make_tire=False,circles=0)
    yield 'Disk-608',e.PLATE,dict(pulley_center=t.SEAT,seat='608',thickness=9.,circles=0)
    yield 'Triangular-windows',e.GUSSET,dict(gusset_shape=f.BRACE,rise=6,length=7,rib_save=True,rib_layout=geo.OUTSIDE)

def main():
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else None
    failed=[]
    for name,k,kw in cases():
        if len(sys.argv)>2 and name not in sys.argv[2:]:continue
        try:
            s=dict(kind=k,pitch=12.7,thickness=3.175,bore=5.3)
            s.update(kw)
            if k==geo.SPACER:
                s=dict(geo.DEFAULTS,**s)
                s.update(height=3.175,diameter=10.)
                plan=f.spacers(s,kw)
            else:plan=e.plan(k,s)
            s['plan']=plan
            for index,part in enumerate(plan.parts):
                paths=part.ops
                raw=check_extras.build(part)
                g.inspect(part,raw.isInside)
                if name=='GT2-30T-45':
                    op={o.label:o for o in paths}
                    lower,upper,lane=[op[l] for l in ('Lower taper','Upper taper','Toothed track')]
                    radius=max(hypot(*a) for a,_,_ in lane.loops[0])
                    assert isclose(lane.depth,6.6) and isclose(lane.z+lane.depth,upper.z)
                    assert isclose(lower.z+lower.depth,lane.z)
                    assert isclose(upper.loops[0].radius,radius) and isclose(lower.end_radius,radius)
                    assert isclose(upper.end_radius-radius,upper.depth) and isclose(lower.loops[0].radius-radius,lower.depth)
                if name=='Matching-608':assert len([x for x in paths if x.label=='Seat'])==2
                if name=='Triangular-grid':assert any(o.label=='Holes' and o.plane=='XZ' and len(o.loops)>=3 for o in paths)
                if name.startswith('Smooth'):
                    assert isclose(paths[0].loops[0].radius-paths[1].loops[0].radius,10.)
                    assert len(paths[-1].loops)==int(name[-1])
                obj=bevel(raw,part,s,[])
                g.inspect(part,obj.isInside)
                save(obj,folder,name if not index else name+('-top' if k==e.BOX else '-arm'))
            print('PASS',name,flush=True)
        except Exception:
            traceback.print_exc()
            print('FAIL',name,flush=True)
            failed.append(name)
    assert not failed,failed
if __name__=='__main__':main()
