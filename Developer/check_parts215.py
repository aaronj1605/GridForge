"""Check the actual voids, circular links and orientation of print roofs."""
from pathlib import Path
import sys, traceback
from math import isclose, pi, sin, cos
from check_edges import geo, g, extras as e, build, save, bevel, check_extras, ui
from GridForge import fusion_build
from GridForge import structures as f, print_profile as pp, profiles as pr


def stock(name, config):
    s = dict(geo.DEFAULTS, **config)
    plan = geo.plan(s)
    part = plan.parts[0]
    recess = s['pocket'] != geo.PLAIN
    tags = ['holes']
    if recess:
        tags.append('pockets')
    if 'slot' in name.lower():
        tags.append('slots')
    raw = build(plan)[0]
    obj = bevel(raw, part, s, tags)
    n = geo.inspect_rims(part, s['pitch'], s, obj.isInside)
    slots = geo.inspect_slots(part, s['pitch'], s, obj.isInside)
    if 'slot' in name.lower():
        assert slots == 1
    if recess:
        assert geo.inspect_pockets(part, s['pitch'], s, obj.isInside) == n
        assert n == (2 if s['kind'] == geo.BEAM else 4)
        numeric = build(fusion_build.numeric_plan(plan))[0]
        assert isclose(numeric.Volume(), raw.Volume(), rel_tol=1e-7)
        if s['pocket'] == geo.NUT:
            missing = build(geo.plan(dict(s,pocket=geo.PLAIN)))[0]
            try:
                geo.inspect_pockets(part,s['pitch'],s,missing.isInside)
            except RuntimeError:
                pass
            else:
                raise AssertionError('Missing cut accepted')
    else:
        assert any(f.path for f in part.features)
        if s['kind']==geo.ANGLE:
            assert all(f.plane=='XZ' for f in part.features if f.path)
    return obj


def linked(n, width, style, radius):
    s = dict(geo.DEFAULTS, kind=geo.SPACER)
    settings = dict(spacer_layout=f.RING, sp_count=n, sp_web=width, sp_style1=style, sp_radius=radius)
    s['plan'] = plan = f.spacers(s, settings)
    part = plan.parts[0]
    assert sum(o.label=='Spacer pad' for o in part.ops)==n
    obj = bevel(check_extras.build(part), part, s, ['outside','windows','holes' if style==pr.HOLES else 'slots'])
    g.inspect(part,obj.isInside)
    a = pi/n
    for delta, expected in ((0,True), (width/2-.05,True), (-width/2+.05,True),
                            (width/2+.05,False), (-width/2-.05,False)):
        r = radius*s['pitch']+delta
        assert obj.isInside((r*cos(a),r*sin(a),s['height']/2)) == expected
    check_bevel(obj,s['height'],radius*s['pitch'],0,1,0,width,angle=a)
    return obj


def check_bevel(obj,h,x,y,nx,ny,w,angle=0):
    for sign in (-1,1):
        u=x+sign*(w/2-.05)*nx
        v=y+sign*(w/2-.05)*ny
        point=(u*cos(angle)-v*sin(angle),u*sin(angle)+v*cos(angle))
        assert obj.isInside((*point,h/2))
        for z in (.05,h-.05):
            assert not obj.isInside((*point,z)),(point,z)


def polygon(layout):
    s=dict(geo.DEFAULTS,kind=geo.SPACER)
    s['plan']=f.spacers(s,dict(spacer_layout=layout,sp_count=4,sp_x=2,sp_y=2,sp_web=3.2))
    part,=s['plan'].parts
    obj=bevel(check_extras.build(part),part,s,['outside','holes','windows'])
    g.inspect(part,obj.isInside)
    p=s['pitch']/2
    if layout==f.GRID:check_bevel(obj,s['height'],p,0,0,1,3.2)
    else:check_bevel(obj,s['height'],p,p,2**-.5,2**-.5,3.2)
    return obj


def frame(k, opts):
    s = dict(kind=k,pitch=12.7,thickness=3.175,bore=5.3,**opts)
    plan = e.plan(k,s)
    cfg = pp.roof(pp.SLIGHT, '+Z', s['bore'], slots=True)
    s['plan'], n = pp.sections(plan,cfg,s['thickness'])
    assert n and plan != s['plan']
    part = s['plan'].parts[0]
    raw = check_extras.build(part)
    g.inspect(part,raw.isInside)
    obj = bevel(raw,part,s,[])
    g.inspect(part,obj.isInside)
    return obj


def bearing():
    from GridForge import bearings as b
    s = dict(geo.DEFAULTS,kind=geo.PLATE,columns=7,rows=4,bearing_plate=True)
    plan = b.plate(s,[dict(place=b.CENTER,seat='608')])
    cfg = pp.roof(pp.SLIGHT,'+Y',5.3)
    s['plan'],n = pp.sections(plan,cfg,s['thickness'],bearing_plate=True)
    assert n > 0
    part = s['plan'].parts[0]
    for first,after in zip(plan.parts[0].ops,part.ops):
        if first.label!='Holes':
            assert first==after
    raw=check_extras.build(part)
    g.inspect(part,raw.isInside)
    obj=bevel(raw,part,s,['holes','seat'])
    g.inspect(part,obj.isInside)
    return obj


def cases():
    yield 'Polygon',polygon,(f.POLYGON,)
    yield 'Grid',polygon,(f.GRID,)
    beam = dict(kind=geo.BEAM,holes=7,beam_pattern=geo.SLOTTED,slot_gap=3.)
    yield 'Beam-7-slot-hex', stock, (dict(beam,pocket=geo.NUT),)
    yield 'Beam-7-slot-round', stock, (dict(beam,pocket=geo.HEAD),)
    yield 'Plate-7x4-hex', stock, (dict(kind=geo.PLATE,columns=7,rows=4,plate_pattern=geo.CORNER_ONLY,pocket=geo.NUT),)
    for n,w,style,r in [(4,3.2,pr.HOLES,1),(5,2.4,pr.HOLES,2),(6,3.2,pr.HOLES,3),
                        (5,3.2,pr.ARC,2),(6,3.2,pr.SLOTS,2)]:
        yield f'Ring-{n}-{style.replace(" ","-")}',linked,(n,w,style,r)
    yield 'Bracket-slight',stock,(dict(kind=geo.ANGLE,roof=pp.roof(pp.SLIGHT,'+Z',5.3)),)
    yield 'Bracket-full',stock,(dict(kind=geo.ANGLE,roof=pp.roof(pp.FULL,'+Z',5.3)),)
    yield 'Bracket-upright-slot',stock,(dict(kind=geo.ANGLE,upright_pattern=geo.SLOT_ONLY,
                  upright_positions=5,roof=pp.roof(pp.SLIGHT,'+Z',5.3,slots=True)),)
    yield 'Beam-custom-slot',stock,(dict(beam,roof=pp.roof(pp.CUSTOM,'-X',5.3,50,.5,True)),)
    yield '608-plate-print-up-Y',bearing,()
    yield 'Channel-slight',frame,(e.CHANNEL,{})
    yield 'Tube-slight',frame,(e.BOX,{})
    yield 'Corner-slight',frame,(e.GUSSET,dict(gusset_shape=f.BRACE,rise=4,span=2,bend=f.INNER))


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else None
    failed=[]
    for name,fn,args in cases():
        if len(sys.argv)>2 and name not in sys.argv[2:]:continue
        try:
            result=fn(name,*args) if fn==stock else fn(*args)
            save(result,folder,name)
            print('PASS',name,flush=True)
        except Exception:
            failed.append(name)
            traceback.print_exc()
    if failed:raise SystemExit(str(failed))
