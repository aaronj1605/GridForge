"""Build and measure real slot profiles, both pivot directions and local bearing lips."""
from math import cos, sin, pi, isclose
from tempfile import TemporaryDirectory
from pathlib import Path
from check_edges import check_extras, extras as e, bevel, g, geo, save
from GridForge import articulated as j, end_slots as tips, bearings

BASE=dict(pitch=12.7,thickness=3.175,bore=5.3)


def build(cfg,label,export=False):
    plan=cfg['plan']
    result=[]
    for i,part in enumerate(plan.parts):
        raw=check_extras.build(part)
        g.inspect(part,raw.isInside)
        solid=bevel(raw,part,cfg,[])
        g.inspect(part,solid.isInside)
        assert solid.isValid() and len(solid.Solids())==1
        if export:
            with TemporaryDirectory() as target:save(solid,Path(target),label+str(i))
        result.append(solid)
    print(label,plan.text[:100],flush=True)
    return result


def disks():
    for name,depth,dual in [('678ZZ',3.5,False),('688ZZ',5,False),('608',7,True)]:
        cfg=dict(BASE,kind=e.PLATE,pulley_center='Bearing seat',seat=name,dual=dual,circles=0)
        cfg['plan']=e.plan(e.PLATE,cfg)
        disk,=build(cfg,name)
        height=depth*(2 if dual else 1)+1.2
        assert isclose(disk.BoundingBox().zlen,height,abs_tol=1e-5)
        assert disk.isInside((20,0,3.0)) and not disk.isInside((20,0,3.3))
        seat=bearings.seat(cfg)
        mid=(seat.radius+seat.rear)/2
        assert disk.isInside((mid,0,height-depth-.6))
        assert not disk.isInside((mid,0,height-depth+.6))
        assert disk.isInside((seat.radius+1,0,height-.5))


def plate():
    cfg=dict(geo.DEFAULTS,kind=geo.PLATE,columns=10,rows=5,bearing_plate=True,
             end_slots=dict(tip_mode=tips.BOTH,tip_a_shape=tips.QUARTER,tip_a_steps=1,tip_a_row=2,
                            tip_b_shape=tips.HALF,tip_b_steps=2))
    cfg['plan']=bearings.plate(cfg,[])
    solid,=build(cfg,'plate',True)
    for i in range(25):
        a=pi*(i/24-.5)
        assert not solid.isInside((95.25+25.4*cos(a),31.75+25.4*sin(a),1.5))
        assert not solid.isInside((19.05-12.7*cos(pi*i/48),19.05+12.7*sin(pi*i/48),1.5))
    assert solid.isInside((95.25+6.35,31.75,1.5))


def channels():
    for profile,where in zip(j.PROFILES,(tips.BOTH,tips.START,tips.END)):
        cfg=dict(BASE,kind=profile,j_wall=True,length=10,rise=5,j_where=where,tip_b_steps=1)
        cfg['plan']=e.plan(profile,cfg)
        solid,=build(cfg,profile)
        assert isclose(solid.BoundingBox().ylen,127,abs_tol=1e-5)
        sign=1 if where==tips.END else -1
        for x in (1.5,42.95):
            for i in range(13):
                a=pi*(i/12-.5)
                assert not solid.isInside((x,sign*25.4*cos(a),34.925+25.4*sin(a)))
                if where==tips.BOTH:assert not solid.isInside((x,76.2+12.7*cos(a),34.925+12.7*sin(a)))
    for mode in (j.ORIGINAL,j.CUSTOM_LENGTH):
        cfg=dict(BASE,kind=j.U,j_config=j.PAIR,j_fit=mode,j_direction=tips.END)
        cfg['plan']=e.plan(j.U,cfg)
        outer,inner=build(cfg,mode)
        for solid in (outer,inner):
            assert isclose(solid.BoundingBox().ylen,63.5,abs_tol=1e-5)
        for x in (1.5,42.95):
            for i in range(13):
                a=pi*(i/12-.5)
                assert not outer.isInside((x,25.4*cos(a),34.925+25.4*sin(a)))
        axis=next(z for _,_,z,_,label in cfg['plan'].parts[1].probes if label=='pivot bore')
        assert not inner.isInside((1.5,-25.4,axis))


def corner_pivots():
    # Reproduce the manual 1,1 pivot, Solid sides and perforated web, then
    # reflect about each axis. Probe the actual chamfered walls and the web.
    for col,row,end in [(1,1,tips.START),(1,5,tips.END),(5,1,tips.START),(5,5,tips.END)]:
        cfg=dict(BASE,kind=j.U,span=3,length=5,rise=5,j_config=j.OUTER,
                 face_edit=True,pair_faces=True,main_layout=geo.ALL,a_layout=geo.SOLID,
                 j_column=col,j_row=row,j_shape=tips.QUARTER,j_radius_steps=1,j_direction=end)
        cfg['plan']=e.plan(j.U,cfg)
        solid,=build(cfg,f'Corner {col},{row} {end}',True)
        assert isclose(solid.BoundingBox().ylen,63.5,abs_tol=1e-5)
        z=3.175+12.7*(row-.5)
        direction=1 if end==tips.START else -1
        along=direction*(1 if col==1 else -1)
        up=1 if row==1 else -1
        for x in (1.5,42.95):
            assert not solid.isInside((x,0,z))
            assert solid.isInside((x,along*6.35,z))
            for i in range(31):
                a=pi*i/60
                assert not solid.isInside((x,along*12.7*cos(a),z+up*12.7*sin(a)))
                assert solid.isInside((x,along*17*cos(a),z+up*17*sin(a)))
        for x in (9.525,22.225,34.925):
            for k in range(5):
                assert not solid.isInside((x,direction*12.7*(k+1-col),1.5))


if __name__=='__main__':
    corner_pivots()
    disks()
    plate()
    channels()
