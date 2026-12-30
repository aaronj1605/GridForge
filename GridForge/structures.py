"""Spacer patterns, bent profiles, adjustable plates and gussets. Units are mm."""
from math import pi, tau, sin, cos, radians, hypot, atan2, ceil
from types import SimpleNamespace
from . import articulated as hinge, moving, supports, add_controls as ui, spacer_rings, geometry as geo, bearings as brg, patterns, standards as std
from .profiles import Disc, Sections, polar, poly, capsule, shift, need

U,C,Z,ANGLE,GUSSET=('U-channel','C-channel','Z-bracket','Adjustable-angle bracket','Gusset plate')
BENT=(U,C,Z)
SINGLE,GRID,RING,WIDE,POLYGON=SPACERS=('Single','Connected grid','Connected circle',ui.WIDE,ui.POLYGON)
STD,INNER,OUTER=BENDS=('Standard','Internal 90','External 90')
TRI,FREE,QUAD,BRACE=SHAPES=('Standard triangle','Custom angle','Adjustable angle plate','90 degree corner support')
LARGE='Custom plate'
BOTH,PLATE,ARM=OUTPUT=('Plate and arm','Plate only','Arm only')
FACES=geo.PLATE_PATTERNS+(geo.SOLID,)
EXTRA={}
HINT={}
def field(key,title,typ,init,tip):
    EXTRA[key]=(title,typ,init)
    HINT[key]=tip

field('tuning','Show pulley adjustments','bool',False,'Show groove tolerances, side play and flange dimensions. Changed values remain visible when this is off.')
field('spacer_layout','Spacer pattern',SPACERS,SINGLE,'Connected circle uses thin curved links. Choose Full-width ring for a solid band or Connected polygon for straight links.')
field('sp_x','Columns',(1,30),4,'Number of spacer holes along X. Use one column for a vertical strip.')
field('sp_y','Rows',(1,30),1,'Number of rows along Y. Choose one for a horizontal chain.')
field('sp_steps','Grid steps',(1,20),1,'Center distance in whole plate pitches along each axis.')
field('sp_grid','Circle spacing',patterns.MODES,patterns.GRID,'Set radius in pitches or choose Custom spacing for radius or circle diameter in mm.')
field('sp_count','Spacers on circle',(2,60),4,'Choose 2 through 60. Non-grid counts are spaced evenly at the selected radius.')
field('sp_radius','Radius in grid steps',(1,20),1,'One step moves one grid pitch along each selected axis.')
field('sp_diag','Diagonal grid', 'bool',False,'Match a wheel with the standard 45 degree diagonal bolt pattern.')
field('sp_pcd','Bolt circle diameter','mm',38.1,'Circle through the hole centers. Match the wheel mounting circle.')
field('sp_rot','Rotation (degrees)',(0,359),0,'Rotation from positive X. Use 45° increments for grid holes. Diagonal grid adds 45°.')
field('sp_web','Link width','mm',3.2,'Width of the solid strip between spacer bodies. Keep it smaller than the spacer OD.')
field('direct_sizes','Enter shaft diameters','bool',False,'Enter both shaft diameters directly. Automatic housing size uses the larger bore.')
field('end_a','Shaft 1 diameter','mm',5.,'Measured first shaft diameter before adding clearance.')
field('match_ends','Same shaft at both ends','bool',False,'Use the first diameter on both sides.')
field('end_b','Shaft 2 diameter','mm',8.,'Measured diameter entering the opposite side, before clearance.')
field('end_fit','Bore adjustment','mm',.3,'Added once to both diameters. Use zero for the exact sizes entered.')
field('bend','Corner position',BENDS,STD,'Standard keeps the original geometry. Internal skips the nearest holes. External adds mating stock to each bend.')
field('bend_b','Second corner',('Same as first',)+BENDS,'Same as first','Right corner on U or C channels, upper corner on Z brackets.')
field('mate_a','First stock (0 shared)','mm',0.,'Thickness of the part inside the first external corner. Zero uses the selected plate thickness.')
field('mate_b','Second stock (0 shared)','mm',0.,'Thickness at the second external corner. Changing it shifts the mounting grid.')
field('z_low','Lower flange pitches',(1,20),1,'Grid positions from the lower bend to the free edge.')
field('z_high','Upper flange pitches',(1,20),1,'Grid positions from the upper bend to the free edge.')
field('face_edit','Customize faces','bool',False,'Choose openings per face. On U and C channels A and B are left and right. On Z they are bottom and top.')
field('pair_faces','Match A and B patterns','bool',True,'Copy A to B. Clear this to choose B separately.')
for key,label in [('main','Web'),('a','Side A'),('b','Side B'),('lip','Return lips')]:
    field(key+'_layout',label+' pattern',FACES if key!='lip' else (geo.SOLID,)+geo.PLATE_PATTERNS,
          geo.ALL if key!='lip' else geo.SOLID,'Web means the floor or central wall. Slots use the selected through diameter. Solid leaves this face blank.')
    field(key+'_first',label+' first position',(1,40),1,'First usable position along the length. Internal corners remove positions across the face separately.')
    field(key+'_cross',label+' across','bool',False,'Run the pattern across the face instead of along the channel length.')
    field(key+'_rows',label+' positions','text','odd','Use 1,2-4,5 for a hole, slot and hole. Separate alternating rows with |. Count after excluded positions.')
field('angle_size','Angle bracket', (STD,LARGE),STD,'Keep the quadrant or choose a larger rectangular plate with adjustable pivot and arc slots.')
field('gusset_shape','Gusset shape',SHAPES,TRI,'Choose a flat gusset with optional bearings, an adjustable plate or a braced right angle.')
field('included','Included angle (deg)',(25,150),60,'Angle between the two straight legs of the triangular gusset.')
field('leg_b','Second leg in pitches',(2,32),5,'Length of the second leg before the half-pitch edge margin.')
field('brace_web','Brace thickness (0 shared)','mm',0.,'Wall thickness of each triangular support. Zero uses the plate thickness.')
field('ap_out','Generate',OUTPUT,BOTH,'Choose the slotted plate, its matching pivot arm, or both as separate bodies.')
field('ap_w','Plate columns',(3,40),6,'Plate width in grid pitches. Add columns to clear larger radii.')
field('ap_h','Plate rows',(3,40),5,'Plate height in grid pitches. Add rows to clear the highest arc.')
field('pivot_x','Pivot column',(1,40),2,'Count from the left edge, starting at one.')
field('pivot_y','Pivot row',(1,40),2,'Count from the lower edge, starting at one.')
field('arc_n','Arc slots',(1,4),1,'Set each arc radius or use equal spacing. Each arc gets a matching locking hole in the arm.')
field('arc_r','First arc radius','mm',25.4,'Pivot to center of the innermost arc slot. This also sets the arm pin location.')
field('arc_from','Start angle (deg)',(-360,359),0,'Zero points to the right. Angles increase counterclockwise.')
field('arc_to','End angle (deg)',(-359,720),90,'End must exceed start by up to 360 degrees. Full circles have interrupted slots for support.')
field('ap_pattern','Plate mounting holes',geo.ROUND_PATTERNS+(geo.SOLID,),geo.ALL,'Mounting holes that interfere with the pivot or arc hardware are skipped.')

hinge.register(field)
EXTRA.update(ui.NEW)
HINT.update(ui.TIPS)

def fields(k,c,keys):
    if k==geo.SPACER:
        keys={'spacer_layout'}
        if c['spacer_layout']==SINGLE:return keys
        if c['spacer_layout'] in (RING,WIDE):return ui.spacer_fields(c)
        keys.add('sp_web')
        if c['spacer_layout']==GRID:return keys|{'sp_x','sp_y','sp_steps'}
        return keys|{'sp_grid','sp_count','sp_rot'}|({'sp_radius','sp_diag'} if c['sp_grid']==patterns.GRID else {'sp_pcd','sp_rot'})
    if k in hinge.PROFILES and (c['j_config']!=hinge.STD or c['j_wall']):
        return hinge.fields(k,c,ui)
    if k in (U,C):keys.update(('j_config','j_wall'))
    if k==ui.BOX:
        keys={'j_config','j_wall','length','span','bend','face_edit','box_split','box_form','box_square','box_side'}
        if not c['box_square']:keys.add('rise')
        if c['box_form']!=ui.FILLET[0]:keys.add('box_r')
        if c['bend']==OUTER:keys.add('mate_a')
        if c['face_edit']:
            keys.update(('pair_faces','box_mirror'))
            for tag in ['main','a']+([] if c['pair_faces'] else ['b'])+([] if c['box_mirror'] else ['top']):
                keys.update(ui.layout_fields(c,tag))
        return keys
    if k==ANGLE:keys.add('angle_size')
    if k==GUSSET:
        keys.add('gusset_shape')
        if c['gusset_shape']==FREE:keys.update(('included','leg_b'))
        if c['gusset_shape']==BRACE:
            keys={'gusset_shape','length','rise','span','brace_web','rib_side','rib_save'}|ui.layout_fields(c,'rib')
            if c['rib_save']:keys.add('rib_wall')
    if (k==ANGLE and c['angle_size']==LARGE) or (k==GUSSET and c['gusset_shape']==QUAD):
        arm_length={'length'} if k==ANGLE and c['ap_out']!=PLATE else set()
        return arm_length|ui.arm_fields(c)|{'angle_size' if k==ANGLE else 'gusset_shape','ap_out','ap_w','ap_h','pivot_x','pivot_y',
                'arc_n','arc_from','arc_to','ap_pattern','gusset_radius'}
    if k not in BENT and not (k==GUSSET and c['gusset_shape']==BRACE):return keys
    keys.update(('bend','face_edit'))
    if k==Z:keys.update(('z_low','z_high'))
    if k in BENT:keys.add('bend_b')
    if c['bend']==OUTER:keys.add('mate_a')
    if k in BENT and (c['bend_b']==OUTER or (c['bend_b']=='Same as first' and c['bend']==OUTER)):keys.add('mate_b')
    if c['face_edit']:
        keys.add('pair_faces')
        sides=['a']+(['main'] if k in BENT else [])+(['lip'] if k==C else [])
        if not c['pair_faces']:sides.append('b')
        for tag in sides:
            pat=c[tag+'_layout']
            keys.add(tag+'_layout')
            if pat==geo.SOLID:continue
            keys.add(tag+'_first')
            if pat in (geo.SLOTTED,geo.SLOT_ONLY,geo.MANUAL):keys.add(tag+'_cross')
            if pat==geo.MANUAL:keys.add(tag+'_rows')
    return keys

def spacers(stock,cfg):
    s=SimpleNamespace(**{**{k:v[2] for k,v in EXTRA.items()},**cfg})
    if s.spacer_layout in (RING,WIDE):
        s.sp_pads=s.spacer_layout==RING
        if 'sp_pcd' in cfg and 'sp_unit1' not in cfg:s.sp_unit1=ui.PCD
        return spacer_rings.build(stock,s)
    p,d,t,r=stock['pitch'],stock['diameter'],stock['height'],stock['bore']/2
    job=Sections(geo.SPACER,r)
    w=s.sp_web
    need(std.MIN_WALL<=w<d-.2,f'Set Link width between {std.MIN_WALL:g} and {d-.21:.2f} mm.')
    if s.spacer_layout==GRID:
        n,m=s.sp_x,s.sp_y
        step=s.sp_steps*p
        need(2<=n*m<=150,'Choose between 2 and 150 spacers total. For one use Single.')
        pts=[(i*step,j*step) for j in range(m) for i in range(n)]
        links=[(i-1 if i%n else i-n,i) for i in range(1,len(pts))]
        extra=[(i-n,i) for i in range(n,len(pts)) if i%n]
        if step <= d + .1:
            minimum = int((d + .1) / p) + 1
            tip = f'Set Grid steps to at least {minimum} or reduce' if minimum <= 20 else 'Reduce'
            raise ValueError(f'Spacer OD {d:g} mm needs more than {step:g} mm between centers. '
                             f'{tip} Spacer OD below {step-.1:g} mm.')
    else:
        n=s.sp_count
        if s.sp_grid==patterns.GRID:
            radius,angle=spacer_rings.grid_circle(p,s.sp_radius,s.sp_rot,s.sp_diag)
            start=radians(angle)
        else:radius,start=s.sp_pcd/2,radians(s.sp_rot)
        need(2*radius*sin(pi/n)>d+.1,f'Increase circle diameter above {(d+.1)/sin(pi/n):.2f} mm or reduce spacer count.')
        pts=[polar(radius,start+tau*i/n) for i in range(n)]
        links=[(i-1,i) for i in range(1,n)]
        extra=[(n-1,0)] if n>2 else []
        job.notes.append(f'Bolt circle Ø{2*radius:.2f} mm.')
        if any(not patterns.on_grid(x,y,p) for x,y in pts):
            job.notes.append('Even spacing. Some centers fall off the square grid.')
    job.stock(Disc(*pts[0],d/2),t)
    joined={0}
    for a,b in links+extra:
        x,y=pts[a]
        dx,dy=pts[b][0]-x,pts[b][1]-y
        bar=shift(brg.rectangle(0,-w/2,hypot(dx,dy),w),x,y,atan2(dy,dx))
        job.add('Link',[bar],0,t,role='join')
        if b not in joined:job.add('Spacer',[Disc(*pts[b],d/2)],0,t,role='join')
        joined.add(b)
        job.probes.append((x+dx/2,y+dy/2,t/2,True,'connecting strip'))
    job.holes(pts,0,t)
    job.probes.extend((x,y,t/2,False,'spacer bore') for x,y in pts)
    job.notes.append(f'{len(pts)} connected spacers, height {t:g} mm. Link width {w:g} mm.')
    return job.plan()

def centers(n,p,start=0):
    return [start+(i+.5)*p for i in range(n)]

def face(job,s,tag,along,across,z,depth,plane='XY',swap=False,allowed=None):
    """Cut one wall only, keeping opening positions local to that wall."""
    if tag=='b' and s.pair_faces:tag='a'
    key=tag+'_'
    pattern=getattr(s,key+'layout') if s.face_edit else geo.ALL
    if pattern==geo.SOLID:return
    name={'a':'Side A','b':'Side B','main':'Web','lip':'Return lips','top':'Top','rib':'Support'}[tag]
    if not across:
        job.notes.append(name+' left solid because the bends exclude every position.')
        return
    if s.face_edit:
        along=along[getattr(s,key+'first')-1:]
        need(along,f'{name} first position exceeds the length. Set it to 1.')
        if pattern in (geo.SLOTTED,geo.SLOT_ONLY,geo.MANUAL) and getattr(s,key+'cross'):
            along,across,swap=across,along,not swap
    n,m=len(along),len(across)
    if pattern==geo.MANUAL:
        try:openings=geo.custom_rows(dict(kind=geo.PLATE,columns=n,rows=m,layout_text=getattr(s,key+'rows')))
        except ValueError as exc:raise ValueError(f'{name} positions. {exc} Use all for a full grid.') from exc
    elif pattern in (geo.SLOTTED,geo.SLOT_ONLY):
        ends=pattern==geo.SLOTTED
        need(n>=(4 if ends else 2),f'{name} needs {4 if ends else 2} usable positions for {pattern}. Increase the length, change direction or select All holes.')
        pieces=[(0,0),(1,n-2),(n-1,n-1)] if ends else [(0,n-1)]
        openings=[(j,a,b) for j in range(m) for a,b in pieces]
    else:
        openings=[]
        for j in range(m):
            for i in range(n):
                end,edge=i in (0,n-1),j in (0,m-1)
                if pattern==geo.ALL or (end and edge) or (pattern==geo.OUTSIDE and (end or edge)):
                    openings.append((j,i,i))
    holes,slots=[],[]
    for j,a,b in openings:
        u,v,h=along[a],along[b],across[j]
        if allowed and not (allowed(h,u,h,v) if swap else allowed(u,h,v,h)):continue
        if a==b:holes.append((h,u) if swap else (u,h))
        else:
            path=capsule(min(u,v),max(u,v),s.bore/2)
            slots.append(shift(path,h,0,pi/2) if swap else shift(path,0,h))
    job.holes(holes,z,depth,plane)
    job.add('Slots',slots,z,depth,plane)

def channel(s,job):
    p,t=s.pitch,s.thickness
    a,b=s.bend,s.bend if s.bend_b=='Same as first' else s.bend_b
    da=(s.mate_a or t) if a==OUTER else 0
    db=(s.mate_b or t) if b==OUTER else 0
    rows=centers(s.length,p)
    length=s.length*p
    if job.kind==Z:
        w=s.z_low*p+da
        v=s.z_high*p+db
        h=s.rise*p+da+db
        need(t*2<h and t+s.bore/2+.1<p/2,'Reduce plate thickness or increase the pitch for the Z bend.')
        job.stock(poly([(0,0),(w+t,0),(w+t,h-t),(w+t+v,h-t),(w+t+v,h),(w,h),(w,t),(0,t)]),length,'XZ')
        left=centers(s.z_low,p)[::-1][int(a==INNER):]
        right=centers(s.z_high,p,w+t+db)[int(b==INNER):]
        face(job,s,'a',rows,left,0,t,swap=True)
        face(job,s,'b',rows,right,h-t,t,swap=True)
        heights=[da+j*p for j in range(1+int(a==INNER),s.rise-int(b==INNER))]
        face(job,s,'main',rows,heights,w,t,'YZ')
        if not (left or right or heights) and not s.face_edit:
            raise ValueError('No usable positions remain after excluding inner bends. Increase each flange to 2 pitches and Height in pitches to 4.')
    else:
        lip=s.lip if job.kind==C else 0
        w=s.span*p+2*t+da+db
        h=s.rise*p+t+max(da,db)+(t if lip else 0)
        need(2*(lip+t)+s.bore+2<w,'Increase Width in pitches or reduce Return lip to leave the channel open.')
        outline=[(0,0),(w,0),(w,h)]
        if lip: outline.extend([(w-t-lip,h),(w-t-lip,h-t),(w-t,h-t)])
        else:outline.append((w-t,h))
        outline.extend([(w-t,t),(t,t)])
        if lip:outline.extend([(t,h-t),(t+lip,h-t),(t+lip,h)])
        else:outline.append((t,h))
        outline.append((0,h))
        job.stock(poly(outline),length,'XZ')
        floor=centers(s.span,p,t+da)[int(a==INNER):s.span-int(b==INNER)]
        face(job,s,'main',rows,floor,0,t,swap=True)
        # Both walls must accept the same cross bolt, even with unequal bends.
        levels=centers(s.rise,p,t+max(da,db))
        for tag,mode,x in [('a',a,0),('b',b,w-t)]:
            inside=mode==INNER
            wall=levels[int(inside):s.rise-int(inside and bool(lip))]
            face(job,s,tag,rows,wall,x,t,'YZ')
        if lip:
            job.notes.append('Return lips may need support.')
            if s.face_edit and s.lip_layout!=geo.SOLID:
                need(lip>=p,f'Set Return lip to at least {p:g} mm or choose Solid for the lips.')
                # The two returns project the floor grid, including mating offsets.
                margin=supports.guard(s)
                for x,sign,grid in ((t,1,floor),(w-t,-1,reversed(floor))):
                    xs=[u for u in grid if margin-1e-7<=sign*(u-x)<=lip-margin+1e-7]
                    face(job,s,'lip',rows,xs,h-t,t,swap=True)
    if INNER in (a,b):job.notes.append('Nearest positions at internal bends are omitted.')
    if OUTER in (a,b):job.notes.append(f'External offsets A {da:g} mm, B {db:g} mm. Match the mating stock for alignment.')
    job.notes.append(f'Lengths in mm. Overall run {length:g}, height {h:g}.')

def triangle(s,job,outline):
    p,t,r=s.pitch,s.thickness,s.bore/2
    a=(s.span+.5)*p
    custom=s.gusset_shape==FREE
    b=(s.leg_b+.5)*p if custom else a
    c=polar(b,radians(s.included)) if custom else (0,a)
    vertices=[(0.,0.),(a,0.),c]
    sides=list(zip(vertices,vertices[1:]+vertices[:1]))
    lengths=[hypot(X-x,Y-y) for (x,y),(X,Y) in sides]
    inradius=a*c[1]/sum(lengths)
    need(0<=s.gusset_radius<inradius-.05,f'Reduce Fillet radius to below {inradius-.05:.2f} mm.')
    def inside(u,v):
        return min(((X-x)*(v-y)-(Y-y)*(u-x))/L for ((x,y),(X,Y)),L in zip(sides,lengths))
    columns=range(int(min(0,c[0])//p),ceil(max(a,c[0])/p))
    pts=[(x,y) for x in (p*(i+.5) for i in columns)
         for y in centers(ceil(c[1]/p),p) if inside(x,y)>=r+.9]
    job.stock(outline(a,s.gusset_radius,pts,r+.9,vertices),t)
    entries=getattr(s,'gusset_entries',[])
    seats=[]
    gap=getattr(s,'bearing_gap',.25)
    need(gap>=0,'Use a nonnegative clearance for the bearing mount.')
    max_boss=max((brg.seat(entry).boss for entry in entries),default=0)
    step=p*ceil((max_boss*2+gap)/p)
    for idx,entry in enumerate(entries,1):
        mode=entry.get('place',brg.AUTO)
        if mode==brg.AUTO:
            # Position the row along the base. Keep the center of one bearing at the incenter.
            x0=(lengths[2]*a+lengths[0]*c[0])/sum(lengths)
            if len(entries)==1:x,y=x0,inradius
            else:
                y=min(inradius,max_boss+max(.5,s.gusset_radius))
                left=y*c[0]/c[1]
                inset=min(max_boss+max(.5,s.gusset_radius),x0-left)
                x=left+inset+(idx-1)*step
        elif mode==brg.CENTER:x,y=(a+c[0])/3,c[1]/3
        else:
            xmin=min(0,c[0])
            width=max(a,c[0])-xmin
            spec=dict(pitch=p,columns=width/p,rows=c[1]/p)
            x,y=brg.locate(entry,spec,idx,len(entries))
            if mode==brg.OFFSET:x+=xmin
        seat=brg.seat(entry,x,y)
        need(inside(x,y)>0,f'Bearing {idx} center falls outside the triangle. Choose Auto or move it toward the interior.')
        extend=getattr(s,'bearing_extend',True)
        need(extend or inside(x,y)>=seat.boss+s.gusset_radius,
             f'Bearing {idx} needs more room. Enable housing extension or increase Width in pitches.')
        for prev in seats:
            dist=hypot(x-prev.x,y-prev.y)
            need(dist>=seat.boss+prev.boss+gap,f'Bearing {idx} is too close. Space centers at least {seat.boss+prev.boss+gap:.2f} mm apart.')
        seats.append(seat)
        pts=[(u,v) for u,v in pts if hypot(u-x,v-y)>=seat.boss+max(r+std.MIN_WALL,s.head_od/2)+gap]
        job.add(f'Housing {idx}',[Disc(x,y,seat.boss)],0,t+seat.depth,role='join')
    need(pts or seats,'Increase Width in pitches or Included angle to fit the mounting holes.')
    for seat in seats:brg.add_seat(job.ops,job.probes,seat,t)
    job.holes(pts,0,t)
    job.notes.append(f'{len(pts)} mounting holes.')
    if seats:
        job.notes.append(f'Bearing mounts {len(seats)}. Holes near the housings are omitted.')

def build(s,job,outline):
    k=job.kind
    if k in hinge.PROFILES and (s.j_config!=hinge.STD or s.j_wall):hinge.build(s,job,face,centers)
    elif k==ui.BOX:supports.box(s,job,face,centers)
    elif k in BENT and (s.bend!=STD or s.bend_b!='Same as first' or s.face_edit or (k==Z and (s.z_low,s.z_high)!=(1,1))):
        channel(s,job)
    elif (k==ANGLE and s.angle_size==LARGE) or (k==GUSSET and s.gusset_shape==QUAD):
        moving.adjustable(s,job)
    elif k==GUSSET and s.gusset_shape==BRACE:supports.corner(s,job,face,centers)
    elif k==GUSSET and (s.gusset_shape==FREE or getattr(s,'gusset_entries',None)):triangle(s,job,outline)
    else:return False
    return True
