"""Box sections and triangular webs with separate cut patterns and outward bearing seats."""
from math import hypot, sqrt
from . import geometry as geo, standards as std, bearings as brg, add_controls as ui
from .profiles import Disc, poly, need, shift, capsule


def guard(s):
    return max(s.bore/2+std.MIN_WALL+getattr(s,'edge_allow',.4),s.head_od/2+.2)


def fits(x,y,X,Y,seats,clear):
    # Closest point of an axis-aligned hole/slot centerline to the bearing.
    for b in seats:
        u=min(max(b.x,min(x,X)),max(x,X))
        v=min(max(b.y,min(y,Y)),max(y,Y))
        if hypot(u-b.x,v-b.y)<clear+b.boss:return False
    return True


def mount(job,b,start,t,plane,high):
    z=start+t if high else start-b.depth
    job.add('Bearing housing',[Disc(b.x,b.y,b.boss)],z,b.depth,plane,'join')
    job.add('Center',[Disc(b.x,b.y,b.rear)],start,t,plane)
    job.add('Seat',[Disc(b.x,b.y,b.radius)],z,b.depth,plane)
    def probe(x,y,d,solid,label):
        pos={'XY':(x,y,d),'YZ':(d,x,y),'XZ':(x,d,y)}[plane]
        job.probes.append((*pos,solid,label))
    probe(b.x,b.y,start+t/2,False,'open shaft')
    probe(b.x+(b.rear+b.radius)/2,b.y,start+t/2,True,'shoulder')
    probe(b.x+(b.radius+b.boss)/2,b.y,z+b.depth/2,True,'housing')


def locate(s,cols,rows,dx,dy,triangle=False,grid_offset=0):
    entries=getattr(s,'frame_entries',[])
    clearance=getattr(s,'bearing_gap',.25)
    need(clearance>=0,'Bearing clearance cannot be negative.')
    p=s.pitch
    out=[]
    for index,entry in enumerate(entries,1):
        mode=entry.get('place',brg.AUTO)
        x,y=brg.locate(dict(entry,place=mode),dict(columns=cols,rows=rows,pitch=p),index,len(entries))
        if mode in (brg.GRID,brg.BETWEEN):
            x+=grid_offset
            y+=grid_offset
        if triangle and mode in (brg.AUTO,brg.CENTER):
            if mode==brg.CENTER:x,y=cols*p/3,rows*p/3
            else:
                x=y=p*(cols+rows-hypot(cols,rows))/2
                if len(entries)>1:
                    x=y=brg.seat(entry).boss+1
                    if cols>=rows:x+=(index-1)*3*p
                    else:y+=(index-1)*3*p
        b=brg.seat(entry,x+dx,y+dy)
        dist=min(x,y,cols*p-x,rows*p-y)
        if triangle:dist=min(dist,p*(1-x/(cols*p)-y/(rows*p))/hypot(1/cols,1/rows))
        need(dist>=b.boss-1e-7,f'Bearing {index} needs {b.boss:.2f} mm to each edge. Enlarge the face or move the center.')
        need(fits(b.x,b.y,b.x,b.y,out,b.boss+max(clearance,.5)),f'Move bearing {index} farther from the previous housing.')
        out.append(b)
    return out


def outer(w,h,r,style,lo,hi):
    if not r:return brg.rectangle(0,lo,w,hi-lo)
    top=r if hi==h else 0
    bottom=r if not lo else 0
    corners=[((w-bottom,lo),(w,lo+bottom),bottom,(1,-1)),
             ((w,hi-top),(w-top,hi),top,(1,1)),
             ((top,hi),(0,hi-top),top,(-1,1)),
             ((0,lo+bottom),(bottom,lo),bottom,(-1,-1))]
    path=[]
    for j,(a,b,q,(sx,sy)) in enumerate(corners):
        if q:
            mid=None
            if style==ui.FILLET[1]:
                mid=((w-q if sx>0 else q)+sx*q/sqrt(2),(hi-q if sy>0 else lo+q)+sy*q/sqrt(2))
            path.append((a,mid,b))
        path.append((b,None,corners[(j+1)%4][0]))
    return path


def box(s,job,face,centers):
    p,t,L=s.pitch,s.thickness,s.length*s.pitch
    need(p/2>=guard(s),'Increase grid pitch or reduce bolt head diameter to clear the box corners.')
    n=s.span
    m=n if s.box_square else s.rise
    delta=(s.mate_a or t) if s.bend=='External 90' else 0.
    extra=t+delta
    w,h=n*p+2*extra,m*p+2*extra
    r=0 if s.box_form==ui.FILLET[0] else s.box_r
    need(r<=t,'Set Corner size to the wall thickness or less.')
    skip=int(s.bend=='Internal 90')
    xs=centers(n,p,extra)[skip:n-skip]
    zs=centers(m,p,extra)[skip:m-skip]
    ys=centers(s.length,p)
    need(xs or zs,'Internal corners remove the first and last rows. Use at least 3 pitches or Standard corners.')
    split=s.box_split==ui.SPLITS[1]
    seam=extra+(m//2)*p
    places=ui.BEAR_SIDES.index(s.box_side)
    chosen=((0,),(1,),(2,),(3,),(0,1),(2,3))[places]
    vertical=chosen[0]<2
    seats=locate(s,n,s.length,extra,0) if vertical else locate(s,s.length,m,0,extra)
    if split and not vertical:
        need(all(abs(b.y-seam)>b.boss+.5 for b in seats),'A bearing crosses the split. Move its center, use top/bottom seats or choose Closed.')
    ranges=[(0,seam),(seam,h)] if split else [(0,h)]
    omit=0
    for part,(lo,hi) in enumerate(ranges):
        job.stock(outer(w,h,r,s.box_form,lo,hi),L,'XZ')
        inner_low=t if lo==0 else lo-1
        inner_high=h-t if hi==h else hi+1
        job.add('Hollow',[brg.rectangle(t,inner_low,w-2*t,inner_high-inner_low)],0,L,'XZ')
        sides=[2,3]+([0] if lo==0 else [])+([1] if hi==h else [])
        for side in sides:
            plane='XY' if side<2 else 'YZ'
            z=(0,h-t,0,w-t)[side]
            local=[b for b in seats if side in chosen and (side<2 or lo<b.y<hi)]
            for b in local:mount(job,b,z,t,plane,side in (1,3))
            across=xs if side<2 else [v for v in zs if lo<v<hi]
            name=('main','main' if s.box_mirror else 'top','a','b')[side]
            def allowed(x,y,X,Y):
                nonlocal omit
                ok=fits(x,y,X,Y,local,guard(s)+getattr(s,'bearing_gap',.25))
                if not ok:omit+=1
                return ok
            face(job,s,name,ys,across,z,t,plane,side<2,allowed)
        job.probes.extend([(w/2,L/2,(lo+hi)/2,False,'channel cavity')])
        label='Box channel' if not split else ('Lower half' if part==0 else 'Upper half')
        job.finish(label,part*(w+20+2*max([b.depth for b in seats] or [0])))
    job.notes.append(f'Outside {w:g} x {h:g} mm. Length {L:g} mm. {len(seats)*len(chosen)} bearing seats, {omit} interfering cuts omitted.')
    if split:job.notes.append('Separate halves. Flip the upper half to print open side up. No joining hardware included.')
    else:job.notes.append('Check side openings and bridges in the selected print orientation.')


def rib_cuts(s,job,face,centers,A,B,t,offset,rib,bosses):
    # The bounding plate grid starts at the inside corner of the two flanges.
    p=s.pitch
    X=centers(s.length,p,t+offset)
    Y=centers(s.rise,p,t+offset)
    normal=hypot(A,B)
    clear=guard(s)
    def room(x,y):
        return min(x-t,y-t,((t+A-x)*B-(y-t)*A)/normal)
    def allowed(x,y,u,v):
        return min(room(x,y),room(u,v))>=clear and fits(x,y,u,v,bosses,clear+getattr(s,'bearing_gap',.25))
    before=len(job.ops)
    if s.rib_layout==geo.SLOT_ONLY:
        across=s.rib_cross
        for v in (X if across else Y):
            row=[u for u in (Y if across else X)[s.rib_first-1:]
                 if (allowed(v,u,v,u) if across else allowed(u,v,u,v))]
            if len(row)<2:continue
            a,b=row[0],row[-1]
            if not (allowed(v,a,v,b) if across else allowed(a,v,b,v)):continue
            loop=capsule(a,b,s.bore/2)
            job.add('Slots',[shift(loop,v,0,1.5707963267948966) if across else shift(loop,0,v)],rib[0],rib[1],'XZ')
    else:
        from types import SimpleNamespace
        copy=SimpleNamespace(**dict(vars(s),face_edit=True))
        face(job,copy,'rib',X,Y,rib[0],rib[1],'XZ',False,allowed)
    cuts=[loop for op in job.ops[before:] for loop in op.loops]
    if not cuts and s.rib_layout!=geo.SOLID:job.notes.append('No requested support openings fit. Increase leg lengths or change the pattern.')
    if s.rib_save:
        need(s.rib_wall>=std.MIN_WALL,'Use at least 1.35 mm around lightening windows.')
        windows=[]
        for x in X[:-1]:
            for y in Y[:-1]:
                u,v=x+p/2,y+p/2
                size=min(p*.30,room(u,v)-s.rib_wall)
                for h in bosses:size=min(size,hypot(u-h.x,v-h.y)-h.boss-s.rib_wall)
                for loop in cuts:
                    if isinstance(loop,Disc):dist=hypot(u-loop.x,v-loop.y)-loop.radius
                    else:
                        pts=[pt for edge in loop for pt in edge if pt]
                        xx,yy=zip(*pts)
                        dist=hypot(max(0,min(xx)-u,u-max(xx)),max(0,min(yy)-v,v-max(yy)))
                    size=min(size,dist-s.rib_wall)
                if size>=1.25:windows.append(Disc(u,v,size))
        job.add('Web windows',windows,rib[0],rib[1],'XZ')
        job.notes.append(f'{len(windows)} lightening windows.')


def corner(s,job,face,centers):
    t,p=s.thickness,s.pitch
    need(p/2>=guard(s),'Increase grid pitch or reduce bolt head diameter to clear the gusset edges.')
    step=(s.mate_a or t) if s.bend=='External 90' else 0
    a,b,w=t+step+s.length*p,t+step+s.rise*p,s.span*p
    A,B=a-p/2-t,b-p/2-t
    rib=s.brace_web or t
    need(std.MIN_WALL<=rib<=w-p,'Reduce Brace thickness or increase Width in pitches. Keep one clear row.')
    job.stock(poly([(0,0),(a,0),(a,t),(t,t),(t,b),(0,b)]),w,'XZ')
    positions=([0],[w-rib],[(w-rib)/2],[0,w-rib])[ui.RIB_SIDES.index(s.rib_side)]
    seats=locate(s,A/p,B/p,t,t,True,grid_offset=step)
    for y in positions:
        job.add('Corner rib',[poly([(t,t),(a-p/2,t),(t,b-p/2)])],y,rib,'XZ','join')
        for seat in seats:mount(job,seat,y,rib,'XZ',y>0)
        rib_cuts(s,job,face,centers,A,B,t,step,(y,rib),seats)
        job.probes.append((t+p/4,y+rib/2,t+p/4,True,'corner rib'))
    reach=max((b.depth for b in seats),default=0.) if s.rib_side=='Center' else 0.
    need(not reach or positions[0]+rib+reach<=w,'Increase Width in pitches or move the bearing support to an outside face.')
    free=[v for v in centers(s.span,p) if all(max(y-v,v-y-rib-reach)>=guard(s) for y in positions)]
    skip=int(s.bend=='Internal 90')
    face(job,s,'a',centers(s.length,p,t+step)[skip:],free,0,t)
    face(job,s,'b',centers(s.rise,p,t+step)[skip:],free,0,t,'YZ',True)
    job.notes.append(f'90 degree support with {len(positions)} triangular web(s), {rib:g} mm thick. {len(free)} clear mounting rows.')
