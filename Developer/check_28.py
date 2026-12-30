"""Digital solids, clearances, bevels and exported references for version 2.8."""
from check_edges import geo, g, extras as e, gear_solid, check_extras, build, bevel, save, sys, Path
from GridForge import running as run, patterns as p, bearings as b, timing as t
from math import isclose,pi,hypot
import traceback
target=Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!='-' else None
group=sys.argv[2] if len(sys.argv)>2 else 'all'
failures=[]
total=0
def check(name,kind,export=True,**kw):
    global total
    print('Trying',name,flush=True)
    try:
        s=dict(kind=kind,pitch=12.7,thickness=3.175,bore=5.3,**kw)
        if kind in geo.KINDS:
            entries=s.pop('entries',None)
            s={**geo.DEFAULTS,**s}
            if entries:plan=b.plate(s,entries)
            else:plan=geo.plan(s)
        elif kind==g.PART:
            s['gear']=kw
            plan=g.plan(kw)
        else:plan=e.plan(kind,s)
        s['plan']=plan
        for i,part in enumerate(plan.parts):
            stock=hasattr(part,'features')
            if stock:body=build(plan)[0]
            elif kind==g.PART:body=gear_solid.make(part)
            else:body=check_extras.build(part)
            if not stock:g.inspect(part,body.isInside)
            if kind==t.PART:assert isclose(body.Volume(),t.expected_volume(part),rel_tol=2e-6)
            if kind==g.PART:assert isclose(body.Volume(),g.volume(part),rel_tol=2e-6)
            required=['holes','bore'] if kind in (e.COLLAR,e.COUPLER) else []
            if required and s.get('fasten')==run.FASTEN[1]:required.append('pockets')
            finished=bevel(body,part,s,required)
            if stock and kind==geo.PLATE:
                geo.inspect_rims(part,s['pitch'],s,finished.isInside)
                count=geo.inspect_slots(part,s['pitch'],s,finished.isInside)
                assert count==(s['columns'] if s['slot_axis']==geo.VERTICAL else s['rows'])
            elif not stock:g.inspect(part,finished.isInside)
            assert finished.isValid() and len(finished.Solids())==1
            if export and target:save(finished,target,name if len(plan.parts)==1 else name+'-'+part.name)
            total+=1
            print('Passed',name,part.title if stock else part.name,round(finished.Volume(),3),flush=True)
    except Exception:
        traceback.print_exc()
        failures.append(name)
def reject(fn,*args,**kw):
    try:fn(*args,**kw)
    except ValueError:return
    raise AssertionError(kw)
if group in ('all','rolling'):
    for i,style in enumerate(run.TOOTH):
        check('Pair-'+style,e.WHEEL,lock=True,lock_shape=style,lips=run.LIPS[i],lock_n=16,shaft='8 mm')
    check('Smooth',e.WHEEL,False)
    check('Tire-only',e.WHEEL,False,make_wheel=False,lock=True)
    check('Wheel-only',e.WHEEL,False,make_tire=False,lock=True)
    check('Collar-square-pilot',e.COLLAR,clamp_shape=run.SHAPES[2],shaft='8 mm',fasten=run.FASTEN[2])
    check('Coupling-5-to-8',e.COUPLER,clamp_shape=run.SHAPES[2],shaft='5 mm',second='8 mm',fasten=run.FASTEN[3])
    check('Collar-captive',e.COLLAR,shaft='6 mm',fasten=run.FASTEN[1])
    check('Coupling-square',e.COUPLER,False,clamp_shape=run.SHAPES[1],shaft='10 mm',second='3 mm',bolt_n=2,bolt_size='M3')
    check('Coupler-round',e.COUPLER,False,shaft='8 mm',second='12 mm',fasten=run.FASTEN[2],tap=5.)
if group in ('all','rotary'):
    check('V-groove-45',e.PLATE,groove=True)
    check('Disk-three-rows',e.PLATE,outside=101.6,circles=3,ring_pattern2=g.ARC,ring_pattern3=g.SLOTS)
    check('Spoked-disk',e.PLATE,outside=88.9,circles=1,ring_pattern1=g.ARC,spoked=True)
    check('Plate-custom',e.PLATE,False,groove=True,slope=50,land=.3,spacing=p.CUSTOM,ring_qty1=6,ring_pcd1=38.1,ring_pattern1=g.ARC,ring_size1=p.MM,ring_travel1=7)
    check('Pulley-dual-625',e.PULLEY,pulley_center=t.SEAT,dual=True,seat='625')
    check('Pulley-608-slots',e.PULLEY,drum=66.,pulley_center=t.SEAT,seat='608',circles=1,ring_steps1=2,ring_pattern1=g.ARC)
    check('Pulley-square',e.PULLEY,False,pulley_center=t.SQ,hub_length=3.)
    check('Pulley-spokes',e.PULLEY,False,drum=55.,spoked=True,pulley_center=t.HEX)
    check('Grid-flange',e.FLANGE,housing=b.SQUARE,arm_grid=p.GRID,seat='608')
    check('Curved-gear',g.PART,teeth=40,rings=1,pattern1=g.ARC,spacing=p.GRID)
    check('Mixed-gear',g.PART,False,teeth=60,rings=2,pattern2=g.ARC,size2=p.DEG,sweep2=35,spacing=p.GRID,align_spokes=True)
if group in ('all','plates'):
    check('Slots-4x7',geo.PLATE,columns=4,rows=7,plate_pattern=geo.SLOT_ONLY)
    check('Vertical-4x7',geo.PLATE,columns=4,rows=7,plate_pattern=geo.SLOT_ONLY,slot_axis=geo.VERTICAL)
    check('Vertical-ends',geo.PLATE,False,columns=4,rows=7,plate_pattern=geo.SLOTTED,slot_axis=geo.VERTICAL,pocket=geo.NUT)
    check('Vertical-608',geo.PLATE,columns=4,rows=7,plate_pattern=geo.SLOT_ONLY,slot_axis=geo.VERTICAL,entries=[{}])
    check('Spacer-3.175',geo.SPACER,height=3.175)
if group in ('all','timing'):
    check('TPU-belt-1-line',t.PART,gt_make=t.BELT,gt_count=60,gt_size=t.COUNT)
    check('GT2-64T-slots',t.PART,gt_make=t.ONE,gt_a='64',circles=1,ring_pattern1=g.ARC,gt_bore=t.SQ,gt_dia=5.)
    check('GT2-dual-625',t.PART,False,gt_make=t.ONE,gt_a='48',gt_bore=t.SEAT,gt_dual=True,gt_width='12')
    check('GT2-hex',t.PART,False,gt_make=t.ONE,gt_bore=t.HEX,gt_dia=5.)
for kind,kw in [(e.WHEEL,dict(make_wheel=False,make_tire=False)),(e.WHEEL,dict(lock=True,lock_fit=2.)),(e.COUPLER,dict(second='Exact bore',second_od=.1)),(e.COLLAR,dict(clamp_width=5)),(e.PLATE,dict(groove=True,groove_cut=3)),(e.FLANGE,dict(arms=3,arm_grid=p.GRID)),(e.PLATE,dict(circles=1,ring_qty1=6)),(e.PLATE,dict(outside=48.,circles=2,ring_steps2=1)),(e.PULLEY,dict(pulley_center=t.SEAT,seat='608',dual=True)),(e.PLATE,dict(circles=1,ring_pattern1=g.ARC,ring_size1=p.DEG,ring_sweep1=90))]:
    reject(e.plan,kind,dict(pitch=12.7,bore=5.3,thickness=3.175,**kw))
print(group,total,'solids passed, failures',failures)
assert not failures
