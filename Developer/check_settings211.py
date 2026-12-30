"""Simulated Fusion dialog tests. Numeric UI fields are in cm."""
from math import isclose
from check_dialog import wf,gen,extras as e,geo,g,create,Path,TemporaryDirectory
from check_feedback29 import controls


def test():
    ins=create()
    fields={o.id:o for o in controls(ins)}
    assert g.BEARINGS['608']==(8,22,7)
    for bearing in ('ext_seat','b1_seat','gear_bearing','ext_gt_brg'):
        assert '608 is the standard skateboard bearing' in fields[bearing].tooltip
    init=wf.snapshot(ins)
    def change(**kwargs):
        wf.restore(ins,dict(wf.snapshot(ins),**kwargs))
        gen.refresh(ins)
        return gen.values(ins)
    def shown(name):return fields[name].isVisible and (not name.startswith('ext_') or fields['addons'].isVisible) and (not name.startswith('gear_') or fields['gears_web'].isVisible)
    assert isclose(init['stock'],.3175) and not init['independent']
    # The common profile flows into all of these kinds without per-part edits.
    for part in (geo.BEAM,geo.PLATE,geo.ANGLE,e.PLATE,e.GUSSET,e.CHANNEL,e.FLANGE):
        s=change(stock=.4,kind=part)
        assert s['thickness']==4. and not shown('thickness'),(part,s['thickness'])
    assert change(kind=geo.SPACER)['height']==4.
    assert change(kind=geo.PLATE,independent=True,thickness=.32)['thickness']==3.2
    assert change(independent=False)['thickness']==4.
    wf.save_book(ins,gen._state)
    ins=create(None)
    gen.session_ui.select(wf.child(ins,'settings').itemById('recall'),'Last used')
    wf.control(ins,gen._state,'recall')
    gen.refresh(ins)
    fields={o.id:o for o in controls(ins)}
    assert gen.values(ins)['thickness']==4.
    assert not shown('ext_window_fillet')
    for part in (e.PLATE,e.WHEEL,e.PULLEY,e.GT2):
        s=change(kind=part,ext_spoked=True,ext_gt_make=e.timing.ONE,ext_gt_a='64')
        assert shown('ext_window_fillet') and not shown('gear_window_fillet') and s['window_fillet']==2.
        assert 'Window fillet' in s['plan'].text
        s=change(ext_window_fillet=0.)
        assert 'Window fillet off' in s['plan'].text
        change(ext_window_fillet=.2,ext_spoked=False)
        assert not shown('ext_window_fillet')
    change(kind=e.WHEEL,ext_make_wheel=False,ext_spoked=True)
    assert not shown('ext_window_fillet')
    for web in (g.SOLID,g.LIGHT,g.SPOKES,g.SWEPT,g.HONEY):
        s=change(kind=g.PART,gear_web=web)
        assert not shown('ext_window_fillet')
        active=web not in (g.SOLID,g.LIGHT)
        assert shown('gear_window_fillet')==active
        if active:assert s['gear']['window_fillet']==2.
    s=change(gear_window_fillet=.125)
    assert 'Window fillet 1.25 mm.' in s['plan'].text
    data=wf.snapshot(ins)
    wf.restore(ins,init)
    wf.restore(ins,data)
    assert wf.snapshot(ins)==data
    previous={k:v for k,v in data.items() if 'window_fillet' not in k}
    wf.restore(ins,previous,prior_build=True)
    assert gen.values(ins)['gear']['window_fillet']==0.
    wf.restore(ins,previous)
    assert gen.values(ins)['gear']['window_fillet']==2.
    print('Shared dimensions, saved defaults, overrides, visibility, radii and legacy revision checks passed.')


if __name__=='__main__':
    with TemporaryDirectory() as d:
        wf.HERE=Path(d)
        test()
