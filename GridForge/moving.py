"""Adjustable angle plates and pivot arms. Coordinates are measured from the fulcrum."""
from math import pi, tau, radians, cos, sin, ceil, hypot, asin, atan2, floor
from . import geometry as geo, bearings as brg, standards as std, patterns, add_controls as ui
from .profiles import need, capsule, Disc, polar, shift


def bearing(job,s,x,y,t):
    b=brg.seat(vars(s),x,y)
    job.add('Housing',[Disc(x,y,b.boss)],0,t+b.depth,role='join')
    brg.add_seat(job.ops,job.probes,b,t)
    return b


def crank(s,job):
    p,t=s.pitch,s.thickness
    throw=s.throw if s.arm=='Custom radius' else (s.length-1)*p
    b=brg.seat(vars(s)) if s.arm_brg!='None' else None
    first=s.arm_brg in ('Pivot','Both')
    end=s.arm_brg in ('End pin','Both')
    pin=(s.pin_d or s.bore)/2
    u=b.boss if first else s.axle/2
    v=b.boss if end else pin
    minimum=u+v+std.MIN_WALL
    if throw<minimum:
        fix=(f'Set Crank radius to at least {ceil(minimum*100)/100:.2f} mm.' if s.arm=='Custom radius' else
             f'Set Length in pitches to at least {1+ceil(minimum/p)}.')
        raise ValueError(f'End pin at {throw:g} mm crowds the pivot. {fix}')
    width=s.beam_w or max(p,2*max(u,v)+4)
    need(width>=2*(max(u,v)+std.MIN_WALL),f'Increase Arm width to {2*(max(u,v)+std.MIN_WALL):.2f} mm or use 0.')
    job.stock(capsule(0,throw,width/2),t)
    for x,r,mounted,label in [(0,u,first,'Center'),(throw,v,end,'Holes')]:
        if mounted:bearing(job,s,x,0,t)
        else:job.add(label,[Disc(x,0,r)],0,t)
    if s.arm=='Grid holes':
        need(width>=2*(pin+std.MIN_WALL),'Increase the arm width to fit the pin holes.')
        use=[(i*p,0) for i in range(1,s.length-1)
             if min(i*p-u,throw-i*p-v)>=max(pin+std.MIN_WALL,s.head_od/2 if first or end else 0)]
        if not (first or end):
            need(len(use)==s.length-2,'First pin overlaps the shaft. Choose End pin or reduce the bore.')
        need(p>=2*pin+std.MIN_WALL,'Reduce Pin bore to clear neighboring holes.')
        if end:job.add('Holes',[Disc(x,y,pin) for x,y in use],0,t)
        else:job.ops[-1].loops[:0]=[Disc(x,y,pin) for x,y in use]
    job.notes.append(f'Outer pin radius {throw:g} mm. In-line stroke {2*throw:g} mm. Width {width:g} mm.')


def radii(s):
    p=s.pitch
    grid=s.arc_units==ui.STEP
    first=s.arc_steps*p if grid else s.arc_r
    inc=s.arc_inc*p if grid else (s.arc_delta or p)
    out=[first]
    for j in range(2,s.arc_n+1):
        if s.arc_mode==ui.RADII[0]:r=first+(j-1)*inc
        else:r=getattr(s,'arc_step'+str(j))*p if grid else getattr(s,'arc_mm'+str(j))
        out.append(r)
    return out


def travel(R,a,sweep,spacing):
    # A closed through-slot would detach the center. Leave four bridges in a
    # full turn, or a single bridge when the ends of a partial arc would meet.
    gap=2*asin(min(1,spacing/(2*R)))
    pieces=4 if sweep>=tau-1e-7 else 1
    span=min(sweep,tau/pieces-gap)
    need(span*R>=1,'Increase arc radius or the angular travel to give at least 1 mm of usable travel.')
    return [(a+j*tau/pieces+(sweep/pieces-span)/2,span) for j in range(pieces)]


def distance(x,y,R,start,span):
    phi=(atan2(y,x)-start)%tau
    if phi<=span:return abs(hypot(x,y)-R)
    return min(hypot(x-R*cos(v),y-R*sin(v)) for v in (start,start+span))


def arm(s,job,rs,bearing_spec,both):
    p,t,r=s.pitch,s.thickness,s.bore/2
    back,out=(s.extra_back*p,s.extra_out*p) if s.ext_units==ui.STEP else (s.mm_back,s.mm_out)
    pivot=(bearing_spec.inner+std.SHAFT_ALLOWANCE)/2 if bearing_spec else r
    width=s.arm_d or max(p,2*pivot+2*std.MIN_WALL)
    need(width>=2*(max(r,pivot)+std.MIN_WALL),'Set Arm width to 0 or increase it to clear the pivot and pin holes.')
    if job.kind=='Adjustable-angle bracket':
        # Count grid positions from the pivot, preserving space for the last pin.
        out += max(0,(s.length-1)*p-rs[-1])
        if (s.length-1)*p < rs[-1]-1e-7:
            job.notes.append('Arm extended to reach the last locking hole.')
    low,high=-back,rs[-1]+out
    job.stock(capsule(low,high,width/2),t)
    job.add('Center',[Disc(0,0,pivot)],0,t)
    job.holes([(u,0) for u in rs],0,t)
    locked=[(0,pivot)]+[(x,r) for x in rs]
    clearance=std.MIN_WALL+2*getattr(s,'edge_allow',std.DEFAULT_BEVEL)
    def safe(a,b):
        return all(b<x-v-r-clearance+1e-7 or a>x+v+r+clearance-1e-7 for x,v in locked)
    # Exact extensions set the outline. Number mounting stations from the
    # first whole pitch inside it, keeping the pivot at station zero.
    first,last=ceil(low/p-1e-7),floor(high/p+1e-7)
    path=[]
    if s.arm_cuts==geo.MANUAL:
        n=last-first+1
        for _,i,j in geo.custom_rows(dict(kind=geo.BEAM,holes=n,layout_text=s.arm_text)):
            a,b=(first+i)*p,(first+j)*p
            if a==b and any(abs(a-x)<1e-6 for x,_ in locked):continue
            need(safe(a,b),f'Arm positions {i+1} to {j+1} touch a locking hole. Remove these positions.')
            path.append((a,b))
    elif s.arm_cuts in (geo.SLOT_ONLY,geo.SLOTTED):
        for (a,u),(b,v) in zip([(low-p,0)]+locked,locked+[(high+p,0)]):
            start=low if not u else a+max(p,u+r+clearance)
            end=high if not v else b-max(p,v+r+clearance)
            if s.arm_cuts==geo.SLOTTED:
                if not u and end>=first*p-1e-7:
                    path.append((first*p,first*p))
                    start=(first+1)*p
                if not v and last*p>=start-1e-7:
                    path.append((last*p,last*p))
                    end=(last-1)*p
            if end-start>=.9:path.append((start,end))
        need(any(b>a for a,b in path),'No room for an arm slot. Increase extension or arc spacing by two pitches or select All holes.')
    elif s.arm_cuts==geo.ALL:
        path=[(j*p,j*p) for j in range(first,last+1) if safe(j*p,j*p)]
    else:
        path=[(u,u) for u,end in ((first*p,low),(last*p,high))
              if safe(end,end) and safe(u,u)]
    job.holes([(a,0) for a,b in path if a==b],0,t)
    job.add('Slots',[capsule(a,b,r) for a,b in path if a<b],0,t)
    job.finish('Pivot arm',back+width/2,-width/2-6 if both else width/2)
    job.notes.append(f'Arm overall {high-low+width:g} mm. Behind pivot {back:g} mm, past last arc {out:g} mm.')


def adjustable(s,job):
    p,t,r=s.pitch,s.thickness,s.bore/2
    a,b=radians(s.arc_from),radians(s.arc_to)
    need(0<b-a<=tau+1e-7,'End angle must be above Start angle by at most 360 degrees.')
    rs=radii(s)
    guard=max(r+std.MIN_WALL+getattr(s,'edge_allow',.4),s.head_od/2+.2)
    seat=brg.seat(vars(s)) if s.arc_brg else None
    center=max(guard,seat.boss if seat else 0)
    need(rs[0]>=center+guard,f'Increase First arc radius to at least {center+guard:.2f} mm.')
    need(all(y-x>=2*guard-1e-7 for x,y in zip(rs,rs[1:])),f'Increase adjacent arc radii by at least {2*guard:.2f} mm.')
    arcs=[(R,start,span) for R in rs for start,span in travel(R,a,b-a,2*guard)]
    if any(span<b-a-1e-6 for _,_,span in arcs):
        job.notes.append('Interrupted travel. Remove and reinsert the locking pin to cross a bridge.')
    if s.ap_out!='Arm only':
        x,y=(s.pivot_x-.5)*p,(s.pivot_y-.5)*p
        angles=[a,b]+[j*pi/2 for j in range(-4,9) if a<j*pi/2<b]
        points=[polar(R,q) for R in rs for q in angles]
        pad=guard+max(0,s.gusset_radius-2)
        left=max(center+max(0,s.gusset_radius-2),pad-min(q[0] for q in points))
        bottom=max(center+max(0,s.gusset_radius-2),pad-min(q[1] for q in points))
        dx=max(0,ceil((left-x)/p-1e-7))
        dy=max(0,ceil((bottom-y)/p-1e-7))
        x+=dx*p;y+=dy*p
        nx=max(s.ap_w+dx,ceil((x+max(center,pad+max(q[0] for q in points)))/p-1e-7))
        ny=max(s.ap_h+dy,ceil((y+max(center,pad+max(q[1] for q in points)))/p-1e-7))
        need(s.arc_expand or (nx==s.ap_w and ny==s.ap_h),f'Enable Grow plate to fit or use {nx} columns, {ny} rows and pivot {s.pivot_x+dx}, {s.pivot_y+dy}.')
        need(nx*ny<=2400,'Reduce arc radii or pitch count. The plate would exceed 2400 positions.')
        w,h=nx*p,ny*p
        need(s.gusset_radius<=p/2,'Reduce Fillet radius to half a pitch or less.')
        job.stock(brg.rectangle(0,0,w,h,s.gusset_radius),t)
        if seat:
            bearing(job,s,x,y,t)
            job.notes.append('Place the arm on the flat side opposite the bearing housing.')
        else:job.holes([(x,y)],0,t)
        holes=[]
        for i in range(nx):
            for j in range(ny):
                end,edge=i in (0,nx-1),j in (0,ny-1)
                if s.ap_pattern==geo.SOLID or (s.ap_pattern==geo.OUTSIDE and not(end or edge)) or (s.ap_pattern==geo.CORNER_ONLY and not(end and edge)):continue
                u,v=(i+.5)*p-x,(j+.5)*p-y
                if hypot(u,v)<center+guard:continue
                if all(distance(u,v,*arc)>=2*guard for arc in arcs):holes.append((u+x,v+y))
        job.holes(holes,0,t)
        job.add('Arc slot',[shift(patterns.arc_slot(R,r,start+span/2,span),x,y) for R,start,span in arcs],0,t)
        job.probes.append((x,y,t/2,False,'pivot'))
        job.finish('Adjustable plate')
        job.notes.append(f'Plate {w:g} x {h:g} mm ({nx} x {ny}). Pivot at {x:g}, {y:g} mm.')
    if s.ap_out!='Plate only':arm(s,job,rs,seat,s.ap_out!='Arm only')
    job.notes.append('Arc radii '+', '.join(f'{R:g}' for R in rs)+f' mm. Travel setting {s.arc_from} to {s.arc_to} degrees.')

