"""Apply stock plans to Fusion components, including sketch and solid checks."""
import os
import traceback

import adsk.core as core
import adsk.fusion as fusion

from . import finish, gear_build, geometry as geo
from .standards import PARAMETRIC

P3 = core.Point3D.create
VI = core.ValueInput.createByString
OPS = fusion.FeatureOperations
DIRECTIONS = fusion.ExtentDirections


def new_prefix(des):
    names = {p.name.lower() for p in des.allParameters}
    i = 1
    while any(n.startswith(f'gf{i:02d}_') for n in names):
        i += 1
    return f'GF{i:02d}_'


def locate(sketch, pt, x, y):
    """Drive a shape's own point once. No extra anchor or coincident point."""
    origin = sketch.originPoint
    orient = fusion.DimensionOrientations
    dims = sketch.sketchDimensions
    p = pt.geometry
    dx = dims.addDistanceDimension(origin, pt, orient.HorizontalDimensionOrientation,
                                   P3(p.x/2, p.y+0.35, 0))
    dx.parameter.expression = x.expr
    if y.n == 0:
        # An axis relation may already have removed the last degree of freedom.
        if not pt.isFullyConstrained:
            sketch.geometricConstraints.addHorizontalPoints(origin, pt)
    else:
        dy = dims.addDistanceDimension(origin, pt, orient.VerticalDimensionOrientation,
                                       P3(p.x+0.35, p.y/2, 0))
        dy.parameter.expression = y.expr


def polygon(sketch, points):
    """Reuse each endpoint to close the profile without coincidence constraints."""
    lines = sketch.sketchCurves.sketchLines
    first = lines.addByTwoPoints(points[0], points[1])
    pts = [first.startSketchPoint, first.endSketchPoint]
    for location in points[2:]:
        pts.append(lines.addByTwoPoints(pts[-1], location).endSketchPoint)
    lines.addByTwoPoints(pts[-1], pts[0])
    return pts


def simple_slot(sketch, x, y, length, width, vertical=False, sign=1):
    # All arguments in internal cm. No slot helper, dimensions or constraint calls.
    arcs = sketch.sketchCurves.sketchArcs
    lines = sketch.sketchCurves.sketchLines
    r = width/2
    def pt(u,v):
        return P3(x+v,y+sign*u,0) if vertical else P3(x+u,y+v,0)
    a=arcs.addByThreePoints(pt(0,r),pt(-r,0),pt(0,-r))
    b=arcs.addByThreePoints(pt(length,-r),pt(length+r,0),pt(length,r))
    def transverse(v):
        return v.geometry.x if vertical else v.geometry.y
    left = sorted([a.startSketchPoint,a.endSketchPoint],key=transverse)
    right = sorted([b.startSketchPoint,b.endSketchPoint],key=transverse)
    for u,v in zip(left, right):
        lines.addByTwoPoints(u,v)


def draw_outline(sketch, f, sign, linked):
    x, y = f.x.n/10, sign*f.y.n/10
    a = f.a.n/10
    if f.path:
        # Reuse actual sketch endpoints. Fusion may reverse clockwise arcs.
        curves=sketch.sketchCurves
        def point(p):
            return P3(x+p[0]/10, y+sign*p[1]/10, 0)
        first=last=None
        for i,(start,mid,end) in enumerate(f.path):
            a=point(start) if last is None else last
            c=first if i==len(f.path)-1 else point(end)
            if mid is None:
                edge=curves.sketchLines.addByTwoPoints(a,c)
            else:
                edge=curves.sketchArcs.addByThreePoints(a,point(mid),c)
            u,v=edge.startSketchPoint,edge.endSketchPoint
            expected=point(start)
            if abs(u.geometry.x-expected.x)+abs(u.geometry.y-expected.y)>1e-6:
                u,v=v,u
            if first is None:
                first=u
            last=v
    elif f.shape in ('slot','vslot'):
        vertical=f.shape=='vslot'
        if not linked:
            simple_slot(sketch, x, y, a, f.b.n/10, vertical, sign)
            return
        # Let the slot own its length and width. Only the start and direction
        # remain to be defined. Point3D avoids the extra coincident constraints
        # Fusion adds for SketchPoint arguments.
        end=P3(x,y+sign*a,0) if vertical else P3(x+a,y,0)
        result = sketch.addCenterToCenterSlot(P3(x,y,0), end,
                                              VI(f.b.expr), True, VI(f.a.expr))
        arc = fusion.SketchArc.cast(result[0])
        axis = fusion.SketchLine.cast(result[4])
        locate(sketch, arc.centerSketchPoint, f.x, f.y)
        if not axis.isFullyConstrained:
            if vertical:
                sketch.geometricConstraints.addVertical(axis)
            else:
                sketch.geometricConstraints.addHorizontal(axis)
    elif f.shape == 'box':
        b = sign*f.b.n/10
        if not linked:
            polygon(sketch, [P3(x,y,0), P3(x+a,y,0), P3(x+a,y+b,0), P3(x,y+b,0)])
            return
        lines = sketch.sketchCurves.sketchLines.addTwoPointRectangle(P3(x,y,0), P3(x+a,y+b,0))
        points = [pt for line in lines for pt in (line.startSketchPoint,line.endSketchPoint)]
        lo = min(points, key=lambda v: v.geometry.x+sign*v.geometry.y)
        hi = max(points, key=lambda v: v.geometry.x+sign*v.geometry.y)
        locate(sketch, lo, f.x, f.y)
        dims = sketch.sketchDimensions
        orient = fusion.DimensionOrientations
        width = dims.addDistanceDimension(lo, hi, orient.HorizontalDimensionOrientation,
                                          P3(x+a/2, y+b+0.4, 0))
        width.parameter.expression = f.a.expr
        height = dims.addDistanceDimension(lo, hi, orient.VerticalDimensionOrientation,
                                           P3(x+a+0.4, y+b/2, 0))
        height.parameter.expression = f.b.expr
    elif f.shape == 'round':
        circle = sketch.sketchCurves.sketchCircles.addByCenterRadius(P3(x,y,0), a/2)
        if linked:
            locate(sketch, circle.centerSketchPoint, f.x, f.y)
            dim = sketch.sketchDimensions.addDiameterDimension(circle, P3(x+a, y+a, 0))
            dim.parameter.expression = f.a.expr
    elif f.shape == 'hex':
        vertices = geo.hex_points(f)
        if not linked:
            polygon(sketch,[P3(u.n/10,v.n/10,0) for u,v in vertices])
            return
        # Dimension only independent points. Connecting them first can infer
        # horizontal edges and make a second vertical coordinate redundant.
        points=[]
        for u,v in vertices:
            pt=sketch.sketchPoints.add(P3(u.n/10,v.n/10,0))
            if not pt:raise RuntimeError('Could not locate nut pocket.')
            locate(sketch,pt,u,v)
            points.append(pt)
        for pt,nxt in zip(points,points[1:]+points[:1]):
            if not sketch.sketchCurves.sketchLines.addByTwoPoints(pt,nxt):
                raise RuntimeError('Incomplete nut pocket profile.')
    else:
        raise ValueError('Unknown sketch profile.')


def profile(comp, f, label, linked, notes=None):
    flat = f.plane == 'XY'
    sketch = comp.sketches.add(comp.xYConstructionPlane if flat else comp.xZConstructionPlane)
    sketch.name = label + ' profile'
    sign = 1
    direction = DIRECTIONS.PositiveExtentDirection
    if not flat:
        # The XZ plane normally has a -Y normal and points down in sketch Y.
        # Map both the circle center and the cutting direction into the actual plane.
        up = sketch.modelToSketchSpace(P3(0, 0, 1))
        right = sketch.modelToSketchSpace(P3(1, 0, 0))
        if abs(up.y) < 0.999 or right.x < 0.999:
            raise RuntimeError('Unexpected XZ sketch orientation.')
        sign = 1 if up.y > 0 else -1
        # With X pointing right, X cross Z is negative Y.
        if up.y > 0:
            direction = DIRECTIONS.NegativeExtentDirection

    try:
        draw_outline(sketch, f, sign, linked)
        if sketch.profiles.count!=1:
            raise RuntimeError(label+' needs one closed profile.')
    except Exception as exc:
        if f.shape!='hex' or not linked:raise
        # Replace only this new empty-feature sketch. Keep extrusion depth
        # and repeated cut patterns tied to the original parameters.
        if not sketch.deleteMe():raise
        msg='Fusion required fixed hex outlines. Regenerate to change hole positions or nut size.'
        if notes is not None and msg not in notes:notes.append(msg)
        core.Application.get().log(msg+' '+str(exc))
        return profile(comp,f,label+' (fixed outline)',False,notes)
    return sketch, direction


def add_feature(comp, step, body, pitch, label, linked, notes=None):
    sketch, direction = profile(comp, step, label, linked, notes)
    action = {'new': OPS.NewBodyFeatureOperation, 'join': OPS.JoinFeatureOperation,
              'cut': OPS.CutFeatureOperation}[step.op]
    extrudes = comp.features.extrudeFeatures
    inp = extrudes.createInput(sketch.profiles.item(0), action)
    distance = fusion.DistanceExtentDefinition.create(VI(step.distance.expr))
    if not inp.setOneSideExtent(distance, direction):
        raise RuntimeError('Invalid extent for ' + label)
    if step.op == 'cut':
        inp.participantBodies = [body]
    feature = extrudes.add(inp)
    if not feature:
        raise RuntimeError('Extrusion failed for ' + label)
    feature.name = label
    sketch.isLightBulbOn = False
    if step.op == 'new':
        body = feature.bodies.item(0)
    axes = []
    if step.nx.n > 1:
        axes.append((comp.xConstructionAxis, step.nx))
    if step.ny.n > 1:
        axes.append((comp.yConstructionAxis if step.plane == 'XY' else comp.zConstructionAxis, step.ny))
    if axes:
        group = core.ObjectCollection.create()
        group.add(feature)
        pats = comp.features.rectangularPatternFeatures
        mode = fusion.PatternDistanceType.SpacingPatternDistanceType
        spec = pats.createInput(group, axes[0][0], VI(axes[0][1].expr), VI(pitch.expr), mode)
        if len(axes) > 1:
            spec.setDirectionTwo(axes[1][0], VI(axes[1][1].expr), VI(pitch.expr))
        pat = pats.add(spec)
        if not pat:
            raise RuntimeError('Pattern failed for ' + label)
        pat.name = label + ' pattern'
    return body


def finish_stock(comp, part, body, name, conf):
    # Only stock edges exist here. Re-query the topology after filleting.
    for rounding, size in ((True, part.radius), (False, part.chamfer)):
        if not size.n:
            continue
        group = core.ObjectCollection.create()
        for edge in body.edges:
            def coords(vertex):
                pt = vertex.geometry if vertex else edge.pointOnEdge
                return (pt.x*10, pt.y*10, pt.z*10)
            a,b=coords(edge.startVertex),coords(edge.endVertex)
            if not rounding and conf['side']!=finish.BOTH:
                bracket=part.features[1].op=='join'
                inside=a[2]>.0001
                if bracket:
                    inside=min(a[1],a[2],b[1],b[2])>.0001
                if not finish.side(conf,inside):continue
            if geo.use_edge(part,a,b,rounding):
                group.add(edge)
        if rounding:
            if group.count != 4:
                raise RuntimeError('Expected four outside corners on ' + name)
            features = comp.features.filletFeatures
            spec = features.createInput()
            spec.edgeSetInputs.addConstantRadiusEdgeSet(group, VI(size.expr), False)
            label = 'Corner radius'
        else:
            if group.count < 1:
                raise RuntimeError('No outer rim found on ' + name)
            features = comp.features.chamferFeatures
            spec = features.createInput2()
            spec.chamferEdgeSets.addEqualDistanceChamferEdgeSet(group, VI(size.expr), False)
            label = 'Outside chamfer'
        feature = features.add(spec)
        if not feature:
            raise RuntimeError(label + ' failed on ' + name)
        feature.name = name + ' | ' + label
        body = feature.bodies.item(0)
    return body


def literal(dim, unit):
    return geo.Dim(dim.n, format(dim.n, '.12g') + unit)


def numeric_plan(layout):
    # No misleading user parameters in fixed mode. Each feature uses its
    # own numeric value, including extrusion, pattern and edge operations.
    mm = lambda dim: literal(dim, ' mm')
    num = lambda dim: literal(dim, '')
    parts = []
    for part in layout.parts:
        jobs = [f._replace(distance=mm(f.distance), nx=num(f.nx), ny=num(f.ny))
                for f in part.features]
        parts.append(part._replace(features=jobs, radius=mm(part.radius), chamfer=mm(part.chamfer)))
    return geo.Plan([], mm(layout.pitch), parts)


def verify_body(comp, body, previous, part, pitch, settings):
    if not body or not body.isValid or not body.isSolid:
        raise RuntimeError('No valid solid. Check the hole and rib dimensions.')
    if comp.bRepBodies.count != previous+1 or body.lumps.count != 1:
        raise RuntimeError('Disconnected material detected. Increase rib width or reduce the cuts.')
    if settings['pocket']==geo.PLAIN and not settings.get('roof_count') and settings['saving']==geo.SOLID and settings['kind']!=geo.ANGLE and not (geo.is_manual(settings) or geo.slotted(settings)):
        return 0
    state=fusion.PointContainment
    def classify(pt):
        return body.pointContainment(P3(*(v/10 for v in pt)))
    def inside(pt):
        result=classify(pt)
        if result==state.PointInsidePointContainment:
            return True
        if result==state.PointOutsidePointContainment:
            return False
        raise RuntimeError('Could not verify a hole rim. Check material thickness and clearance.')
    holes=geo.inspect_rims(part,pitch.n,settings,inside)
    slots=geo.inspect_slots(part,pitch.n,settings,inside)
    if settings['pocket']!=geo.PLAIN:
        pockets=geo.inspect_pockets(part,pitch.n,settings,inside)
        if not pockets or pockets!=holes:raise RuntimeError('Each through hole must have one complete recess.')
    return f'{holes} rims, {slots} slots' if slots else f'{holes} rims' 


def build(des, settings):
    """Generate bodies in the supplied design for preview or final execution."""
    if 'plan' in settings:
        return gear_build.build(des,settings['plan'],settings)
    made=[]
    root = des.rootComponent
    prefix = new_prefix(des)
    # Leave an extra pitch beyond existing geometry.
    shift = 0
    if root.bRepBodies.count or root.occurrences.count or root.meshBodies.count:
        shift = max(0.0, root.boundingBox.maxPoint.x * 10) + settings['pitch']
    shift=settings.get('_origin',shift)
    settings['_placed']=shift
    layout = geo.plan(settings, prefix, shift)
    linked = settings.get('mode', PARAMETRIC) == PARAMETRIC and settings['saving']!=geo.OFFSET
    if not linked:
        layout = numeric_plan(layout)
    for param in layout.params:
        arg = core.ValueInput.createByReal(param.dim.n / (10 if param.units == 'mm' else 1))
        if not des.userParameters.add(param.name, arg, param.units, param.note):
            raise RuntimeError('Cannot create ' + param.name)
    types = getattr(fusion, 'DesignIntentTypes', None)
    use_components = not types or getattr(des, 'designIntent', None) != types.PartDesignIntentType
    for part in layout.parts:
        comp = root
        name = (prefix[:-1] if linked else 'Fixed') + ' ' + part.title
        if settings['kind']==geo.ANGLE:
            name+=f" {settings['mount']} {settings['base_positions']}x{settings['upright_positions']} W{settings['width']}"
        elif settings['kind'] in (geo.BEAM,geo.PLATE):
            name+=f" {settings['holes']}" if settings['kind']==geo.BEAM else f" {settings['columns']}x{settings['rows']}"
        name+=f" D{settings['bore']:g}"
        if use_components:
            comp = root.occurrences.addNewComponent(core.Matrix3D.create()).component
            comp.name = name
        previous = comp.bRepBodies.count
        body = None
        finished = False
        for i, step in enumerate(part.features, 1):
            stage = 'corner radius / chamfer'
            try:
                if step.op == 'cut' and not finished:
                    body = finish_stock(comp, part, body, name,settings["edge"])
                    finished = True
                label = dict(new='Stock', join='Upright', cut='Cut')[step.op]
                if step.op == 'cut':
                    label = {'slot':'Slot','vslot':'Slot', 'box':'Window', 'scallop':'Hole offset'}.get(step.shape, label)
                stage = f'{label} {i} ({step.shape}, {step.plane})'
                body = add_feature(comp, step, body, layout.pitch, f'{name} | {label} {i}', linked, settings.setdefault('_notes',[]))
            except Exception as error:
                trace = traceback.extract_tb(error.__traceback__)
                here = [frame for frame in trace if os.path.basename(frame.filename) == os.path.basename(__file__)]
                at = f'{here[-1].name} L{here[-1].lineno}' if here else stage
                hint = ' Try Build mode > Fixed size.' if linked else ''
                raise RuntimeError(f'{part.title} / {stage} / {at}: {error}.{hint}') from error
        body=finish.apply(comp,body,part,settings)
        made.append(body)
        verified=verify_body(comp,body,previous,part,layout.pitch,settings)
        body.name = name
        if verified:
            report=f'Build check: 1 connected solid, {verified} checked.'
            core.Application.get().log(name+' | '+report)
            body.name=name+f' (checked {verified} at build)'
    return made
