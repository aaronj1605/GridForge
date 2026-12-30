"""Independent motor and frame patterns on a common plate. All lengths in mm."""
from math import ceil, floor, hypot, pi, sqrt
from typing import NamedTuple
from . import geometry as geo, standards as std
from .bearings import rectangle
from .profiles import Disc, capsule, shift, need

STEPPER,SERVO,DC,GENERIC=MOUNTS=('Stepper','Servo','DC motor','Custom square')
# Max case width, height, pilot cutout, bolt spans X and Y, drill. Zero span means one row.
STEPPERS={'NEMA 17':(42.3,42.3,22.5,31,31,3.3),
          'NEMA 11':(28.2,28.2,22.5,23,23,2.8),
          'NEMA 14':(35.2,35.2,22.5,26,26,3.3),
          'NEMA 23':(57.2,57.2,38.6,47.14,47.14,5.3)}
MOTORS={'Pololu 25D':(25,25,7.5,0,17,3.3),'Mabuchi RS-540SH':(35.8,35.8,13.5,0,25,3.3)}
# Through window, ear spans X and Y, drill. Use the actual servo to confirm ear spacing.
SERVOS={'SG90 / MG90S type':(23.4,12.8,27.5,0,2.2),
        'FEETECH FS90-C':(23.7,13.,27,0,1.9),
        'FEETECH FS5106B':(40.8,20.8,49.5,10,3.3)}

AUTO, CUSTOM = SIZES = ('Automatic', 'Custom grid')
CENTER, GRID, OFFSET = LOCATIONS = ('Centered', 'Grid position', 'Distance from corner')
CORNERS = ('Bottom left','Bottom right','Top left','Top right')
STANDARD = 'Four mounting holes'
PATTERNS = (STANDARD,)+geo.PLATE_PATTERNS
ZERO = {'mp_t','mp_r','mp_distance','mp_x','mp_y'}
FIELDS, DEFAULTS, HELP = {}, {}, {}


def field(key, label, typ, value, tip):
    FIELDS[key] = (label, typ)
    DEFAULTS[key] = value
    HELP[key] = tip


field('mp_size','Plate size',SIZES,AUTO,'Automatic fits the template and its motion. Custom grid fixes the plate size in pitches.')
field('mp_cols','Plate columns',(2,40),9,'Plate width along X in grid pitches. The first bolt center is half a pitch from the left edge.')
field('mp_rows','Plate rows',(2,40),7,'Plate height along Y in grid pitches. Row 1 is at the bottom.')
field('mp_t','Plate thickness (0 shared)','mm',0.,'Set a thickness for this plate only. Zero follows General Settings.')
field('mp_r','Corner radius (0 square)','mm',0.,'Outside radius in the plate plane. Large radii may remove corner mounting holes.')
field('mp_at','Motor position',LOCATIONS,CENTER,'Locate the center of the pilot or servo opening at the midpoint of any travel.')
field('mp_col','Motor column',(1,40),5,'Count grid centers from the left, starting at 1.')
field('mp_row','Motor row',(1,40),4,'Count grid centers from the bottom, starting at 1.')
field('mp_corner','Reference corner',CORNERS,CORNERS[0],'Measure both distances inward from the original square plate corner.')
field('mp_x','Motor X distance','mm',50.8,'Horizontal distance from the reference corner to the motor center.')
field('mp_y','Motor Y distance','mm',38.1,'Vertical distance from the reference corner to the motor center.')
field('mp_slide','Adjustable motor slots','bool',False,'Slot the motor screws and extend the pilot or servo opening for belt adjustment. Frame slots are independent.')
field('mp_axis','Motor travel direction',(geo.VERTICAL,geo.HORIZONTAL),geo.VERTICAL,'Move the motor along Y (vertical) or X (horizontal) in the plate plane.')
field('mp_travel','Motor travel','mm',1.5,'Total center travel in mm, shared equally on both sides of the chosen center. A 6 mm setting gives 3 mm each way.')
field('mp_pattern','Frame pattern',PATTERNS,STANDARD,'Choose the mounting holes for the construction grid. Blocked positions around the motor are omitted.')
field('mp_dir','Frame slot direction',geo.PLATE_AXES,geo.HORIZONTAL,'Horizontal runs along X. Vertical runs along Y. Slots stop clear of the motor and its hardware.')
field('mp_distance','Frame slot travel (0 auto)','mm',0.,'Distance between round end centers. Zero uses the full available run. The finished length also includes the hole diameter.')
field('mp_first','First frame column',(1,40),1,'Skip columns from the left. The plate size and motor location stay fixed.')
field('mp_bottom','First frame row',(1,40),1,'Skip rows from the bottom. The motor pattern keeps its separate position.')
field('mp_custom','Positions by row','text','all','Enter 1,3-6,8 for two holes and one slot. Use | between rows, odd or even for alternating holes and - to leave a row empty.')


def fields(cfg):
    keys={'mp_size','mp_t','mp_r','mp_at','mp_slide','mp_pattern'}
    if cfg['mp_size']==CUSTOM:
        keys.update(('mp_cols','mp_rows'))
    if cfg['mp_at']==GRID:
        keys.update(('mp_col','mp_row'))
    if cfg['mp_at']==OFFSET:
        keys.update(('mp_corner','mp_x','mp_y'))
    if cfg['mp_slide']:
        keys.update(('mp_axis','mp_travel'))
    pat=cfg['mp_pattern']
    if pat==geo.MANUAL:
        keys.add('mp_custom')
    elif pat!=STANDARD:
        keys.update(('mp_first','mp_bottom'))
    if pat in (geo.SLOT_ONLY,geo.SLOTTED):
        keys.update(('mp_dir','mp_distance'))
    return keys


class Template(NamedTuple):
    w: float
    h: float
    opening: object
    screws: list
    frame: list
    cols: int
    rows: int
    text: str


def _template(s):
    p,d=s.pitch,s.bore
    if s.mount==SERVO:
        model=s.servo
        w,h,sx,sy,drill=SERVOS[model]
        sx=s.ear_span or sx
        pilot=None
        case_w,case_h=w,h
    else:
        if s.mount==GENERIC:
            model='Custom square'
            case_w=case_h=max(s.boss_hole,s.bolt_span+d)
            sx=sy=s.bolt_span
            pilot,drill=s.boss_hole,d
        else:
            model=s.stepper if s.mount==STEPPER else s.dc
            case_w,case_h,pilot,sx,sy,drill=(STEPPERS if s.mount==STEPPER else MOTORS)[model]
    drill=s.mount_drill or drill
    need(1.2<=drill<=20,'Enter 0 for the preset screw hole or 1.2 to 20 mm.')
    if s.mount==GENERIC:
        need(pilot>=1 and sx>=1,'Set Pilot opening and Motor bolt square to at least 1 mm.')
    if pilot:
        need(hypot(sx,sy)>=pilot+drill+2.7,f'Motor screw hole crowds the pilot. Set Screw hole to 0 for the preset or reduce the pilot below {hypot(sx,sy)-drill-2.7:.2f} mm.')
        opening=Disc(0,0,pilot/2)
        desc=f'Pilot Ø{pilot:g}'
        occupied=max(case_w/2,pilot/2)
        half_h=max(case_h/2,pilot/2+std.MIN_WALL)
    else:
        web=(sx-w-drill)/2
        need(web>=.65-1e-8 and sx<1000,f'Servo ear centers {sx:g} mm. Set Ear centers to at least {ceil((w+drill+1.30)*100-1e-7)/100:.2f} mm and below 1000 mm, or set both overrides to 0.')
        opening=rectangle(-w/2,-h/2,w,h)
        desc=f'Window {w:g} x {h:g}'
        occupied=max(w/2,sx/2+3)
        half_h=h/2+std.MIN_WALL
    need(min(q for q in (sx,sy) if q)>drill+std.MIN_WALL,'Screw holes too close together.')
    # A frame bolt head needs room beside the motor case and the model screws.
    head=max(d/2+std.MIN_WALL,s.head_od/2)
    occupied=max(occupied,sx/2+max(drill,drill/2+std.MIN_WALL))
    need(head*2<=p,'Frame bolt heads exceed the grid pitch.')
    if s.mount==GENERIC:
        # Preserve 2.3 square-mount frame centers.
        y=p*int((max(s.bolt_span,pilot)/2+d/2+std.MIN_WALL)/p+1)
        x=y+p
        fx,fy=x-p/2,p/2
        need(fx-sx/2>=d/2+drill/2+std.MIN_WALL,'Motor screws crowd the frame bolts.')
    elif s.mount==SERVO:
        # Center the window between rows. The servo spline is normally offset.
        x=p*ceil((occupied+head+.5+p/2)/p)
        y=p*ceil(max(half_h,sy/2+drill/2+std.MIN_WALL,p/2+head+.5)/p)
        fx,fy=x-p/2,p/2
    else:
        # A concentric motor shaft lands on a grid site, so gear distances use whole pitches.
        fx=p*ceil((occupied+head+.5)/p)
        fy=p
        x=fx+p/2
        y=p*(ceil(max(half_h,sy/2+drill/2+std.MIN_WALL,fy+head)/p-.5)+.5)
    coords=lambda q:(-q/2,q/2) if q else (0.,)
    screws=[Disc(u,v,drill/2) for u in coords(sx) for v in coords(sy)]
    frame=[(u,v) for u in (-fx,fx) for v in (-fy,fy)]
    pattern=f'{sx:g} x {sy:g}' if sx and sy else f'{max(sx,sy):g}'
    text=f'{model}. {desc} mm. {len(screws)} x Ø{drill:g} on {pattern} mm centers.'
    return Template(case_w,case_h,opening,screws,frame,round(2*x/p),round(2*y/p),text)


def _travel_limit(m,vertical):
    """Distance before any swept opening loses its minimum material web."""
    def separation(x,y,required):
        along,across=(abs(y),abs(x)) if vertical else (abs(x),abs(y))
        if across>=required:
            return float('inf')
        return along-sqrt(required**2-across**2)

    limit=float('inf')
    for i,q in enumerate(m.screws):
        if isinstance(m.opening,Disc):
            cut=separation(q.x,q.y,q.radius+m.opening.radius+std.MIN_WALL)
        else:
            # The servo opening is a swept rectangle with screws on its ears.
            cut=separation(max(0,abs(q.x)-m.w/2),max(0,abs(q.y)-m.h/2),q.radius+.65)
        limit=min(limit,cut)
        for prev in m.screws[:i]:
            limit=min(limit,separation(q.x-prev.x,q.y-prev.y,q.radius+prev.radius+std.MIN_WALL))
    return max(0,limit)


class Plate(NamedTuple):
    nx: int
    ny: int
    w: float
    h: float
    cx: float
    cy: float
    avoid_x: float
    avoid_y: float
    edge: float


def _inside(x,y,w,h,r,edge):
    # An inset rounded rectangle is convex, so testing both slot ends suffices.
    a,b=w/2-abs(x),h/2-abs(y)
    if min(a,b)<edge-1e-7:
        return False
    return r<=edge or hypot(max(0,r-a),max(0,r-b))<=r-edge+1e-7


def _plate(s,m,dx,dy):
    p=s.pitch
    edge=max(s.head_od/2,s.bore/2+std.MIN_WALL)
    # Cover the full motion of the case, pilot and screw heads.
    def limits(dim,i,travel):
        screw=max(abs(q[i])+q.radius+std.MIN_WALL for q in m.screws)
        hardware=max(abs(q[i])+max(q.radius*2,q.radius+std.MIN_WALL) for q in m.screws)
        body=dim/2
        cut=(m.opening.radius if isinstance(m.opening,Disc) else body)+std.MIN_WALL
        return (max(body,cut,screw)+travel,max(body,hardware)+travel+edge+.5)

    ex,ax=limits(m.w,0,dx)
    ey,ay=limits(m.h,1,dy)
    nx,ny=s.mp_cols,s.mp_rows
    centered=s.mp_at==CENTER
    right=top=False
    if s.mp_at==GRID:
        ux,uy=(s.mp_col-.5)*p,(s.mp_row-.5)*p
    elif s.mp_at==OFFSET:
        ux,uy=s.mp_x,s.mp_y
        right=s.mp_corner in (CORNERS[1],CORNERS[3])
        top=s.mp_corner in CORNERS[2:]
    else:
        ux=uy=0.
    if s.mp_size==AUTO:
        # Keep odd/even parity on a centered automatic plate, including
        # the half-grid origin of the original servo templates.
        def grow(n,half):
            return n+2*max(0,ceil((half-n*p/2-1e-7)/p))
        want_x,want_y=max(ex,ax+p/2),ey
        if s.mp_pattern in (geo.SLOT_ONLY,geo.SLOTTED):
            if s.mp_dir==geo.HORIZONTAL:
                want_y=max(want_y,ay+p/2)
            min_count=4 if s.mp_pattern==geo.SLOTTED else 2
            if s.mp_dir==geo.VERTICAL:
                want_y=max(want_y,min_count*p/2)
            else:
                want_x=max(want_x,min_count*p/2)
        if centered:
            nx,ny=grow(m.cols,want_x),grow(m.rows,want_y)
        else:
            nx=max(m.cols,ceil((ux+want_x-1e-7)/p))
            ny=max(m.rows,ceil((uy+want_y-1e-7)/p))
        need(max(nx,ny)<=100,'Automatic plate exceeds 100 pitches. Reduce the offsets or check the motor dimensions.')
    w,h=nx*p,ny*p
    cx=0. if centered else (w/2-ux if right else ux-w/2)
    cy=0. if centered else (h/2-uy if top else uy-h/2)
    if w/2-abs(cx)<ex-1e-7 or h/2-abs(cy)<ey-1e-7:
        if s.mp_at==GRID:
            lo=ceil(ex/p+.5-1e-7)
            bottom=ceil(ey/p+.5-1e-7)
            need(nx>=2*lo-1 and ny>=2*bottom-1,
                 f'Plate size is too small. Use at least {2*lo-1} columns and {2*bottom-1} rows for a grid center.')
            raise ValueError(f'Plate size {nx} x {ny}. Set Motor column to {lo} through {nx+1-lo} and Motor row to {bottom} through {ny+1-bottom}.')
        if s.mp_at==OFFSET:
            raise ValueError(f'Plate size {w:g} x {h:g} mm. Allow at least {ceil(ex*100)/100:g} mm to each X edge and {ceil(ey*100)/100:g} mm to each Y edge. Move the motor or increase the plate.')
        raise ValueError(f'Plate size is too small. Set at least {ceil(2*ex/p)} columns and {ceil(2*ey/p)} rows for the centered motor. Allow extra room for frame bolts.')
    need(s.mp_r<=min(w,h)/2 and (not s.mp_r or s.mp_r>=.2),
         f'Corner radius must be 0 or between 0.20 and {min(w,h)/2:g} mm.')
    need(_inside(abs(cx)+ex,abs(cy)+ey,w,h,s.mp_r,0),
         'The corner radius reaches the motor. Reduce Corner radius or move the motor toward the center.')
    return Plate(nx,ny,w,h,cx,cy,ax,ay,edge)


def _frame(s,m,b):
    """Clip each requested run to contiguous free grid sites, then cut."""
    p=s.pitch
    holes,slots=[],[]
    blocked=short=0
    best=0.
    slot_runs=[]
    a,bottom=s.mp_first-1,s.mp_bottom-1
    style=s.mp_pattern
    if style not in (STANDARD,geo.MANUAL):
        need(a<b.nx and bottom<b.ny,
             f'First frame column must be 1 to {b.nx} and first frame row 1 to {b.ny}.')
    if style in (geo.SLOTTED,geo.SLOT_ONLY) and s.mp_distance:
        need(s.mp_distance>=.2,'Set Frame slot travel to 0 for automatic length or at least 0.20 mm.')

    def clear(x,y):
        return (_inside(x,y,b.w,b.h,s.mp_r,b.edge) and
                (abs(x-b.cx)>=b.avoid_x-1e-7 or abs(y-b.cy)>=b.avoid_y-1e-7))

    def point(i,j):
        return ((i+.5)*p-b.w/2,(j+.5)*p-b.h/2)

    def add_slot(start,end,manual=False):
        nonlocal short,best
        x,y=start
        u,v=end
        length=hypot(x-u,y-v)
        best=max(best,length)
        travel=length if manual else s.mp_distance or length
        if length<.2 or travel>length+1e-7:
            short+=1
            return
        center=((x+u)/2,(y+v)/2)
        slots.append(shift(capsule(-travel/2,travel/2,s.bore/2),*center,pi/2 if abs(x-u)<1e-7 else 0))
        slot_runs.append((center,travel,abs(x-u)<1e-7))

    def consume(run,pattern):
        if not run:
            return
        if pattern==geo.SLOTTED:
            holes.append(run[0])
            if len(run)>1:
                holes.append(run[-1])
            run=run[1:-1]
        if run:
            add_slot(run[0],run[-1],pattern==geo.MANUAL)

    def slots_in_line(points,pattern):
        nonlocal blocked
        run=[]
        for pt in points:
            if not clear(*pt):
                blocked+=1
                consume(run,pattern)
                run=[]
            else:
                # A small keep-out can fall between two adjacent centers.
                if run and not clear((pt[0]+run[-1][0])/2,(pt[1]+run[-1][1])/2):
                    consume(run,pattern)
                    run=[]
                run.append(pt)
        consume(run,pattern)

    if style==STANDARD:
        # Retain the original four points for a centered automatic mount.
        if (s.mp_size==AUTO and s.mp_at==CENTER and (b.nx,b.ny)==(m.cols,m.rows)
                and all(clear(*pt) for pt in m.frame)):
            holes.extend(m.frame)
        else:
            holes.extend(point(i,j) for i in (0,b.nx-1) for j in (0,b.ny-1) if clear(*point(i,j)))
            need(len(holes)==4,'Plate size leaves fewer than four clear corners. Enlarge the plate, reduce Corner radius or choose All holes.')
    elif style==geo.MANUAL:
        try:
            entries=geo.custom_rows(dict(kind=geo.PLATE,columns=b.nx,rows=b.ny,layout_text=s.mp_custom))
        except ValueError as exc:
            raise ValueError(f'Positions by row on {b.nx} x {b.ny}. {exc}') from exc
        for j,first,last in entries:
            if first==last:
                pt=point(first,j)
                if clear(*pt):holes.append(pt)
                else:blocked+=1
            else:
                slots_in_line([point(i,j) for i in range(first,last+1)],style)
    elif style in (geo.SLOTTED,geo.SLOT_ONLY):
        if s.mp_dir==geo.HORIZONTAL:
            for j in range(bottom,b.ny):
                slots_in_line([point(i,j) for i in range(a,b.nx)],style)
        else:
            for i in range(a,b.nx):
                slots_in_line([point(i,j) for j in range(bottom,b.ny)],style)
        if not slots:
            if s.mp_distance and best>=.2:
                raise ValueError(f'Frame slot travel is too long. Set it to {floor(best*100)/100:g} mm or less, or use 0 for automatic length.')
            n=4 if style==geo.SLOTTED else 2
            raise ValueError(f'Frame slots need {n} consecutive clear positions. Increase the plate size, change Frame slot direction or choose All holes.')
    else:
        for j in range(bottom,b.ny):
            for i in range(a,b.nx):
                end,edge=i in (a,b.nx-1),j in (bottom,b.ny-1)
                if style==geo.CORNER_ONLY and not (end and edge):continue
                if style==geo.OUTSIDE and not (end or edge):continue
                pt=point(i,j)
                if clear(*pt):holes.append(pt)
                else:blocked+=1
    need(holes or slots,'No clear frame positions. Increase plate size, change Frame pattern or move the motor.')
    return holes,slots,slot_runs,blocked,short


def build(s,job):
    m=_template(s)
    t=s.thickness
    vertical=s.mp_axis==geo.VERTICAL
    travel=s.mp_travel if s.mp_slide else 0.
    if s.mp_slide:
        need(travel>=.2,'Set Motor travel to at least 0.20 mm or clear Adjustable motor slots.')
        limit=_travel_limit(m,vertical)
        if travel>limit+1e-7:
            other=_travel_limit(m,not vertical)
            option='Horizontal' if vertical else 'Vertical'
            tip=f'Switch Motor travel direction to {option}.' if travel<=other+1e-7 else 'Reduce travel or turn off Adjustable motor slots.'
            if limit<.2:
                raise ValueError(f'Motor travel in this direction would join two openings. {tip}')
            raise ValueError(f'Motor travel would join openings. Use at most {floor(100*limit+1e-7)/100:g} mm. {tip}')
    dx,dy=(0.,travel/2) if vertical else (travel/2,0.)
    b=_plate(s,m,dx,dy)
    holes,slots,runs,blocked,short=_frame(s,m,b)
    job.stock(rectangle(-b.w/2,-b.h/2,b.w,b.h,s.mp_r),t)

    def sweep(q):
        x,y=b.cx+q.x,b.cy+q.y
        if not travel:return Disc(x,y,q.radius)
        return shift(capsule(-travel/2,travel/2,q.radius),x,y,pi/2 if vertical else 0.)

    if isinstance(m.opening,Disc):
        job.add('Center',[sweep(m.opening)],0,t)
    else:
        window=rectangle(b.cx-m.w/2-dx,b.cy-m.h/2-dy,m.w+2*dx,m.h+2*dy)
        job.add('Servo opening',[window],0,t)
    job.add('Motor screws',[sweep(q) for q in m.screws],0,t)
    job.holes(holes,0,t)
    job.add('Slots',slots,0,t)

    def probe(x,y,label,solid=False):
        job.probes.append((x,y,t/2,solid,label))

    for sign in ((-1,1) if travel else (0,)):
        x,y=b.cx+sign*dx,b.cy+sign*dy
        probe(x,y,'motor center')
        if travel:
            r=m.opening.radius if isinstance(m.opening,Disc) else (m.h if vertical else m.w)/2
            probe(x+(0 if vertical else sign*(r-.05)),y+(sign*(r-.05) if vertical else 0),'moving pilot')
        for q in m.screws:
            probe(x+q.x,y+q.y,'mount screw')
            if travel:
                dist=sign*(q.radius-.05)
                probe(x+q.x+(0 if vertical else dist),y+q.y+(dist if vertical else 0),'motor slot end')
    for x,y in holes:
        probe(x,y,'frame bolt')
    for (x,y),length,along_y in runs:
        for sign in (-1,0,1):
            step=sign*length/2
            probe(x+(0 if along_y else step),y+(step if along_y else 0),'frame slot')
    job.notes.append(m.text)
    job.notes.append(f'Plate {b.nx} x {b.ny} ({b.w:g} x {b.h:g} x {t:g} mm). Center X {b.cx+b.w/2:g}, Y {b.cy+b.h/2:g} mm from bottom left.')
    if travel:job.notes.append(f'{s.mp_axis} motor travel ±{travel/2:g} mm.')
    job.notes.append(f'Frame Ø{s.bore:g} mm. {len(holes)} holes, {len(slots)} slots.')
    if blocked:job.notes.append(f'{blocked} blocked grid positions skipped.')
    if short:job.notes.append(f'{short} runs too short for a slot.')
    if s.mp_pattern==STANDARD:
        job.notes.append(f'Frame centers {max(x for x,y in holes)-min(x for x,y in holes):g} x {max(y for x,y in holes)-min(y for x,y in holes):g} mm.')
    job.notes.append('Check hardware.')
