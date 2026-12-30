"""Print-oriented external spur gears, stacks, racks and mounting patterns.
All dimensions are millimetres. No third-party packages or Fusion calls.
Every profile is a closed sequence of lines and three-point arcs, or a circle.
"""
from math import (pi, tau, radians, hypot, sin, cos, tan, atan,
                  sqrt, asin, isfinite, floor)
from collections import namedtuple
from types import SimpleNamespace
from . import standards as std, window_fillet as fillets
from .standards import BEARINGS
# Keep the existing gear constants and profile helpers available to scripted callers.
from .profiles import (EPS, Disc, Op, Part, Plan, Pad, polar, poly, regular, shift, capsule,
                       need, area, SOLID, SPOKES, SWEPT, LIGHT, HONEY, WEBS, HOLES,
                       SLOTS, ARC, PATTERNS, PLAIN, HEAD, NUT, RECESSES)
from .patterns import spread_grid, windows, pads as pad_circles, paths as mounting_paths

PART = "Gears and racks"
SINGLE, PAIR, STACK, MODULAR, RACK = TYPES = (
    "Single spur gear", "Gear pair", "Compound stack", "Bolt-together stack", "Rack and pinion")
STD, FLAT, HEAVY, CUSTOM = MODES = ("Standard", "Support-free", "Heavy duty", "Custom")
AUTO, NORMAL, COARSE, MANUAL = SYSTEMS = ("Match print mode", "Grid / 10", "Grid / 5", "Enter module")
COUNTS, RATIO = PAIR_MODES = ("Tooth counts", "Grid spaces + ratio")
SEPARATE, MESH = LAYOUTS = ("Separate for printing", "Meshed preview")
ROUND, HEX, SQUARE, DFLAT, KEY, SEAT, DUAL = CENTERS = (
    "Round through", "Hex through", "Square through", "D shaft", "Keyed shaft",
    "Top bearing seat", "Two bearing seats")
PRESET="Preset"
FINE,MEDIUM,BIG,STUB=FAMILIES=("Standard","Medium","Heavy","Stub")
CATALOG={FINE:(10,(20,40,60,80,100,120)),MEDIUM:(8,(32,48,64,80,96,112)),
         BIG:(5,tuple(range(20,91,10))),STUB:(10,(20,40,60,80,100,120))}
ANGLE=radians(20)
DEFAULTS=dict(source=CUSTOM,family=MEDIUM,rpm=60.,outer_line=std.X1C.outer,initial=std.X1C.first,stub=False,kind=SINGLE,mode=STD,system=AUTO,grid=std.PITCH,module=std.PITCH/10,backlash=.2,
              teeth=40,driver=20,mate=40,face=std.PITCH/2,face2=std.PITCH/2,face3=std.PITCH/2,
              stack1=60,stack2=40,stack3=20,stages=2,space1=0.,space2=0.,
              sizing=COUNTS,spaces=3,ratioA=2,ratioB=1,layout=SEPARATE,
              rack_teeth=16,rack_back=std.PITCH,rack_holes=1,rack_bore=std.M5,
              center=ROUND,bore=std.M5,flat=1.,key_w=2.,key_d=1.,
              bearing="625",bearing_id=5.,bearing_od=16.,bearing_w=5.,
              fit=std.SHAFT_ALLOWANCE,relief=0.,hub=0.,boss=0.,
              spacing='Custom spacing',align_spokes=False,bridge=3.,edge_allow=std.DEFAULT_BEVEL,rings=0,ring_target="Both",web=SOLID,windows=6,spoke=0.,rim=0.,web_angle=0.,window_fillet=fillets.DEFAULT,
              nozzle=std.X1C.nozzle,line=0.,layer=std.X1C.layer,wall=std.MIN_WALL,tip=.68,base=1.0,min_rim=2.,
              strict=0)
for i in ("1","2","3"):
    DEFAULTS.update({"steps"+i:int(i),"sweep"+i:30.,"size"+i:"Automatic","pattern"+i:HOLES,"qty"+i:4,
                     "pcd"+i:2*std.PITCH*int(i),"mount"+i:std.M5,
                     "rotate"+i:0.,"travel"+i:4.,"seat"+i:PLAIN,
                     "hardware"+i:std.HEAD_OD,"head"+i:std.HEAD_OD+std.HEAD_ALLOWANCE,"nut"+i:std.NUT_FLATS+std.NUT_ALLOWANCE,"depth"+i:1.5})

Tooth=namedtuple("Tooth","n rp rb rf ra half tip root")
Limits=namedtuple("Limits","line wall tip floor rim width strict")
def up(mm):
    from math import ceil
    return f'{ceil(mm*100-1e-8)/100:.2f}'


def live_od(opts):
    s=SimpleNamespace(**dict(DEFAULTS,**opts))
    m,_=limits(s)
    if s.kind==PAIR:
        counts=[s.driver,s.mate]
        if s.sizing==RATIO:
            counts=[round(2*s.spaces*s.grid*r/(m*(s.ratioA+s.ratioB))) for r in (s.ratioB,s.ratioA)]
        labels=['Driver','Driven']
    elif s.kind in (STACK,MODULAR):
        counts=[s.stack1,s.stack2,s.stack3][:s.stages]
        labels=[f'Stage {i+1}' for i in range(len(counts))]
    else:
        counts=[s.driver if s.kind==RACK else s.teeth]
        labels=['Pinion' if s.kind==RACK else 'Gear']
    stub=s.family==STUB if s.source==PRESET else s.stub
    return '    '.join(f'{label} OD {up(m*(n+(1.6 if stub else 2)))} mm' for label,n in zip(labels,counts))


def limits(s):
    need(s.mode in MODES and s.system in SYSTEMS,"Select a print mode and a tooth system.")
    need(s.grid>0 and s.nozzle>0 and s.line>=0,"Grid pitch and nozzle must be positive. Use 0 for automatic line width.")
    need(0<s.layer<=.8*s.nozzle+EPS,"Layer height must be positive and no more than 80% of nozzle size.")
    w=s.line or (1.125*s.nozzle)
    need(.8*s.nozzle<=w<=2*s.nozzle,"Check nozzle and line width. Use 0 for automatic width.")
    heavy=s.mode==HEAVY
    m=s.module if s.system==MANUAL else s.grid/(5 if s.system==COARSE or (s.system==AUTO and heavy) else 10)
    if s.source==PRESET:
        m=s.grid/CATALOG[s.family][0]
    need(.5<=m<=8,"Use a module from 0.5 to 8 mm.")
    need(.02*m<=s.backlash<.4*m,"Use pair backlash from 2% to under 40% of module.")
    if s.mode==CUSTOM:
        wall,tip,base,rim=s.wall,s.tip,s.base,s.min_rim
        need(min(wall,tip,rim)>=w-EPS and base>=s.layer-EPS,
             "Custom minimums require a full line of material and at least one floor layer.")
    else:
        wall=(6 if heavy else 3)*w
        tip=(3 if heavy else 1.5)*w
        base=max((8 if heavy else 4)*s.layer,(4 if heavy else 2)*w)
        rim=max(wall,(1.5 if heavy else 1.2)*m)
    width=max(base,(2.5 if heavy else 1.25)*m)
    return m,Limits(w,wall,tip,base,max(wall,rim),width,s.mode==FLAT or (s.mode==CUSTOM and s.strict))

def tooth(z,m,j,rules,stub=False):
    need(isinstance(z,int) and 18<=z<=120,"Use 18 to 120 teeth for the 20 degree gears.")
    rp=z*m/2
    rb,rf,ra=rp*cos(ANGLE),rp-(1.05 if stub else 1.25)*m,rp+(.8 if stub else 1)*m
    half=pi/(2*z)-j/(4*rp)+tan(ANGLE)-ANGLE
    def thick(r):
        t=sqrt(max(0,(r/rb)**2-1))
        return 2*r*sin(half-t+atan(t))
    tip=thick(ra)
    root=thick(rf)
    need(tip+EPS>=rules.tip,
         f"{z}T tip {tip:.2f} mm is below {rules.tip:.2f} mm. Use a coarser module or smaller nozzle.")
    need(root+EPS>=rules.tip,"Tooth root is too thin. Increase module.")
    return Tooth(z,rp,rb,rf,ra,half,tip,root)

def outline(t,phase=0):
    """Four circular interpolants per true involute flank, with a radial
    extension below the base circle. Small relieved corners for deep roots.
    The tip and root lands are concentric arcs.
    """
    pitch=tau/t.n
    tmin=sqrt(max(0,(t.rf/t.rb)**2-1))
    tmax=sqrt((t.ra/t.rb)**2-1)
    fillet=min(.12*(t.ra-t.rp),.82*(t.rb-t.rf))
    if fillet<.06:
        fillet=0.
    rad=sqrt(t.rf**2+2*t.rf*fillet)
    da=asin(fillet/(t.rf+fillet)) if fillet else 0.
    t0=t.half-(tmin-atan(tmin))
    atip=t.half-(tmax-atan(tmax))
    aroot=t0+da
    need(2*aroot<pitch-EPS and atip>0,"Invalid tooth profile.")
    def inv(q):
        return polar(t.rb*sqrt(1+q*q),t.half-(q-atan(q)))
    flank=[]
    if fillet:
        cen=polar(t.rf+fillet,aroot)
        v=aroot+pi/2+(pi/2-da)/2
        # Center to root is inward radial, center to flank is clockwise normal.
        mid=(cen[0]+fillet*cos(v+pi/2),cen[1]+fillet*sin(v+pi/2))
        # Shortest arc between inward radial and the negative tangent.
        v=pi+aroot+(pi/2-da)/2
        mid=(cen[0]+fillet*cos(v),cen[1]+fillet*sin(v))
        flank.append((polar(t.rf,aroot),mid,polar(rad,t0)))
    if t.rb-rad>0.002:
        flank.append((polar(rad,t0),None,inv(0)))
    for i in range(4):
        a=tmin+(tmax-tmin)*i/4
        c=tmin+(tmax-tmin)*(i+1)/4
        p=inv(a)
        if not i and not flank:
            p=polar(t.rf,aroot)
        flank.append((p,inv((a+c)/2),inv(c)))
    def flip(pt):
        return (pt[0],-pt[1]) if pt else None
    unit=[(flip(a),flip(b),flip(c)) for a,b,c in flank]
    unit.append((flip(flank[-1][2]),(t.ra,0),flank[-1][2]))
    unit.extend((c,b,a) for a,b,c in reversed(flank))
    unit.append((flank[0][0],polar(t.rf,pitch/2),polar(t.rf,pitch-aroot)))
    return [edge for i in range(t.n) for edge in shift(unit,angle=phase+i*pitch)]

def bore_profile(s,rules):
    need(s.center in CENTERS,"Select a shaft or bearing type.")
    seat=None
    if s.center in (SEAT,DUAL):
        if s.bearing==CUSTOM:
            inner,od,deep=s.bearing_id,s.bearing_od,s.bearing_w
        else:
            need(s.bearing in BEARINGS,"Unknown bearing.")
            inner,od,deep=BEARINGS[s.bearing]
        need(0<inner<od and deep>0 and abs(s.fit)<min(1.,od-inner),
             "Check bearing dimensions and diametral fit adjustment.")
        r=(od+s.fit)/2
        lip=max(1.,2*rules.line)
        d=s.relief or max(inner+1.,od-2.8)
        need(inner<d<=2*(r-lip)+EPS,
             f"Shoulder opening must exceed {inner:g} mm and leave a {lip:g} mm retaining lip.")
        return Disc(0,0,d/2),r,(r,deep,s.center==DUAL)
    d=s.bore
    need(d>0,"Use a positive axle bore or size across flats.")
    r=d/2
    if s.center==ROUND:
        return Disc(0,0,r),r,seat
    if s.center in (HEX,SQUARE):
        n=6 if s.center==HEX else 4
        maximum=r/cos(pi/n)
        return regular(n,maximum,pi/n),maximum,seat
    if s.center==DFLAT:
        need(0<s.flat<r,"Flat depth must be greater than zero and below the radius.")
        x=r-s.flat
        y=sqrt(r*r-x*x)
        a,b=(-r,0),(x,-y)
        c=(x,y)
        return [(a,(0,-r),b),(b,None,c),(c,(0,r),a)],r,seat
    need(0<s.key_w<d and s.key_d>0,"Use a keyway narrower than the bore with positive depth.")
    h=s.key_w/2
    x=sqrt(r*r-h*h)
    out=r+s.key_d
    a,b,c,e,f=(-r,0),(x,-h),(out,-h),(out,h),(x,h)
    return [(a,(0,-r),b),(b,None,c),(c,None,e),(e,None,f),(f,(0,r),a)],hypot(out,h),seat

def volume(part):
    # Account for cuts that remove the annulus around a previous through cut.
    return sum(o.depth*(sum(area(p) for p in o.loops)-o.overlap)*(1 if o.role!='cut' else -1)
               for o in part.ops)

def wheel(s,rules,stages,spaces,pads,name,phase,warn,last=True,spacer=0):
    # All windows and bolt circles pass through the smallest common disk.
    ops,tests=[],[]
    center,shaft,bearing=bore_profile(s,rules)
    hub=max(6.35,shaft+rules.wall,3*rules.wall) if not s.hub else s.hub/2
    need(hub>=shaft+rules.wall-EPS,
         f"Hub needs OD {2*(shaft+rules.wall):.2f} mm or larger. Set 0 for automatic.")
    need(s.boss>=0 and s.hub>=0,"Hub dimensions cannot be negative.")
    height=s.boss if last and not spacer else 0
    need(height==0 or height>=s.layer,"Hub extension must be at least a layer.")
    if spacer:
        bearing=None
    band=hub
    for pad in pads:
        guard=max(pad.keep,pad.radius+rules.wall)
        need(pad.reach-guard>=shaft-EPS,
             f"Circle {pad.index} crowds the center. In Circular mounting patterns increase the diameter from {2*pad.reach:.2f} to at least {up(2*(shaft+guard))} mm or select Standard grid.")
        if height:
            need(pad.reach-guard>=hub-EPS,
                 f"Circle {pad.index} is too close to the raised hub. Set Top extension to 0 mm or increase Ring {pad.index} circle diameter to at least {up(2*(hub+guard))} mm.")
        band=max(band,pad.reach+guard)
    rim=s.rim or rules.rim
    if s.web!=SOLID:
        need(rim>=rules.rim-EPS,f"Rim must be at least {rules.rim:.2f} mm. Use 0 for automatic.")
    need(s.web in WEBS,"Choose a web style.")
    core=band if spacer else min(t.rf for t,_ in stages)
    need(hub<=core+EPS,f"{name} needs a smaller hub or more teeth.")
    for p in pads:
        min_root=p.reach+max(p.keep,p.radius+(rules.wall if spacer else rules.rim))
        if core<min_root-EPS:
            m,_=limits(s)
            minimum=-floor(-(2*min_root/m+(2.1 if s.stub else 2.5))+EPS)
            sizes=CATALOG[s.family][1] if s.source==PRESET else range(18,121)
            first=next((n for n in sizes if n>=minimum),None)
            action=(f'Use at least {first} teeth on each affected gear or reduce the circle diameter.' if first
                    else 'Reduce mounting rows or choose a larger tooth size.')
            raise ValueError(f'{name}, circle {p.index} needs {up(2*min_root)} mm root diameter. Available {2*core:.2f} mm. {action}')
    if spacer:
        need(spacer>=rules.floor-EPS,f"Separate spacers must be at least {rules.floor:g} mm thick.")
        ops.append(Op("new","Spacer",0,spacer,[Disc(0,0,band)]))
        z=spacer
        zero=spacer
    else:
        z=0.
        for i,(t,width) in enumerate(stages):
            need(width+EPS>=rules.width,f"Gear width must be at least {rules.width:g} mm.")
            if i:
                gap=spaces[i-1]
                need(gap>=0,"The distance between stages cannot be negative.")
                if gap:
                    need(gap>=s.layer,"Stage separation must be at least one layer or zero.")
                    warn("Upper gear overhangs the connecting hub. Use a bolt-together stack to print flat.",True)
                    ops.append(Op("join","Connecting land",z,gap,[Disc(0,0,band)]))
                    z+=gap
                elif t.ra>stages[i-1][0].rf+EPS and t.n!=stages[i-1][0].n:
                    warn("An upper stage projects past the lower root. Choose a smaller upper gear or split the stack.",True)
            ops.append(Op("new" if not i else "join",f"{t.n}T face",z,width,[outline(t,phase)]))
            # Verify a tooth and a space in every stage of the actual solid.
            tests.append((*polar((t.rp+t.ra)/2,phase),z+width/2,True,"tooth"))
            tests.append((*polar((t.rp+t.ra)/2,phase+pi/t.n),z+width/2,False,"tooth space"))
            z+=width
        zero=z
        if height:
            ops.append(Op("join","Raised hub",z,height,[Disc(0,0,hub)]))
            z+=height
        if s.web!=SOLID:
            holes=windows(s,rules,band,core-rim,s.mount_notes,name if s.kind in (PAIR,MODULAR) else '')
            # Positive gaps between stages contain no web beyond the central land.
            # Subtract each stage separately so volume and topology are predictable.
            level=0.
            for i,(t,width) in enumerate(stages):
                if i:
                    level+=spaces[i-1]
                ops.append(Op("cut","Web windows",level,width,holes))
                if holes:
                    a=radians(s.web_angle)
                    if s.web==SWEPT:
                        a+=min(pi/s.windows*.42,.25)/2
                    tests.append((*polar((band+core-rim)/2,a),level+width/2,False,"window"))
                level+=width
    ops.append(Op("cut","Center",0,z,[center]))
    tests.append((0,0,z/2,False,"axle bore"))
    if bearing:
        r,depth,dual=bearing
        layers=2 if dual else 1
        need(z+EPS>=layers*depth+rules.floor,
             f"{name} needs {layers*depth+rules.floor:.2f} mm of center height. Add width or a hub extension.")
        if dual:
            warn("The lower bearing shoulder faces the bed. Use a top seat or separate parts.",True)
        for start in ([z-depth,0] if dual else [z-depth]):
            ops.append(Op("cut","Bearing seat",start,depth,[Disc(0,0,r)],area(center)))
            tests.append(((center.radius+r)/2,0,start+depth/2,False,"bearing counterbore"))
        tests.append(((center.radius+r)/2,0,(z/2 if dual else (z-depth)/2),True,"bearing shoulder"))
    if pads:
        loops=mounting_paths(s,pads,zero,tests,rules.wall)
        ops.append(Op("cut","Mounting circles",0,zero,loops))
        for i in ("1","2","3"):
            group=[p for p in pads if str(p.index)==i]
            seat=getattr(s,"seat"+i)
            if not group or spacer or not last or seat==PLAIN or getattr(s,"pattern"+i)!=HOLES:
                continue
            depth=getattr(s,"depth"+i)
            need(depth+rules.floor<=stages[-1][1]+EPS,
                 f"Ring {i} needs {depth+rules.floor:g} mm top gear width for this pocket.")
            pockets=[Disc(*p.pos,p.radius) if seat==HEAD else shift(regular(6,p.radius),*p.pos,p.angle)
                     for p in group]
            ops.append(Op("cut","Fastener recesses",zero-depth,depth,pockets,
                          sum(pi*p.hole**2 for p in group)))
    return Part(name,0,0,ops,tests)

def rack(s,rules,m):
    n=s.rack_teeth
    need(4<=n<=160,"Choose 4 to 160 rack teeth.")
    p=pi*m
    half=p/4-s.backlash/4
    add=m*(.8 if s.stub else 1.)
    toe=half-add*tan(ANGLE)
    foot=half+(add+.25*m)*tan(ANGLE)
    need(2*toe>=rules.tip-EPS and foot<p/2,"Rack tips are too thin. Choose a larger module.")
    back=s.rack_back
    need(back>=rules.wall and s.face2>=rules.width-EPS,f"Rack needs a {rules.wall:g} mm back and {rules.width:g} mm face or larger.")
    # Origin at the middle of the rack pitch line, tips toward +Y.
    l=n*p/2
    root=-add-.25*m
    pts=[(-l,root-back),(l,root-back),(l,root)]
    for i in reversed(range(n)):
        x=(i+.5)*p-l
        pts.extend([(x+foot,root),(x+toe,add),(x-toe,add),(x-foot,root)])
    pts.append((-l,root))
    ops=[Op("new","Rack",0,s.face2,[poly(pts)])]
    tests=[(l-p/2,m*.5,s.face2/2,True,"rack tooth")]
    if s.rack_holes:
        d=s.rack_bore
        safe=d/2+rules.wall
        need(0<d and 2*safe<=min(2*l,back)+EPS and 2*safe<=s.grid+EPS,
             "Rack mounting holes need more back width or grid spacing.")
        k=1+floor((2*l-2*safe)/s.grid)
        loops=[Disc((i-(k-1)/2)*s.grid,root-back/2,d/2) for i in range(k)]
        ops.append(Op("cut","Grid mounting holes",0,s.face2,loops))
        tests.extend((c.x,c.y,s.face2/2,False,"rack mounting hole") for c in loops)
    return Part(f"Rack {n}T",0,0,ops,tests)

def plan(settings=None):
    opts=dict(DEFAULTS)
    opts.update(settings or {})
    s=SimpleNamespace(**opts)
    need(all(isfinite(v) and abs(v)<1e6 for v in opts.values() if isinstance(v,(int,float))),
         "Check all numbers and dimensions.")
    need(s.kind in TYPES,"Select a gear type.")
    if s.source==PRESET:
        need(s.family in FAMILIES,"Choose a tooth family.")
        s.stub=s.family==STUB
    need(0<=s.rpm<=100000,"Enter a non-negative input speed.")
    m,rules=limits(s)
    if s.spoke==0:
        s.spoke=max(3.2,1.6*rules.wall)
    warnings=[]
    def warn(message,unsupported=False):
        if unsupported and rules.strict:
            raise ValueError("Support-free check. "+message)
        if message not in warnings:
            warnings.append(message)
    stack=s.kind in (STACK,MODULAR)
    pair=s.kind==PAIR
    if pair and s.sizing==RATIO:
        need(all(isinstance(v,int) and v>=1 for v in (s.spaces,s.ratioA,s.ratioB)),"Check the requested ratio and grid spacing.")
        total=2*s.spaces*s.grid/m
        exact=[total*r/(s.ratioA+s.ratioB) for r in (s.ratioB,s.ratioA)]
        sizes=[round(x) for x in exact]
        need(all(abs(a-b)<1e-6 and 18<=b<=120 for a,b in zip(exact,sizes)),
             f"That spacing and ratio need {exact[0]:.2f} and {exact[1]:.2f} teeth. Change spacing for whole counts from 18 to 120.")
    elif pair:
        sizes=[s.driver,s.mate]
    elif stack:
        need(s.stages in (2,3),"Choose two or three stages.")
        sizes=[s.stack1,s.stack2,s.stack3][:s.stages]
    else:
        sizes=[s.driver if s.kind==RACK else s.teeth]
    if s.source==PRESET:
        allowed=CATALOG[s.family][1]
        need(all(z in allowed for z in sizes),"Choose counts in "+s.family+" or switch to Custom.")
    ts=[tooth(z,m,s.backlash,rules,s.stub) for z in sizes]
    dims=list(zip(ts,[s.face,s.face2,s.face3]))
    if min(t.tip for t in ts)<s.initial:
        raise ValueError("First layer line exceeds a tooth tip. Choose a coarser family or review line width.")
    if min(t.tip for t in ts)<2*s.outer_line:
        warn(f"Tip below {2*s.outer_line:g} mm (2 outer lines). Try Medium or Stub.")
    elif min(t.tip for t in ts)<2*rules.line:
        warn("Tips under two line widths. Check the slicer.")
    need(s.kind!=MODULAR or s.rings>0,"A bolt-together stack needs a shared mounting circle.")
    _,center,_=bore_profile(s,rules)
    if s.boss: center=max(center,s.hub/2 if s.hub else max(6.35,center+rules.wall,3*rules.wall))
    moves=spread_grid(s,rules,center)
    pads=pad_circles(s,rules)
    s.mount_notes[:0]=moves
    parts=[]
    info=[]
    if pair:
        a,b=ts
        centers=a.rp+b.rp
        steps=centers/s.grid
        roll=lambda t:sqrt(t.ra**2-t.rb**2)
        contact=(roll(a)+roll(b)-centers*sin(ANGLE))/(pi*m*cos(ANGLE))
        need(contact>=1.1 and max(roll(a),roll(b))<centers*sin(ANGLE),
             "Insufficient tooth engagement for this pair.")
        if abs(steps-round(steps))>1e-6:
            warn("Off grid. Change teeth or use Grid spaces + ratio.")
        info.append(f"{a.n}T to {b.n}T, {b.n/a.n:g}:1. Axles {centers:g} mm ({steps:g} spaces). Opposite, {s.rpm*a.n/b.n:.2f} rpm. Contact ratio {contact:.2f}.")
        for i,t in enumerate(ts):
            include=s.ring_target=="Both" or (s.ring_target=="Driver" and not i) or (s.ring_target=="Driven" and i)
            phase=0 if not i else pi-pi/t.n
            item=wheel(s,rules,[dims[i]],[],pads if include else [],f"{'Driven' if i else 'Driver'} {t.n}T",phase,warn)
            parts.append(item._replace(x=0 if not i else centers if s.layout==MESH else a.ra+b.ra+6))
    elif s.kind==RACK:
        t=ts[0]
        phase=-pi/2+(pi/t.n if s.rack_teeth%2 else 0)
        gear=wheel(s,rules,dims,[],pads,f"Pinion {t.n}T",phase,warn)
        linear=rack(s,rules,m)
        parts=[gear._replace(y=t.rp if s.layout==MESH else t.ra+m+6),linear]
        info.append(f"Pinion {t.n}T. Rack {s.rack_teeth*pi*m:.2f} mm. Travel per turn {t.n*pi*m:.2f} mm.")
    elif s.kind==MODULAR:
        start=0
        for i,(t,width) in enumerate(dims):
            if i:
                space=[s.space1,s.space2][i-1]
                need(space>=0,"Spacer width cannot be negative.")
                if space:
                    disc=wheel(s,rules,[],[],pads,f"Spacer {i}",0,warn,last=False,spacer=space)
                    rd=disc.ops[0].loops[0].radius
                    parts.append(disc._replace(x=start+rd))
                    start+=2*rd+6
            gear=wheel(s,rules,[(t,width)],[],pads,f"Stage {i+1} {t.n}T",0,warn,last=i==len(dims)-1)
            parts.append(gear._replace(x=start+t.ra))
            start+=2*t.ra+6
        info.append(f"{len(parts)} separate bodies. Shared mounting pattern.")
    else:
        title="Compound" if stack else "Spur"
        title+=" "+" + ".join(str(n)+"T" for n in sizes)
        parts.append(wheel(s,rules,dims,[s.space1,s.space2],pads,title,0,warn))
    if (pair or s.kind==RACK) and s.layout==MESH:
        warn("Preview only. Select Separate for printing before slicing.")
    if s.kind==STACK and any(a==b and gap==0 for a,b,gap in zip(sizes,sizes[1:],[s.space1,s.space2])):
        warn("Matching adjacent tooth counts with no gap form one wider gear.")
    if stack:
        total=sum(width for t,width in dims)+sum([s.space1,s.space2][:len(dims)-1])+s.boss
        info.append(f"Stack height {total:g} mm.")
    if s.center in (SEAT,DUAL):
        profile,unused,seat=bore_profile(s,rules)
        info.append(f"Seat Ø{2*seat[0]:g} x {seat[1]:g}, shoulder ID {profile.radius*2:g} mm.")
    if s.kind==RACK:
        info.append(f"Rack speed {s.rpm*t.n*pi*m/60:.2f} mm/s.")
    if s.kind==STACK or s.kind==MODULAR:
        info.append(f"Coaxial, same direction at {s.rpm:g} rpm.")
    info.append("Pitch Ø "+" / ".join(f"{t.rp*2:g}" for t in ts)+".")
    info.append("OD "+" / ".join(up(t.ra*2) for t in ts)+" mm.")
    info.extend(s.mount_notes)
    info.append(f"Module {m:g}. Min tip {min(t.tip for t in ts):.2f} mm. Wall limit {rules.wall:.2f} mm.")
    if s.web!=SOLID:
        info.append(f"Spokes {s.spoke:g} mm. Rim {s.rim or rules.rim:g} mm.")
    if s.mode==HEAVY:
        info.append("Use this module on both gears.")
    if max(s.layer,getattr(s,'first_height',s.layer))>min(width for t,width in dims)+EPS:
        raise ValueError("Each gear needs at least one print layer.")
    if s.mode==CUSTOM and s.strict:
        info.append("Flat-print rules on.")
    return Plan(parts,' '.join(info),warnings,m,rules,sizes)

def inspect(part,inside):
    for x,y,z,expected,label in part.probes:
        if bool(inside((x,y,z)))!=expected:
            raise RuntimeError(part.name+" failed the "+label+" check.")

def compatible(layout,settings):
    """Exactly on-grid mates that also fit this printer profile, per stage."""
    s=SimpleNamespace(**{**DEFAULTS,**settings})
    m=layout.module
    stub=(s.family==STUB if s.source==PRESET else s.stub)
    choices=CATALOG[s.family][1] if s.source==PRESET else range(18,121)
    rows=[]
    for n in layout.counts:
        data=[]
        a=tooth(n,m,s.backlash,layout.rules,stub)
        for z in choices:
            steps=(z+n)*m/(2*s.grid)
            if abs(steps-round(steps))>1e-6:
                continue
            try:
                b=tooth(z,m,s.backlash,layout.rules,stub)
            except ValueError:
                continue
            roll=lambda t:sqrt(t.ra**2-t.rb**2)
            if (roll(a)+roll(b)-(a.rp+b.rp)*sin(ANGLE))<1.1*pi*m*cos(ANGLE):
                continue
            if max(roll(a),roll(b))>=(a.rp+b.rp)*sin(ANGLE):continue
            if b.tip<s.initial or 2*b.ra>settings.get('bed_limit',float('inf'))+EPS:continue
            data.append((z,round(steps)))
        rows.append((n,data))
    return rows
