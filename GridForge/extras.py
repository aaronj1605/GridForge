"""Grid accessories. Coordinates are in mm. XZ sections extrude in +Y, YZ in +X."""
from math import pi, tau, sqrt, hypot, ceil, atan2
from . import timing, bearings, running, patterns, structures as frames
from types import SimpleNamespace
from .rotary import disk, pulley, UPPER, BOTH, SQUARE, FLARES
from . import standards as std
from .standards import BEARINGS
from .profiles import Disc, Sections, polar, poly, capsule, need

CHANNEL,CCHANNEL,STEP,ANGLE,GUSSET,PLATE,FLANGE,COLLAR,COUPLER,PULLEY,GT2,CRANK,MOTOR,WHEEL=TYPES=(
    'U-channel','C-channel','Z-bracket','Adjustable-angle bracket','Gusset plate','Circular plate',
    'Bearing Mount','Shaft collar','Axle coupling','Pulley',timing.PART,'Crank arm',
    'Motor mount','Wheel and Tire')
BOX=frames.ui.BOX
TYPES=(CHANNEL,CCHANNEL,STEP,BOX)+tuple(k for k in TYPES[3:] if k!=CRANK)
FOLLOW,CUSTOM_SHAFT,EXACT=('Use M5 fit','Custom shaft','Exact bore')
SHAFTS=(FOLLOW,CUSTOM_SHAFT,EXACT)+running.SIZES
PIN,GRID,THROW=ARMS=('End pin','Grid holes','Custom radius')
from . import motor_mount as motor
from .motor_mount import STEPPER, SERVO, DC, GENERIC, MOUNTS, STEPPERS, SERVOS, MOTORS
DEFAULTS=dict(head_od=std.HEAD_OD,length=5,span=3,rise=2,lip=4.,outside=63.5,qty=8,pcd=38.1,seat='625',
    seat_fit=std.SHAFT_ALLOWANCE,bearing_id=8.,bearing_od=22.,bearing_width=7.,shoulder=0.,
    shaft=FOLLOW,shaft_diameter=8.,shaft_fit=std.SHAFT_ALLOWANCE,axle=std.M5,drum=38.1,belt=9.,flare=UPPER,
    flange_rise=2.,gusset_radius=2.,arm=PIN,throw=25.4,
    mount=STEPPER,stepper=next(iter(STEPPERS)),servo=next(iter(SERVOS)),dc=next(iter(MOTORS)),
    mount_drill=0.,ear_span=0.,bolt_span=31.,boss_hole=22.5,wheel_od=50.8,tread=5.,
    tyre_fit=.1,band=std.PITCH,split=1.2,shaft_len=0.)
FIELDS={
    'arm':('Crank pattern',ARMS),'throw':('Crank radius','mm'),
    'length':('Length in pitches', (2,40)), 'span':('Width in pitches',(2,12)),
    'gusset_radius':('Fillet radius (0 off)','mm'),
    'rise':('Height in pitches',(2,12)), 'lip':('Return lip','mm'),
    'outside':('Disk OD','mm'),
    'seat':('Bearing',tuple(BEARINGS)+('Custom',)),
    'bearing_id':('Bearing ID','mm'),'bearing_od':('Bearing OD','mm'),'bearing_width':('Bearing width','mm'),
    'seat_fit':('Seat OD adjustment','mm'),'shoulder':('Rear opening (0 auto)','mm'),
    'shaft':('Shaft sizing',SHAFTS),'shaft_diameter':('Shaft diameter','mm'),
    'shaft_fit':('Bore adjustment','mm'),'axle':('Finished bore','mm'),
    'drum':('Belt surface OD','mm'),'belt':('Flat belt width','mm'),
    'flare':('Flange taper',FLARES),'flange_rise':('Flange radial rise','mm'),
    'mount':('Mount type',MOUNTS),'stepper':('Stepper frame',tuple(STEPPERS)),
    'servo':('Servo model',tuple(SERVOS)),'dc':('Motor model',tuple(MOTORS)),
    'ear_span':('Ear centers (0 auto)','mm'),'bolt_span':('Motor bolt square','mm'),
    'boss_hole':('Pilot opening','mm'),'mount_drill':('Screw hole (0 auto)','mm'),
    **motor.FIELDS,
    'wheel_od':('Wheel OD','mm'),'tread':('Tire radial wall','mm'),'tyre_fit':('Tire ID adjustment','mm'),
    'band':('Wheel / tire width','mm'),'split':('Clamp slit','mm'),'shaft_len':('Length (0 auto)','mm')}
KEYS={
 CHANNEL:'length span rise',CCHANNEL:'length span rise lip',STEP:'length rise',ANGLE:'length',
 GUSSET:'span gusset_radius',PLATE:'outside groove',FLANGE:'seat seat_fit shoulder',COLLAR:'shaft split shaft_len',
 COUPLER:'shaft split shaft_len',PULLEY:'shaft drum belt flare flange_rise',GT2:'',
 CRANK:'shaft arm',MOTOR:'mount mount_drill',WHEEL:'make_wheel make_tire wheel_od band lock lips'}
DEFAULTS.update(motor.DEFAULTS)
DEFAULTS.update({k:v[2] for k,v in bearings.STANDALONE.items()})
FIELDS.update({k:v[:2] for k,v in bearings.STANDALONE.items()})
ADDED={**frames.EXTRA,**running.FIELDS,
    'disk_rows':('Mounting rows',(0,3),1),
    'groove':('V-groove','bool',False),'slope':('Side angle from flat (°)',(20,80),45),
    'groove_cut':('Groove depth (0 auto)','mm',0.),'land':('Flat bottom width','mm',0.),
    'rim_min':('Minimum lip per side','mm',.9),
    'pulley_center':('Center type',('Round','D shaft','Square shaft','Hex shaft','Bearing seat'),'Round'),
    'pulley_flat':('D flat depth','mm',.5),
    'dual':('Seats on both faces','bool',False),'seat_depth':('Seat depth (0 auto)','mm',0.),
    'hub_length':('Top hub height (0 off)','mm',0.),'hub_od':('Hub OD (0 auto)','mm',0.),
    'arm_grid':('Mount spacing',patterns.MODES,patterns.GRID),
}
for key,items in ADDED.items():
    DEFAULTS[key]=items[2];FIELDS[key]=items[:2]
# Keep the two independent output switches at the front of the wheel fields.
first=('make_wheel','make_tire','wheel_od','band','tread','lock','lock_shape','lock_n','lock_depth','lock_fit','tyre_fit','lips')
FIELDS={**{k:FIELDS[k] for k in first},**FIELDS}
DEFAULTS.update(timing.DEFAULTS)
FIELDS.update(timing.FIELDS)
for key,items in patterns.FIELDS.items():
    DEFAULTS[key]=items[2];FIELDS[key]=items[:2]
priority=('beam_type','arm','direct_sizes','end_a','match_ends','end_b','end_fit','pulley_center',
          'shaft','shaft_now','shaft_diameter','axle','shaft_fit','second','shaft_next','second_od','second_fit',
          'seat','bearing_id','bearing_od','bearing_width','seat_fit','seat_depth','shoulder','dual',
          'angle_size','gusset_shape','ap_out','j_config','j_wall','j_inner','j_mate','j_fit','length','span','rise','box_square','j_length',
          'j_lock','j_where','j_direction','j_column','j_row','j_shape','j_units','j_radius_steps','j_radius',
          'j_start','j_end','j_tracks','j_side','j_tips','j_pivot','j_bore','j_gap','j_swing',
          'j_bottom_wall','j_open_wall','j_open_end_wall','j_bottom_outer','j_open_outer','j_open_end_outer',
          'j_bottom_inner','j_open_inner','j_open_end_inner','j_offset','j_steps','j_mm','j_view','j_pose',
          'j_far_outer','j_far_inner','j_other','spacer_layout','sp_grid','sp_rows','sp_hub')
FIELDS={**{k:FIELDS[k] for k in priority},**FIELDS}

def active_fields(kind,values):
    cfg={**DEFAULTS,**values}
    if kind==frames.geo.PLATE:return frames.hinge.tips.fields(cfg)
    if kind==GT2:
        mode=cfg['gt_make']
        keys=timing.active(cfg)
        if mode not in (timing.BELT,timing.JIG):keys.add('tuning')
        if mode not in (timing.BELT,timing.JIG,timing.KIT):keys.update(patterns.fields(cfg,mode in timing.DRIVES))
        return keys
    if kind==frames.geo.BEAM:
        return {'beam_type'} | (active_fields(CRANK,cfg) if cfg['beam_type']==frames.ui.BEAM_TYPES[1] else set())
    if kind==frames.geo.SPACER or kind in (*frames.BENT,ANGLE,GUSSET,BOX):
        return frames.fields(kind,cfg,set(KEYS.get(kind,'').split()))
    keys=set(KEYS[kind].split())
    if kind in (COLLAR,COUPLER):keys=running.active(cfg,kind==COUPLER)
    if kind==COUPLER:
        keys.add('direct_sizes')
        if cfg['direct_sizes']:
            keys.difference_update(('second','second_fit','second_od','shaft'))
            keys.update(('end_a','end_fit','match_ends'))
            if not cfg['match_ends']:keys.add('end_b')
    if kind==PLATE and cfg['groove']:keys.update(('slope','groove_cut','land','rim_min'))
    if kind==WHEEL:
        if cfg['make_wheel']:keys.add('shaft')
        else:keys.discard('lips')
        if cfg['make_tire']:keys.add('tread')
        if cfg['lock']:keys.update(('lock_shape','lock_n','lock_depth','lock_fit'))
        elif cfg['make_tire'] or cfg['lips']!=running.LIPS[0]:keys.add('tyre_fit')
    if kind in (PLATE,PULLEY) or (kind==WHEEL and cfg['make_wheel']):keys.update(patterns.fields(cfg))
    if kind in (PULLEY,PLATE) or (kind==WHEEL and cfg['make_wheel']):
        keys.update(('shaft','pulley_center'))
        if kind==PULLEY:keys.update(('hub_length','hub_od','tuning'))
        if cfg['pulley_center']==timing.SEAT:
            keys.discard('shaft')
            keys.update(('seat','seat_fit','seat_depth','shoulder','dual'))
            if cfg['seat']=='Custom':keys.update(('bearing_id','bearing_od','bearing_width'))
        if cfg['pulley_center']==timing.FLAT:keys.add('pulley_flat')
    if 'shaft' in keys:
        if cfg['shaft']==CUSTOM_SHAFT:keys.update(('shaft_diameter','shaft_fit'))
        if cfg['shaft']==EXACT:keys.add('axle')
        if cfg['shaft'] in running.SIZES:keys.add('shaft_fit')
    if kind in (COLLAR,COUPLER) and 'shaft' in keys:
        if cfg['shaft'] not in (CUSTOM_SHAFT,EXACT):keys.add('shaft_now')
        if kind==COUPLER and cfg['second'] not in (CUSTOM_SHAFT,EXACT):keys.add('shaft_next')
    if kind==FLANGE:
        keys=bearings.fields(cfg)
        if cfg['housing']!=bearings.BARE:
            keys.add('arm_grid')
            if cfg['arm_grid']==patterns.GRID:keys.difference_update(('mount_pitch','reach'))
        return keys
    if kind==CRANK:
        keys.update(('beam_w','arm_brg','pin_d'))
        if cfg['arm_brg']!='None':keys.update(frames.ui.seat_fields(cfg))
        keys.add('throw' if cfg['arm']==THROW else 'length')
    if kind==MOTOR:
        keys.update(motor.fields(cfg))
        keys.update({STEPPER:['stepper'],SERVO:['servo','ear_span'],DC:['dc'],
                     GENERIC:['bolt_span','boss_hole']}[cfg['mount']])
    return keys

def gusset_outline(a,fillet,points,keep,vertices=None):
    vs=vertices or [(0.,0.),(a,0.),(0.,a)]
    if not fillet:return poly(vs)
    need(.2<=fillet and (vertices or fillet<a/(2+sqrt(2))-.05),'Reduce the gusset fillet or use 0 for square corners.')
    arcs=[]
    for i,(x,y) in enumerate(vs):
        def unit(j):
            u,v=vs[j%3]
            m=hypot(u-x,v-y)
            return (u-x)/m,(v-y)/m
        u,v=unit(i-1),unit(i+1)
        dot=u[0]*v[0]+u[1]*v[1]
        tangent=fillet*sqrt((1+dot)/(1-dot))
        scale=fillet/sqrt(1-dot*dot)
        cx,cy=x+scale*(u[0]+v[0]),y+scale*(u[1]+v[1])
        k=fillet/hypot(x-cx,y-cy)
        start=(x+tangent*u[0],y+tangent*u[1])
        end=(x+tangent*v[0],y+tangent*v[1])
        arcs.append((start,(cx+k*(x-cx),cy+k*(y-cy)),end))
        # In the angular sector of a fillet the intact wall is bounded by the arc.
        lo=atan2(start[1]-cy,start[0]-cx)
        sweep=(atan2(end[1]-cy,end[0]-cx)-lo)%tau
        for X,Y in points:
            if (atan2(Y-cy,X-cx)-lo)%tau<=sweep+1e-9:
                need(hypot(X-cx,Y-cy)+keep<=fillet+1e-8,
                     'The fillet reaches a bolt hole. Reduce its radius or the hole diameter.')
    path=[]
    for i,arc in enumerate(arcs):path.extend((arc,(arc[2],None,arcs[(i+1)%3][0])))
    return path

def rect(x,y,w,h):
    return poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h)])

def arcslot(R,r):
    k=sqrt(.5)
    a,b,c,d=(R+r,0),(0,R+r),(0,R-r),(R-r,0)
    return [(a,((R+r)*k,(R+r)*k),b),(b,(-r,R),c),(c,((R-r)*k,(R-r)*k),d),(d,(R,-r),a)]

def _options(kind,settings):
    settings=patterns.separate_arc_input(settings)
    if kind in (WHEEL,PLATE) and 'qty' in settings and 'circles' not in settings:
        settings=dict(settings,circles=int(bool(settings['qty'])),ring_qty1=settings['qty'],ring_pcd1=settings.get('pcd',38.1),spacing=patterns.CUSTOM)
    if kind==FLANGE and 'arm_grid' not in settings and any(k in settings for k in ('arms','rotation','circle_count','mount_pitch','reach')):
        settings=dict(settings,arm_grid=patterns.CUSTOM)
    if kind in frames.hinge.PROFILES:
        settings=dict(settings)
        frames.hinge.normalize(settings)
    s=SimpleNamespace(**{**DEFAULTS,**settings})
    if 'circles' not in settings and (kind==PLATE or kind==WHEEL and s.make_wheel):s.circles=1
    if kind==MOTOR and s.mp_t:
        s.thickness=s.mp_t
    p,d,t=s.pitch,s.bore,s.thickness
    if kind==WHEEL:
        if s.make_wheel and s.circles:
            need(p>0 and d>=1,"Check mounting pitch and hole diameter.")
    else:
        need(p>d+3 and d>=1 and t>=1,"Increase pitch or wall thickness, or reduce the hole diameter.")
    active=active_fields(kind,vars(s))
    for key in active:
        typ=FIELDS[key][1]
        val=getattr(s,key)
        if typ=='mm':
            lower=-1000 if key in ('seat_fit','shaft_fit','second_fit','tyre_fit','end_fit') else (0 if key in motor.ZERO or key in frames.ui.ZERO or key.startswith('ring_travel') or key in
                ('mate_a','mate_b','brace_web','window_fillet','clamp_width','lock_fit','tap','land','seat_depth','hub_length','hub_od','groove_cut','reach','arm_length','mount_pitch','mount_radius','shaft_len','gusset_radius','mount_drill','ear_span','shoulder') else .05)
            need(lower<=val<=1000,'Check '+FIELDS[key][0]+'.')
        elif typ=='text':need(isinstance(val,str),'Check the positions entered.')
        elif typ=='bool':need(isinstance(val,bool),'Check '+FIELDS[key][0]+'.')
        elif isinstance(typ[0],int):
            need(typ[0]<=val<=typ[1],'Check '+FIELDS[key][0]+'.')
        else:need(val in typ,'Select '+FIELDS[key][0]+'.')
    if 'shaft' in active:
        if s.shaft in running.SIZES:s.shaft_diameter=float(s.shaft.split()[0])
        if s.shaft==CUSTOM_SHAFT or s.shaft in running.SIZES:
            need(abs(s.shaft_fit)<=.6,'Use a diametral shaft adjustment from -0.6 to +0.6 mm.')
            s.axle=s.shaft_diameter+s.shaft_fit
        elif s.shaft==FOLLOW and ('shaft' in settings or 'axle' not in settings):
            s.axle=d
        need(1<=s.axle<=1000,'The finished shaft bore must be at least 1 mm.')
    if kind==COUPLER and s.direct_sizes:
        need(abs(s.end_fit)<=.6,'Set Bore adjustment between -0.6 and +0.6 mm.')
        s.axle=s.end_a+s.end_fit
        s.second=EXACT
        s.second_od=(s.end_a if s.match_ends else s.end_b)+s.end_fit
        need(1<=min(s.axle,s.second_od) and max(s.axle,s.second_od)<=1000,
             'Use finished shaft diameters between 1 and 1000 mm.')
    return s, active


def _channel(s, job):
    p,d,t = s.pitch,s.bore,s.thickness
    L,W,H = p*s.length,p*s.span,p*s.rise
    rows = [(i+.5)*p for i in range(s.length)]
    lip=s.lip if job.kind==CCHANNEL else 0
    W+=2*t
    H+=t+(t if lip else 0)
    need(2*(lip+t)+d+2<W,"Insufficient clearance for channel holes or lips.")
    points=[(0,0),(W,0),(W,H)]
    if lip:
        points.extend([(W-t-lip,H),(W-t-lip,H-t),(W-t,H-t)])
    else:points.append((W-t,H))
    points.extend([(W-t,t),(t,t)])
    if lip:
        points.extend([(t,H-t),(t+lip,H-t),(t+lip,H)])
        job.notes.append("Return lips may need support.")
    else:points.append((t,H))
    points.append((0,H))
    job.stock(poly(points),L,'XZ')
    job.holes([(t+(j+.5)*p,y) for y in rows for j in range(s.span)],0,t)
    walls=[(y,t+(j+.5)*p) for y in rows for j in range(s.rise)]
    if getattr(s,'force_faces',False):
        # Keep the original pattern, but allow the walls to have different profiles.
        for offset in (0,W-t):job.holes(walls,offset,t,'YZ')
    else:job.holes(walls,0,W,'YZ')
    job.notes.append("Check inside fastener clearance next to the walls.")


def _step(s, job):
    p,r,t = s.pitch,s.bore/2,s.thickness
    L,H = p*s.length,p*s.rise
    rows = [(i+.5)*p for i in range(s.length)]
    a=p+t+p/2
    need(t*2<H and t+r+.1<p/2,"Wall too thick for the step.")
    job.stock(poly([(0,0),(p+t,0),(p+t,H-t),(2*p+t,H-t),(2*p+t,H),(p,H),(p,t),(0,t)]),L,'XZ')
    if getattr(s,'force_faces',False):
        for x,offset in ((p/2,0),(a,H-t)):
            job.holes([(x,y) for y in rows],offset,t)
    else:job.holes([(x,y) for y in rows for x in (p/2,a)],0,H)
    job.holes([(y,j*p) for j in range(1,s.rise) for y in rows],p,t,'YZ')


def _angle(s, job):
    p,r,t = s.pitch,s.bore/2,s.thickness
    L = p*s.length
    need(s.length>=4,"Use four or more positions on the arm.")
    outer=2.5*p
    a,b=(outer,0),(0,outer)
    top=poly([(-p/2,-1.5*p),(outer,-1.5*p),a,b,(-p/2,outer)])
    top[2]=(a,polar(outer,pi/4),b)
    job.stock(top,t)
    job.holes([(0,0)]+[(j*p,-p) for j in range(3)],0,t)
    job.add('Arc slot',[arcslot(2*p,r)],0,t)
    job.finish('Quadrant')
    job.stock(capsule(0,L-p,p/2),t)
    job.holes([(i*p,0) for i in range(s.length)],0,t)
    job.finish('Pivot arm',0,-2.5*p)
    job.notes.append("Attach arm hole 1 at the pivot. Hole 3 locks to the 90 degree slot.")


def _gusset(s, job):
    p,r,t = s.pitch,s.bore/2,s.thickness
    need((p*.5)/sqrt(2)>r+.9,"Hole too close to diagonal.")
    a=(s.span+.5)*p
    pts=[((i+.5)*p,(j+.5)*p) for i in range(s.span) for j in range(s.span-i)]
    job.stock(gusset_outline(a,s.gusset_radius,pts,r+.9),t)
    job.holes(pts,0,t)
    job.notes.append(f'{len(pts)} holes. Corner radius {s.gusset_radius:g} mm.')


def _crank(s, job):
    frames.moving.crank(s,job)

_BUILDERS = {
    CHANNEL: _channel, CCHANNEL: _channel, STEP: _step, ANGLE: _angle,
    GUSSET: _gusset, PLATE: disk, PULLEY: pulley, CRANK: _crank, MOTOR: motor.build,
}


def plan(kind, settings):
    if kind == GT2:
        return timing.plan(settings)
    if kind not in TYPES and kind!=CRANK:
        raise ValueError('Unknown accessory.')
    s, active = _options(kind, settings)
    if kind == FLANGE:
        return bearings.standalone(s)
    if kind in (COLLAR, COUPLER):
        return running.clamp(s, kind == COUPLER)
    if kind == WHEEL:
        return running.wheels(s)
    job = Sections(kind, s.bore/2)
    if 'shaft' in active:
        job.notes.append(f'Bore Ø{s.axle:g} mm.')
    if not frames.build(s,job,gusset_outline):
        _BUILDERS[kind](s, job)
    return job.plan()
