"""Shared circular mounting bands. The shaft center is the local plate-grid origin."""
from math import pi,tau,cos,sin,hypot,asin,radians,degrees,sqrt,gcd,floor,ceil
from types import SimpleNamespace as NS
from . import profiles, window_fillet as fillets, standards as std
from .profiles import (EPS, need, polar, Disc, shift, capsule, Section, regular,
                       SOLID, SPOKES, LIGHT, HONEY)

GRID,CUSTOM=MODES=('Standard grid','Custom spacing')
AUTO,DEG,MM=SIZES=('Automatic','Degrees','Arc length in mm')
FIELDS={
 'circles':('Mounting rows',(0,3),0),
 'circle_target':('Apply rows to',('Both','Driver','Driven'),'Both'),
 'spacing':('Mount spacing',MODES,GRID),
 'align_spokes':('Auto-align spokes','bool',True),
 'bridge':('Minimum bridge','mm',3.),
}
for i in range(1,4):
    for name,title,kind,default in (
        ('pattern','pattern',profiles.PATTERNS,profiles.HOLES),('qty','count',(1,48),4),
        ('steps','grid steps',(1,30),i),('pcd','circle diameter','mm',2*std.PITCH*i),
        ('rotate','rotation (degrees)',(0,359),0),('size','slot sizing',SIZES,AUTO),
        ('sweep','travel (degrees)',(1,359),30),('travel','radial travel (0 auto)','mm',0.),
        ('arc','arc travel','mm',4.)):
        FIELDS['ring_'+name+str(i)]=(f'Row {i} '+title,kind,default)
FIELDS.update({
 'spoked':('Cut spoke windows','bool',False),'spokes':('Spoke count',(3,24),4),
 'spoke_mm':('Spoke width','mm',3.),'rim_mm':('Rim thickness','mm',2.),
 'window_fillet':('Window fillet (0 off)','mm',fillets.DEFAULT)})

def fields(c,drive=False):
    k={'circles','spoked'}
    if c['spoked']:k.update(('spokes','spoke_mm','rim_mm','window_fillet'))
    if c['circles']:
        k.add('spacing')
        arcs=sum(c['ring_pattern'+str(i)]==profiles.ARC for i in range(1,c['circles']+1))
        if arcs:k.add('bridge')
        if arcs and (c['spoked'] or arcs>1):k.add('align_spokes')
        if drive:k.add('circle_target')
    for j in range(1,c['circles']+1):
        tag='ring_';i=str(j)
        keys=['pattern','qty','rotate','steps' if c['spacing']==GRID else 'pcd']
        if c[tag+'pattern'+i]==profiles.SLOTS:keys.append('travel')
        if c[tag+'pattern'+i]==profiles.ARC:
            keys.append('size')
            mode=c[tag+'size'+i]
            if mode!=AUTO:keys.append('arc' if mode==MM else 'sweep')
        k.update(tag+key+i for key in keys)
    return k

def separate_arc_input(settings):
    """2.8 and scripted calls can supply a single travel value for both profiles."""
    cfg=dict(settings)
    for i in ('1','2','3'):
        if cfg.get('ring_pattern'+i)==profiles.ARC and 'ring_travel'+i in cfg:
            cfg.setdefault('ring_arc'+i,cfg['ring_travel'+i])
    return cfg

def grid_radius(pitch,steps,angle):
    """Steps count along each grid axis. A diagonal step spans both axes."""
    return pitch*steps*(sqrt(2) if round(angle/45)%2 else 1.)


def row_radius(s,i):
    n=getattr(s,'qty'+i)
    a=radians(getattr(s,'rotate'+i))
    if s.spacing==GRID:
        need(n in (1,2,4) and abs(a/(pi/4)-round(a/(pi/4)))<1e-6,
             f'Row {i}. Standard grid takes 1, 2 or 4 positions at 45° increments. Choose Custom spacing for other counts or angles.')
        r=grid_radius(s.grid,getattr(s,'steps'+i),getattr(s,'rotate'+i))
    else:r=getattr(s,'pcd'+i)/2
    need(r>0,f'Row {i}. Use a positive circle diameter.')
    return r

def path_distance(R,run,S,other,angle):
    """Shortest distance between two bolt center paths on rays from the axle.
    Each path extends by one half of the travel on either side of its center.
    The closest pair on two rays is at an endpoint and its clipped projection.
    """
    c=cos(angle)
    h=sin(angle)
    def to_segment(x,r,l):
        return hypot(x*h,max(0.,abs(x*c-r)-l))
    return min(to_segment(R-run,S,other),to_segment(R+run,S,other),
               to_segment(S-other,R,run),to_segment(S+other,R,run))

def fit_radial(q,rules,center,outer):
    """Resolve auto travel on the local machining copy only. All dimensions in mm."""
    q.automatic=set()
    indices=[str(j) for j in range(1,q.rings+1)]
    slots=[i for i in indices if getattr(q,'pattern'+i)==profiles.SLOTS]
    if not slots:return
    def value(name,i):return getattr(q,name+i)
    radius={i:row_radius(q,i) for i in indices}
    spacing=max(value('hardware','1'),value('mount','1')+rules.wall)
    guard=max(value('hardware','1')/2,value('mount','1')/2+rules.wall)
    reserve=q.rim+rules.wall if q.web!=profiles.SOLID else 0.
    available=outer-reserve
    cap={}
    manual={}
    def down(x):return floor(x*100+1.e-6)/100
    def up(x):return ceil(x*100-1.e-6)/100
    for i in slots:
        r=radius[i]
        n=value('qty',i)
        request=value('travel',i)
        need(request>=0,f'Row {i}. Enter a positive radial travel or 0 for automatic sizing.')
        if request:manual[i]=request
        else:q.automatic.add(int(i))
        inside=max(center+guard,spacing/(2*sin(pi/n)) if n>1 else 0.)
        minimum=inside+.05
        if r<minimum-1e-7:
            text=f'Row {i}. Use fewer slots or move the row out. For {n} slots, use Custom spacing with a circle diameter of at least {up(2*minimum):g} mm.'
            if available<minimum+guard+.05:
                text+=f' Allow at least {up(2*(minimum+guard+.05+reserve)):g} mm usable outside diameter.'
            raise ValueError(text)
        if r>available-guard-.05+1.e-7:
            text=f'Row {i}. Move the slots inward or allow at least {up(2*(r+guard+.05+reserve)):g} mm usable outside diameter.'
            if reserve:text+=' Turning off Cut spoke windows also frees space.'
            raise ValueError(text)
        cap[i]=2*min(r-inside,available-r-guard)
        if request>cap[i]+1e-7:
            raise ValueError(f'Row {i}. Maximum radial travel is {down(cap[i]):g} mm at this radius. Set travel to 0 to fit automatically or move the row.')
        need(not request or request>=.1,f'Row {i}. Enter at least 0.1 mm of radial travel or 0 for automatic sizing.')
    # Compare the nearest pair of angular positions for each pair of rows.
    # Two automatic rows share any available travel. Manual dimensions stay fixed.
    for a,i in enumerate(indices):
        for j in indices[a+1:]:
            if i not in slots and j not in slots:continue
            ni,nj=value('qty',i),value('qty',j)
            step=tau*gcd(ni,nj)/(ni*nj)
            delta=radians(value('rotate',i)-value('rotate',j))
            angle=delta-step*round(delta/step)
            # As elsewhere in pads(), reserve the full circular band for arcs.
            arc=profiles.ARC in (value('pattern',i),value('pattern',j))
            def fits(length):
                def run(k):
                    if k not in slots:return 0.
                    return manual[k]/2 if k in manual else min(cap[k],length)/2
                x,y=run(i),run(j)
                d=abs(radius[i]-radius[j])-x-y if arc else path_distance(radius[i],x,radius[j],y,angle)
                return d+1e-7>=spacing
            hi=max(cap.get(i,0),cap.get(j,0))
            if fits(hi):continue
            need(fits(.1),f'Rows {i} and {j} are too close for the fasteners. Set both radial travels to 0, change row spacing or stagger the rows.')
            lo=.1
            for _ in range(38):
                mid=(lo+hi)/2
                if fits(mid):lo=mid
                else:hi=mid
            for k in (i,j):
                if k in cap and k not in manual:cap[k]=min(cap[k],lo)
    for i in slots:
        travel=manual.get(i,down(cap[i]))
        need(travel>=.1,f'Row {i}. Insufficient radial travel. Separate rows or use fewer positions.')
        setattr(q,'travel'+i,travel)

def on_grid(x,y,pitch):
    return all(abs(v/pitch-round(v/pitch))<1.e-6 for v in (x,y))

def arc_slot(radius,r,a,span):
    # Two circular rails and two semicircular ends. Split long rails for CAD kernels.
    lo,hi=a-span/2,a+span/2
    def rail(rad,start,end):
        mid=(start+end)/2
        if abs(end-start)>pi+1e-7:return rail(rad,start,mid)+rail(rad,mid,end)
        return [(polar(rad,start),polar(rad,mid),polar(rad,end))]
    def cap(ang,sign):
        x,y=polar(radius,ang)
        return (polar(radius+sign*r,ang),(x-sign*r*sin(ang),y+sign*r*cos(ang)),polar(radius-sign*r,ang))
    return rail(radius+r,lo,hi)+[cap(hi,1)]+rail(radius-r,hi,lo)+[cap(lo,-1)]

def pads(s,rules):
    need(0<=s.rings<=3,'Use up to three mounting rows.')
    result=[]
    s.mount_notes=[]
    s.arcs={}
    if not s.rings:return result
    grid=s.spacing==GRID
    align=s.align_spokes
    phase=None
    for j in range(1,s.rings+1):
        i=str(j)
        def get(key):return getattr(s,key+i)
        n,d,hw=get('qty'),get('mount'),get('hardware')
        mode=get('pattern')
        a=radians(get('rotate'))
        need(1<=n<=48 and d>0 and hw>=0 and mode in profiles.PATTERNS,'Check row count and hole size.')
        R=row_radius(s,i)
        slot=mode==profiles.SLOTS
        arc=mode==profiles.ARC
        travel=get('travel') if slot else 0
        need(not slot or travel>0,'Radial slot travel must be positive.')
        rad=d/2
        seat=get('seat') if mode==profiles.HOLES else profiles.PLAIN
        if seat!=profiles.PLAIN:
            size=get('head') if seat==profiles.HEAD else get('nut')
            need(get('depth')>0 and size>d,f'Ring {i} recess must be wider than the hole and have positive depth.')
            rad=size/2 if seat==profiles.HEAD else size/sqrt(3)
        if arc:
            need(s.bridge>=rules.wall-1e-7,f'Use at least {rules.wall:g} mm of bridge material.')
            # Allow for the bevel on both sides of the remaining bridge.
            gap=max(d+s.bridge+2*s.edge_allow,hw)
            need(2*R>gap,'Increase the slot circle diameter.')
            allowable=tau/n-2*asin(gap/(2*R))
            how=get('size')
            span=allowable if how==AUTO else radians(get('sweep')) if how==DEG else get('travel')/R
            need(.8<=span*R and span<=allowable+1.e-7 and R>rad,
                 f'Row {i}. Maximum arc travel {max(0,degrees(allowable)):.2f}°. Reduce travel or count, or enlarge the circle.')
            s.arcs[j]=span
            s.mount_notes.append(f'Row {i} travel {degrees(span):.2f}° / {span*R:.2f} mm.')
        if align and arc:
            if phase is None:phase=a+pi/n
            elif not grid:a=phase-pi/n
            else:need(abs(sin((a+pi/n-phase)*n/2))<1e-6,
                      'Grid bridge directions differ. Match the row angles or clear Auto-align spokes.')
        if slot:
            how='auto ' if j in getattr(s,'automatic',()) else ''
            s.mount_notes.append(f'Row {i}. {n} radial slot{"s" if n!=1 else ""}, {travel+d:g} × {d:g} mm, {how}travel {travel:g} mm on Ø{2*R:g} mm.')
        else:
            typ='curved slot' if arc else 'hole'
            s.mount_notes.append(f'Row {i}. {n} {typ}{"s" if n!=1 else ""} on Ø{2*R:g} mm.')
        off=False
        for k in range(n):
            ang=a+tau*k/n
            pos=polar(R,ang)
            off|=not on_grid(*pos,s.grid)
            keep=max(hw/2,rad)+travel/2
            pad=profiles.Pad(pos,rad+travel/2,keep,d/2,ang,j,R)
            for old in result:
                if arc and old.index==j:continue  # exact bridge test above
                dist=hypot(pos[0]-old.pos[0],pos[1]-old.pos[1])
                minimum=max(old.keep+keep,old.radius+pad.radius+rules.wall)
                if arc or old.index in s.arcs:
                    dist=abs(old.reach-R)
                elif slot or getattr(s,'pattern'+str(old.index))==profiles.SLOTS:
                    prev=(getattr(s,'travel'+str(old.index))/2
                          if getattr(s,'pattern'+str(old.index))==profiles.SLOTS else 0.)
                    dist=path_distance(old.reach,prev,R,travel/2,ang-old.angle)
                    minimum-=prev+travel/2
                need(dist+1e-7>=minimum,
                     f'Ring {i} hits another hole or fastener. Adjust count, spacing or diameter.')
            result.append(pad)
        need(not (grid and off),'Mount centers are off the plate grid.')
        if off:s.mount_notes.append(f'Row {i} is off the plate grid.')
    if align and phase is not None and s.web!=profiles.SOLID:
        s.web_angle=degrees(phase)-180/s.windows
    return result

def paths(s,pads,z,tests,wall):
    paths_out=[]
    for p in pads:
        u,v=p.pos
        mode=getattr(s,'pattern'+str(p.index))
        if mode==profiles.SLOTS:
            run=getattr(s,'travel'+str(p.index))/2
            loop=shift(capsule(-run,run,p.hole),u,v,p.angle)
        elif mode==profiles.ARC:
            loop=arc_slot(p.reach,p.hole,p.angle,s.arcs[p.index])
        else:loop=Disc(u,v,p.hole)
        paths_out.append(loop)
        tests.append((u,v,z/2,False,'mounting hole'))
        if mode==profiles.SLOTS:
            # A round bore at the midpoint must not pass as a completed slot.
            for sign in (-1,1):
                x,y=polar(p.reach+sign*(run+p.hole-min(.12,run/2)),p.angle)
                tests.append((x,y,z/2,False,'radial slot end'))
        for angle in (0,pi/2,pi,3*pi/2):
            if mode==profiles.ARC and angle in (pi/2,3*pi/2):continue
            r=(p.hole if mode==profiles.SLOTS and angle in (pi/2,3*pi/2) else p.radius)+min(.12,wall/4)
            x,y=polar(r,p.angle+angle)
            tests.append((u+x,v+y,z/2,True,'mounting rim'))
        if mode==profiles.ARC:
            a=p.angle+s.arcs[p.index]/2
            tests.append((*polar(p.reach,a),z/2,False,'slot end'))
            tests.append((*polar(p.reach,p.angle+pi/getattr(s,'qty'+str(p.index))),z/2,True,'slot bridge'))
    return paths_out

def windows(s,rules,inner,outer,notes=None,label=''):
    if s.web==SOLID:
        return []
    n=s.windows
    need(3<=n<=24,"Use 3 to 24 windows.")
    need(outer-inner>=rules.wall,"No room between the hub / mounting band and the rim. Use a larger gear or Solid.")
    need(s.spoke>=rules.wall-EPS,f"Spokes need at least {rules.wall:g} mm for this print mode.")
    if s.web in (LIGHT,HONEY):
        center=(inner+outer)/2
        radius=min((outer-inner)/2,center*sin(pi/n)-s.spoke/2)
        need(2*radius>=rules.wall-EPS,"Fewer windows or a larger gear are needed.")
        profile=Disc(center,0,radius) if s.web==LIGHT else shift(regular(6,radius),dx=center)
    else:
        # Sides are straight. A small outward sweep is conservatively bounded
        # using the nearest distance between adjacent side segments.
        swing=0 if s.web==SPOKES else min(pi/n*.42,.25)
        need(s.spoke<2*inner*sin(pi/n),"Spokes meet at the hub. Use fewer spokes or a larger hub.")
        cut=asin(s.spoke/(2*inner))
        gap=pi/n-cut
        need(2*inner*sin(gap)>=rules.line,"Opening at the hub is too small.")
        need(outer*cos(swing)>inner+EPS,"Insufficient width for the chosen sweep.")
        a,b=polar(inner,-gap),polar(outer,-gap+swing)
        c,d=polar(outer,gap+swing),polar(inner,gap)
        profile=[(a,None,b),(b,polar(outer,swing),c),(c,None,d),(d,polar(inner,0),a)]
        # For the next pair of edges, check both endpoint projections.
        nxt=shift([profile[0]],angle=tau/n)[0]
        def distance(pt,v,w):
            x,y=w[0]-v[0],w[1]-v[1]
            k=max(0,min(1,((pt[0]-v[0])*x+(pt[1]-v[1])*y)/(x*x+y*y)))
            return hypot(pt[0]-v[0]-k*x,pt[1]-v[1]-k*y)
        f,h=nxt[0],nxt[2]
        need(min(distance(c,f,h),distance(d,f,h),distance(f,c,d),distance(h,c,d))>=rules.wall-EPS,
             "Swept spokes are too thin at the hub. Increase spoke width.")
    if s.web!=LIGHT:
        profile,actual=fillets.round_window(profile,inner,outer,s.window_fillet,s.web==HONEY)
        if notes is not None:
            text=f'Window fillet {actual:g} mm.' if actual else 'Window fillet off.'
            if actual<s.window_fillet:
                text=f'Window fillet reduced from {s.window_fillet:g} to {actual:g} mm to fit.'
            if label:text=label+'. '+text
            notes.append(text)
    return [shift(profile,angle=radians(s.web_angle)+i*tau/n) for i in range(n)]

def machine(s,ops,tests,notes,center,outer,start,depth,driven=None):
    if driven is not None and s.circle_target not in ('Both','Driven' if driven else 'Driver'):return
    if not s.circles and not s.spoked:return
    q=NS(web_angle=0.)
    q.grid=s.pitch
    q.rings=s.circles
    q.spacing=s.spacing
    q.bridge=s.bridge
    q.align_spokes=s.align_spokes
    q.edge_allow=getattr(s,'edge_allow',std.DEFAULT_BEVEL)
    q.web=profiles.SPOKES if s.spoked else profiles.SOLID
    q.windows=s.spokes
    q.spoke=s.spoke_mm
    q.rim=s.rim_mm
    q.window_fillet=s.window_fillet
    for j in range(1,q.rings+1):
        i=str(j)
        for key in ('qty','pattern','rotate','pcd','steps','travel','size','sweep'):
            setattr(q,key+i,getattr(s,'ring_'+key+i))
        if getattr(q,'pattern'+i)==profiles.ARC and getattr(q,'size'+i)==MM:
            setattr(q,'travel'+i,getattr(s,'ring_arc'+i))
        setattr(q,'seat'+i,profiles.PLAIN)
        setattr(q,'mount'+i,s.bore)
        setattr(q,'hardware'+i,s.head_od)
    wall=std.mounting_wall(getattr(s,'inner_line',std.X1C.inner),q.edge_allow)
    rules=NS(wall=wall,line=wall/3)
    notes.extend(spread_grid(q,rules,center))
    fit_radial(q,rules,center,outer)
    data=pads(q,rules)
    notes.extend(q.mount_notes)
    band=center+wall
    for p in data:
        size=max(p.keep,p.radius+wall)
        if p.reach+size>outer+1e-7 or center+2*size>outer+1e-7:
            raise MountSizeError(p.index,2*(max(p.reach,center+size)+size),2*outer)
        need(p.reach-size>=center-1e-7,f'Row {p.index} crowds the shaft. Increase Row {p.index} circle diameter from {p.reach*2:.2f} to at least {ceil(200*(center+size))/100:.2f} mm.')
        band=max(band,p.reach+size)
    if data:
        samples=[]
        loops=paths(q,data,depth,samples,wall)
        tests.extend((x,y,z+start,v,l) for x,y,z,v,l in samples)
        ops.append(Section('cut','Mounting circles',start,depth,loops))
    if s.spoked:
        need(q.rim>=wall,'Increase rim thickness to protect the track.')
        band=max(band,q.spoke/(2*sin(pi/q.windows))+wall)
        need(outer-q.rim-band>=wall-1.e-7,
             f'Spoke windows need {2*(band+wall+q.rim):.2f} mm usable outside diameter. Enlarge the part or turn off Cut spoke windows.')
        label=('Driven' if driven else 'Driver') if driven is not None else ''
        openings=windows(q,rules,band,outer-q.rim,notes,label)
        ops.append(Section('cut','Web windows',start,depth,openings))
        for i in range(q.windows):
            a=radians(q.web_angle)+tau*i/q.windows
            tests.append((*polar((band+outer-q.rim)/2,a+pi/q.windows),start+depth/2,True,'spoke'))


class MountSizeError(ValueError):
    def __init__(self, index, required, actual):
        self.required=required
        super().__init__(f'Row {index} needs {ceil(required*100-1e-7)/100:.2f} mm of solid diameter. '
                         f'Only {actual:.2f} mm is available inside the rim. Increase the part diameter or reduce the bolt circle.')


def spread_grid(q,rules,center):
    """Resolve crowded rows on a local settings copy, preserving count and phase."""
    moves=[]
    if q.spacing!=GRID:return moves
    placed=[]
    for j in range(1,q.rings+1):
        i=str(j)
        def get(key):return getattr(q,key+i)
        radius=row_radius(q,i)
        original=get('steps')
        step=radius/original
        mode=get('pattern')
        n=get('qty')
        rad=get('mount')/2
        if mode==profiles.HOLES:
            if get('seat')==profiles.HEAD:rad=get('head')/2
            if get('seat')==profiles.NUT:rad=get('nut')/sqrt(3)
        screw=max(rad,get('hardware')/2)
        half=max(.05,get('travel')/2) if mode==profiles.SLOTS else 0.
        spacing=max(2*screw,2*rad+rules.wall)
        inner=center+max(screw,rad+rules.wall)
        phase=radians(get('rotate'))
        for k in range(original,31):
            R=k*step
            if R-half<inner-1e-7:continue
            if n>1 and 2*(R-half)*sin(pi/n)<spacing-1.e-7:continue
            if mode==profiles.ARC:
                gap=max(get('mount')+q.bridge+2*q.edge_allow,2*screw)
                if 2*R<=gap:continue
                span=tau/n-2*asin(gap/(2*R))
                minimum=.8/R if get('size')==AUTO else radians(get('sweep')) if get('size')==DEG else get('travel')/R
                if span<minimum-1e-7:continue
            for old,b,run,angle,count,hardware,hole in placed:
                inc=tau*gcd(count,n)/(count*n)
                delta=phase-angle
                delta-=inc*round(delta/inc)
                distance=(abs(R-old)-half-run if profiles.ARC in (mode,b)
                          else path_distance(R,half,old,run,delta))
                if distance<max(screw+hardware,rad+hole+rules.wall)-1e-7:break
            else:break
        else:
            raise ValueError(f'Row {i} cannot clear the center or neighboring rows within 30 grid steps. Reduce count or travel.')
        placed.append((R,mode,half,phase,n,screw,rad))
        if k!=original:
            setattr(q,'steps'+i,k)
            moves.append(f'Row {i} moved from {original} to {k} grid steps (Ø{2*R:.2f} mm) for clearance.')
    return moves
