"""Run with CadQuery 2.7 installed. Optional --out exports the test suite."""
from gear_solid import *
import argparse
from check_models import mesh_check
samples=[
('grid',dict(kind=g.PAIR,sizing=g.RATIO,layout=g.MESH)),
('bearing',dict(center=g.SEAT,teeth=60,rings=1,pcd1=38.1,qty1=6,web=g.SPOKES,mode=g.FLAT)),
('compound',dict(kind=g.STACK,stages=3,center=g.HEX,bore=8.2,mode=g.FLAT)),
('rack',dict(kind=g.RACK,driver=24,layout=g.MESH)),
('heavy',dict(mode=g.HEAVY,web=g.SWEPT,spoke=5,rings=1,pcd1=38.1,teeth=30,center=g.KEY)),
('modular',dict(kind=g.MODULAR,rings=1,space1=2,seat1=g.NUT,center=g.DFLAT)),
('loose',dict(kind=g.STACK,space1=3,stack1=36,stack2=20)),
('double',dict(teeth=36,center=g.DUAL,face=12,web=g.LIGHT)),
('two',dict(teeth=60,rings=2,pattern1=g.SLOTS,pcd1=26,pcd2=51,seat2=g.HEAD,rotate2=22.5,center=g.SQUARE)),
('spoked',dict(teeth=40,web=g.SPOKES,boss=3)),
('hex',dict(mode=g.CUSTOM,teeth=26,web=g.HONEY)),
('custom',dict(teeth=18,mode=g.CUSTOM,system=g.MANUAL,module=1.5,face=4)),
('large',dict(teeth=56,center=g.SEAT,bearing='608',face=9,web=g.SWEPT,hub=27,spoke=3.5)),
('stackWeb',dict(kind=g.STACK,web=g.SPOKES,stack1=40,stack2=28))]
def check(name,options,out):
    plan=g.plan(options)
    for i,part in enumerate(plan.parts):
        print(name,i,part.name,flush=True)
        body=make(part)
        g.inspect(part,body.isInside)
        if out:
            out.mkdir(exist_ok=True,parents=True)
            path=out/f'{name}-{i}'
            step=path.with_suffix('.step')
            stl=path.with_suffix('.stl')
            body.exportStep(str(step))
            copy=cq.importers.importStep(str(step)).val()
            assert copy.isValid() and len(copy.Solids())==1
            assert isclose(body.Volume(),copy.Volume(),rel_tol=2e-6)
            body.exportStl(str(stl),tolerance=.006,angularTolerance=.085,relative=False)
            mesh_check(stl,body.Volume())
    print(name,'passed',flush=True)
if __name__=='__main__':
    import check_gear_rules
    check_gear_rules.check()
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path)
    p.add_argument('--only',nargs='+')
    args=p.parse_args()
    failed=[]
    for name,opts in samples:
        if not args.only or name in args.only:
            try:check(name,opts,args.out)
            except Exception:
                import traceback
                traceback.print_exc()
                failed.append(name)
    if failed:
        raise RuntimeError(str(failed))
