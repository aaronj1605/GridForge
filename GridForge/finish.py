"""Find exposed, planar rims on the finished solid. Internal pocket floors are excluded."""
import adsk.core as core
from math import hypot,sqrt
from . import gears,geometry as geo,extras,standards as std

BOTH,TOP,BOTTOM=SIDES=('Both faces','Top / inside','Bottom / outside')
DIMS={'outside':('Outside edges',std.DEFAULT_BEVEL),'holes':('Holes',std.DEFAULT_BEVEL),'slots':('Slots',std.DEFAULT_BEVEL),
      'windows':('Cutouts / spokes',std.DEFAULT_BEVEL),'pockets':('Recess entrances',.3),
      'teeth':('Tooth tips',.2),'bore':('Center bore',.3),'seat':('Bearing entrances',.3),'hub':('Hub rim',.3)}
def side(opt,top):
    return opt['side']==BOTH or opt['side']==(TOP if top else BOTTOM)

def limit(opt,key,cap,notes):
    if opt[key]<=cap+1e-6:
        return
    if not opt['auto']:
        raise ValueError(f"Reduce {DIMS[key][0]} chamfer to {max(0,cap):.2f} mm or less.")
    opt[key]=max(0,int(cap*100+1e-6)/100)
    notes.append(f"{DIMS[key][0]} chamfer limited to {opt[key]:g} mm.")

def prepare(s,opt):
    notes=[]
    for k in DIMS:
        if not 0<=opt[k]<100:
            raise ValueError("Chamfers must be nonnegative. Enter 0 to disable.")
    if s['kind']==gears.PART:
        plan=s['plan']
        q=s['gear']
        faces=[op.depth for part in plan.parts for op in part.ops if op.role in ('new','join') and 'land' not in op.label]
        cap=min(faces)*.35
        for k in DIMS:limit(opt,k,cap,notes)
        limit(opt,'teeth',.25*plan.module,notes)
        for k in ('holes','slots','bore','seat','pockets','windows','hub'):
            limit(opt,k,.39*plan.rules.wall,notes)
        for part in plan.parts:
            for op in part.ops:
                if op.label in ('Fastener recesses','Raised hub','Bearing seat'):
                    limit(opt,{'Fastener recesses':'pockets','Raised hub':'hub','Bearing seat':'seat'}[op.label],op.depth*.7,notes)
    else:
        t=s['height'] if s['kind']==geo.SPACER else s['thickness']
        if s['kind']==extras.WHEEL:
            t=s.get('band',extras.DEFAULTS['band'])
            if s.get('make_tire',extras.DEFAULTS['make_tire']):
                limit(opt,'outside',.4*s.get('tread',extras.DEFAULTS['tread']),notes)
        for k in ('outside','holes','slots','windows','pockets','bore','seat','hub','teeth'):
            limit(opt,k,t*.4,notes)
        if s['kind']==extras.FLANGE or s.get('gusset_entries') or (s['kind']==geo.PLATE and (s.get('bearing_plate') or 'plan' in s)):
            for key in ('hub','seat','bore'):limit(opt,key,.5,notes)
            if s.get('mount_radius'):limit(opt,'outside',.8*s['mount_radius'],notes)
        if s['kind']==extras.PLATE and 'plan' in s:
            for part in s['plan'].parts:
                for op in part.ops:
                    if op.label=='Raised hub':limit(opt,'hub',op.depth*.65,notes)
        if s['kind']==extras.GT2:
            for key in ('outside','bore','hub','holes','slots','seat'):
                limit(opt,key,.4,notes)
        if s['kind']==extras.MOTOR:
            if s.get('mount')==extras.SERVO:
                for key in ('holes','windows'):limit(opt,key,.15,notes)
            else:
                for key in ('holes','bore'):limit(opt,key,.5,notes)
        if s['kind']==extras.GUSSET:
            rad=s.get('gusset_radius',extras.DEFAULTS['gusset_radius'])
            if rad:limit(opt,'outside',.8*rad,notes)
            for key in ('holes','outside'):limit(opt,key,.4,notes)
        if s['kind']==extras.PULLEY:
            limit(opt,'outside',min(.8,.6*max(1.6,t/2)),notes)
        if s['kind'] in geo.KINDS:
            if s['pocket']!=geo.PLAIN:
                limit(opt,'pockets',.65*s['depth'],notes)
                limit(opt,'holes',.65*(s['thickness']-s['depth']),notes)
            width=s['diameter'] if s['kind']==geo.SPACER else s['pitch']
            edge=(width-s['bore'])/2
            if s['pocket']!=geo.PLAIN:
                edge=(width-(s['head'] if s['pocket']==geo.HEAD else 2*s['flats']/sqrt(3)))/2
                limit(opt,'pockets',.75*s['depth'],notes)
            for k in ('outside','holes','slots','pockets'):
                limit(opt,k,(edge-.12)/2,notes)
            if s['kind']==geo.ANGLE:
                space=geo.bend_clearance(s)-s['bore']/2-.15
                for k in ('holes','slots'):limit(opt,k,space,notes)
            if s['saving']!=geo.SOLID:
                m=min(s['offset'],s['rib']) if s['saving']==geo.OFFSET else s['margin']
                for k in ('outside','holes','windows','pockets'):limit(opt,k,(m-.12)/2,notes)
            if (geo.slotted(s) and s.get('plate_pattern')!=geo.SLOT_ONLY) or (s['kind']==geo.ANGLE and geo.SLOTTED in (s['base_pattern'],s['upright_pattern'])):
                for k in ('slots','holes','pockets'):limit(opt,k,(s['slot_gap']-.15)/2,notes)
            s['chamfer']=opt['outside']
    return notes

def coords(p):
    return p.x*10,p.y*10,p.z*10

def profile_tag(ops,loop,pt,dx,dy,plane,*,outline=False):
    """Use the closest programmed profile to distinguish slots, scallops and pockets."""
    x,y,z=pt
    u,v=(x-dx,y-dy) if plane=='XY' else ((x-dx,z) if plane=='XZ' else (y-dy,z))
    best=1e99
    group=None
    for op in ops:
        if (not outline and op.role!='cut') or getattr(op,'plane','XY')!=plane:continue
        tag={'Center':'bore','Bearing seat':'seat','Seat':'seat','Fastener recesses':'pockets',
             'Web windows':'windows','Servo opening':'windows','Locking arc':'slots','Arc slot':'slots','Slots':'slots'}.get(op.label,'holes')
        for path in op.loops:
            key=tag
            if isinstance(path,gears.Disc):
                dist=abs(hypot(u-path.x,v-path.y)-path.radius)
            else:
                if op.label=='Mounting circles':key='slots'
                dist=1e99
                for a,b,c in path:
                    vx,vy=c[0]-a[0],c[1]-a[1]
                    if b:
                        hx,hy=b[0]-a[0],b[1]-a[1]
                        det=hx*vy-hy*vx
                        if abs(det)<1e-10:continue
                        X=((hx*hx+hy*hy)*vy-(vx*vx+vy*vy)*hy)/(2*det)
                        Y=((vx*vx+vy*vy)*hx-(hx*hx+hy*hy)*vx)/(2*det)
                        dist=min(dist,abs(hypot(u-a[0]-X,v-a[1]-Y)-hypot(X,Y)))
                    else:
                        frac=max(0,min(1,((u-a[0])*vx+(v-a[1])*vy)/(vx*vx+vy*vy)))
                        dist=min(dist,hypot(u-a[0]-frac*vx,v-a[1]-frac*vy))
            if dist<best:
                best,group=dist,key
    return group if best<1.e-4 else None

def stock_tag(part,pt,plane,settings):
    u,v=(pt[0],pt[1] if plane=='XY' else pt[2])
    p=settings['pitch']
    for f in part.features:
        if f.plane!=plane or f.op!='cut':continue
        if f.shape=='hex':key='pockets'
        elif f.shape=='round':
            key='pockets' if abs(f.a.n-settings['bore'])>.0001 else 'holes'
        elif f.shape in ('slot','vslot'):key='slots'
        else:continue
        i=max(0,min(int(f.nx.n)-1,round((u-f.x.n)/p)))
        j=max(0,min(int(f.ny.n)-1,round((v-f.y.n)/p)))
        a,b=u-f.x.n-i*p,v-f.y.n-j*p
        if f.shape=='hex':
            if abs(max(abs(b),abs(a)*sqrt(3)/2+abs(b)/2)-f.a.n/2)<.0001:return key
            continue
        if f.path:
            from .profiles import Section
            op=Section('cut','Holes' if key=='holes' else 'Slots',0,1,[f.path])
            if profile_tag([op],None,(a,b,0),0,0,'XY'):return key
            continue
        rad=f.a.n/2 if f.shape=='round' else f.b.n/2
        if f.shape=='slot':a-=max(0,min(f.a.n,a))
        if f.shape=='vslot':b-=max(0,min(f.a.n,b))
        if abs(hypot(a,b)-rad)<.0001:return key
    return 'windows'

def rim_edges(body,part,settings,dx,dy,options,requested=None):
    """Re-query after each chamfer feature. Never re-use a stale BRep edge."""
    stock=hasattr(part,'features')
    gear=settings['kind']==gears.PART
    paths=[] if stock else part.ops
    linked=settings['kind']==geo.SPACER and any(o.label in ('Open center','Link') for o in paths)
    if linked:
        bores=[o for o in paths if o.label in ('Center','Mounting circles','Holes')]
        outline=[o for o in paths if o.role!='cut' or o.label=='Open center']
    clamp_bounds=None
    if settings['kind'] in (extras.COLLAR,extras.COUPLER):
        ys=[pt[1] for edge in paths[0].loops[0] for pt in edge if pt is not None]
        clamp_bounds=(min(ys),max(ys))
    mount=not stock and (settings['kind'] in (extras.FLANGE,geo.PLATE) or bool(settings.get('gusset_entries')))
    mount=mount or (settings['kind']==extras.PLATE and any(op.label=='Raised hub' for op in paths))
    roots=[op.loops[0] for op in paths if op.label.startswith('Housing') and op.z==0
           and op.depth>settings['thickness']] if mount else []
    timing=settings['kind']==extras.GT2
    # The belt and the jig keep their full form over the complete width.
    if timing and (paths[0].label in ('Jig teeth','Smooth back','Cord land')):return
    bb=getattr(body,'preciseBoundingBox',None) or body.boundingBox
    top=10*bb.maxPoint.z
    roof=top
    if gear:
        roof=max(op.z+op.depth for op in paths if op.role in ('new','join') and op.label!='Raised hub')
    for face in body.faces:
        plane=core.Plane.cast(face.geometry)
        if not plane:continue
        # Only end faces can contribute gear chamfers. Avoid evaluating normals
        # at a point on hundreds of individual flank faces.
        if gear and abs(plane.normal.z)<=.999999:continue
        at=face.pointOnFace
        ok,n=face.evaluator.getNormalAtPoint(at)
        if not ok:continue
        if abs(n.z)>.999999:axis,high='XY',n.z>0
        elif abs(n.y)>.999999:axis,high='XZ',n.y>0
        elif abs(n.x)>.999999:axis,high='YZ',n.x>0
        else:continue
        if not side(options,high):continue
        val={'XY':at.z,'XZ':at.y,'YZ':at.x}[axis]*10
        if timing:
            if axis!='XY':continue
            if abs(val-(top if high else 0.))>.0001:
                if not any(o.label in ('Mounting circles','Web windows') and abs(val-(o.z+o.depth if high else o.z))<1e-4 for o in paths):continue
        if stock:
            if axis=='YZ' or (axis=='XZ' and settings['kind']!=geo.ANGLE):continue
            end=settings['height'] if settings['kind']==geo.SPACER else settings['thickness']
            if abs(val-(end if high else 0))>.0001:continue
        if gear:
            if axis!='XY':continue
            if high and not (abs(val-top)<1e-4 or abs(val-roof)<1e-4):continue
            if not high and abs(val)>1e-4:continue
        for loop in face.loops:
            if gear and loop.isOuter and requested not in (None,'teeth','hub'):
                continue
            edges=list(loop.edges)
            if not edges:continue
            pt=coords(edges[0].pointOnEdge)
            if linked:
                if axis!='XY' or abs(val-(top if high else 0))>1e-4:continue
                if loop.isOuter:
                    tag='outside'
                else:
                    tag=profile_tag(bores,loop,pt,dx,dy,axis)
                    if tag is None:
                        # The open windows are bounded by the joined links and pads.
                        # A re-queried, already beveled bore matches neither contour.
                        if not any(profile_tag(outline,loop,coords(edge.pointOnEdge),dx,dy,axis,outline=True)
                                   for edge in edges):continue
                        tag='windows'
                for edge in edges:yield tag,edge
                continue
            if settings['kind']==extras.WHEEL:
                if axis!='XY' or abs(val-(top if high else 0))>1e-4:continue
                if loop.isOuter and any(o.label=='Wheel face' and not isinstance(o.loops[0],gears.Disc) and
                                        abs((o.z+o.depth if high else o.z)-val)<1e-4 for o in paths):continue
                if not loop.isOuter and part.name=='Tire':continue
            if mount:
                if axis!='XY':continue
                t=settings['thickness']
                base=abs(val-t)<.0001
                if not high and abs(val)>.0001:continue
                if high and val<t-.0001:continue
                if loop.isOuter:
                    if base and profile_tag(paths,loop,pt,dx,dy,axis) in ("bore","seat"):continue
                    if high and not base:tag='hub'
                    elif roots and len(paths)>3:
                        # Keep the boss arcs square where they meet projecting arms or plate edges.
                        # Their uninterrupted wall also borders the upper shoulder.
                        for edge in edges:
                            x,y,_=coords(edge.pointOnEdge)
                            # Short exposed corner segments can be smaller than the bevel itself.
                            margin=4*options['outside'] if settings['kind']==geo.PLATE else .00001
                            if not any(hypot(x-dx-b.x,y-dy-b.y)<=b.radius+margin for b in roots):
                                yield 'outside',edge
                        continue
                    else:tag='outside'
                else:
                    tag=profile_tag(paths,loop,pt,dx,dy,axis)
                    if not tag or (base and tag in ('bore','seat')):continue
                    if high and not base and tag!='seat':continue
            elif timing and loop.isOuter:
                if abs(val-(top if high else 0.))>.0001:continue
                ends=[op for op in paths if op.role!='cut']
                face_kind=ends[-1 if high else 0].label
                if face_kind=='Toothed track':continue
                tag='hub' if face_kind in ('Top hub','Hub pad') else 'outside'
            elif stock:
                if loop.isOuter:continue
                tag=stock_tag(part,pt,axis,settings)
            elif gear and loop.isOuter:
                if high and top>roof+.001 and abs(val-top)<.001:tag='hub'
                elif part.name.startswith('Spacer'):tag='hub'
                elif part.name.startswith('Rack'):
                    y=max(a[1] for a,_,_ in paths[0].loops[0])+dy
                    for edge in edges:
                        if abs(edge.pointOnEdge.y*10-y)<1e-5:
                            yield 'teeth',edge
                    continue
                else:
                    radii=[hypot(a[0],a[1]) for op in paths if op.label.endswith('T face') and
                               abs((op.z+op.depth if high else op.z)-val)<1e-4 for a,b,c in op.loops[0]]
                    if not radii:continue
                    tip=max(radii)
                    for edge in edges:
                        arc=core.Arc3D.cast(edge.geometry)
                        if not arc:continue
                        if hypot(arc.center.x*10-dx,arc.center.y*10-dy)>.0001:continue
                        if abs(arc.radius*10-tip)<1e-4:yield 'teeth',edge
                    continue
            elif loop.isOuter:
                kind=settings['kind']
                if kind in ('U-channel','C-channel','Z-bracket',extras.BOX):
                    # A recessed web can start at Y=0 inside a pair of side walls.
                    # Its junctions with those walls are not exposed end rims.
                    if any(o.label=='Side wall' for o in paths) and axis=='XZ':
                        extreme=bb.maxPoint if high else bb.minPoint
                        if abs(val-extreme.y*10)>.0001:continue
                    if axis!='XZ' or abs(val-dy-(paths[0].depth if high else 0))>.0001:continue
                    tag='outside'
                else:
                    if axis!='XY' or not (abs(val)<.0001 or abs(val-top)<.0001):continue
                    if kind in ('Shaft collar','Axle coupling'):
                        # The slit merges the shaft bore into the outside loop.
                        for edge in edges:
                            hit=profile_tag(paths,loop,coords(edge.pointOnEdge),dx,dy,axis)
                            if hit!='holes':yield (hit or 'outside'),edge
                        continue
                    tag='outside'
            else:
                tag=profile_tag(paths,loop,pt,dx,dy,axis)
                if not tag:continue
                if clamp_bounds and axis=='XZ':
                    # Only the outside entrances, never the inner slit or pocket floor.
                    if abs(val-dy-clamp_bounds[int(high)])>.0001:continue
                if gear and tag=='bore' and abs(val-roof)<1e-4 and top>roof+.001:continue
            for edge in edges:yield tag,edge

def link_blend(part, conf):
    # A sharp intersection between two cylindrical surfaces can prevent a
    # continuous bevel. Soften only the vertical pad/link seams first.
    size=max(conf['outside'],conf['windows'])
    ops=getattr(part,'ops',())
    if not size or not any(op.label=='Spacer pad' for op in ops):return None
    radii=[op.loops[0].radius for op in ops if op.label in ('Stock','Open center','Ring')]
    return min(.6,1.5*size),radii


def link_corner(a,b,radii):
    return (abs(a[2]-b[2])>.001 and hypot(a[0]-b[0],a[1]-b[1])<1e-5
            and any(abs(hypot(a[0],a[1])-r)<1e-4 for r in radii))


def blend_links(comp,body,blend,dx,dy):
    radius,radii=blend
    group=core.ObjectCollection.create()
    def point(vertex):
        a,b,z=coords(vertex.geometry)
        return a-dx,b-dy,z
    for edge in body.edges:
        if edge.startVertex and edge.endVertex and link_corner(point(edge.startVertex),point(edge.endVertex),radii):
            group.add(edge)
    if not group.count:return body
    features=comp.features.filletFeatures
    spec=features.createInput()
    spec.edgeSetInputs.addConstantRadiusEdgeSet(group,core.ValueInput.createByReal(radius/10),False)
    result=features.add(spec)
    if not result or result.bodies.count!=1:raise RuntimeError('Could not blend the curved links.')
    result.name='Curved link transitions'
    return result.bodies.item(0)


def apply(comp,body,part,settings,dx=0,dy=0):
    conf=settings.get('edge')
    if not conf:return body
    notes=settings.setdefault('_notes',[])
    blend=link_blend(part,conf) if settings['kind']==geo.SPACER else None
    if blend:
        try:body=blend_links(comp,body,blend,dx,dy)
        except RuntimeError:
            notes.append('Curved link blend unavailable. Trying the original edges.')
    first=list(rim_edges(body,part,settings,dx,dy,conf))
    tags=sorted(set(k for k,e in first if conf[k]>0))
    for tag in tags:
        size=conf[tag]
        err='No matching edges'
        for factor in ([1,.5] if conf['auto'] else [1]):
            group=core.ObjectCollection.create()
            seen=set()
            # The initial scan is still valid until the first feature attempt.
            edges = first if first is not None else rim_edges(body,part,settings,dx,dy,conf,tag)
            first = None
            for key,edge in edges:
                if key==tag and edge.tempId not in seen:
                    seen.add(edge.tempId)
                    group.add(edge)
            if not group.count:break
            try:
                coll=comp.features.chamferFeatures
                spec=coll.createInput2()
                val=core.ValueInput.createByReal(size*factor/10)
                spec.chamferEdgeSets.addEqualDistanceChamferEdgeSet(group,val,False)
                result=coll.add(spec)
                if not result:raise RuntimeError("No chamfer created")
            except Exception as exc:
                err=str(exc)
                continue
            if result.bodies.count!=1 or result.bodies.item(0).lumps.count!=1:
                raise RuntimeError(f"{tag} chamfer split the body.")
            body=result.bodies.item(0)
            result.name=DIMS[tag][0]+f" {size*factor:g} mm"
            if factor!=1:notes.append(f"{tag} chamfer reduced to {size*factor:g} mm")
            err=None
            break
        if err:
            if not conf['auto']:raise RuntimeError(f"{tag} chamfer. {err}")
            notes.append(f"{tag} chamfer skipped. Inspect the edges.")
    return body
