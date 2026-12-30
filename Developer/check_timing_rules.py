"""Standalone dimensional checks for pitch, fit, clearance and backing."""
from pathlib import Path
import sys
from math import pi, hypot, atan2, sqrt, isclose
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from GridForge import timing as t
def reject(**kwargs):
    try:t.plan(kwargs)
    except ValueError:return
    raise AssertionError(kwargs)
def arc_r(edge,angle):
    (x,y),(u,v),(j,k)=edge
    u-=x;v-=y;j-=x;k-=y
    det=2*(u*k-v*j)
    X=x+((u*u+v*v)*k-(j*j+k*k)*v)/det
    Y=y+((j*j+k*k)*u-(u*u+v*v)*j)/det
    radius=hypot(x-X,y-Y)
    dx,dy=t.polar(1,angle)
    off=X*dx+Y*dy
    cross=X*dy-Y*dx
    delta=sqrt(max(0,radius**2-cross**2))
    r1=off-delta
    r2=off+delta
    ref=hypot(*edge[1])
    return min((r1,r2),key=lambda r:abs(r-ref))
def section(n,**kw):
    edges=t.tooth_shape(n,**kw)[0][:6]
    rp=n/pi
    def profile(x):
        angle=x/rp
        e=next(e for e in edges if atan2(e[2][1],e[2][0])>=angle-1e-11)
        return arc_r(e,angle)
    return profile
def checks():
    s=t.plan({})
    assert len(s.parts)==3 and s.counts==[24,48]
    assert len(t.plan(dict(gt_wrap=True)).parts)==4
    assert len(t.plan(dict(gt_make=t.BELT)).parts)==1
    assert len(t.plan(dict(gt_make=t.BELT,gt_wrap=True)).parts)==2
    assert len(t.plan(dict(gt_make=t.JIG)).parts)==1
    assert isclose(t.loop_length(24,48,63.5),199.92018425752983)
    assert isclose(t.solve(24,48,100),63.54019966223086)
    assert isclose(t.solve(24,24,151),127.)
    assert t.plan(dict(gt_make=t.PAIR,gt_method=t.MATCH,gt_size=t.LENGTH,gt_length=200)).counts==[24,48]
    for a,b in [(16,20),(24,48),(40,20),(60,60),(30,42)]:
        for n in range(100,201,10):
            c=t.solve(a,b,n)
            assert isclose(t.loop_length(a,b,c),2*n,abs_tol=1.e-9)
    for k in t.OUTPUTS:
        s=t.plan(dict(gt_make=k))
        assert s.parts
        for part in s.parts:
            assert t.expected_volume(part)>0
    ring=section(100)
    jig=section(100,relief=.04,side=.02,inset=.14)
    xs=[i/500 for i in range(501)]
    assert min(ring(x)-jig(x) for x in xs)>.13
    for n in (16,20,24,32,36,40,48,60,72,80,100,150):
        pulley=section(n,relief=.06,side=.03)
        # An ideal belt bent onto the pulley without stretch. Compare at the same pitch coordinate.
        space=[ring(x)-(100-n)/pi-pulley(x) for x in xs]
        assert min(space)>-.001,(n,min(space))
        assert isclose(space[0],.06,abs_tol=1e-6)
        assert abs(space[-1])<1e-6
        print(n,'teeth, sampled radial clearance',round(min(space),5),round(max(space),4))
    for n in (24,35,55,100,333):
        out=t.plan(dict(gt_make=t.BELT,gt_size=t.COUNT,gt_count=n,gt_wrap=True,gt_back=t.COMBINED,gt_short='1%'))
        belt,tool=out.parts
        assert len(belt.ops[-1].loops[0])==len(tool.ops[0].loops[0])==n*6
        assert isclose(sum(o.depth for o in belt.ops if o.role!='cut'),6.)
        assert isclose(belt.ops[0].loops[0].radius,(n/pi-.254)*.99+.42+.3)
    for cfg in [dict(gt_size=t.LENGTH,gt_length=201),dict(gt_spaces=1),dict(gt_method=t.MATCH,gt_r2=20),
                dict(gt_bore=t.SEAT,gt_brg='608'),dict(gt_edges=t.NONE,gt_bore=t.EXACT,gt_cut=12),
                dict(gt_widen=.15),dict(gt_hub=t.TOP,gt_hub_d=14),dict(gt_make=t.BELT,gt_t=.3),
                dict(gt_size=t.COUNT,gt_count=440),dict(gt_make=t.BELT,gt_back=t.CORD,gt_cords=12),
                dict(gt_make=t.KIT,gt_travel=1),dict(gt_make=t.JIG,gt_slip=0),
                dict(gt_size=t.COUNT,gt_count=24),dict(gt_short='3%'),dict(line=.5)]:
        reject(**cfg)
    print('Timing geometry, belt lengths and 15 invalid configurations passed.')
if __name__=='__main__': checks()
