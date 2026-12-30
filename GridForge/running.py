"""Split collars and matched wheel/tire profiles. All dimensions in mm."""
from math import pi,tau,sqrt
from . import standards as std
from .profiles import Disc, Part, Plan, need, polar, poly, shift, regular, Section
from .patterns import machine

SHAPES=('Round','Square','Square with 45° corners')
SCREWS=('M5','M3','M4','Custom')
FASTEN=('Through with nut','Captured hex nut','Thread into plastic','Custom diameters')
TOOTH=('Rounded','Trapezoidal','Triangular')
LIPS=('None','One side','Both sides')
SIZES=('3 mm','4 mm','5 mm','6 mm','8 mm','10 mm','12 mm','15 mm','16 mm','20 mm','22 mm','25 mm','30 mm','32 mm','35 mm','40 mm','50 mm')
FIELDS={
 'make_wheel':('Generate wheel','bool',True),'make_tire':('Generate tire','bool',True),
 'lock':('Interlocking teeth','bool',False),'lock_shape':('Tooth profile',TOOTH,TOOTH[0]),
 'lock_n':('Teeth (0 auto)',(0,120),0),'lock_depth':('Tooth depth','mm',1.4),
 'lock_fit':('Radial tooth clearance','mm',.2),'lips':('Retaining lips',LIPS,LIPS[0]),
 'clamp_shape':('Body shape',SHAPES,SHAPES[0]),'clamp_width':('Body width (0 auto)','mm',0.),
 'chop':('45° corner cut','mm',2.),'clamp_wall':('Minimum wall','mm',3.),
 'bolt_n':('Screws per shaft end',(1,2),1),'bolt_size':('Clamp screw',SCREWS,SCREWS[0]),
 'bolt_d':('Nominal screw OD','mm',5.),'fasten':('Fastening',FASTEN,FASTEN[0]),
 'lead':('Entry ear diameter','mm',std.M5),'pilot':('Other ear diameter','mm',5.),
 'tap':('Pilot diameter (0 auto)','mm',0.),'trap':('Nut pocket across flats','mm',std.NUT_FLATS+std.NUT_ALLOWANCE),
 'trap_depth':('Nut pocket depth','mm',4.2),
 'second':('Second shaft',('Same as first','Custom shaft','Exact bore')+SIZES,'Same as first'),
 'second_od':('Second shaft OD','mm',8.),'second_fit':('Second bore adjustment','mm',std.SHAFT_ALLOWANCE),
}
def active(cfg,coupler):
    k={'shaft','split','shaft_len','clamp_shape','clamp_width','clamp_wall','bolt_size','bolt_n','fasten'}
    if cfg['clamp_shape']==SHAPES[2]:k.add('chop')
    if cfg['bolt_size']=='Custom':k.add('bolt_d')
    if cfg['fasten']==FASTEN[1]:k.update(('trap','trap_depth'))
    if cfg['fasten']==FASTEN[2]:k.add('tap')
    if cfg['fasten']==FASTEN[3]:k.update(('lead','pilot'))
    if coupler:
        k.add('second')
        if cfg['second'] in ('Custom shaft','Exact bore'):k.add('second_od')
        if cfg['second'] not in ('Exact bore','Same as first'):k.add('second_fit')
    return k

def clamp(s,coupler):
    dims=[s.axle]
    if coupler:
        other=s.axle
        if s.second!='Same as first':
            other=s.second_od if s.second in ('Custom shaft','Exact bore') else float(s.second.split()[0])
            if s.second!='Exact bore':
                need(abs(s.second_fit)<=.6,'Check second shaft fit.')
                other+=s.second_fit
        need(1<=other<=1000,'Use a second bore from 1 to 1000 mm.')
        dims.append(other)
    w=s.clamp_wall
    screw=s.bolt_d if s.bolt_size=='Custom' else float(s.bolt_size[1:])
    need(1.5<=screw<=20 and w>=std.MIN_WALL,'Check the clamp screw and leave at least 1.35 mm wall.')
    entry=other=s.bore if s.bolt_size=='M5' else screw+.3
    nut=s.fasten==FASTEN[1]
    if s.fasten==FASTEN[2]:
        other=s.tap or {3.:2.5,4.:3.3,5.:4.2}.get(screw,.84*screw)
        need(.5*screw<=other<=screw,'Use a smaller pilot or choose Custom diameters.')
    if s.fasten==FASTEN[3]:entry,other=s.lead,s.pilot
    need(entry>0 and other>0,'Check both clamp ear diameters.')
    head=max(s.head_od if s.bolt_size=='M5' else screw*2,entry,other)/2
    if nut:
        need(s.trap>entry and s.trap_depth>=.5,'Check nut pocket width and depth.')
        head=max(head,s.trap/sqrt(3))
    need(.2<=s.split<min(dims)/2,'Clamp slit must be smaller than both bores.')
    count=len(dims)*s.bolt_n
    pitch=max(s.pitch,2*head+2)
    height=s.shaft_len or count*pitch
    need(height/count>=2*head+1,'Increase body length for screw heads or reduce screw count.')
    rad=max(dims)/2
    square=s.clamp_shape!=SHAPES[0]
    cut=s.chop if s.clamp_shape==SHAPES[2] else 0.
    x=rad+head+w/2
    minimum=max(rad+w,s.split/2+w+(s.trap_depth if nut else 0),head+w/2)
    if square:minimum=max(minimum,x+head+cut+w/2)
    side=s.clamp_width/2 or minimum
    need(side>=minimum-1e-6,f'Use a body width of at least {2*minimum:g} mm or 0 for automatic.')
    need(cut<side/2,'Reduce the corner cut.')
    if square:
        stop=side
        outline=poly([(-side+cut,-side),(side-cut,-side),(side,-side+cut),(side,side-cut),
                      (side-cut,side),(-side+cut,side),(-side,side-cut),(-side,-side+cut)]) if cut else poly(
                      [(-side,-side),(side,-side),(side,side),(-side,side)])
    else:
        stop=max(side,x+head+w/2)
        outline=[((0,side),(-side,0),(0,-side)),((0,-side),None,(stop,-side)),
                 ((stop,-side),None,(stop,side)),((stop,side),None,(0,side))]
    ops=[Section('new','Stock',0,height,[outline])]
    probes=[]
    # A stepped bore is cut in two axial ranges. Both halves keep a true circular bore.
    for j,d in enumerate(dims if len(set(dims))>1 else [dims[0]]):
        z=height/2 if len(set(dims))>1 else height
        ops.append(Section('cut','Center',j*z,z,[Disc(0,0,d/2)]))
        probes.extend([(-d/2+.15,0,(j+.5)*z,False,'shaft passage'),(-d/2-.15,0,(j+.5)*z,True,'bore wall')])
    h=s.split/2
    ops.append(Section('cut','Split',0,height,[poly([(0,-h),(stop+1,-h),(stop+1,h),(0,h)])]))
    pts=[(x,(i+.5)*height/count) for i in range(count)]
    if abs(entry-other)<1e-7:
        ops.append(Section('cut','Holes',-side,2*side,[Disc(u,v,entry/2) for u,v in pts],'XZ'))
    else:
        for start,d in ((-side,entry),(h,other)):
            ops.append(Section('cut','Holes',start,side-h,[Disc(u,v,d/2) for u,v in pts],'XZ'))
    if nut:
        ops.append(Section('cut','Fastener recesses',side-s.trap_depth,s.trap_depth,
                           [shift(regular(6,s.trap/sqrt(3)),u,v) for u,v in pts],'XZ'))
    for u,v in pts:
        for j,diam in enumerate((entry,other)):
            y=(1 if j else -1)*(side+h-(s.trap_depth if j and nut else 0))/2
            probes.extend([(u,y,v,False,'cross bore'),(u+diam/2+.1,y,v,True,'clamp ear')])
    msg=('Bores ' if coupler else 'Bore ')+' / '.join(f'Ø{d:g}' for d in dims)+f' mm. Width {side*2:g}, length {height:g} mm. {count} screw{"s" if count>1 else ""}, entry Ø{entry:g}, far side Ø{other:g} mm.'
    msg+=f' Minimum body width {2*minimum:.2f} mm. Overall size with ears {stop+side:.2f} x {2*side:.2f} mm.'
    if s.fasten in FASTEN[2:]:
        msg+=' Plain pilot, no modeled threads. Test in scrap.'
        if other>=screw:msg+=' No nominal thread engagement at this diameter.'
    if nut:msg+=' Check nut fit and pocket bridging.'
    return Plan([Part('Axle coupling' if coupler else 'Shaft collar',0,0,ops,probes)],msg,[],0,None,[])

def tread_profile(r,d,n,style):
    # Identical radii and phases are used on both sides of the joint.
    t=tau/n
    edges=[]
    for i in range(n):
        a=t*i
        p=lambda f,h=0:polar(r+h,a+f*t)
        lo,hi=p(-.32),p(.32)
        if style==TOOTH[0]:edges.append((lo,p(0,d),hi))
        elif style==TOOTH[1]:
            l,h=p(-.15,d),p(.15,d)
            edges.extend([(lo,None,l),(l,p(0,d),h),(h,None,hi)])
        else:edges.extend([(lo,None,p(0,d)),(p(0,d),None,hi)])
        edges.append((hi,p(.5),p(.68)))
    return edges

def wheels(s):
    need(s.make_wheel or s.make_tire,'Select Generate wheel, Generate tire or both.')
    r,z=s.wheel_od/2,s.band
    need(r>=4 and z>=1.5,'Increase wheel diameter or width.')
    n=s.lock_n or max(6,min(120,round(tau*r/7)))
    d=s.lock_depth if s.lock else 0.
    gap=s.lock_fit if s.lock else s.tyre_fit/2
    if s.lock:
        pitch=tau*r/n
        need(n>=4 and pitch>=4 and .6<=d<=min(.4*pitch,r/4),
             'Use 4 or more teeth, at least 4 mm pitch and depth 0.6 to 40% of pitch.')
        need(0<=gap<d-.15,'Allow tooth engagement. Reduce radial clearance.')
    if s.make_tire:
        inner = r + gap
        outer = inner + d + s.tread
        need(inner >= 1 and abs(gap) < s.tread, 'Check tire wall and fit.')
        need(outer - inner - d >= std.MIN_WALL - 1e-8,
             f'Leave at least {std.MIN_WALL:g} mm tire wall beyond the fitted bore or teeth.')
    def shape(radius):
        return tread_profile(radius,d,n,s.lock_shape) if s.lock else Disc(0,0,radius)
    parts=[]
    lip=s.lips!=LIPS[0]
    both=s.lips==LIPS[2]
    od=r+d+max(0.,gap)+.8
    msg=[]
    if s.make_wheel:
        from . import rotary
        profile=rotary.center_profile(s,msg)
        need(profile[1]+std.MIN_WALL<=r,'The axle is too large for this wheel.')
        ops=[];checks=[]
        bottom=1.2 if lip else 0.
        if lip:ops.append(Section('new','Lower lip',0,bottom,[Disc(0,0,od)]))
        ops.append(Section('join' if lip else 'new','Wheel face',bottom,z,[shape(r)]))
        total=bottom+z
        if both:
            ops.append(Section('join','Upper lip',total,1.2,[Disc(0,0,od)]))
            total+=1.2
            msg.append('Stretch tire over one lip. The upper lip may need supports.')
        bound=rotary.cut_center(s,ops,total,msg,profile)
        checks.append((0,0,total/2,False,'axle'))
        if s.lock:checks.extend([(r+d/2,0,bottom+z/2,True,'wheel tooth'),(*polar(r+d/2,pi/n),bottom+z/2,False,'wheel root')])
        rows=[]
        machine(s,ops,checks,rows,bound,r,0,total)
        if hasattr(s,'wheel_rows'):s.wheel_rows.extend(rows)
        msg.extend(rows)
        parts.append(Part('Wheel',0,0,ops,checks))
    if s.make_tire:
        ops=[Section('new','Tire',0,z,[Disc(0,0,outer)]),Section('cut','Tire profile',0,z,[shape(inner)])]
        checks=[(outer-.5,0,z/2,True,'tread'),(0,0,z/2,False,'tire center')]
        if s.lock:checks.extend([(r+gap+d/2,0,z/2,False,'tooth pocket'),(*polar(r+gap+d/2,pi/n),z/2,True,'tire tooth')])
        parts.append(Part('Tire',od+outer+10 if parts else 0,0,ops,checks))
        msg.append(f'Tire OD {2*outer:g} mm. Wall {s.tread:g} mm.')
    if s.lock:msg.append(f'{n} {s.lock_shape.lower()} teeth, {d:g} deep. Radial clearance {gap:g} mm.')
    if s.make_wheel and s.pulley_center=='Round':msg.append(f'Bore Ø{s.axle:g} mm.')
    return Plan(parts,' '.join(msg),[],0,None,[])
