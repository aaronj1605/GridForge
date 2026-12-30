"""Compare wheel and holder mounting centers and optionally export the 608 example."""
from check_edges import g,extras as e,bevel,save,check_extras,sys,Path,cq
import check_dialog as dialog
from GridForge import workflow as wf, bearings as b, patterns as p
from math import hypot,isclose
out=Path(sys.argv[1]) if len(sys.argv)>1 else None

def matches(source,target):
    assert len(source)==len(target)
    for center in source:
        x,y=(center.x,center.y) if isinstance(center,g.Disc) else [(v+w)/2 for v,w in zip(center[0][0],center[2][-1])]
        assert any(hypot(x-dot.x,y-dot.y)<1.e-6 and abs(dot.radius-2.65)<1.e-6 for dot in target)

def inspect_pair(settings,holder,wheel):
    def make(s):
        part=s['plan'].parts[0]
        raw=check_extras.build(part)
        g.inspect(part,raw.isInside)
        solid=bevel(raw,part,s,['holes'])
        g.inspect(part,solid.isInside)
        assert len(solid.Solids())==1 and solid.isValid()
        return solid
    a=make(holder)
    w=make(wheel)
    assert isclose(wheel['wheel_od'],63.5) and '8.15' in wheel['plan'].text
    for part,name in [(a,'608-Holder'),(w,'608-Wheel')]:
        if out:save(part,out,name)
    if out:
        a,w=[cq.importers.importStep(str(out/(n+'.step'))).val() for n in ['608-Holder','608-Wheel']]
    # The bearing seat faces out. Put the flat back of the mount against the wheel.
    w=w.translate((0,0,-wheel['band']))
    assert w.intersect(a).Volume()<1.e-6
    for x,r in [(-25.4,2.5),(25.4,2.5),(0.,4.)]:
        pin=cq.Solid.makeCylinder(r,30,(x,0,-15))
        assert pin.intersect(w).Volume()<1.e-6 and pin.intersect(a).Volume()<1.e-6
    print('608 pair. Verified faces, M5 paths and 8 mm shaft path.',flush=True)

def cases():
    with dialog.TemporaryDirectory() as folder:
        wf.HERE=Path(folder)
        ins=dialog.create()
        gen=dialog.gen
        init=wf.snapshot(ins)
        def check(seat,style,example=False,**kw):
            cfg=dict(init,kind=e.FLANGE,ext_seat=seat,ext_housing=style,ext_make_tire=False,
                     ext_shaft='8 mm' if seat=='608' else '5 mm')
            cfg.update({'ext_'+k:v for k,v in kw.items()})
            wf.restore(ins,cfg)
            gen.refresh(ins)
            holder=gen.values(ins)
            dirs=[x for op in holder['plan'].parts[0].ops if op.label in ('Holes','Arc slot') for x in op.loops]
            wf.restore(ins,dict(wf.snapshot(ins),kind=e.WHEEL))
            gen.refresh(ins)
            btn=ins.itemById('copy_bearing')
            assert btn.isVisible
            btn.value=True
            gen.Changed().notify(dialog.NS(input=btn,inputs=ins))
            feedback=ins.itemById('wheel_result').text
            assert 'Copied ' in feedback and not btn.value,feedback
            wheel=gen.values(ins)
            wheelcuts=[h for op in wheel['plan'].parts[0].ops if op.label=='Mounting circles' for h in op.loops]
            matches(dirs,wheelcuts)
            assert not wheel['make_tire']
            assert 'copy_bearing' not in wf.snapshot(ins)
            if example:inspect_pair(cfg,holder,wheel)
        for seat in ('625','608'):
            check(seat,b.ARMS,seat=='608')
            check(seat,b.ARMS,arms=4)
            check(seat,b.ARMS,rotation=90,per_arm=2)
            check(seat,b.ARMS,mount_pattern=b.SLOTS)
            for style in (b.SQUARE,b.CIRCLE):
                for rotation in (0,45,90):check(seat,style,rotation=rotation)
        check('Custom',b.ARMS,arm_grid=p.CUSTOM,arms=3,rotation=23,reach=2.65)
        check('608',b.CIRCLE,arm_grid=p.CUSTOM,circle_count=6,rotation=15,reach=2.8)
        for spec in (dict(ext_housing=b.BARE),dict(ext_per_arm=4)):
            wf.restore(ins,dict(init,kind=e.WHEEL,**spec))
            gen.refresh(ins)
            before=wf.snapshot(ins)
            try:wf.copy_bearing(ins)
            except ValueError:pass
            else:raise AssertionError('Invalid copy accepted')
            assert wf.snapshot(ins)==before
        print('Matched 22 holder layouts. Rejected 2 unsupported cases without changes.')
if __name__=='__main__':cases()
