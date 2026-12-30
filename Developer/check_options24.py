"""Check accessory dimensions, edges, solid connectivity and exported parts outside Fusion."""
from check_edges import bevel,save,extras as ex,g,check_extras,sys,Path
from math import isclose,hypot
import re

base=dict(pitch=12.7,thickness=3.175,bore=5.3)
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
cases=0

def check(kind,stem,tags=(),standard=False,**settings):
    global cases
    s=dict(base,kind=kind,**settings)
    s['plan']=ex.plan(kind,s)
    part,=s['plan'].parts
    solid=check_extras.build(part)
    g.inspect(part,solid.isInside)
    result=bevel(solid,part,s,tags)
    g.inspect(part,result.isInside)
    assert len(result.Solids())==1 and result.isValid()
    if out and stem:
        folder=out/('Accessories' if standard else 'Options')
        save(result,folder,stem)
    cases+=1
    print(stem or kind,'passed',flush=True)
    return part,result
def reject(kind,**settings):
    try:ex.plan(kind,dict(base,**settings))
    except ValueError:return
    raise AssertionError((kind,settings))
def op(part,name):return next(o for o in part.ops if o.label==name)
def bore(part):return op(part,'Center').loops[0].radius*2
def main():
    for flare,n in zip(ex.FLARES,(1,2,0)):
        stem=['Pulley-square','10-Pulley','Pulley-both-45'][n]
        part,solid=check(ex.PULLEY,stem,['outside','bore'],standard=n==1,flare=flare)
        track=op(part,'Track')
        assert isclose(track.depth,9) and isclose(track.loops[0].radius,19.05)
        assert isclose(track.z,3.6 if n==2 else 1.6)
        assert isclose(max(v.Center().z for v in solid.Vertices()),12.2+2*n,abs_tol=.00001)
        assert sum(o.end_radius is not None for o in part.ops)==n
        for o in part.ops:
            if o.end_radius is None:continue
            assert isclose(abs(o.end_radius-o.loops[0].radius),o.depth)
            if o.label=='Upper taper':assert isclose(o.z,track.z+9) and o.end_radius>o.loops[0].radius
            else:assert isclose(o.z+o.depth,track.z) and o.end_radius<o.loops[0].radius
    part,solid=check(ex.PULLEY,'Pulley-8mm-12mm-flat',flare=ex.BOTH,flange_rise=3.,belt=12.,
                     shaft=ex.CUSTOM_SHAFT,shaft_diameter=8.,shaft_fit=.2)
    assert isclose(bore(part),8.2) and isclose(max(v.Center().z for v in solid.Vertices()),21.2,abs_tol=.00001)
    part,_=check(ex.FLANGE,'Bearing-8x16x5',seat='Custom',bearing_id=8,bearing_od=16,bearing_width=5,shoulder=12.8)
    assert isclose(bore(part),12.8) and isclose(op(part,'Seat').loops[0].radius,8.075)
    assert op(part,'Seat').depth==5
    for key,(ID,OD,width) in ex.BEARINGS.items():
        part,_=check(ex.FLANGE,None,seat=key)
        assert isclose(op(part,'Seat').loops[0].radius*2,OD+.15)
        assert op(part,'Seat').depth==width
    for kind in (ex.COLLAR,ex.COUPLER,ex.WHEEL):
        part,_=check(kind,'Collar-8mm' if kind==ex.COLLAR else None,
                     make_tire=False,shaft=ex.CUSTOM_SHAFT,shaft_diameter=8.,shaft_fit=.15)
        assert isclose(bore(part),8.15)
        for o in part.ops:
            if o.label=='Holes':assert all(isclose(d.radius,2.65) for d in o.loops)
    part,_=check(ex.COLLAR,None,shaft=ex.EXACT,axle=6.2)
    assert isclose(bore(part),6.2)
    for fillet in (0,2,3,5):
        part,_=check(ex.GUSSET,'05-Gusset-plate' if fillet==2 else None,['outside','holes'],
                     standard=True,gusset_radius=fillet)
        assert len(part.ops[0].loops[0])==(6 if fillet else 3)
        assert len(op(part,'Holes').loops)==6
    part,_=check(ex.CRANK,'12-Crank-arm',['bore','holes'],standard=True)
    assert len(op(part,'Holes').loops)==1 and isclose(op(part,'Holes').loops[0].x,50.8)
    part,_=check(ex.CRANK,'Crank-8mm-radius-18',arm=ex.THROW,throw=18.,shaft=ex.CUSTOM_SHAFT,shaft_diameter=8.)
    assert isclose(op(part,'Holes').loops[0].x,18) and isclose(bore(part),8.15)
    part,_=check(ex.CRANK,None,arm=ex.GRID)
    assert len(op(part,'Holes').loops)==4
    for typ,mode,table in ((ex.STEPPER,'stepper',ex.STEPPERS),(ex.SERVO,'servo',ex.SERVOS),(ex.DC,'dc',ex.MOTORS)):
        for name,values in table.items():
            isdefault=name=='NEMA 17'
            stem='13-Motor-mount' if isdefault else 'Mount-'+re.sub(r'[^a-zA-Z0-9]+','-',name)
            tags=['holes','windows' if typ==ex.SERVO else 'bore']
            part,result=check(ex.MOTOR,stem,tags,standard=isdefault,mount=typ,**{mode:name})
            sx,sy,drill=values[-3:]
            screws=op(part,'Motor screws').loops
            assert len(screws)==(4 if sx and sy else 2)
            assert all(isclose(2*q.radius,drill) and isclose(2*abs(q.x),sx) and isclose(2*abs(q.y),sy) for q in screws)
            if typ==ex.SERVO:
                win=op(part,'Servo opening').loops[0]
                assert all(isclose(2*abs(x),values[0]) and isclose(2*abs(y),values[1]) for (x,y),m,e in win)
            else:assert isclose(bore(part),values[2])
            frame=op(part,'Holes').loops
            assert len(frame)==4 and all(isclose(q.radius,2.65) for q in frame)
            for q in frame:
                if typ==ex.SERVO:
                    assert abs(q.x*2/12.7-round(q.x*2/12.7))<1e-6 and isclose(abs(q.y*2),12.7)
                else:
                    assert abs(q.x/12.7-round(q.x/12.7))<1e-6 and isclose(abs(q.y),12.7)
    part,_=check(ex.MOTOR,None,mount=ex.GENERIC)
    assert all(q.radius==2.65 for q in op(part,'Motor screws').loops)
    part,_=check(ex.MOTOR,None,mount=ex.SERVO,ear_span=28,mount_drill=2.5)
    assert all(abs(q.x)==14 and q.radius==1.25 for q in op(part,'Motor screws').loops)
    for kind,opts in [(ex.MOTOR,dict(mount=ex.SERVO,mount_drill=5.3)),(ex.MOTOR,dict(mount=ex.SERVO,ear_span=24)),
            (ex.MOTOR,dict(mount=ex.DC,mount_drill=10)),(ex.FLANGE,dict(shoulder=15.5)),
            (ex.FLANGE,dict(seat='Custom',bearing_id=20,bearing_od=18)),(ex.FLANGE,dict(shoulder=4)),
            (ex.PULLEY,dict(drum=6)),(ex.GUSSET,dict(gusset_radius=13)),
            (ex.COLLAR,dict(shaft=ex.CUSTOM_SHAFT,shaft_diameter=1.6)),(ex.PULLEY,dict(flange_rise=-2.)),
            (ex.CRANK,dict(arm=ex.THROW,throw=4)),(ex.CRANK,dict(arm=ex.GRID,shaft=ex.EXACT,axle=20))]:
        reject(kind,**opts)
    print(cases,'solids and 12 invalid configurations passed.')
if __name__=='__main__':main()
