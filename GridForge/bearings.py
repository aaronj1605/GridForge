"""Bearing supports, in millimeters. Both mounting styles use the same seat and shoulder."""
from math import ceil, sqrt, hypot, pi, tau, sin, radians
from collections import namedtuple
from . import geometry as geo, patterns, profiles
from . import standards as std
from .standards import BEARINGS
from .profiles import Disc, Part, Plan, capsule, polar, poly, shift, need, Section

ARMS, SQUARE, CIRCLE, BARE = STYLES = ('Arms','Square flange','Circular flange','Housing only')
HOLES, SLOTS = PATTERNS = ('Holes','Slots')
AUTO, CENTER, GRID, BETWEEN, OFFSET = PLACES = ('Auto along long side','Plate center','Grid position','Between grid positions','Corner offsets')
CORNERS = ('Lower left','Lower right','Upper left','Upper right')
SPLIT, LONGEST, REMOVE = POLICIES = ('Split or shorten','Keep longest section','Remove affected slots')
MAX_COUNT = 8

# Only the bearing menus show dimensions. Profiles, recipes and the geometry
# planners keep stable part numbers, even if a user names a saved preset "608".
_BEARING_INPUTS = {'ext_seat', 'gear_bearing', 'ext_gt_brg'} | {
    f'b{i}_seat' for i in range(1, MAX_COUNT + 1)
}
_LABELS = {
    code: f'{code} ({inner:g} ID × {outer:g} OD × {width:g} W)'
    for code, (inner, outer, width) in BEARINGS.items()
}
_CODES = {label: code for code, label in _LABELS.items()}


def choice_label(key, value):
    return _LABELS.get(value, value) if key in _BEARING_INPUTS else value


def choice_value(key, label):
    return _CODES.get(label, label) if key in _BEARING_INPUTS else label


STANDALONE = {
    'housing':('Mount style',STYLES,ARMS),
    'arms':('Mounting arms',(2,12),2),
    'per_arm':('Holes per arm',(1,10),1),
    'circle_count':('Bolt positions',(2,24),4),
    'mount_pattern':('Mounting pattern',PATTERNS,HOLES),
    'travel':('Slot travel','mm',std.PITCH),
    'mount_pitch':('Spacing (0 = grid)','mm',0.),
    'reach':('First bolt radius (0 auto)','mm',0.),
    'arm_length':('Arm length (0 auto)','mm',0.),
    'rotation':('Rotation (degrees)',(0,359),0),
    'mount_radius':('Fillet radius (0 off)','mm',2.),
    'wall':('Housing wall','mm',3.),
}
SPEC = ('seat','bearing_id','bearing_od','bearing_width','seat_fit','shoulder','wall')
Seat = namedtuple('Seat','x y inner outer depth radius rear boss')
def fields(cfg):
    keys={'seat','wall','seat_fit','shoulder','housing'}
    if cfg['seat']=='Custom':keys.update(SPEC)
    style=cfg['housing']
    if style==BARE:return keys
    keys.update(('rotation','mount_pattern','mount_pitch','reach'))
    if style==CIRCLE:keys.add('circle_count')
    else:keys.add('mount_radius')
    if style==ARMS:
        keys.update(('arms','arm_length'))
        if cfg['mount_pattern']==HOLES:keys.add('per_arm')
    if cfg['mount_pattern']==SLOTS:keys.add('travel')
    return keys

def seat(cfg,x=0.,y=0.):
    typ=cfg.get('seat','608')
    if typ=='Custom':
        inner,outer,depth=(cfg[k] for k in SPEC[1:4])
    else:
        need(typ in BEARINGS,'Choose a bearing size.')
        inner,outer,depth=BEARINGS[typ]
    adj=cfg.get('seat_fit',std.SHAFT_ALLOWANCE)
    wall=cfg.get('wall',3.)
    r=(outer+adj)/2
    rear=cfg.get('shoulder',0.) or max(inner+.8,outer-2.8)
    need(1<=inner<outer<=1000 and 1<=depth<=1000 and abs(adj)<=.6,
         'Check the bearing ID, OD, width and fit adjustment (±0.6 mm maximum).')
    need(std.MIN_WALL<=wall<=1000,'Use at least 1.35 mm of housing wall.')
    need(inner+.2<=rear<=2*r-1.6,'Leave shaft clearance and at least 0.8 mm of shoulder per side.')
    return Seat(x,y,inner,outer,depth,r,rear/2,r+wall)

def describe(b):
    return f'Seat Ø{2*b.radius:g} x {b.depth:g}, rear Ø{2*b.rear:g}, housing Ø{2*b.boss:g} mm.'

def rectangle(x,y,w,h,r=0.):
    need(0<=r<=min(w,h)/2,'Reduce the fillet radius.')
    X,Y=x+w,y+h
    if not r:return poly([(x,y),(X,y),(X,Y),(x,Y)])
    a=r-r/sqrt(2)
    corners=[((X-r,y),(X-a,y+a),(X,y+r)),((X,Y-r),(X-a,Y-a),(X-r,Y)),
             ((x+r,Y),(x+a,Y-a),(x,Y-r)),((x,y+r),(x+a,y+a),(x+r,y))]
    path=[]
    for i,corner in enumerate(corners):
        p,q=corners[i-1][-1],corner[0]
        if hypot(p[0]-q[0],p[1]-q[1])>1e-7:path.append((p,None,q))
        path.append(corner)
    return path

def add_seat(ops,checks,b,t):
    x,y=b.x,b.y
    ops.extend([Section('cut','Center',0,t,[Disc(x,y,b.rear)]),
                Section('cut','Seat',t,b.depth,[Disc(x,y,b.radius)])])
    mid=(b.rear+b.radius)/2
    checks.extend([(x,y,t/2,False,'shaft opening'),(x+mid,y,t/2,True,'bearing shoulder'),
                   (x+mid,y,t+b.depth/2,False,'bearing seat')])
    for j in range(12):
        u,v=polar((b.radius+b.boss)/2,j*tau/12)
        checks.append((x+u,y+v,t+b.depth/2,True,'housing wall'))
        checks.append((x+u,y+v,t/2,True,'housing base'))

def openings(ops,checks,t,holes,slots,depth=0.,margin=.1):
    if holes:ops.append(Section('cut','Holes',0,t,holes))
    if slots:ops.append(Section('cut','Arc slot',0,t,slots))
    for h in holes:
        checks.append((h.x,h.y,t/2,False,'mounting hole'))
        for j in range(8):
            dx,dy=polar(h.radius+margin,j*pi/4)
            checks.append((h.x+dx,h.y+dy,(t+depth)/2,True,'hole rim'))
    for path in slots:
        a,_,c=path[0]
        b,_,d=path[2]
        for f in (0.,.5,1.):
            u,v=(a[0]+d[0])/2,(a[1]+d[1])/2
            x,y=(b[0]+c[0])/2,(b[1]+c[1])/2
            px,py=u+(x-u)*f,v+(y-v)*f
            checks.append((px,py,t/2,False,'slot passage'))
            nx,ny=a[0]-u,a[1]-v
            scale=1+margin/hypot(nx,ny)
            for side in (-scale,scale):
                checks.append((px+nx*side,py+ny*side,t/2,True,'slot wall'))

def standalone(s):
    t,p,r=s.thickness,s.pitch,s.bore/2
    b=seat(vars(s))
    standard=s.arm_grid==patterns.GRID
    style=s.housing
    phase=radians(s.rotation)
    holes,slots,ops,checks=[],[],[],[]
    summary=[style+'.',describe(b)]
    if style==BARE:
        ops.append(Section('new','Housing',0,t+b.depth,[Disc(0,0,b.boss)]))
    else:
        pitch=p if standard else (s.mount_pitch or p)
        width=p
        head=max(s.head_od/2,r+std.MIN_WALL)
        need(pitch>=head*2+.25 and width>=2*head,'Increase bolt spacing or stock width for this fastener.')
        n={ARMS:s.arms,CIRCLE:s.circle_count,SQUARE:4}[style]
        minimum=max(b.boss+head+.25,(head+.125)/sin(pi/n))
        if style==SQUARE:
            # Adjacent bolt centers span a whole number of pitches.
            step=pitch*sqrt(2) if standard else pitch/sqrt(2)
            minimum=max(minimum,(b.boss+std.MIN_WALL-p/2)*sqrt(2))
        else:step=pitch
        if standard:
            need(n in (2,4),'Standard plate grid needs 2 or 4 arms or bolts. Select Custom spacing for other counts.')
            if style!=SQUARE and s.rotation%90==45:
                step=pitch=p*sqrt(2)
            if style==SQUARE and s.rotation%90==45:step=p
        start=ceil(minimum/step)*step if standard else (s.reach or ceil(minimum/step)*step)
        need(start>=minimum-1e-7,f'Increase first bolt radius to at least {ceil(minimum*100)/100:g} mm.')
        slotted=s.mount_pattern==SLOTS
        each=s.per_arm if style==ARMS and not slotted else 1
        travel=s.travel if slotted else (each-1)*pitch
        if slotted:need(travel>=.9,'Allow at least 0.9 mm of slot travel.')
        last=start+travel
        end=last+p/2
        if style==ARMS:
            end=s.arm_length or end
            need(end>=last+p/2-1e-6,f'Arm length must be at least {last+p/2:g} mm, measured from center.')
            need(0<=s.mount_radius<=width/2,'Fillet radius must be at most half the arm width.')
            ops.append(Section('new','Housing',0,t+b.depth,[Disc(0,0,b.boss)]))
            # Each arm joins the boss separately so overlapping arm roots never share a sketch.
            arm=rectangle(0,-width/2,end,width,s.mount_radius)
            for j in range(n):
                ops.append(Section('join','Arm '+str(j+1),0,t,[shift(arm,angle=phase+j*tau/n)]))
            summary.append(f'{n} arms, {end:g} mm from center to tip.')
        else:
            if style==SQUARE:
                half=last/sqrt(2)+p/2
                need(s.mount_radius<=p/2,'Use a flange fillet no larger than half a grid pitch.')
                outline=shift(rectangle(-half,-half,2*half,2*half,s.mount_radius),angle=phase)
                phase+=pi/4
                summary.append(f'Bolt square {start*sqrt(2):g} mm.')
            else:outline=Disc(0,0,end)
            ops.extend([Section('new','Flange',0,t,[outline]),Section('join','Boss',t,b.depth,[Disc(0,0,b.boss)])])
        for j in range(n):
            a=phase+j*tau/n
            if slotted:slots.append(shift(capsule(start,last,r),angle=a))
            else:holes.extend(Disc(*polar(start+i*pitch,a),r) for i in range(each))
        coords=[(h.x,h.y) for h in holes] or [polar(start,phase+j*tau/n) for j in range(n)]
        if not all(patterns.on_grid(x,y,p) for x,y in coords):
            need(not standard,'This rotation or pitch misses the plate grid. Try 0° or select Custom spacing.')
            summary.append('Mounting centers are off the plate grid.')
        summary.append(f'{len(holes)} holes, {len(slots)} slots. First radius {start:g} mm.')
    add_seat(ops,checks,b,t)
    openings(ops,checks,t,holes,slots)
    return result('Bearing mount '+s.seat+' '+style,ops,checks,summary)

def mounting_rows(plan,pitch,grid):
    """Translate the actual bearing cuts into wheel rows, including corner flanges."""
    from math import atan2,degrees
    groups={}
    for op in plan.parts[0].ops:
        if op.label not in ('Holes','Arc slot'):continue
        for path in op.loops:
            if isinstance(path,Disc):x,y=path.x,path.y
            else:
                # The start of the slot is the innermost allowable bolt center.
                x,y=((a+b)/2 for a,b in zip(path[0][0],path[2][2]))
            groups.setdefault(round(hypot(x,y),7),[]).append((x,y))
    need(groups,'Housing only has no mounting holes. Choose arms or a flange under Bearing Mount.')
    need(len(groups)<=3,'Wheels support up to three rows. Reduce Holes per arm on the bearing mount.')
    updates={'disk_rows':len(groups),'spacing':grid}
    for j,(_,points) in enumerate(sorted(groups.items()),1):
        i=str(j)
        x,y=points[0]
        radius=hypot(x,y)
        angle=round(degrees(atan2(y,x)))%360
        updates.update({'ring_pattern'+i:profiles.HOLES,'ring_qty'+i:len(points),'ring_rotate'+i:angle})
        if grid==patterns.GRID:
            step=pitch*(sqrt(2) if angle%90==45 else 1)
            n=round(radius/step)
            need(1<=n<=30 and abs(n*step-radius)<1.e-6,'The bearing radius is outside the wheel grid range.')
            updates['ring_steps'+i]=n
        else:
            updates['ring_pcd'+i]=radius*2
    return updates,radius,[p for row in groups.values() for p in row]

def extent(plan):
    # Conservative envelope for the build volume notice, including any projecting arms.
    bounds=[]
    for op in plan.parts[0].ops:
        if op.role=='cut':continue
        for path in op.loops:
            if isinstance(path,Disc):
                bounds.extend((path.x+i*path.radius,path.y+i*path.radius,op.z+op.depth) for i in (-1,1))
            else:
                bounds.extend((pt[0],pt[1],op.z+op.depth) for edge in path for pt in edge if pt)
    x,y,z=zip(*bounds)
    return max(max(x)-min(x),max(y)-min(y),max(z))

def result(name,ops,checks,summary):
    return Plan([Part(name,0,0,ops,checks)],' '.join(summary),[],0,None,[])

def locate(cfg,s,idx=1,count=1):
    p=s['pitch']
    w,h=s['columns']*p,s['rows']*p
    mode=cfg.get('place',CENTER)
    if mode==AUTO:
        # Center the group as a unit. Use whole pitches between shaft centers.
        steps=max(1,int(max(s['columns'],s['rows'])/count+.5))
        shift_mm=(idx-(count+1)/2)*steps*p
        return (w/2+shift_mm,h/2) if w>=h else (w/2,h/2+shift_mm)
    if mode==CENTER:return w/2,h/2
    if mode in (GRID,BETWEEN):
        c,row=cfg['col'],cfg['row']
        skip=int(mode==BETWEEN)
        need(1<=c<=s['columns']-skip and 1<=row<=s['rows']-skip,'Grid position is outside the plate.')
        a=.5 if mode==GRID else 0.
        return (c-a)*p,(row-a)*p
    need(mode==OFFSET and cfg['corner'] in CORNERS,'Select a bearing position and a corner.')
    x,y=cfg['x'],cfg['y']
    need(0<=x<=w and 0<=y<=h,f'Center must be inside the original {w:g} x {h:g} mm bounds.')
    corner=CORNERS.index(cfg['corner'])
    return (w-x if corner%2 else x,h-y if corner>=2 else y)

MIN_TRAVEL = .9


def separate_ends(pieces, distance):
    """Trim inside the safe intervals only, never towards a bearing.

    Distance includes both end radii and the required finished bridge. Drop
    the shorter side only if two minimum-length slots cannot both fit.
    """
    kept = []
    for start, end in pieces:
        while kept and start - kept[-1][1] < distance - 1e-8:
            left, right = kept.pop()
            if end - left >= distance + 2 * MIN_TRAVEL:
                mid = (start + right) / 2
                stop = min(max(mid - distance/2, left + MIN_TRAVEL), end - MIN_TRAVEL - distance)
                kept.append((left, stop))
                start = stop + distance
                break
            if right - left >= end - start:
                start, end = left, right
                break
        kept.append((start, end))
    return kept


def cut_intervals(start,end,y,seats,keep,policy,separation):
    pieces=[(start,end)]
    for b in seats:
        square=(b.boss+keep)**2-(y-b.y)**2
        if square<=0:continue
        dx=sqrt(square)
        lo,hi=b.x-dx,b.x+dx
        new=[]
        for a,c in pieces:
            if hi<=a or lo>=c:new.append((a,c))
            elif policy==REMOVE:return []
            else:
                if lo-a>=MIN_TRAVEL:new.append((a,lo))
                if c-hi>=MIN_TRAVEL:new.append((hi,c))
        pieces=new
    if policy==LONGEST and pieces:return [max(pieces,key=lambda z:z[1]-z[0])]
    return separate_ends(pieces, separation)

def plate(s,entries,extend=True,policy=SPLIT,clearance=.25,head=std.HEAD_OD,nut=std.NUT_FLATS):
    need((0 if s.get('end_slots') else 1)<=len(entries)<=MAX_COUNT,'Check bearing count.')
    need(policy in POLICIES and 0<=clearance<=1000,'Check clearance and slot options.')
    stock=geo.plan(s).parts[0]
    t,p,r=s['thickness'],s['pitch'],s['bore']/2
    w,h=s['columns']*p,s['rows']*p
    rad=p/2 if stock.features[0].shape=='slot' else stock.radius.n
    ops=[Section('new','Plate',0,t,[rectangle(0,0,w,h,rad)])]
    seats,checks,extended=[],[],[]
    for idx,cfg in enumerate(entries,1):
        try:
            x,y=locate(cfg,s,idx,len(entries))
            b=seat(cfg,x,y)
            # Exact signed distance inside a rounded rectangle.
            u,v=abs(x-w/2)-w/2+rad,abs(y-h/2)-h/2+rad
            distance=rad-hypot(max(0,u),max(0,v))-min(max(u,v),0)
            need(distance>=-1e-7,'Move the center inside the rounded outline.')
            if distance<b.boss-1e-7:
                need(extend,f'Allow local extension or leave {b.boss:g} mm from the center to the edge.')
                extended.append(idx)
            for j,other in enumerate(seats,1):
                limit=b.boss+other.boss+max(.45,clearance)
                need(hypot(x-other.x,y-other.y)>=limit-1e-7,
                     f'Move centers {j} and {idx} at least {limit:g} mm apart.')
        except ValueError as e:raise ValueError(f'Bearing {idx}. {e}') from e
        seats.append(b)
        z=0 if idx in extended else t
        ops.append(Section('join','Housing '+str(idx),z,t+b.depth-z,[Disc(x,y,b.boss)]))
    for b in seats:add_seat(ops,checks,b,t)
    # Use the hardware envelope in addition to the through cut, even for plain holes.
    pocket=(s['head']/2 if s['pocket']==geo.HEAD else s['flats']/sqrt(3) if s['pocket']==geo.NUT else r)
    keep=max(head/2,nut/sqrt(3),r+std.MIN_WALL,pocket+(std.MIN_WALL if s['pocket']!=geo.PLAIN else 0.))+clearance
    holes,slots,pockets,windows=[],[],[],[]
    bevel=s.get('edge',{}).get('slots',std.DEFAULT_BEVEL)
    separation=2*r+std.min_wall(s.get('inner_line',std.X1C.inner))+2*bevel
    arcs=[]
    if s.get('end_slots'):
        from . import end_slots
        arcs=end_slots.plate(s,ops,checks,seats,rad)
    arc_clear=max(separation,r+pocket+std.MIN_WALL+2*bevel)
    nh=ns=nw=edited=0
    for f in stock.features[1:]:
        for i in range(int(f.nx.n)):
            for j in range(int(f.ny.n)):
                x,y=f.x.n+(i-.5)*p,f.y.n+(j-.5)*p
                if f.shape in ('round','hex'):
                    thru=abs(f.distance.n-t)<1e-6
                    if thru:nh+=1
                    if any(cut.distance(x,y)<arc_clear for cut in arcs):continue
                    if any(hypot(x-b.x,y-b.y)<b.boss+keep-1e-7 for b in seats):continue
                    if thru:holes.append(Disc(x,y,r))
                    elif f.shape=='round':pockets.append(Disc(x,y,f.a.n/2))
                    else:pockets.append(poly([(x+u.n-f.x.n,y+v.n-f.y.n) for u,v in geo.hex_points(f)]))
                elif f.shape in ('slot','vslot'):
                    ns+=1
                    vertical=f.shape=='vslot'
                    u,v=(y,x) if vertical else (x,y)
                    if any(not cut.allows(x,y,x+(0 if vertical else f.a.n),y+(f.a.n if vertical else 0),arc_clear) for cut in arcs):
                        edited+=1
                        continue
                    projected=[b._replace(x=b.y,y=b.x) for b in seats] if vertical else seats
                    spans=cut_intervals(u,u+f.a.n,v,projected,keep,policy,separation)
                    for left,right in zip(spans,spans[1:]):
                        # The middle of a large interruption can be the bearing bore.
                        # Probe the material immediately beyond each rounded cap.
                        for pos in (left[1]+r+.1,right[0]-r-.1):
                            point=(v,pos) if vertical else (pos,v)
                            checks.append((*point,t/2,True,'slot bridge'))
                    if spans!=[(u,u+f.a.n)]:edited+=1
                    for a,c in spans:
                        slots.append(shift(capsule(a,c,r),dx=x,angle=pi/2) if vertical else shift(capsule(a,c,r),dy=y))
                else:
                    need(f.shape in ('scallop','box'),'Unknown saving cut.')
                    nw+=1
                    path=shift(f.path,x,y) if f.shape=='scallop' else rectangle(x,y,f.a.n,f.b.n)
                    xs,ys=zip(*(point for edge in path for point in edge if point))
                    # The concave scallops stay inside the support rectangle.
                    pad=max(std.MIN_WALL,s['offset'] if f.shape=='scallop' else s['margin'])
                    if any(hypot(max(min(xs)-b.x,0,b.x-max(xs)),max(min(ys)-b.y,0,b.y-max(ys)))<
                           b.boss+pad for b in seats):continue
                    if any(cut.distance((max(xs)+min(xs))/2,(max(ys)+min(ys))/2) <
                           hypot(max(xs)-min(xs),max(ys)-min(ys))/2+pad+r for cut in arcs):continue
                    windows.append(path)
    probe=min(.1,s['offset']/2 if s['saving']==geo.OFFSET else s['margin']/2)
    openings(ops,checks,t,holes,slots,s['depth'] if pockets else 0.,probe)
    if pockets:ops.append(Section('cut','Fastener recesses',0,s['depth'],pockets))
    if windows:ops.append(Section('cut','Web windows',0,t,windows))
    summary=[f'{w:g} x {h:g} x {t:g} mm base. {len(holes)} of {nh} holes kept.']
    for cut in arcs:summary.append(f'Pivot ({cut.x:g}, {cut.y:g}) mm. Radius {cut.radius:g} mm.')
    if ns:summary.append(f'{len(slots)} slots from {ns}. {edited} affected.')
    if nw:summary.append(f'{len(windows)} of {nw} windows kept.')
    if extended:
        sizes=[max([0]+[v for v in seq]) for seq in
               [[b.boss-b.x for b in seats],[b.boss+b.x-w for b in seats],
                [b.boss-b.y for b in seats],[b.boss+b.y-h for b in seats]]]
        summary.append('Local extension at '+', '.join(map(str,extended))+f'. Overall {w+sum(sizes[:2]):g} x {h+sum(sizes[2:]):g} mm.')
    for i,b in enumerate(seats,1):
        summary.append(f'{i}. XY ({b.x:g}, {b.y:g}) from lower left. '+describe(b))
    title='Bearing plate' if seats else 'Pivot plate'
    return result(f'{title} {s["columns"]}x{s["rows"]}',ops,checks,summary)
