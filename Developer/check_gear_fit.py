"""Validate choice bounds, matching tooth counts, optional reverse advice and solid exports."""
from pathlib import Path
from math import isclose
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from GridForge import gears as g, gear_fit as f

def first(key,labels):return labels[0] if labels else f.EMPTY
def run():
    base=dict(g.DEFAULTS,source=g.CUSTOM,kind=g.SINGLE,teeth=24,find_mate=True,system=g.NORMAL,bed_limit=256.)
    items,_=f.search(base)
    assert [x.mate for x in items]==[36,56,76,96,116]
    assert isclose(items[0].od,33.02) and isclose(items[0].od2,48.26)
    query=dict(base,fit_od=True,od_a=34.,od_b=49.,fit_spaces=3,make_pair=True)
    choice,summary=f.resolve(query,first)
    plan=g.plan(choice)
    assert plan.counts==[24,36] and '38.1 mm' in summary
    assert not f.search(dict(query,od_a=33.019))[0]
    assert not f.search(dict(query,od_b=48.259))[0]
    assert len(f.search(dict(query,od_a=33.02,od_b=48.26))[0])==1
    assert f.search(dict(query,od_a=65.,od_b=100.,fit_spaces=5,center=g.SEAT,bearing='608',face=9,face2=9))[0]
    assert not f.search(dict(query,center=g.SEAT,bearing='608',face=7,face2=7))[0]
    assert not f.search(dict(query,rings=1,pcd1=60.))[0]
    stub,_=f.search(dict(base,fit_od=True,find_mate=False,stub=True,od_a=32.52))
    assert stub[0].count==24 and isclose(stub[0].od,32.512)
    for preset in (True,False):
        q=dict(query,od_a=67.,od_b=85.,fit_spaces=0,source=g.PRESET if preset else g.CUSTOM,compare=preset)
        rows,_=f.search(q)
        if preset:assert {r.family for r in rows}==set(g.FAMILIES)
        for row in rows:
            assert row.od<=67. and row.od2<=85. and abs((row.count+row.mate)*row.module/2-12.7*row.spaces)<1e-6
            active,_=f.resolve(q,lambda key,labels:f.driver_label(row) if key=='fit_driver' else f.mate_label(row))
            assert g.plan(active).counts==[row.count,row.mate]
        print('Preset' if preset else 'Custom',len(rows),'pairs checked')
    bad=dict(base,system=g.MANUAL,module=1.3,fit_spaces=3)
    unchanged=bad.copy()
    rows,msg=f.search(bad)
    assert not rows and 'Keep 24T' in msg and '59' in msg and bad==unchanged
    assert any(r.mate==35 and r.spaces==3 for r in f.search(dict(bad,module=76.2/59))[0])
    near=dict(base,kind=g.PAIR,find_mate=False,driver=24,mate=40)
    old=near.copy()
    assert '36T' in f.off_grid_hint(g.plan(near),near) and near==old
    print('All size limits and reverse advice checks passed.')
    if len(sys.argv)>1:
        from check_edges import gear_solid,bevel,save
        for part in plan.parts:
            solid=bevel(gear_solid.make(part),part,dict(kind=g.PART,gear=choice,plan=plan),['teeth','bore'])
            g.inspect(part,solid.isInside)
            save(solid,Path(sys.argv[1]),part.name.replace(' ','-'))
            print(part.name,'finished and checked')
if __name__=='__main__':run()
