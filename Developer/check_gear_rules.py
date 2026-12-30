"""Exercise the four print modes, pair math, mounting and support checks.
Run with Python 3, without Fusion or CadQuery.
"""
import sys
from pathlib import Path
from math import isclose
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from GridForge import gears as g

def rejected(reason,**options):
    try:
        g.plan(options)
    except ValueError as exc:
        assert reason.lower() in str(exc).lower(),(reason,options,str(exc))
    else:
        raise AssertionError(('Incorrectly allowed',options))

def check():
    # Default grid, default printer, all four modes.
    for kind in g.TYPES:
        for mode in g.MODES:
            result=g.plan(dict(mode=mode,kind=kind,rings=int(kind==g.MODULAR)))
            for item in result.parts:
                assert g.volume(item)>0
            assert abs(result.module-(2.54 if mode==g.HEAVY else 1.27))<1e-8
    for spaces,ratioA,ratioB,expected in [(2,1,1,[20,20]),(3,2,1,[20,40]),
                                         (4,3,1,[20,60]),(5,4,1,[20,80])]:
        p=g.plan(dict(kind=g.PAIR,sizing=g.RATIO,spaces=spaces,ratioA=ratioA,ratioB=ratioB,layout=g.MESH))
        assert p.counts==expected and isclose(p.parts[1].x,12.7*spaces)
    p=g.plan(dict(kind=g.PAIR,mode=g.HEAVY,layout=g.MESH))
    assert isclose(p.parts[1].x,76.2)
    assert any(w.startswith('Off grid') for w in g.plan(dict(kind=g.PAIR,driver=22,mate=41)).warnings)
    assert g.plan(dict(kind=g.STACK,space1=2)).warnings
    assert g.plan(dict(center=g.DUAL,face=12)).warnings
    for bearing,(axle,od,w) in g.BEARINGS.items():
        p=g.plan(dict(center=g.SEAT,bearing=bearing,face=w+2))
        op=p.parts[0].ops[-1]
        assert isclose(op.loops[0].radius*2,od+.15) and isclose(op.depth,w)
    for i in (18,20,30,40,41,42,60,80,120):
        result=g.plan(dict(teeth=i))
        path=result.parts[0].ops[0].loops[0]
        for j,(a,b,c) in enumerate(path):
            prev=path[j-1][2]
            assert abs(prev[0]-a[0])+abs(prev[1]-a[1])<1.e-7
    rejected('upper stage',kind=g.STACK,stack1=30,stack2=45,mode=g.FLAT)
    rejected('overhang',kind=g.STACK,space1=2,mode=g.FLAT)
    rejected('lower bearing',center=g.DUAL,face=12,mode=g.FLAT)
    rejected('lower bearing',center=g.DUAL,face=12,mode=g.CUSTOM,strict=1)
    rejected('upper stage',kind=g.STACK,stack1=39,stack2=38,mode=g.FLAT)
    rejected('height',center=g.SEAT,bearing='608')
    rejected('shoulder',center=g.SEAT,relief=15.7)
    rejected('hub',center=g.SEAT,bearing='6001',teeth=20,face=14)
    rejected('slot travel',pattern1=g.SLOTS,rings=1,travel1=0)
    rejected('fastener',rings=1,qty1=12)
    rejected('crowds',rings=1,qty1=1,pcd1=10)
    rejected('root diameter',teeth=20,rings=1)
    rejected('top gear width',rings=1,seat1=g.HEAD,depth1=6)
    rejected('another hole',rings=2,pcd2=25.4)
    rejected('layer height',layer=.4)
    rejected('minimums',mode=g.CUSTOM,wall=.1)
    rejected('tip',nozzle=.6)
    rejected('tip',mode=g.HEAVY,system=g.NORMAL)
    rejected('spokes',mode=g.HEAVY,web=g.SPOKES,spoke=1.)
    rejected('rim',mode=g.HEAVY,web=g.SPOKES,rim=1.)
    rejected('width',mode=g.HEAVY,face=3.)
    rejected('center',bore=20,rings=1)
    rejected('backlash',backlash=0)
    rejected('whole counts',kind=g.PAIR,sizing=g.RATIO,ratioA=4,ratioB=3)
    rejected('module',system=g.MANUAL,module=0)
    rejected('rack mounting',kind=g.RACK,rack_back=4.)
    rejected('shared',kind=g.MODULAR)
    rejected('gear',teeth=12)
    print('Gear settings, print modes, limits and intended rejections passed.')

if __name__=='__main__':
    check()
