"""Map OpenCascade faces and loops to the add-in's edge selector and test actual chamfers."""
import check_dialog as ui
from check_dialog import NS,geo,g,extras
from GridForge import finish
from check_models import build,mesh_check,cq,Path,sys
import gear_solid, check_extras
def cm(v):
    return NS(x=v.x/10,y=v.y/10,z=v.z/10)
ui.adsk.core.Plane.cast=lambda x:x
ui.adsk.core.Arc3D.cast=lambda x:x
def surface(obj):
    faces=[]
    for f in obj.Faces():
        if f.geomType()!='PLANE':continue
        n=cm(f.normalAt()*10)
        outer=f.outerWire()
        loops=[]
        for w in [outer]+f.innerWires():
            edges=[]
            for e in w.Edges():
                arc=NS(center=cm(e.arcCenter()),radius=e.radius()/10) if e.geomType()=='CIRCLE' else None
                edges.append(NS(pointOnEdge=cm(e.positionAt(.432)),geometry=arc,edge=e))
            loops.append(NS(edges=edges,isOuter=w==outer))
        faces.append(NS(geometry=NS(normal=n),pointOnFace=cm(f.Center()),evaluator=NS(getNormalAtPoint=lambda _,n=n:(True,n)),loops=loops))
    return NS(faces=faces,boundingBox=NS(minPoint=NS(y=obj.BoundingBox().ymin/10),maxPoint=NS(y=obj.BoundingBox().ymax/10,z=obj.BoundingBox().zmax/10)))
def bevel(solid,part,s,req):
    cfg={k:v for k,(_,v) in finish.DIMS.items()}
    cfg.update(side=finish.BOTH,auto=True)
    finish.prepare(s,cfg)
    blend=finish.link_blend(part,cfg) if s['kind']==geo.SPACER else None
    if blend:
        radius,radii=blend
        seams=[edge for edge in solid.Edges() if finish.link_corner(edge.startPoint().toTuple(),edge.endPoint().toTuple(),radii)]
        assert seams
        solid=solid.fillet(radius,seams).Solids()[0]
        assert solid.isValid()
    def collect(shape):
        return list(finish.rim_edges(surface(shape),part,s,0,0,cfg))
    tags=set(k for k,e in collect(solid))
    assert set(req)<=tags,(tags,req)
    for k in sorted(tags):
        edges=list(set(e.edge for tag,e in collect(solid) if tag==k))
        assert edges,k
        new=solid.chamfer(cfg[k],None,edges)
        assert new.isValid() and len(new.Solids())==1 and new.Volume()<solid.Volume()
        solid=new.Solids()[0]
    return solid
def save(solid,folder,stem):
    if not folder:return
    folder.mkdir(exist_ok=True,parents=True)
    path=folder/(stem+'.stl')
    fine=stem.startswith(('TPU-belt','Wrap-jig'))
    solid.exportStl(str(path),tolerance=.00045 if fine else .006,angularTolerance=.045 if fine else .06,relative=False)
    mesh_check(path,solid.Volume())
    solid.exportStep(str(path.with_suffix('.step')))
    back=cq.importers.importStep(str(path.with_suffix('.step'))).val()
    assert back.isValid() and len(back.Solids())==1 and abs(back.Volume()/solid.Volume()-1)<.0001
def main(out):
    for name,o,tags in [
      ('Inner',dict(kind=geo.ANGLE,width=2,base_positions=5,base_pattern=geo.SLOTTED),['holes','slots']),
      ('Outer',dict(kind=geo.ANGLE,width=2,mount=geo.OUTER,base_first=1,upright_first=2,base_positions=10,upright_positions=2,base_pattern=geo.SLOTTED),['holes','slots']),
      ('Cross',dict(kind=geo.ANGLE,width=4,base_pattern=geo.SLOT_ONLY,base_direction=geo.ACROSS),['holes','slots']),
      ('Slots',dict(kind=geo.PLATE,plate_pattern=geo.SLOTTED),['holes','slots']),
      ('Custom',dict(kind=geo.BEAM,beam_pattern=geo.MANUAL,layout_text='1,2-4,5'),['holes','slots']),
      ('Spacer',dict(kind=geo.SPACER),['holes']),
      ('Nut',dict(kind=geo.BEAM,pocket=geo.NUT),['holes','pockets']),
      ('Head',dict(kind=geo.BEAM,pocket=geo.HEAD),['holes','pockets']),
      ('Offset',dict(kind=geo.PLATE,plate_pattern=geo.OUTSIDE,saving=geo.OFFSET),['holes','windows'])]:
        s=dict(geo.DEFAULTS,**o)
        layout=geo.plan(s)
        part=layout.parts[0]
        obj=bevel(build(layout)[0],part,s,tags)
        if s['kind']==geo.SPACER:s['thickness']=s['height']
        geo.inspect_rims(part,s['pitch'],s,obj.isInside)
        geo.inspect_slots(part,s['pitch'],s,obj.isInside)
        print(name,'passed')
        save(obj,out,name)
    for fam in g.FAMILIES:
        cfg=dict(kind=g.PAIR,source=g.PRESET,family=fam,driver=g.CATALOG[fam][1][0],mate=40 if fam==g.BIG else g.CATALOG[fam][1][1],face=4,face2=4)
        plan=g.plan(cfg)
        s=dict(kind=g.PART,gear=cfg,plan=plan)
        for part in plan.parts:
            obj=bevel(gear_solid.make(part),part,s,['teeth','bore'])
            g.inspect(part,obj.isInside)
            print(fam,part.name,'passed')
            save(obj,out,fam+'-'+part.name.replace(' ','-'))
    for i,kind in enumerate(extras.TYPES):
        s=dict(kind=kind,bore=5.3,thickness=3.175,pitch=12.7,axle=5.3)
        plan=s['plan']=extras.plan(kind,s)
        for part in plan.parts:
            solid=bevel(check_extras.build(part),part,s,[])
            save(solid,out,f"{i+1:02d}-"+part.name.replace(' ','-'))
            print(part.name,'passed')
if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else None)
