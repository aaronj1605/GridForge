"""Use CadQuery to make the optional fit check at the factory dimensions."""
import cadquery as cq
from check_models import mesh_check, Path
p=12.7
t=3.175
def coupon():
    work=cq.Workplane('XY').box(p*4,p*3,t,centered=(False,False,False)).edges('|Z').fillet(2)
    solid=work.faces('>Z or <Z').edges().chamfer(.4).val()
    for i,d in enumerate((5.1,5.3,5.5)):
        y=(2.5-i)*p
        a=cq.Workplane('XY').center(p/2,y).circle(d/2).extrude(t).val()
        b=cq.Workplane('XY').center(2*p,y).slot2D(p+d,d).extrude(t).val()
        solid=solid.cut(a,b).clean().Solids()[0]
    edges=[e for f in solid.Faces() if f.geomType()=='PLANE' and abs(f.normalAt().z)>.9999 for w in f.innerWires() for e in w.Edges()]
    solid=solid.chamfer(.4,None,edges).Solids()[0]
    for i,d in enumerate((5.1,5.3,5.5)):
        y=(2.5-i)*p
        cut=cq.Workplane('XY').text(f'{d:g}',4.6,1,font='DejaVu Sans',kind='bold',combine=False).translate((3.42*p,y,t-.6))
        for shape in cut.vals():solid=solid.cut(shape).clean().Solids()[0]
        for x in [p*.5,p*1.5,p*2,p*2.5]:
            for sign in [-1,1]:
                assert not solid.isInside((x,y+sign*(d/2-.02),t/2))
                assert solid.isInside((x,y+sign*(d/2+.02),t/2))
    assert solid.isValid() and len(solid.Solids())==1
    return solid
if __name__=='__main__':
    out=Path(__file__).resolve().parent.parent/'Print-check'
    out.mkdir(exist_ok=True)
    solid=coupon()
    path=out/'M5-fit-check.stl'
    solid.exportStl(str(path),tolerance=.005,angularTolerance=.055,relative=False)
    mesh_check(path,solid.Volume())
    print(path,solid.Volume())
