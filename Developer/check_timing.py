"""Build, probe and round-trip the finished drive examples without Autodesk Fusion."""
from check_edges import check_extras,bevel,save,Path,sys,g
from GridForge import timing as t
from math import isclose, pi
from time import monotonic
from collections import Counter

def checks(folder=None,skip=0,stop=100):
    examples=[
        ('Drive',dict(gt_wrap=True)),
        ('Cord',dict(gt_make=t.BELT,gt_wrap=False,gt_back=t.COMBINED)),
        ('Idler-kit',dict(gt_make=t.KIT)),
        ('8mm-shaft',dict(gt_make=t.PAIR,gt_bore=t.MEASURED)),
        ('Stepped',dict(gt_make=t.DOUBLE)),
        ('Toothed-idler',dict(gt_make=t.TOOTHED,gt_bore=t.SEAT)),
        ('Smooth-idler',dict(gt_make=t.SMOOTH,gt_bore=t.SEAT)),
        ('D-shaft',dict(gt_make=t.ONE,gt_bore=t.FLAT,gt_dia=5,gt_edges=t.LOWER,gt_hub=t.TOP)),
        ('Flat',dict(gt_make=t.ONE,gt_edges=t.NONE,gt_a='16')),
        ('Double',dict(gt_make=t.DOUBLE,gt_a='30',gt_b='30',gt_slope=t.BOTH)),
        ('Jig',dict(gt_make=t.JIG,gt_size=t.COUNT,gt_count=60,gt_short='0.5%')),
        ('Shortened',dict(gt_make=t.BELT,gt_size=t.LENGTH,gt_length=120,gt_width='9',gt_back=t.PLAIN,gt_wrap=False,gt_short='0.5%')),
        ('2-hubs',dict(gt_make=t.ONE,gt_hub=t.DUAL,gt_slope=t.SQUARE)),
        ('Custom',dict(gt_make=t.ONE,gt_bore=t.SEAT,gt_brg=t.CUSTOM,gt_id=8,gt_outer=22,gt_depth=7,gt_a='48')),
        ('Tensioner',dict(gt_make=t.KIT,gt_idler='Toothed',gt_edges=t.NONE)),
        ('Thicker-back',dict(gt_make=t.BELT,gt_t=.9,gt_wrap=False)),
        ('Mixed-bore',dict(gt_make=t.PAIR,gt_bore=t.FLAT,gt_dia=5.,gt_second=8.15))]
    total=0
    for idx,(name,cfg) in list(enumerate(examples))[skip:stop]:
        s=dict(kind=t.PART,pitch=12.7,thickness=3.175,bore=5.3,**cfg)
        plan=s['plan']=t.plan(s)
        for i,part in enumerate(plan.parts):
            label=name+'-'+part.name.replace(' ','-').replace('+','and')
            print('Building',label,flush=True)
            at=monotonic()
            body=check_extras.build(part)
            assert isclose(body.Volume(),t.expected_volume(part),rel_tol=2e-6),(body.Volume(),t.expected_volume(part))
            g.inspect(part,body.isInside)
            req=[]
            if part.name=='Sliding tensioner plate':req=['holes','slots','outside']
            if 'idler' in part.name.lower():req=['seat','bore']
            body=bevel(body,part,s,req)
            g.inspect(part,body.isInside)
            if folder and (idx<=7 or name=='Thicker-back'):
                save(body,folder/name,part.name.replace(' ','-').replace('+','and'))
            print('Passed',label,round(body.Volume(),4),round(monotonic()-at,1),flush=True)
            total+=1
    print('Checked',total,'finished solids.',flush=True)
if __name__=='__main__':
    checks(Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!='-' else None,*map(int,sys.argv[2:]))
