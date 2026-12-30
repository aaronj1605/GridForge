"""Test the same recipes and edge selection as the add-in in a separate solid modeler."""
from check_edges import bevel,save,extras as ex,g,geo,check_extras,sys,Path
from GridForge import bearings as b
from math import isclose, hypot
from collections import Counter

out=Path(sys.argv[1]) if len(sys.argv)>1 else None
base=dict(geo.DEFAULTS,kind=geo.PLATE,columns=4,rows=7)
first=dict(place=b.OFFSET,corner=b.CORNERS[0],x=10.,y=12.,seat='608')
second=dict(first,corner=b.CORNERS[3])
count=0
def check(s,plan,stem=None,req=(),nh=None,ns=None):
    global count
    s['plan']=plan
    obj,=plan.parts
    print(stem or obj.name,plan.text,flush=True)
    groups=Counter()
    for op in obj.ops:groups[op.label]+=len(op.loops)
    if nh!=None:assert groups['Holes']==nh,groups
    if ns!=None:assert groups['Arc slot']==ns,groups
    solid=check_extras.build(obj)
    g.inspect(obj,solid.isInside)
    result=bevel(solid,obj,s,['hub','bore','seat',*req])
    assert len(result.Solids())==1 and result.isValid()
    g.inspect(obj,result.isInside)
    if stem:save(result,out,stem)
    count+=1
    return result

def plate(stem=None,entries=(first,),policy=b.SPLIT,req=('holes',),nh=None,ns=None,**kw):
    s=dict(base,**kw)
    return check(s,b.plate(s,entries,policy=policy),stem,req,nh,ns)
def stand(stem=None,req=('holes','outside'),**kw):
    s=dict(pitch=12.7,thickness=3.175,bore=5.3,kind=ex.FLANGE,seat='608')
    s.update(kw)
    return check(s,ex.plan(ex.FLANGE,s),stem,req)
def reject(func,*args,**kw):
    try:func(*args,**kw)
    except ValueError:return
    raise AssertionError(kw)


def exact_bounds(s):
    # Ignore the display mesh stored on the BRep by STL export.
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box=Bnd_Box()
    BRepBndLib.AddOptimal_s(s.wrapped,box,False,False)
    return box.Get()


def small_bearings():
    for code,od,width in [('678ZZ',12,3.5),('688ZZ',16,5)]:
        solid=stand('Mount-'+code,seat=code)
        # Probe the finished bore, seat wall and shoulder away from the chamfers.
        top=exact_bounds(solid)[-1]
        floor=top-width
        assert isclose(floor,3.175,abs_tol=1e-5)
        r=(od+.15)/2
        assert not solid.isInside((4.,0,floor/2))
        assert not solid.isInside((r-.01,0,top-width/2))
        assert solid.isInside((r+.01,0,top-width/2))
        assert solid.isInside((r-.6,0,floor-.01))
        assert not solid.isInside((r-.6,0,floor+.01))
    plate('Plate-678ZZ-688ZZ',entries=[dict(place=b.GRID,col=3,row=3,seat='678ZZ'),
                                     dict(place=b.GRID,col=7,row=3,seat='688ZZ')],columns=9,rows=5)


def main():
    small_bearings()
    s=plate('Plate-4x7-608-X10-Y12',nh=24)
    x,y,z,X,Y,Z=exact_bounds(s)
    for val,expected in zip((x,y,X-x,Y-y,Z-z),(-4.075,-2.075,54.875,90.975,10.175)):
        assert isclose(val,expected,abs_tol=.0001),(val,expected)
    plate('Plate-4x7-outside',plate_pattern=geo.OUTSIDE,nh=15)
    plate(plate_pattern=geo.CORNER_ONLY,nh=3)
    plate('Plate-dual-608',entries=[dict(place=b.GRID,col=i,row=3) for i in (3,7)],columns=9,rows=5)
    plate('Plate-dual-custom',entries=[dict(first,x=18,y=20),dict(second,seat='Custom',bearing_id=8,bearing_od=16,bearing_width=5,x=18,y=20)],pocket=geo.NUT,req=['holes','pockets'])
    for policy,n in [(b.SPLIT,2),(b.LONGEST,1),(b.REMOVE,0)]:
        # One center row of slots, two unmodified outer rows.
        plate('Plate-split-slots' if policy==b.SPLIT else None,entries=[{}],plate_pattern=geo.SLOTTED,
              columns=9,rows=5,ns=2+3*n,policy=policy,req=['holes','slots'])
    plate('Plate-offset-windows',entries=[dict(place=b.BETWEEN,col=3,row=3,seat='625')],columns=6,rows=6,
          saving=geo.OFFSET,req=['holes','windows'])
    plate(entries=[{}],columns=8,rows=3,plate_pattern=geo.MANUAL,layout_text='1,2-7,8 | odd',req=['slots','holes'])
    plate(entries=[{}],columns=7,rows=1)
    plate(entries=[{}],columns=5,rows=5,pocket=geo.HEAD,req=['holes','pockets'])
    for pattern in [geo.ROWS,geo.COLS,geo.GRID,geo.CENTER]:
        s=dict(base,columns=7,rows=7,saving=pattern,plate_pattern=geo.OUTSIDE if pattern==geo.CENTER else geo.ALL)
        assert b.plate(s,[{}]).parts[0]
    stand('Mount-2-arms-4-holes',per_arm=2)
    stand('Mount-3-slots',arms=3,rotation=30,mount_pattern=b.SLOTS,req=['slots','outside'])
    stand('Mount-4-arms',arms=4,mount_radius=6.35)
    stand('Mount-square',housing=b.SQUARE)
    stand('Mount-circle',housing=b.CIRCLE,circle_count=6,rotation=15)
    stand('Mount-housing',housing=b.BARE,req=[])
    stand(housing=b.SQUARE,mount_pattern=b.SLOTS,req=['slots'],rotation=25)
    stand(housing=b.CIRCLE,mount_pattern=b.SLOTS,req=['slots'])
    stand(arms=5,per_arm=3,arm_length=60,mount_pitch=12,reach=26,rotation=9,mount_radius=0)
    reject(b.plate,base,[first],extend=False)
    reject(b.plate,base,[first,first])
    reject(b.plate,base,[dict(first,x=-1)])
    reject(b.plate,base,[dict(first,wall=.5)])
    reject(b.plate,base,[dict(first,shoulder=21)])
    reject(b.plate,base,[dict(place=b.BETWEEN,col=4,row=2)])
    reject(stand,reach=4)
    reject(stand,arm_length=22)
    reject(stand,mount_pitch=4)
    print(count,'bearing solids passed. Rejected 9 invalid cases.')
if __name__=='__main__':main()
