from gear_solid import *
from GridForge import extras as ex
from check_models import mesh_check
def build(part):
    body=None
    for o in part.ops:
        solids=[]
        for loop in o.loops:
            if o.end_radius is not None:
                b=cq.Solid.makeCone(loop.radius,o.end_radius,o.depth,cq.Vector(loop.x,loop.y,o.z),cq.Vector(0,0,1))
            else:
                b=cq.Solid.extrudeLinear(wire(loop,o.z),[],cq.Vector(0,0,o.depth))
            if o.plane=='XZ':
                b=b.rotate((0,0,0),(1,0,0),90).translate((0,o.depth+2*o.z,0))
            if o.plane=='YZ':
                b=b.rotate((0,0,0),(1,1,1),120)
            solids.append(b)
        if o.role=='new':body,=solids
        elif o.role=='cut':body=body.cut(*solids).clean()
        else:body=body.fuse(*solids).clean()
        assert len(body.Solids())==1 and body.isValid(),o.label
    return body.Solids()[0]
if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else None
    if out:out.mkdir(exist_ok=True,parents=True)
    for i,k in enumerate(ex.TYPES):
        for j,part in enumerate(ex.plan(k,dict(pitch=12.7,bore=5.3,thickness=3.175)).parts):
            s=build(part)
            print(i,j,k,round(s.Volume(),3))
            if out:
                path=out/f'part{i}-{j}.stl'
                s.exportStl(str(path),tolerance=.005,angularTolerance=.06,relative=False)
                mesh_check(path,s.Volume())
                s.exportStep(str(path.with_suffix('.step')))
                assert cq.importers.importStep(str(path.with_suffix('.step'))).val().isValid()
