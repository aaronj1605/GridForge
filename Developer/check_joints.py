"""Check first centers of each stock bracket in the guide and optional exports."""
from check_edges import bevel,save,Path,sys,geo,build
from math import isclose

def run(folder=None):
    for name,j,a,b in [('Inner',None,19.05,19.05),
                    ('Base-under-upright',geo.BASE_RUN,9.525,12.7),
                    ('Upright-past-base',geo.UP_RUN,12.7,9.525),
                    ('Both-set-back',geo.SETBACK,12.7,12.7),
                    ('Miter-flush',geo.MITER,9.525,9.525)]:
        s=dict(geo.DEFAULTS,kind=geo.ANGLE)
        if j:s.update(mount=geo.OUTER,joint=j,base_first=1,upright_first=1)
        plan=geo.plan(s)
        part=plan.parts[0]
        shape=bevel(build(plan)[0],part,s,['holes'])
        assert geo.inspect_rims(part,12.7,s,shape.isInside)==(6 if j else 4)
        bb=shape.BoundingBox()
        dx=(bb.xmin+bb.xmax)/2
        for leg,y,f in [('base',a,part.features[2]),('upright',b,part.features[3])]:
            assert isclose(f.y.n,y) and isclose(geo.corner(s,leg),y)
            point=(dx,y,1.5875) if leg=='base' else (dx,1.5875,y)
            assert not shape.isInside(point)
            for z in (1,-1):
                assert shape.isInside((dx+z*2.66,point[1],point[2]))
                assert not shape.isInside((dx+z*2.64,point[1],point[2]))
        print(name,geo.alignment(s))
        save(shape.translate((-bb.xmin,0,0)),folder,name+'-3x3')
if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
