"""Annular spacers and transfer of actual hole / slot paths from a rotary plan."""
from math import pi,tau,cos,sin,asin,atan2,hypot,degrees,radians,sqrt,ceil
from types import SimpleNamespace
from . import add_controls as ui, patterns, bearings as brg, standards as std, geometry as geo
from .profiles import Disc, Sections, shift, capsule, polar, need, HOLES, ARC, SLOTS

def grid_circle(pitch,steps,rotation,diagonal):
    angle=(rotation+45*int(diagonal))%360
    if angle%45==0:
        return patterns.grid_radius(pitch,steps,angle),angle
    # Preserve the radius for free rotations stored by earlier versions.
    return pitch*steps*(sqrt(2) if diagonal else 1.),angle


def rows(s,p,d,bore):
    out=[]
    for j in range(1,s.sp_rows+1):
        def val(name):return getattr(s,'sp_'+name+str(j))
        n=s.sp_count if j==1 else val('count')
        rot=s.sp_rot if j==1 else val('rot')
        a=radians(rot)
        if s.sp_grid==patterns.GRID:
            radius,angle=grid_circle(p,s.sp_radius if j==1 else val('steps'),rot,s.sp_diag)
            a=radians(angle)
        elif val('unit')==ui.MM:radius=val('rad')
        else:radius=(s.sp_pcd if j==1 else val('pcd'))/2
        size=val('dia') or bore
        mode=val('style')
        travel=0 if mode==HOLES else val('travel')
        need(2<=n<=60 and radius>0,f'Ring {j} needs 2 to 60 positions and a positive radius.')
        need(1<=size<=d-2*std.MIN_WALL,f'Ring {j}. Increase Spacer OD to at least {size+2*std.MIN_WALL:.2f} mm.')
        need(mode==HOLES or travel>=.1,f'Ring {j}. Set slot travel to 0.10 mm or more.')
        half=travel/2 if mode==SLOTS else 0
        keep=max(size+std.MIN_WALL,getattr(s,'head_od',10.),d+.01 if s.sp_pads else 0.)
        minimum=half+keep/(2*sin(pi/n))
        need(radius>=minimum-1.e-7,f'Ring {j}. Set radius to at least {ceil(100*minimum)/100:.2f} mm or reduce count.')
        if mode==ARC:
            maximum=radius*(tau/n-2*asin(keep/(2*radius)))
            need(travel<=maximum+1.e-7,f'Ring {j}. Reduce slot travel to {int(maximum*100)/100:.2f} mm or increase radius.')
        extent=d/2+half
        need(radius>extent+.4,f'Ring {j}. Increase radius above {extent+.4:.2f} mm to keep the center open.')
        if out:
            last=out[-1]
            limit=last.R+last.extent+extent+1.
            need(radius>=limit-1e-7,f'Ring {j} needs a radius of at least {limit:.2f} mm to clear the previous ring.')
        out.append(SimpleNamespace(n=n,R=radius,phase=a,style=mode,r=size/2,travel=travel,extent=extent))
    return out

def build(stock,s):
    t,d,p=stock['height'],stock['diameter'],stock['pitch']
    w=s.sp_web if s.sp_pads or s.sp_rows>1 or s.sp_hub==ui.HUB[1] else min(3.2,d)
    need(std.MIN_WALL<=w<=d,f'Set Link width between {std.MIN_WALL:g} and {d:g} mm.')
    job=Sections(geo.SPACER,stock['bore']/2)
    circles=rows(s,p,d,stock['bore'])
    hub=s.sp_hub==ui.HUB[1]
    if hub:
        need(s.sp_hole>=1 and s.sp_hod>=s.sp_hole+2*std.MIN_WALL,'Increase Center hub OD to leave 1.35 mm on both sides of the shaft.')
        need(s.sp_hod/2+1<=circles[0].R-circles[0].extent,'Increase the first ring radius or reduce Center hub OD.')
    cuts=[]
    for j in reversed(range(len(circles))):
        row=circles[j]
        R=row.R
        # Form concentric annuli from the outside inward. The next disk joins
        # the existing spokes before its center is removed.
        if s.sp_pads:
            need(w<=d-.2,f'Set Link width to {d-.2:.2f} mm or less, or choose Full-width ring.')
        band=w if s.sp_pads else 2*row.extent
        disk=Disc(0,0,R+band/2)
        if not job.ops:job.stock(disk,t)
        else:job.add('Ring',[disk],0,t,role='join')
        job.add('Open center',[Disc(0,0,R-band/2)],0,t)
        actual_grid=True
        for i in range(row.n):
            angle=row.phase+tau*i/row.n
            x,y=polar(R,angle)
            actual_grid &= patterns.on_grid(x,y,p)
            def pad(r):
                if row.style==SLOTS:
                    h=row.travel/2
                    return shift(capsule(-h,h,r),x,y,angle)
                if row.style==ARC:return patterns.arc_slot(R,r,angle,row.travel/R)
                return Disc(x,y,r)
            if band<d:
                job.add('Spacer pad',[pad(d/2)],0,t,role='join')
            cuts.append(pad(row.r))
            job.probes.append((x,y,t/2,False,'spacer opening'))
            if row.style!=ARC:
                job.probes.append((*polar(R,angle+pi/row.n),t/2,True,'round web'))
        info='On grid.' if actual_grid else 'Even spacing. Some centers fall off the square grid.'
        job.notes.insert(0,f'Ring {j+1}. {row.n} positions, Ø{2*R:.2f} mm, {360/row.n:.2f}° apart. {info}')
        if j or hub:
            inner=circles[j-1].R if j else s.sp_hod*.38
            need(2*inner*sin(pi/s.sp_ribs)>w+.2,'Reduce Spokes or Link width, or enlarge the inner ring or hub.')
            for i in range(s.sp_ribs):
                a=row.phase+pi/row.n+i*tau/s.sp_ribs
                bar=shift(brg.rectangle(inner,-w/2,R-inner,w),angle=a)
                job.add('Spoke',[bar],0,t,role='join')
    if hub:
        job.add('Hub',[Disc(0,0,s.sp_hod/2)],0,t,role='join')
        job.add('Center',[Disc(0,0,s.sp_hole/2)],0,t)
    if s.sp_pads:job.notes.append(f'Curved links {w:g} mm wide.')
    job.add('Mounting circles',cuts,0,t)
    job.notes.append(f'Height {t:g} mm. One connected body.')
    return job.plan()

def decode(path):
    if isinstance(path,Disc):return (path.x,path.y,path.radius,HOLES,0.)
    if path[0][1] is None:
        a,b=path[0][0],path[2][0]
        x,y=(a[0]+b[0])/2,(a[1]+b[1])/2
        length=hypot(b[0]-path[0][2][0],b[1]-path[0][2][1])
        return (x,y,length/2,SLOTS,hypot(path[0][2][0]-a[0],path[0][2][1]-a[1]))
    n=len(path)//2-1
    r1=hypot(*path[0][0])
    r2=hypot(*path[n][2])
    R=(r1+r2)/2
    def arg(q):return atan2(q[1],q[0])
    start=arg(path[0][0])
    span=sum((arg(b)-arg(a))%tau for a,_,b in path[:n])
    return (*polar(R,start+span/2),(r1-r2)/2,ARC,span*R)

def capture(plan,holder=False):
    groups={}
    if holder:
        _,_,pts=brg.mounting_rows(plan,12.7,patterns.CUSTOM)
        for x,y in pts:groups.setdefault(round(hypot(x,y),7),[]).append((x,y,0,HOLES,0.))
    else:
        op=next((op for part in plan.parts for op in part.ops if op.label=='Mounting circles'),None)
        if not op:return None
        for loop in op.loops:
            q=decode(loop)
            groups.setdefault(round(hypot(q[0],q[1]),7),[]).append(q)
    if not groups:return None
    need(len(groups)<=3,'Reduce the source to three mounting rows before copying.')
    data={'spacer_layout':'Connected circle','sp_rows':len(groups),'sp_grid':patterns.CUSTOM}
    for j,(R,pts) in enumerate(sorted(groups.items()),1):
        i=str(j)
        x,y,r,style,travel=pts[0]
        rot=degrees(atan2(y,x))%360
        need(abs(rot-round(rot))<1e-5,'Set the source rotation to whole degrees before copying.')
        need(2<=len(pts)<=60,'Each copied ring needs 2 to 60 positions.')
        remaining=list(pts)
        for step in range(len(pts)):
            a=radians(rot)+tau*step/len(pts)
            u,v=polar(R,a)
            match=next((q for q in remaining if hypot(q[0]-u,q[1]-v)<1e-5 and q[3]==style
                        and abs(q[2]-r)<1e-5 and abs(q[4]-travel)<1e-5),None)
            need(match,'Only evenly spaced openings of the same size can be copied into one ring.')
            remaining.remove(match)
        data.update({'sp_unit'+i:ui.MM,'sp_rad'+i:R,'sp_style'+i:style,'sp_dia'+i:2*r,
                     'sp_count' if j==1 else 'sp_count'+i:len(pts),
                     'sp_rot' if j==1 else 'sp_rot'+i:round(rot)%360})
        if travel:data['sp_travel'+i]=travel
    return data
