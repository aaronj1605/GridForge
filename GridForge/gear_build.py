"""Fixed size Fusion features for the print-oriented gear generator."""
from math import hypot,atan2
from time import perf_counter
import adsk.core as core
import adsk.fusion as fusion
from . import gears as g, finish, timing

def sketch_curves(sketch,loop,x,y,map_point=None):
    # Input coordinates and offsets are in mm. Fusion's internal units are cm.
    def point(p):
        if map_point:return map_point(p)
        return core.Point3D.create((x+p[0])/10,(y+p[1])/10,0)
    curves=sketch.sketchCurves
    if isinstance(loop,g.Disc):
        if not curves.sketchCircles.addByCenterRadius(point((loop.x,loop.y)),loop.radius/10):
            raise RuntimeError("Could not create circle.")
        return
    lines=curves.sketchLines
    arcs=curves.sketchArcs
    first=last=None
    for i,(a,b,c) in enumerate(loop):
        p=point(a) if last is None else last
        q=first if i==len(loop)-1 else point(c)
        edge=arcs.addByThreePoints(p,point(b),q) if b else lines.addByTwoPoints(p,q)
        if not edge:
            raise RuntimeError(f"Curve {i+1} failed.")
        u,v=edge.startSketchPoint,edge.endSketchPoint
        if b:
            # Arc winding in Fusion is always counterclockwise.
            p0=u.geometry
            expected=point(a)
            if hypot(p0.x-expected.x,p0.y-expected.y)>1e-6:
                u,v=v,u
        if first is None:
            first=u
        last=v

def operation(comp,op,body,dx,dy):
    plane=getattr(op,'plane','XY')
    sk=comp.sketches.add({'XY':comp.xYConstructionPlane,'XZ':comp.xZConstructionPlane,'YZ':comp.yZConstructionPlane}[plane])
    mapper=None
    sign=1
    start=op.z
    if plane!='XY':
        def mapper(p):
            v=(dx+p[0],0,p[1]) if plane=='XZ' else (0,dy+p[0],p[1])
            return sk.modelToSketchSpace(core.Point3D.create(*(a/10 for a in v)))
        start+=dy if plane=='XZ' else dx
        normal=sk.modelToSketchSpace(core.Point3D.create(*( (0,1,0) if plane=='XZ' else (1,0,0) )))
        sign=1 if normal.z>0 else -1
    sk.name=op.label+' profile'
    sk.isLightBulbOn=False
    sk.isComputeDeferred=True
    try:
        for loop in op.loops:
            sketch_curves(sk,loop,dx,dy,mapper)
    finally:
        sk.isComputeDeferred=False
    profiles=sk.profiles
    if profiles.count!=len(op.loops):
        raise RuntimeError(f"Expected {len(op.loops)} closed profiles, got {profiles.count}.")
    if profiles.count>1:
        profile=core.ObjectCollection.create()
        for i in range(profiles.count):
            profile.add(profiles.item(i))
    else:
        profile=profiles.item(0)
    ops=fusion.FeatureOperations
    action={'new':ops.NewBodyFeatureOperation,'join':ops.JoinFeatureOperation,'cut':ops.CutFeatureOperation}[op.role]
    extrudes=comp.features.extrudeFeatures
    spec=extrudes.createInput(profile,action)
    mm=lambda v:core.ValueInput.createByReal(v/10)
    if start:
        spec.startExtent=fusion.OffsetStartDefinition.create(mm(sign*start))
    dist=fusion.DistanceExtentDefinition.create(mm(op.depth))
    direction=fusion.ExtentDirections.PositiveExtentDirection if sign>0 else fusion.ExtentDirections.NegativeExtentDirection
    if getattr(op,'end_radius',None) is not None:
        # Fusion expects taper in radians. Positive expands the disk along +Z.
        angle=atan2(op.end_radius-op.loops[0].radius,op.depth)
        ok=spec.setOneSideExtent(dist,direction,core.ValueInput.createByReal(angle))
    else:
        ok=spec.setOneSideExtent(dist,direction)
    if not ok:
        raise RuntimeError("Could not set the extrusion distance.")
    if op.role=='cut':
        spec.participantBodies=[body]
    feature=extrudes.add(spec)
    if not feature or feature.bodies.count!=1:
        raise RuntimeError("Feature did not produce one body.")
    feature.name=op.label
    return feature.bodies.item(0)

def build(des,plan,settings):
    made=[]
    root=des.rootComponent
    # Keep the batch clear of existing work even for the wide rack and mesh view.
    xmin=0.
    for part in plan.parts:
        for op in part.ops:
            if op.role=='cut':continue
            for shape in op.loops:
                left=shape.x-shape.radius if isinstance(shape,g.Disc) else min(pt[0] for edge in shape for pt in edge if pt)
                xmin=min(xmin,part.x+left)
    origin=0.
    if root.bRepBodies.count or root.occurrences.count or root.meshBodies.count:
        origin=max(0.,root.boundingBox.maxPoint.x*10)+15-xmin
    origin=settings.get('_origin',origin)
    settings['_placed']=origin
    types=getattr(fusion,'DesignIntentTypes',None)
    components=not types or getattr(des,'designIntent',None)!=types.PartDesignIntentType
    for part in plan.parts:
        name=(f'{part.name} m{plan.module:g}' if plan.module else part.name)
        stage='component'
        started=perf_counter()
        try:
            comp=root
            if components:
                comp=root.occurrences.addNewComponent(core.Matrix3D.create()).component
                comp.name=name
            old=comp.bRepBodies.count
            body=None
            for op in part.ops:
                stage=op.label
                body=operation(comp,op,body,origin+part.x,part.y)
            modeled=perf_counter()
            stage='solid and clearance checks'
            if not body.isValid or not body.isSolid or body.lumps.count!=1 or comp.bRepBodies.count!=old+1:
                raise RuntimeError('Disconnected material. Check the hub, teeth, holes and web.')
            expected=g.volume(part) if plan.module else None
            if settings['kind']==timing.PART:expected=timing.expected_volume(part)
            if expected is not None and (expected<=0 or abs(body.volume*1000-expected)>.02*expected):
                raise RuntimeError("Volume differs from the planned geometry. Check cut profiles.")
            def inside(pt):
                u,v,w=pt
                sample=core.Point3D.create((origin+part.x+u)/10,(part.y+v)/10,w/10)
                result=body.pointContainment(sample)
                if result==fusion.PointContainment.PointInsidePointContainment:
                    return True
                if result==fusion.PointContainment.PointOutsidePointContainment:
                    return False
                raise RuntimeError("A geometry check landed on an ambiguous boundary.")
            g.inspect(part,inside)
            checked=perf_counter()
            stage='edge finishing'
            body=finish.apply(comp,body,part,settings,origin+part.x,part.y)
            finished=perf_counter()
            if settings.get("edge"):
                g.inspect(part,inside)
            body.name=name
            made.append(body)
            if settings['kind']==g.PART and finished-started>=2:
                core.Application.get().log(
                    f'GridForge {name}. Modeling {modeled-started:.2f}s, '
                    f'checks {checked-modeled+perf_counter()-finished:.2f}s, '
                    f'chamfers {finished-checked:.2f}s.')
        except Exception as exc:
            raise RuntimeError(f'{name} / {stage}. {exc}') from exc
    return made
