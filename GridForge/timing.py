"""2 mm pitch timing drives. Geometry in mm, nominal pitch measured along the belt pitch line."""
from math import asin, atan2, ceil, cos, floor, hypot, pi, sin, sqrt, tau
from types import SimpleNamespace
from . import patterns
from . import standards as std
from .standards import BEARINGS
from .profiles import regular, Disc, Part, Plan, need, polar, capsule, shift, poly, area, Section

PART='GT2 pulleys and belts'
SET,ONE,PAIR,BELT,JIG,DOUBLE,TOOTHED,SMOOTH,KIT=OUTPUTS=(
    'Complete drive','Single pulley','Pulley pair','TPU belt','Wrapping jig','Double or stepped pulley',
    'Toothed idler','Smooth idler','Adjustable tensioner')
DRIVES=(SET,PAIR)
IDLERS=(TOOTHED,SMOOTH,KIT)
MANUAL,MATCH=METHODS=('Choose teeth','Match ratio on grid')
AUTO,LENGTH,COUNT=LENGTHS=('Fit to grid','Pitch length in mm','Belt teeth')
NO,YES=('No','Yes')
CUSTOM='Custom'
PRESETS=tuple(map(str,(24,16,18,20,22,25,28,30,32,36,40,42,44,48,50,60,64,72,80)))+(CUSTOM,)
WIDTHS=('6','4','9','10','12',CUSTOM)
SHAFT,MEASURED,EXACT,FLAT,SEAT,SQ,HEX=BORES=('Use M5 fit','Custom shaft','Exact bore','D shaft','Bearing seat','Square shaft','Hex shaft')
BACKING=('1 line','2 lines','3 lines','4 lines','Custom thickness')
TWO,LOWER,UPPER,NONE=FLANGES=('Both','Lower only','Upper only','None')
RAMP,BOTH,SQUARE=SLOPES=('45° upper','45° both','Square')
CLOTH,PLAIN,CORD,COMBINED=BACKS=('Cloth wrap','Plain TPU','Cord grooves','Cord and cloth')
TOP,BOTTOM,DUAL,HUB_OFF='Top','Bottom','Both ends','No hub'
HUBS=(HUB_OFF,TOP,BOTTOM,DUAL)
PITCH=2.
PLD=.254
TOOTH=.75
# Key, caption, input type or choices, default. Drop-down defaults come first.
FIELDS={}
DEFAULTS={}
def field(key,title,typ,default=None):
    FIELDS[key]=(title,typ)
    DEFAULTS[key]=typ[0] if default is None else default
field('gt_make','Generate',OUTPUTS)
field('gt_idler','Idler surface',('Smooth','Toothed'))
field('gt_method','Pulley selection',METHODS)
field('gt_a','First pulley (T)',PRESETS)
field('gt_n','First teeth',(16,150),24)
field('gt_b','Second pulley (T)',('48',)+tuple(v for v in PRESETS if v!='48'))
field('gt_m','Second teeth',(16,150),48)
field('gt_free','Idler teeth',(16,150),36)
field('gt_r1','Ratio, driver',(1,60),1)
field('gt_r2','Ratio, driven',(1,60),2)
field('gt_spaces','Shaft grid spaces',(1,80),5)
field('gt_size','Belt sizing',LENGTHS)
field('gt_length','Pitch length','mm',200.)
field('gt_count','Belt tooth count',(24,1200),100)
field('gt_width','Belt width (mm)',WIDTHS)
field('gt_custom_w','Custom belt width','mm',6.)
field('gt_side','Side play per edge','mm',.3)
field('gt_play','Groove extra depth','mm',.06)
field('gt_widen','Groove side play','mm',.03)
field('gt_od','Smooth idler OD','mm',25.4)
field('gt_edges','Flanges',FLANGES)
field('gt_slope','Flange taper',SLOPES)
field('gt_rise','Flange rise','mm',1.4)
field('gt_lip','Flange thickness','mm',1.2)
field('gt_bore','Center type',BORES)
field('gt_dia','Shaft diameter','mm',8.)
field('gt_adjust','Bore adjustment','mm',.15)
field('gt_cut','Finished bore','mm',8.)
field('gt_flat','D flat depth','mm',.5)
field('gt_second','Driven bore (0 same)','mm',0.)
field('gt_dual','Seats on both faces','bool',False)
field('gt_seat_depth','Seat depth (0 auto)','mm',0.)
field('gt_brg','Bearing',tuple(BEARINGS)+(CUSTOM,))
field('gt_id','Bearing ID','mm',5.)
field('gt_outer','Bearing OD','mm',16.)
field('gt_depth','Bearing width','mm',5.)
field('gt_fit','Bearing OD adjustment','mm',std.SHAFT_ALLOWANCE)
field('gt_rear','Rear opening (0 auto)','mm',0.)
field('gt_hub','Hub position',HUBS)
field('gt_hub_d','Hub OD','mm',11.)
field('gt_hub_h','Hub length per end','mm',3.)
field('gt_travel','Idler travel','mm',std.PITCH)
field('gt_back','Belt reinforcement',BACKS)
field('gt_lines','TPU backing at root',BACKING)
field('gt_t','Custom backing','mm',std.X1C.outer)
field('gt_short','Loop shortening',('0%','0.25%','0.5%','0.75%','1%','1.5%','2%','-0.5%','-1%'))
field('gt_cords','Cord channels',(1,12),2)
field('gt_groove','Cord depth','mm',.30)
field('gt_wrap','Include wrapping jig','bool',False)
field('gt_slip','Jig radial relief','mm',.14)
TIPS={
    'gt_make':'Complete drive creates separate pulleys, a circular TPU belt and an optional rigid wrapping jig.',
    'gt_method':'Match tests exact ratios from 16 to 80 teeth per pulley and picks the smallest center adjustment that fits both bores and mounting patterns.',
    'gt_size':'Fit to grid rounds to a whole tooth. Enter an existing belt length to calculate the required center distance.',
    'gt_short':'Positive values shorten the relaxed ring. They leave the pulley pitch and installed target unchanged.',
    'gt_second':'Zero copies the driver bore. A value above zero uses a round bore on the driven pulley.',
    'gt_t':'Thickness from the tooth valley to the outside. Cord lands add material outside this thickness.',
    'gt_play':'Extra radial room at each groove bottom. Does not change the 2 mm pitch.',
    'gt_widen':'Relief on each side. Excess relief can leave pulley tips too thin to print.',
    'gt_side':'Added at each side of the belt before starting any flange transition.',
    'gt_r1':'For a two-to-one reduction set driver to 1 and driven to 2.',
    'gt_rear':'Set a diameter that clears the inside race and retains the outer race.',
    'gt_wrap':'The rigid, open-center form supports the relaxed belt during wrapping. Print separately from TPU.',
    'gt_idler':'The kit includes an idler for a 625 bearing, an M5 stand-off and a slotted plate.'
}
def active(values):
    s=SimpleNamespace(**{**DEFAULTS,**values})
    k=s.gt_make
    keys={'gt_make','gt_width'}
    if s.gt_width==CUSTOM:keys.add('gt_custom_w')
    if k in DRIVES:keys.update(('gt_method','gt_spaces'))
    if k in DRIVES and s.gt_method==MATCH:
        keys.update(('gt_r1','gt_r2'))
    elif k in (ONE,DOUBLE,SET,PAIR):
        keys.add('gt_a')
        if s.gt_a==CUSTOM:keys.add('gt_n')
        if k!=ONE:
            keys.add('gt_b')
            if s.gt_b==CUSTOM:keys.add('gt_m')
    if k in (BELT,JIG) or k in DRIVES:
        keys.add('gt_size')
        if s.gt_size==LENGTH:keys.add('gt_length')
        elif s.gt_size==COUNT:keys.add('gt_count')
        elif k not in DRIVES:
            keys.update(('gt_spaces','gt_a','gt_b'))
            if s.gt_a==CUSTOM:keys.add('gt_n')
            if s.gt_b==CUSTOM:keys.add('gt_m')
    if k not in (BELT,JIG):
        keys.update(('gt_side','gt_edges'))
        if k==KIT:keys.update(('gt_idler','gt_travel'))
        if k==SMOOTH or (k==KIT and s.gt_idler=='Smooth'):keys.add('gt_od')
        else:
            keys.update(('gt_play','gt_widen'))
            if k in (TOOTHED,KIT):keys.add('gt_free')
        if s.gt_edges!=NONE:keys.update(('gt_slope','gt_rise','gt_lip'))
        if k==KIT:keys.add('gt_fit')
        else:
            keys.add('gt_bore')
            if s.gt_bore==SEAT:
                keys.update(('gt_brg','gt_fit','gt_rear','gt_dual','gt_seat_depth'))
                if s.gt_brg==CUSTOM:keys.update(('gt_id','gt_outer','gt_depth'))
            else:
                if s.gt_bore in (MEASURED,FLAT,SQ,HEX):keys.update(('gt_dia','gt_adjust'))
                if s.gt_bore==FLAT:keys.add('gt_flat')
                if s.gt_bore==EXACT:keys.add('gt_cut')
                if k in DRIVES:keys.add('gt_second')
            keys.add('gt_hub')
            if s.gt_hub!=HUB_OFF:keys.update(('gt_hub_d','gt_hub_h'))
    if k in (BELT,JIG,SET):
        keys.add('gt_short')
        if k!=JIG:
            keys.update(('gt_back','gt_lines','gt_wrap'))
            if s.gt_lines==BACKING[-1]:keys.add('gt_t')
            if s.gt_back in (CORD,COMBINED):keys.update(('gt_cords','gt_groove'))
        if k==JIG or s.gt_wrap is True:keys.add('gt_slip')
    return keys

def loop_length(a,b,c):
    """Uncrossed belt with two tangent spans and two wrap arcs at pitch radii."""
    u,v=a/pi,b/pi
    need(c>u+v,'The pulley pitch circles overlap. Increase shaft spacing.')
    delta=abs(u-v)
    return 2*sqrt(c*c-delta*delta)+a+b+2*delta*asin(delta/c)

def solve(a,b,count):
    lo=(a+b)/pi+1e-7
    hi=count+lo
    need(loop_length(a,b,lo)<PITCH*count,'Belt too short for these two pulleys.')
    for i in range(49):
        mid=(lo+hi)/2
        if loop_length(a,b,mid)<count*PITCH:lo=mid
        else:hi=mid
    return (lo+hi)*.5

def number(choice,custom):
    return custom if choice==CUSTOM else int(choice)

def belt_count(s):
    if s.gt_size==LENGTH:
        n=round(s.gt_length/PITCH)
        need(abs(s.gt_length-PITCH*n)<1e-5,'Pitch length must be an exact multiple of 2 mm.')
        return n
    if s.gt_size==COUNT:return s.gt_count

def dimensions(a,b,grid,count,radial):
    need(grid>(a+b)/pi+radial,'Pulley rims overlap on the grid. Increase spacing or reduce the tooth counts.')
    exact=loop_length(a,b,grid)
    n=int(floor(exact/2+.5)) if count is None else count
    need(24<=n<=1200,'Select a belt between 24 and 1200 teeth.')
    actual=solve(a,b,n)
    need(actual>(a+b)/pi+radial,'Belt too short for the selected flange diameters.')
    return n,exact,actual

# Local coordinates run along the pitch line and inward from the land.
# Two R1 flanks, a tangent R0.555 tip and R0.15 root blends per tooth.
# Map the tangent points and arc midpoints onto the circular pitch line.
def tooth_shape(n,relief=0.,side=0.,shrink=1.,inset=0.):
    rp=n/pi
    land=rp-PLD-inset
    c=.40
    rf=1.
    tip=.555
    fil=.15
    ct=TOOTH-tip
    fy=ct-sqrt((rf-tip)**2-c*c)
    fx=sqrt((rf+fil)**2-(fil-fy)**2)-c
    join=(tip*c/(rf-tip),ct+tip*(ct-fy)/(rf-tip))
    corner=(-c+(fx+c)/(rf+fil),fy+(fil-fy)/(rf+fil))
    def mid(o,a,b):
        u=atan2(a[1]-o[1],a[0]-o[0])
        v=atan2(b[1]-o[1],b[0]-o[0])
        w=u+((v-u+pi)%tau-pi)/2
        r=hypot(a[0]-o[0],a[1]-o[1])
        return (o[0]+r*cos(w),o[1]+r*sin(w))
    def map_pt(pt):
        x,y=pt
        return polar(shrink*(land-y*(1+relief/TOOTH)),x*(1+side/fx)/rp)
    # Positive tangential half of the groove, from the tip arc to the land.
    j=map_pt(join)
    q=map_pt(corner)
    t=map_pt((fx,0))
    p=map_pt(mid((-c,fy),join,corner))
    h=map_pt(mid((fx,fil),corner,(fx,0)))
    flip=lambda a:(a[0],-a[1])
    arc=tau/n
    sector=[(flip(t),flip(h),flip(q)),(flip(q),flip(p),flip(j)),
            (flip(j),map_pt((0.,TOOTH)),j),(j,p,q),(q,h,t),
            (t,polar(land*shrink,arc/2),polar(land*shrink,arc-atan2(t[1],t[0])))]
    path=[e for i in range(n) for e in shift(sector,angle=i*arc)]
    # Snap the last vertex on each pitch to its neighbour to remove floating point seams.
    for i in range(5,len(path),6):
        a,b,_=path[i]
        path[i]=(a,b,path[(i+1)%len(path)][0])
    return path,shrink*(land-TOOTH-relief),shrink*land,shrink*land*(arc-2*atan2(t[1],t[0]))

def disk(r):
    return Disc(0,0,r)

class Piece:
    def __init__(self,name):
        self.name=name
        self.ops=[]
        self.probes=[]
        self.radius=0.
        self.z=0.
    def band(self,label,section,height,end=None):
        need(height>1e-5,'One layer of the part has no thickness.')
        loop=disk(section) if isinstance(section,(int,float)) else section
        self.ops.append(Section('join' if self.ops else 'new',label,self.z,height,[loop],'XY',end))
        self.z+=height
        r=loop.radius if isinstance(loop,Disc) else max(hypot(*q) for a,b,c in loop for q in (a,b,c) if q)
        self.radius=max(self.radius,r,end or 0.)
    def holes(self,label,loops,z=0,depth=None):
        self.ops.append(Section('cut',label,z,self.z-z if depth is None else depth,loops))
    def point(self,r,z,material,label,angle=0):
        self.probes.append((*polar(r,angle),z,material,label))

def opening(s,driven=False):
    mode=SEAT if s.gt_make==KIT else s.gt_bore
    if mode==SEAT:
        b='625' if s.gt_make==KIT else s.gt_brg
        ID,OD,deep=BEARINGS[b] if b!=CUSTOM else (s.gt_id,s.gt_outer,s.gt_depth)
        if s.gt_make!=KIT and s.gt_seat_depth:deep=s.gt_seat_depth
        R=(OD+s.gt_fit)/2
        d=(s.gt_rear if s.gt_make!=KIT else 0.) or max(ID+.8,OD-2.8)
        need(abs(s.gt_fit)<=.6 and deep>=1 and ID>=1 and OD>ID and ID+.2<=d<=2*R-1.6,
             'Check bearing dimensions, fit and shoulder clearance.')
        return disk(d/2),R,deep
    if mode==SHAFT:d=s.bore
    elif mode==EXACT:d=s.gt_cut
    else:
        d=s.gt_dia+s.gt_adjust
        need(abs(s.gt_adjust)<=.6,'Bore adjustment must be within ±0.6 mm.')
    if driven and s.gt_second:d,mode=s.gt_second,EXACT
    need(1<=d<=250,'Check the finished bore diameter.')
    if mode in (SQ,HEX):
        sides=4 if mode==SQ else 6
        rad=d/(2*cos(pi/sides))
        return regular(sides,rad,pi/sides),rad,None
    if mode==FLAT:
        need(.1<=s.gt_flat<d/2,'Check the D shaft flat depth.')
        r=d/2
        x=r-s.gt_flat
        y=sqrt(r*r-x*x)
        a,b,c=(-r,0),(x,-y),(x,y)
        return [(a,(0,-r),b),(b,None,c),(c,(0,r),a)],r,None
    return disk(d/2),d/2,None

def root_radius(s,n):
    return n/pi-PLD-TOOTH-s.gt_play

def check_core(s,n,driven=False):
    cut,r,deep=opening(s,driven)
    base=root_radius(s,n) if n else s.gt_od/2
    if base<r+std.MIN_WALL:
        fix=(f'Use at least {ceil(pi*(r+std.MIN_WALL+PLD+TOOTH+s.gt_play))} teeth' if n else
             f'Increase Smooth idler OD to at least {ceil(200*(r+std.MIN_WALL))/100:.2f} mm')
        raise ValueError(f'Bore or bearing too large. {fix} to leave a 1.35 mm wall.')
    if s.gt_hub!=HUB_OFF:
        need(r+std.MIN_WALL<=s.gt_hub_d/2<=base-.1 and 1<=s.gt_hub_h<=80,
             f'Hub must fit around the bore. Set Hub position to No hub or use OD {ceil(200*(r+std.MIN_WALL))/100:.2f} to {floor(200*(base-.1))/100:.2f} mm and length 1 to 80 mm.')
    return cut,r,deep

def ranked_drives(s):
    grid=s.pitch*s.gt_spaces
    count=belt_count(s)
    rim=2*(s.gt_rise if s.gt_edges!=NONE else 0.)-2*PLD+.3
    if s.gt_method!=MATCH:
        a=number(s.gt_a,s.gt_n)
        b=number(s.gt_b,s.gt_m)
        return [(a,b,*dimensions(a,b,grid,count,max(0,rim)))]
    candidates=[]
    for a in range(16,81):
        if a*s.gt_r2%s.gt_r1:continue
        b=a*s.gt_r2//s.gt_r1
        if not 16<=b<=80:continue
        try:
            check_core(s,a)
            check_core(s,b,True)
            n,exact,actual=dimensions(a,b,grid,count,max(0,rim))
        except ValueError:continue
        candidates.append((abs(actual-grid),a,b,n,exact,actual))
    need(candidates,'No on-grid ratio candidate. Check bore, belt length, ratio and spacing.')
    return [candidate[1:] for candidate in sorted(candidates)]


def check_bed(s, piece):
    if s.bed_limit:
        need(max(piece.radius*2,piece.z)<=s.bed_limit+.001,
             f'{piece.name} exceeds {s.bed_limit:g} mm. Reduce the part or use a larger printer.')


def select_drive(s):
    """Try each ratio match in order of center error. Reuse the first valid parts."""
    first_error = None
    for candidate in ranked_drives(s):
        if s.gt_make not in DRIVES:
            return candidate, (), ()
        a,b,n,_,_ = candidate
        trial = SimpleNamespace(**dict(vars(s),messages=[]))
        try:
            pieces = [wheel(trial,f'GT2 driver {a}T',[a]),
                      wheel(trial,f'GT2 driven {b}T',[b],True)]
            if s.gt_make == SET:
                pieces.append(ring(trial,n,False))
                if s.gt_wrap is True:
                    pieces.append(ring(trial,n,True))
            for part in pieces:
                check_bed(s,part)
        except ValueError as exc:
            if s.gt_method != MATCH:
                raise
            if first_error is None:
                first_error = f'{a}T / {b}T. {exc}'
            continue
        return candidate, pieces, trial.messages
    raise ValueError('No pair fits these settings. Closest candidate was '+str(first_error))

def wheel(s,name,counts,driven=False):
    piece=Piece(name)
    profile,r,deep=check_core(s,counts[-1],driven)
    hub=s.gt_hub
    if hub in (BOTTOM,DUAL):piece.band('Hub pad',s.gt_hub_d/2,s.gt_hub_h)
    base_start=piece.z
    for i,n in enumerate(counts):
        if n:
            path,root,land,tip=tooth_shape(n,s.gt_play,s.gt_widen)
            need(tip>=max(.36,s.line)-1e-6,
                 f'{n}T land {tip:.3f} mm is narrower than the outer line. Reduce groove side play or nozzle width.')
        else:root=land=path=s.gt_od/2
        width=s.width+2*s.gt_side
        rim=land+s.gt_rise
        # Keep the full belt lane between two flat shoulders at the tooth tips.
        # The top shoulder bridges each groove before the 45 degree slope.
        heel=land
        if s.gt_edges in (TWO,LOWER):
            piece.band('Lower flange',rim,s.gt_lip)
            if s.gt_slope==BOTH:piece.band('Lower taper',rim,rim-heel,heel)
        mid=piece.z+width/2
        piece.band('Toothed track' if n else 'Smooth track',path,width)
        if n:
            for j in (0,n//3,2*n//3):
                piece.point((land+root)/2,mid,False,'groove',j*tau/n)
                piece.point((land+root)/2,mid,True,'land',(j+.5)*tau/n)
        piece.point(root-.5,mid,True,'rim')
        if s.gt_edges in (TWO,UPPER):
            if s.gt_slope!=SQUARE:
                z=piece.z
                piece.band('Upper taper',heel,rim-heel,rim)
                piece.point(heel+(rim-heel)*.3,z+(rim-heel)*.5,True,'taper')
                piece.point(heel+(rim-heel)*.7,z+(rim-heel)*.5,False,'taper')
            piece.band('Upper flange',rim,s.gt_lip)
        if i+1<len(counts):
            # The next stage is no larger than the first. A short neck clears the belt edges.
            next_root=root_radius(s,counts[i+1])
            neck=next_root-.05
            if s.gt_edges in (TWO,LOWER):
                need(s.gt_edges==TWO,'Use both flanges or no lower flange on a stack.')
                neck=counts[i+1]/pi-PLD+s.gt_rise
            piece.band('Stage separator',neck,1.2)
    base_end=piece.z
    if hub in (TOP,DUAL):piece.band('Top hub',s.gt_hub_d/2,s.gt_hub_h)
    piece.holes('Center',[profile])
    piece.point(0.,piece.z/2,False,'open bore')
    if deep:
        need(piece.z>=deep*(2 if s.gt_dual else 1)+1.2,'Increase width or hub length to leave a 1.2 mm shoulder.')
        if s.gt_dual:piece.holes('Seat',[disk(r)],0,deep)
        piece.holes('Seat',[disk(r)],piece.z-deep,deep)
        piece.point((r+profile.radius)/2,(piece.z/2 if s.gt_dual else (piece.z-deep)/2),True,'retaining shoulder')
        piece.point((r+profile.radius)/2,piece.z-deep/2,False,'bearing pocket')
    if s.gt_make!=KIT:
        center=max(r,s.gt_hub_d/2 if hub!=HUB_OFF else 0)
        outer=min(root_radius(s,n) if n else s.gt_od/2 for n in counts)-.05
        try:
            patterns.machine(s,piece.ops,piece.probes,s.messages,center,outer,base_start,base_end-base_start,
                             driven if s.gt_make in DRIVES else None)
        except patterns.MountSizeError as exc:
            minimum=ceil(pi*(exc.required/2+.05+PLD+TOOTH+s.gt_play)-1e-7)
            advice=(f'This row needs at least {minimum} teeth on each affected pulley. '
                    'Check shaft spacing after resizing.') if min(counts)>0 else 'Increase Smooth idler OD.'
            raise ValueError(f'{name}. {exc} {advice} Set Mounting rows to 0 for a plain pulley.') from exc
    return piece

def tensioner(s,idler):
    p=s.pitch
    travel=s.gt_travel
    need(3<=travel<=150 and 4.8<=s.bore<=5.7,'Use M5 fit and 3 to 150 mm travel for the tensioner.')
    need(s.thickness>=2 and p>=11,'Use at least 2 mm stock and 11 mm pitch for the plate.')
    start=p*ceil((idler.radius+max(6,s.head_od/2+1))/p)
    end=start+travel
    plate=Piece('Sliding tensioner plate')
    x0=-max(p/2,7.)
    x1=end+p/2
    h=1.5*p
    plate.band('Plate',poly([(x0,-h),(x1,-h),(x1,h),(x0,h)]),s.thickness)
    plate.holes('Holes',[disk(s.bore/2)])
    plate.holes('Arc slot',[shift(capsule(start,end,s.bore/2),dy=y) for y in (-p,p)])
    for y in (-p,p):
        plate.probes.append((start+travel/2,y,s.thickness/2,False,'travel slot'))
    # The spacer reaches through the shoulder to the inner race of the 625.
    spacer=Piece('625 inner race spacer')
    spacer.band('Spacer',4.,idler.z-5+2.)
    spacer.holes('Center',[disk(s.bore/2)])
    return plate,spacer

def ring(s,n,jig):
    scale=1-float(s.gt_short[:-1])/100
    need(24<=n<=1200,'Use at least 24 and at most 1200 belt teeth.')
    if jig:
        need(.05<=s.gt_slip<=.5,'Use 0.05 to 0.5 mm radial jig relief.')
        path,root,land,tip=tooth_shape(n,.04,.02,scale,s.gt_slip)
        piece=Piece(f'Wrap jig {n}T')
        piece.band('Jig teeth',path,s.width)
        piece.holes('Center',[disk(root-3.2)])
        piece.point(root-2.,s.width/2,True,'jig ring')
        piece.point(root+.3,s.width/2,False,'jig groove')
        piece.point(land-.3,s.width/2,True,'jig land',pi/n)
        return piece
    need(s.line-1e-7<=s.gt_t<=5.,'Backing must be at least one outer line and at most 5 mm.')
    path,root,land,tip=tooth_shape(n,shrink=scale)
    need(tip>=s.line,'Belt valleys are narrower than the outer line. Use a finer profile.')
    piece=Piece(f'TPU belt {n}T {n*2}mm')
    R=land+s.gt_t
    if s.gt_back in (CORD,COMBINED):
        d=s.gt_groove
        cell=s.width/s.gt_cords
        floor_width=.4
        shoulder=(cell-2*d-floor_width)/2
        need(.2<=d<=.8 and shoulder>=.5,'Use 0.2 to 0.8 mm grooves. Reduce channels or widen the belt.')
        # Preserve the entire backing below the channels. Ramps are 1:1 in both directions.
        piece.band('Cord land',R+d,shoulder)
        for i in range(s.gt_cords):
            piece.band('Cord entry',R+d,d,R)
            z=piece.z+floor_width/2
            piece.band('Cord floor',R,floor_width)
            piece.band('Cord exit',R,d,R+d)
            piece.band('Cord land',R+d,shoulder if i+1==s.gt_cords else 2*shoulder)
            piece.point(R+d/2,z,False,'cord channel')
            piece.point(land+s.gt_t/2,z,True,'backing')
    else:
        piece.band('Smooth back',R,s.width)
    piece.holes('Belt teeth',[path])
    for i in (0,n//4,n//2,n-1):
        piece.point((root+land)/2,s.width/2,True,'belt tooth',i*tau/n)
        piece.point((root+land)/2,s.width/2,False,'belt valley',(i+.5)*tau/n)
        piece.point(land+s.gt_t/2,s.width/2,True,'backing',(i+.5)*tau/n)
    return piece

def plan(settings):
    # Ignore inactive edits so switching modes cannot silently change hidden geometry.
    if 'gt_t' in settings and 'gt_lines' not in settings:settings=dict(settings,gt_lines=BACKING[-1])
    settings=patterns.separate_arc_input(settings)
    use=active(settings)
    values={**{k:f[2] for k,f in patterns.FIELDS.items()},**DEFAULTS,**{k:v for k,v in settings.items() if k not in FIELDS or k in use}}
    for key in use:
        title,typ=FIELDS[key]
        val=values[key]
        if typ=='mm':
            need(-.6<=val<=10000,'Check '+title+'.')
        elif typ=='bool':need(isinstance(val,bool),'Check '+title+'.')
        elif isinstance(typ[0],int):
            need(isinstance(val,int) and typ[0]<=val<=typ[1],'Check '+title+'.')
        else:need(val in typ,'Select '+title+'.')
    s=SimpleNamespace(**dict(dict(line=std.X1C.outer,pitch=std.PITCH,bore=std.M5,thickness=std.STOCK,head_od=std.HEAD_OD,bed_limit=std.BED),**values))
    if s.gt_lines!=BACKING[-1]:s.gt_t=s.line*(BACKING.index(s.gt_lines)+1)
    s.width=s.gt_custom_w if s.gt_width==CUSTOM else float(s.gt_width)
    k=s.gt_make
    need(3<=s.width<=50,'Use a belt width of 3 to 50 mm.')
    need(s.pitch>0 and .1<=s.line<=1.2,'Check grid pitch and extrusion width.')
    if k not in (KIT,SMOOTH) or (k==KIT and s.gt_idler=='Toothed'):
        need(getattr(s,'nozzle',std.X1C.nozzle)<=.5,'Use a 0.4 mm or finer nozzle profile for a 2 mm tooth pitch.')
    need(0<=s.gt_side<=2 and 0<=s.gt_play<=.25 and 0<=s.gt_widen<=.15,'Check side play and groove clearances.')
    need(.6<=s.gt_rise<=6 and .8<=s.gt_lip<=6,'Use a flange rise of 0.6 to 6 and thickness of 0.8 to 6 mm.')
    if s.gt_edges==LOWER and s.gt_slope==RAMP:s.gt_slope=SQUARE
    parts=[]
    reports=s.messages=[]
    warnings=[]
    counts=[]
    cursor=0.
    def place(piece):
        nonlocal cursor
        check_bed(s,piece)
        x=cursor+piece.radius if parts else 0.
        parts.append(Part(piece.name,x,0.,piece.ops,piece.probes))
        cursor=x+piece.radius+8.
    n=None
    if k in DRIVES or (k in (JIG,BELT) and s.gt_size==AUTO):
        (a,b,n,exact,c),drive_parts,row_notes=select_drive(s)
        counts=[a,b]
        grid=s.pitch*s.gt_spaces
        wrap=pi-2*asin(abs(a-b)/pi/c)
        engaged=min(a,b)*wrap/tau
        reports.extend([f'{a}T / {b}T, {b/a:.4g}:1 reduction. {grid:g} mm grid needs {exact:.3f} mm.',
                        f'{n}T belt ({2*n} mm). Centers {c:.3f} mm, shift {c-grid:+.3f} mm.'])
        if abs(c-grid)>.25:warnings.append('Move a shaft or tension the slack span. Check the signed shift.')
        if engaged<6:warnings.append('Fewer than six teeth engaged on the smaller pulley.')
        if k in DRIVES:
            reports.extend(row_notes)
            for pulley in drive_parts[:2]:place(pulley)
    elif k in (BELT,JIG):
        n=belt_count(s)
        reports.append(f'{n}T belt, {n*2} mm pitch length.')
    elif k in (ONE,DOUBLE):
        a=number(s.gt_a,s.gt_n)
        counts=[a]
        if k==DOUBLE:
            counts=sorted([a,number(s.gt_b,s.gt_m)],reverse=True)
            reports.append('Larger stage prints first.')
        tag=' + '.join(f'{v}T' for v in counts)
        item=wheel(s,'GT2 '+tag,counts)
        place(item)
        reports.append(f'{tag}. OD '+ ' / '.join(f'{2*(v/pi-PLD):.2f}' for v in counts)+f' mm. Height {item.z:.2f} mm.')
    else:
        teeth=s.gt_free if k==TOOTHED or (k==KIT and s.gt_idler=='Toothed') else 0
        need(8<=s.gt_od<=200,'Check smooth idler OD.')
        item=wheel(s,(f'GT2 idler {teeth}T' if teeth else 'Smooth idler'),[teeth])
        place(item)
        if teeth:counts=[teeth]
        if k==KIT:
            for aux in tensioner(s,item):place(aux)
            reports.append(f'625 bearing, M5 spacer, two slots {2*s.pitch:g} mm apart. Travel {s.gt_travel:g} mm.')
        elif s.gt_bore!=SEAT:reports.append('Select Bearing seat for a rolling idler.')
    if k not in (BELT,JIG):
        cut,r,deep=opening(s)
        if deep:
            reports.append(('Two seats' if s.gt_dual else 'Seat')+f' Ø{2*r:g} x {deep:g} mm.')
            if s.gt_dual:warnings.append('Lower bearing shoulder may need supports.')
        else:
            msg=f'Bore Ø{2*r:g}' if s.gt_bore not in (SQ,HEX) else f'{s.gt_dia+s.gt_adjust:g} across flats'
            if k in DRIVES and s.gt_second:msg+=f' / Ø{s.gt_second:g}'
            reports.append(msg+' mm.')
        if s.gt_hub in (BOTTOM,DUAL):warnings.append('Bottom hub may require supports.')
        if s.gt_edges in (UPPER,TWO) and s.gt_slope!=SQUARE and any(counts):
            warnings.append('Taper begins at the tooth tips. Check short bridges over the tooth grooves in the slicer.')
        if s.gt_edges in (UPPER,TWO) and s.gt_slope==SQUARE:warnings.append('Square upper flange may need support.')
        if k==DOUBLE and s.gt_edges==UPPER:warnings.append('Check stage transition in the slicer.')
    if k in (SET,BELT):
        item=drive_parts[2] if k==SET else ring(s,n,False)
        place(item)
        reports.append(f'Ring OD {2*item.radius:.2f} mm.')
        if s.gt_back in (CLOTH,COMBINED):
            reports.append(f'Outer wrap {tau*item.radius:.1f} mm before seam allowance.')
    if k in (SET,BELT,JIG) and (k==JIG or s.gt_wrap is True):
        place(drive_parts[3] if k==SET else ring(s,n,True))
    if k in (SET,BELT):
        reports.append(f'Backing {s.gt_t:g} mm.')
        if s.gt_t<2*s.line:warnings.append('Thin TPU back. Verify continuous lines and first layer in the slicer.')
        if s.gt_back in (CLOTH,COMBINED) and float(s.gt_short[:-1])>0:
            warnings.append('A low-stretch wrap can prevent a shortened belt from fitting.')
    if n and s.gt_short!='0%':reports.append(f'Relaxed length {2*n*(1-float(s.gt_short[:-1])/100):.2f} mm.')
    if k in (SET,BELT):reports.append('Print the belt separately in TPU.')
    return Plan(parts,' '.join(reports+warnings),warnings,0,None,counts)

def expected_volume(part):
    # The construction is a stack of touching layers. Seat cuts overlap the axial hole.
    total=0.
    center_area=0.
    for op in part.ops:
        if op.end_radius is not None:
            r=op.loops[0].radius
            t=op.end_radius
            a=pi*(r*r+r*t+t*t)/3
        else:a=sum(area(loop) for loop in op.loops)
        if op.label=='Center':center_area=a
        if op.label=='Seat':a-=center_area
        total+=op.depth*a*(-1 if op.role=='cut' else 1)
    return total
