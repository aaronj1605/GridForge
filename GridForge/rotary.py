"""Flat-belt pulleys and circular plates with optional mounting rows."""
from math import cos, pi, radians, sqrt, tan

from . import bearings, patterns, standards as std, timing
from .profiles import Disc, need, regular, Section

UPPER,BOTH,SQUARE=FLARES=('45° upper flange','45° both flanges','Square flanges')


def center_profile(s,notes):
    spec=None
    mode=s.pulley_center
    bound=s.axle/2
    center=Disc(0,0,bound)
    if mode==timing.SEAT:
        spec=bearings.seat(dict(vars(s),wall=3.))
        bound=spec.radius
        center=Disc(0,0,spec.rear)
    elif mode in (timing.SQ,timing.HEX):
        sides=4 if mode==timing.SQ else 6
        bound/=cos(pi/sides)
        center=regular(sides,bound,pi/sides)
        notes[:]=[f'{s.axle:g} mm across flats.']
    elif mode==timing.FLAT:
        need(0<s.pulley_flat<bound,'Reduce D flat depth.')
        x=bound-s.pulley_flat
        y=sqrt(bound**2-x*x)
        center=[((-bound,0),(0,-bound),(x,-y)),((x,-y),None,(x,y)),((x,y),(0,bound),(-bound,0))]
    return center,bound,spec


def cut_center(s,ops,total,notes,profile=None):
    center,bound,spec=profile or center_profile(s,notes)
    ops.append(Section('cut','Center',0,total,[center]))
    if spec:
        deep=s.seat_depth or spec.depth
        required=deep*(2 if s.dual else 1)+1.2
        need(deep>=1,'Set Seat depth to at least 1 mm or 0 for automatic depth.')
        need(total>=required-1e-7,f'Bearing seat needs {required:g} mm total thickness. Increase stock, wheel width or pulley width, or reduce seat depth.')
        ops.append(Section('cut','Seat',total-deep,deep,[Disc(0,0,bound)]))
        if s.dual:
            ops.append(Section('cut','Seat',0,deep,[Disc(0,0,bound)]))
            notes.append('Lower bearing shoulder may need supports.')
        notes.append(f'Seat Ø{2*bound:g} x {deep:g} mm.')
    return bound


def disk(s, job):
    profile=center_profile(s,job.notes)
    r,t=profile[1],s.thickness
    radius=s.outside/2
    usable=radius
    need(radius>r+1.5 and t>=1.5,'Increase disk diameter or thickness.')
    if s.groove:
        rise=tan(radians(s.slope))
        bevel=getattr(s,'outer_bevel',std.DEFAULT_BEVEL)
        need(s.rim_min>=max(.6,bevel+.3),'Increase lip thickness or reduce the outside bevel.')
        limit=min((t-2*s.rim_min-s.land)/(2*rise),radius-r-std.MIN_WALL)
        depth=s.groove_cut or limit
        need(.15<=depth<=limit+1e-7,f'Increase stock thickness or reduce groove depth. Available {max(0,limit):.3f} mm.')
        run=depth*rise
        lip=(t-2*run-s.land)/2
        usable=radius-depth
        job.stock(Disc(0,0,radius),lip)
        job.add('Lower groove',[Disc(0,0,radius)],lip,run,role='join',end_radius=usable)
        if s.land:job.add('Groove floor',[Disc(0,0,usable)],lip+run,s.land,role='join')
        job.add('Upper groove',[Disc(0,0,usable)],lip+run+s.land,run,role='join',end_radius=radius)
        job.add('Top lip',[Disc(0,0,radius)],t-lip,lip,role='join')
        job.probes.extend([(radius-depth/2,0,t/2,False,'groove'),(usable-.1,0,t/2,True,'groove wall')])
        job.notes.append(f'V-groove {depth:.3f} deep, {t-2*lip:.3f} wide. Lips {lip:.3f} mm.')
        if s.slope<45:job.notes.append('Shallow slope. Check for supports.')
    else:job.stock(Disc(0,0,radius),t)
    # Keep the plate and its mounting cuts at stock thickness. Only the
    # central housing needs enough depth for a seat and its rear shoulder.
    total=t
    seat=profile[2]
    if seat:
        required=(s.seat_depth or seat.depth)*(2 if s.dual else 1)+1.2
        if required>t+1e-7:
            total=required
            r=min(seat.boss,usable-.5)
            need(r-seat.radius>=std.MIN_WALL,'Increase disk diameter or reduce groove depth to leave room for the bearing lip.')
            job.add('Raised hub',[Disc(0,0,r)],t,total-t,role='join')
            job.notes.append(f'Bearing lip Ø{2*r:g} × {total-t:g} mm. Plate {t:g} mm, center {total:g} mm.')
            job.probes.append(((r+seat.radius)/2,0,(total+t)/2,True,'bearing lip'))
    cut_center(s,job.ops,total,job.notes,profile)
    patterns.machine(s,job.ops,job.probes,job.notes,r,usable,0,t)


def pulley(s, job):
    t = s.thickness
    radius=s.drum/2
    profile=center_profile(s,job.notes)
    bound=profile[1]
    need(radius>=bound+std.MIN_WALL and s.belt>1,"Increase the belt diameter or track width.")
    flange=max(1.6,t/2)
    rise=s.flange_rise
    need(.5<=rise<=radius,'Use a flange rise of at least 0.5 mm and at most the drum radius.')
    lip=radius+rise
    job.stock(Disc(0,0,lip),flange)
    z=flange
    def ramp(label,start,end,z):
        job.add(label,[Disc(0,0,start)],z,rise,role='join',end_radius=end)
        job.probes.extend([(radius+q*rise,0,z+rise/2,q<.5,label) for q in (.25,.75)])
        return z+rise
    if s.flare==BOTH:z=ramp('Lower taper',lip,radius,z)
    job.add('Track',[Disc(0,0,radius)],z,s.belt,role='join')
    job.probes.extend([(radius+q*rise,0,z+s.belt/2,q<0,'belt track') for q in (-.1,.1)])
    z+=s.belt
    if s.flare!=SQUARE:z=ramp('Upper taper',radius,lip,z)
    job.add('Flange',[Disc(0,0,lip)],z,flange,role='join')
    total=z+flange+s.hub_length
    protect=bound
    if s.hub_length:
        protect=s.hub_od/2 or bound+2
        need(bound+std.MIN_WALL<=protect<=radius,'Check hub wall and OD against the belt track.')
        job.add('Raised hub',[Disc(0,0,protect)],z+flange,s.hub_length,role='join')
    cut_center(s,job.ops,total,job.notes,profile)
    patterns.machine(s,job.ops,job.probes,job.notes,protect,radius,0,z+flange)
    job.notes.append(f'Flat track {s.belt:g} mm. Total width {total:g} mm. '+
                 ('Square upper lip may need support.' if s.flare==SQUARE else 'Print lower flange on the bed, shaft vertical.'))
