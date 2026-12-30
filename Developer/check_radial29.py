"""Offline modeling tests for 2.9. Pass a folder to export the sample pair."""
from check_edges import g,extras as e,bevel,save,check_extras,sys,Path,gear_solid
from GridForge import patterns as p
from math import hypot,isclose,cos,sin,pi
out=Path(sys.argv[1]) if len(sys.argv)>1 else None

def model(label,part_type=e.WHEEL,**kw):
    s=dict(kind=part_type,pitch=12.7,thickness=3.175,bore=5.3,ring_pattern1=g.SLOTS,circles=1)
    s.update(kw)
    if part_type==g.PART:
        s['gear']=dict(rings=1,pattern1=g.SLOTS,qty1=6,travel1=4.,teeth=48)
        plan=g.plan(s['gear'])
    else:plan=e.plan(part_type,s)
    s['plan']=plan
    print(label,plan.text,flush=True)
    for part in plan.parts:
        wheel=part.name!='Tire'
        cuts=[op for op in part.ops if op.label=='Mounting circles']
        assert bool(cuts)==wheel
        if wheel:
            profiles=cuts[0].loops
            n=6 if part_type==g.PART else s.get('ring_qty1',4)
            assert len(profiles)>=n
            for path in profiles[:n]:
                assert len(path)==4 and path[0][1] is None and path[2][1] is None
                a,b=path[1][1],path[3][1]
                length=hypot(a[0]-b[0],a[1]-b[1])
                if s.get('ring_travel1'):assert isclose(length,s['ring_travel1']+5.3)
                assert isclose(hypot(path[0][0][0]-path[2][-1][0],path[0][0][1]-path[2][-1][1]),5.3)
                assert length>5.3
                assert abs(a[0]*b[1]-a[1]*b[0])<1e-6
        solid=gear_solid.make(part) if part_type==g.PART else check_extras.build(part)
        g.inspect(part,solid.isInside)
        body=bevel(solid,part,s,['slots'] if wheel else [])
        g.inspect(part,body.isInside)
        assert body.isValid() and len(body.Solids())==1
        if label=='Demo' and out:save(body,out,'Radial-'+part.name)
        print('Checked',part.name,flush=True)

model('Demo')
model('Manual',make_tire=False,ring_travel1=4.)
model('Six',spacing=p.CUSTOM,ring_qty1=6,ring_travel1=4.,shaft='8 mm',lock=True,lock_n=16)
model('8mm',shaft='8 mm',lock=True,lock_n=16,lips=e.running.LIPS[1])
model('Custom',make_tire=False,spacing=p.CUSTOM,ring_qty1=8,ring_pcd1=31.,ring_rotate1=17)
model('Windows',spoked=True,make_tire=False)
model('Diagonal',make_tire=False,ring_rotate1=45)
model('Mixed',wheel_od=76.2,circles=2,ring_pattern2=g.ARC,make_tire=False)
model('Two radial',wheel_od=76.2,circles=2,ring_pattern2=g.SLOTS,make_tire=False)
model('Three rows',wheel_od=101.6,circles=3,ring_pattern2=g.SLOTS,ring_pattern3=g.SLOTS,make_tire=False)
model('Tire',make_wheel=False)
model('Disk',e.PLATE)
model('Pulley',e.PULLEY)
model('GT2',e.GT2,gt_make=e.timing.ONE,gt_a='64')
model('Gear',g.PART)
print('All radial solid checks passed.')
