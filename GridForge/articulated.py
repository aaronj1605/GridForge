"""Adjustable channel walls and nested pivots. Lengths in mm, angles in degrees from straight."""
from dataclasses import dataclass, replace
from math import pi, radians, sin, cos, tan, ceil, floor, hypot, sqrt
from . import end_slots as tips, standards as std, patterns, bearings, supports, moving
from .profiles import Disc, need, shift

U, C, BOX = PROFILES = ('U-channel', 'C-channel', 'Box channel')
STD, PAIR, OUTER, INNER = CONFIGS = ('Standard', 'Complete pivot assembly', 'Outer pivot', 'Inner pivot')
ADJUST, FREE, FIXED, INDEX = LOCKS = ('Adjustable arc', 'Free pivot', 'Fixed angle', 'Indexed holes')
BORE, CUSTOM, BEARING = PIVOTS = ('Use M5 fit', 'Custom bore', 'Bearing')
AUTO, GRID, MM = OFFSETS = ('Automatic', 'Grid steps', 'Millimeters')
PLAIN = 'Plain'
ORIGINAL, FLUSH, CUSTOM_LENGTH, SWEEP = INNER_FITS = ('Standard', 'Rounded flush', 'Rounded custom length', 'Rounded 180°')
FULL, CLEAR, AT_PIVOT, OPPOSITE, BOTH_GAPS = BOTTOMS = (
    'Full length', 'Automatic clearance', 'Gap at pivot', 'Gap opposite pivot', 'Open both ends')
TRIMS = 'Use web trims'
GAPPED = (AT_PIVOT, OPPOSITE, BOTH_GAPS)
TIPS = ('Rectangular','Rounded start','Rounded end','Rounded both ends')
SIDES = ('Both walls','Side A','Side B')
STEPS = ('30', '5', '10', '15', '22.5', '45', 'Custom')


def register(field):
    tips.register(field)
    def add(k, title, typ, default, help_text):
        field('j_' + k, title, typ, default, help_text)
    add('config', 'Generate', CONFIGS, STD, 'Make a normal channel, both nested members, or just one end of a matched pair.')
    add('wall', 'Angle slots in walls', 'bool', False, 'Cut a pivot and a matching arc in the channel walls. Adjust the pivot, sweep and radius under Pivot and locking.')
    add('direction','Pivot end',(tips.START,tips.END),tips.START,'Mirror both members, including the pivot, grid and openings.')
    add('where','Pivot end',tips.ENDS[1:],tips.START,'Choose the start, end or both ends. Columns count from the selected end.')
    add('other','Add opposite end slot','bool',False,'Add a separate grid pivot and arc on the other end of the outer walls.')
    add('tips', 'Wall ends', TIPS, TIPS[0], 'Round either end or both. Each semicircle has the same diameter as the wall height and leaves the channel width unchanged.')
    add('side', 'Slotted walls', SIDES, SIDES[0], 'Keep the pivot on both walls. Select the wall or walls that receive a locking slot or indexed holes.')
    add('column','Pivot column (0 auto)',(0,40),0,'Count from the pivot end. Zero centers a nested pivot where possible, or places a standalone slot near the end.')
    add('row','Pivot row (0 auto)',(0,40),0,'Count from the connecting web. Zero centers the pivot where possible.')
    add('shape','Arc shape',tips.SHAPES,tips.HALF,'Preset arcs turn to stay inside the wall at a manual pivot. Custom angles keep their direction.')
    add('units','Radius units',(GRID,MM),GRID,'Use whole grid pitches or enter the radius in mm.')
    add('radius_steps','Radius (pitches)',(1,40),2,'One pitch spans three rows. Two pitches span five. The center is the pivot hole.')
    for role, label in (('outer','Outer bottom'),('inner','Inner bottom'),('wall','Bottom plate')):
        choices = BOTTOMS if role!='wall' else (FULL, AT_PIVOT, OPPOSITE, BOTH_GAPS, TRIMS)
        add('bottom_'+role, label, choices, choices[0],
            'Full length reaches both ends of the straight walls. Choose an end to leave open. '
            'Filling the pivot end may restrict rotation. Box tops and C lips follow the bottom.')
        title = ('Bottom' if role=='wall' else role.capitalize())+' opening (pitches)'
        add('open_'+role, title, (0, 200), 1,
            'Count pitches from the chosen end. For both ends, this sets the pivot opening. Zero means one pitch.')
        add('open_end_'+role, label+' opposite opening',(1,40),1,'Pitches removed at the other end. Keep at least one pitch connected.')
    add('trim_start','Web start trim (pitches)',(0,39),0,'Shorten the connecting plate from the first end by this many grid pitches. The side walls stay full length.')
    add('trim_end','Web end trim (pitches)',(0,39),0,'Remove grid pitches from the far end of the connecting plate. Leave at least one pitch connected.')
    add('inner', 'Inner profile', PROFILES, U, 'Choose the moving member. Its outside width fits between the outer walls.')
    add('fit','Inner fit',INNER_FITS,ORIGINAL,'Rounded flush matches the straight end of the outer channel at zero degrees. Rounded custom length sets the total length including the rounded end. Rounded 180° fits both ends inside the pivot sweep. Its size follows the available clearance.')
    add('swing','Swing clearance','mm',.30,'Running space in mm between the rounded pivot end and the inside of the outer bottom. Side clearance controls width separately.')
    add('mate','Mating outer profile',PROFILES,U,'Select the stationary profile to calculate the opening for this inner member.')
    add('length', 'Inner length in pitches', (2, 40), 5, 'Finished inner length including the pivot and end features. No pitches are added.')
    add('lock', 'Joint type', LOCKS, ADJUST, 'Choose free rotation, sliding lock bolts, a single fixed angle or a series of locking positions.')
    add('gap', 'Clearance per side', 'mm', .30, 'Space between each pair of nested walls. Increase for a looser printed fit.')
    add('pivot', 'Pivot bore', PIVOTS, BORE, 'Use the M5 hole, enter a diameter, or add two outboard bearing seats and matching shaft holes.')
    add('bore', 'Pivot diameter', 'mm', 8., 'Finished pivot diameter on both members. Lock bolts use the M5 fit.')
    add('offset', 'Bottom setback', OFFSETS, AUTO, 'Choose the distance from the pivot to the connecting web. The wall length stays fixed.')
    add('steps', 'Offset in grid steps', (1, 40), 3, 'Set the setback in multiples of the shared pitch.')
    add('mm', 'Web setback', 'mm', 40., 'Distance from pivot axis to the start of the web, in mm.')
    add('tracks', 'Locking rows', (1, 2), 1, 'Cut matching locks on both sides. The second row is one grid pitch further out.')
    add('radius', 'First locking radius', 'mm', 25.4, 'Distance from the pivot center to the first locking bolt.')
    add('start', 'Start angle (deg)', (-180, 179), 0, 'Smallest locking angle. Zero means straight.')
    add('end', 'End angle (deg)', (-179, 180), 90, 'Last angle of the locking arc or upper limit for indexed positions.')
    add('angle', 'Fixed angle (deg)', (0, 135), 45, 'A single matching lock hole holds the arm at this angle.')
    add('step', 'Index spacing (deg)', STEPS, STEPS[0], 'Angle between locking positions. A finer step needs a larger radius.')
    add('increment', 'Custom step (deg)', (1, 135), 20, 'Step between indexed holes, starting at Start angle.')
    add('view', 'Preview assembled', 'bool', False, 'Show the pair in position. OK and export always create separate parts.')
    add('pose', 'Preview angle (deg)', (-180, 180), 45, 'Preview the nearest permitted angle. Indexed joints snap to the nearest hole.')
    add('sleeves', 'Include spacer tubes', 'bool', False, 'Generate separate tubes between the inner walls for the pivot and each locking bolt.')
    for role in ('outer', 'inner'):
        add('far_' + role, role.capitalize() + ' far end', (PLAIN, OUTER, INNER), PLAIN,
            'Add a second pivot to chain arms together. Both ends use the same joint settings.')


def bottom_roles(mode):
    if mode==STD:return ('wall',)
    if mode==PAIR:return ('outer','inner')
    return ('outer',) if mode==OUTER else ('inner',)


def fields(k, c, ui):
    keys = {'j_config','span','rise','j_lock','j_pivot','face_edit','j_tips','j_row'}
    standalone = c['j_config'] == STD
    for role in bottom_roles(c['j_config']):
        key = 'j_bottom_'+role
        keys.add(key)
        if c[key] in GAPPED:
            keys.add('j_open_'+role)
        if c[key]==BOTH_GAPS:keys.add('j_open_end_'+role)
        if c[key]==CLEAR:keys.add('j_offset')
        if c[key] in (CLEAR,TRIMS):
            keys.update(('j_trim_start','j_trim_end'))
    if standalone:
        keys.update(('j_wall','j_where'))
        if c['j_where']==tips.BOTH:keys.update(tips.fields(c,True))
    else:
        keys.update(('j_gap','j_sleeves','j_direction'))
    outer, inner = c['j_config'] != INNER, c['j_config'] in (INNER, PAIR)
    if outer:
        keys.update(('length', 'j_column'))
        if not standalone:
            keys.add('j_far_outer')
            if c['j_far_outer']==PLAIN:
                keys.add('j_other')
                if c['j_other']:keys.update(tips.fields(c,True))
        if c['j_lock'] != FREE:keys.add('j_side')
    if inner:
        keys.add('j_fit')
        if c['j_fit']==ORIGINAL:
            keys.update(('j_length','j_far_inner'))
        else:
            keys.add('j_swing')
            if c['j_fit']==CUSTOM_LENGTH:keys.add('j_length')
            if not outer:
                keys.add('j_mate')
                if c['j_fit']!=SWEEP:keys.add('j_column')
                keys.difference_update(('j_tips','j_offset'))
    if outer and inner:
        keys.update(('j_inner', 'j_view'))
        if c['j_view'] and c['j_lock'] != FIXED:
            keys.add('j_pose')
    profiles = {k, c['j_inner']} if outer and inner else {k}
    if C in profiles:
        keys.add('lip')
    if c['face_edit']:
        keys.add('pair_faces')
        tags = ['main','a'] + ([] if c['pair_faces'] else ['b'])
        if BOX in profiles:
            keys.add('box_mirror')
            if not c['box_mirror']:
                tags.append('top')
        for tag in tags:
            keys.update(ui.layout_fields(c,tag))
    if c['j_pivot'] == CUSTOM:
        keys.add('j_bore')
    if c['j_pivot'] == BEARING:
        keys.update(ui.seat_fields(c))
    if 'j_offset' in keys and c['j_offset'] != AUTO:
        keys.add('j_steps' if c['j_offset'] == GRID else 'j_mm')
    if c['j_lock'] != FREE:
        keys.update(('j_units','j_tracks','j_radius' if c['j_units']==MM else 'j_radius_steps'))
        if c['j_lock'] == FIXED:
            keys.add('j_angle')
        else:
            if c['j_lock']==ADJUST:keys.add('j_shape')
            if c['j_lock']==INDEX or c['j_shape']==tips.CUSTOM:keys.update(('j_start','j_end'))
        if c['j_lock'] == INDEX:
            keys.add('j_step')
            if c['j_step'] == 'Custom':
                keys.add('j_increment')
    return keys


def normalize(data):
    """Compute the same physical dimensions for plan, preview and spacer placement."""
    if data.get('j_config',STD)==STD and not data.get('j_wall'):return
    data.setdefault('rise',5)
    if data.get('j_lock',ADJUST)==FREE:return
    data.setdefault('j_units',MM if 'j_radius' in data else GRID)
    if data['j_units']==GRID:
        data['j_radius']=data.get('j_radius_steps',2)*data['pitch']
    if data.get('j_lock',ADJUST)==ADJUST:
        legacy='j_start' in data or 'j_end' in data
        data.setdefault('j_shape',tips.CUSTOM if legacy else tips.HALF)
        p=data['pitch']
        R=data['j_radius']+(data.get('j_tracks',1)-1)*p
        wall=std.MIN_WALL+2*data.get('edge_allow',std.DEFAULT_BEVEL)
        pad=max(data['bore']/2+wall,data.get('head_od',std.HEAD_OD)/2+.5)
        reach=ceil((R+pad)/p-.5-1e-7) if p>0 else 0
        lo,hi,zero,sense=tips.orient(data['j_shape'],data.get('j_start',0),data.get('j_end',90),
                                    data.get('length',5),data['rise'],data.get('j_column',0),data.get('j_row',0),reach)
        data.update(j_start=lo,j_end=hi,j_frame=(zero,sense))


def step(s):
    return s.j_increment if s.j_step == 'Custom' else float(s.j_step)


def preview_angle(cfg):
    mode = cfg['j_lock']
    if mode == FIXED:
        return cfg['j_angle']
    angle = cfg.get('j_pose', 45)
    if mode == FREE:
        return angle
    lo, hi = cfg['j_start'], cfg['j_end']
    if mode==ADJUST:
        origin,sense=cfg.get('j_frame',(0,1))
        angle=origin+sense*angle
    angle = min(hi, max(lo, angle))
    if mode == INDEX:
        inc = cfg['j_increment'] if cfg['j_step'] == 'Custom' else float(cfg['j_step'])
        angle = lo + min(floor((angle-lo)/inc+.5), floor((hi-lo)/inc))*inc
    return angle


@dataclass(frozen=True)
class Fit:
    outer: float
    inner: float
    axis: float
    height: float
    rows: int
    outer_lead: float
    inner_lead: float
    after: float
    keep: float
    setback: float
    bore: float
    boss_depth: float
    radii: tuple
    angles: tuple


class JointError(ValueError):
    def __init__(self, message, field, value):
        super().__init__(message)
        self.joint_fix = {'ext_j_'+field: value}


class SizeError(ValueError):
    def __init__(self,needed):
        labels={'length':'Length','rise':'Height','j_length':'Inner length'}
        msg=', '.join(f'{labels[k]} {v}' for k,v in needed.items())
        super().__init__(f'Required size in pitches is {msg}. Increase the size or reduce the slot or opening.')
        self.joint_fix={'ext_'+k:v for k,v in needed.items()} if all(v<=(12 if k=='rise' else 40) for k,v in needed.items()) else {}


def inset(s):
    return s.j_config in (PAIR,INNER) and s.j_fit!=ORIGINAL


def fit(s):
    p, t = s.pitch, s.thickness
    w = p*s.span + 2*t
    inner = w - 2*(t+s.j_gap)
    wall = std.MIN_WALL + 2*getattr(s, 'edge_allow', std.DEFAULT_BEVEL)
    need(s.j_config == STD or inner-2*t >= s.bore+2*wall, 'Increase Width in pitches or reduce Clearance per side to fit the inner web.')
    bearing = bearings.seat(vars(s)) if s.j_pivot == BEARING else None
    d = bearing.inner+std.SHAFT_ALLOWANCE if bearing else s.j_bore if s.j_pivot == CUSTOM else s.bore
    need(d >= 1, 'Set Pivot diameter to at least 1 mm.')
    keep = bearing.boss if bearing else max(d/2,s.head_od/2)
    radii, angles, travel = (), (), 135
    pad = max(s.bore/2+wall,s.head_od/2+.5)
    if s.j_lock != FREE:
        radii = tuple(s.j_radius+i*p for i in range(s.j_tracks))
        minimum = keep+pad+wall
        if s.j_lock == FIXED:
            angles, travel = (s.j_angle,), s.j_angle
        else:
            need(s.j_end > s.j_start, 'Set End angle above Start angle, for example 0 to 90 degrees.')
            travel = s.j_end
            if s.j_lock == INDEX:
                inc = step(s)
                count = floor((travel-s.j_start)/inc)+1
                need(count >= 2, 'Reduce Index spacing to fit at least two holes in the selected travel.')
                minimum = max(minimum, (s.bore+wall)/(2*sin(radians(inc)/2)))
                angles = tuple(s.j_start+i*inc for i in range(count))
        if s.j_radius < minimum:
            safe = ceil(minimum*100)/100
            if safe > 1000:
                raise ValueError('Reduce the pivot size or increase index spacing. The locking radius would exceed 1000 mm.')
            if s.j_units==GRID:
                steps=ceil(safe/p)
                need(steps<=40,'Reduce the pivot diameter or increase index spacing. Radius would exceed 40 pitches.')
                raise JointError(f'Increase radius to {steps} pitches for clearance.', 'radius_steps', steps)
            raise JointError(f'First locking radius is {s.j_radius:g} mm. Increase it to at least {safe:g} mm for clearance.', 'radius', safe/10)
        need(s.j_tracks == 1 or p >= max(s.head_od+.5, s.bore+wall), 'Use one locking row or increase the grid pitch for bolt clearance.')
    # Measure all extrema, including interior horizontal and vertical directions.
    # Wall coordinates are measured from the pivot along the channel.
    extents = (list(angles) or tips.extrema(s.j_start,s.j_end)) if radii else [0.]
    travel=max(map(abs,extents)) if radii else 135
    R = radii[-1] if radii else 0.
    def grid_count(distance):
        return max(1,ceil(distance/p+.5-1e-7))
    base = max(keep+.5, d/2+wall)
    if inset(s):
        closed=(s.j_inner if s.j_config==PAIR else s.kind)!=U
        base=max(base,max(d,s.bore)/2+wall+s.j_swing+(t if closed else 0))
    low=grid_count(max(base,max(pad-R*sin(radians(a)) for a in extents)))
    high=grid_count(max(base,max(pad+R*sin(radians(a)) for a in extents)))
    minimum_col=grid_count(max(base,max(pad+R*cos(radians(a)) for a in extents)))
    if inset(s) and s.j_fit==FLUSH:
        minimum_col=max(minimum_col,2,grid_count(R+pad))
    after=max(base,max(pad-R*cos(radians(a)) for a in extents))
    backward=grid_count(after)
    row=s.j_row or max(low,min((s.rise+1)//2,s.rise-high+1))
    # A second hinge and an automatic opening both need a stable end
    # station as length changes. Other nested pairs start at the center.
    at_end=(s.j_config==STD or s.j_bottom_outer==CLEAR or s.j_far_outer!=PLAIN)
    target=minimum_col if at_end else (s.length+1)//2
    col=s.j_column or max(minimum_col,min(target,s.length-backward+1))
    axes=[('j_row','Pivot row',s.j_row,low,s.rise-high+1)]
    if s.j_config!=INNER:
        axes.append(('j_column','Pivot column',s.j_column,minimum_col,s.length-backward+1))
    elif inset(s) and s.j_column and s.j_column<minimum_col:
        axes.append(('j_column','Pivot column',s.j_column,minimum_col,40))
    tips.check_position(axes)
    needed={}
    if row+high-1>s.rise:needed['rise']=row+high-1
    if s.j_config!=INNER and col+backward-1>s.length:needed['length']=col+backward-1
    pin=grid_count(max(base,R+pad))
    short=grid_count(base)
    if s.j_config in (PAIR,INNER) and not inset(s) and s.j_length<short+pin-1:
        needed['j_length']=short+pin-1
    if needed:raise SizeError(needed)
    rows=s.rise
    axis=t+(row-.5)*p
    height = rows*p+t+(t if s.kind!=U or s.j_config!=STD else 0)
    lead=(col-.5)*p
    # The moving pin sits one radius along its own member. Keep the pivot
    # centered if possible, unless the user asked for rotation clearance.
    auto_web=any(getattr(s,'j_bottom_'+role)==CLEAR for role in bottom_roles(s.j_config))
    at_end=s.j_bottom_inner==CLEAR or s.j_far_inner!=PLAIN or s.j_far_outer==INNER
    inner_col=short if at_end else max(short,min((s.j_length+1)//2,s.j_length-pin+1))
    inner_lead=(inner_col-.5)*p
    offset=0.
    if auto_web and s.j_config!=STD and not (s.j_config==INNER and inset(s)) and not (inset(s) and s.j_fit==SWEEP):
        if travel>=180:
            raise ValueError('Automatic clearance cannot clear a folded channel. Move the pivot, choose a custom angle or set the bottom opening manually.')
        vertical=max(axis,height-axis)
        limit=max(hypot(inner_lead,vertical),vertical*tan(radians(travel/2)))+s.j_gap+1
        auto=(ceil(limit/p-.5)+.5)*p
        offset=auto if s.j_offset==AUTO else s.j_steps*p if s.j_offset==GRID else s.j_mm
        if offset < limit:
            raise JointError(f'Increase the web setback to at least {ceil(limit*100)/100:g} mm for this rotation.', 'offset', AUTO)
    return Fit(w,inner,axis,height,rows,lead,inner_lead,after,keep,offset,d,
               bearing.depth if bearing else 0,radii,angles)


def rounded(s,far):
    return s.j_tips in (TIPS[2 if far else 1],TIPS[3])


def wall_outline(y0,y1,height,left,right):
    """Tangent half-rounds occupy only the height of the existing wall."""
    a,b,c,d=(y0,0),(y1,0),(y1,height),(y0,height)
    r=height/2
    return [(a,None,b),(b,(y1+r,r) if right else None,c),
            (c,None,d),(d,(y0-r,r) if left else None,a)]


def lock_paths(s,f,outer):
    for radius in f.radii:
        if not outer:
            yield Disc(radius,f.axis,s.bore/2)
        elif s.j_lock==ADJUST:
            mid=pi-radians((s.j_start+s.j_end)/2)
            yield shift(patterns.arc_slot(radius,s.bore/2,mid,radians(s.j_end-s.j_start)),0,f.axis)
        else:
            for angle in f.angles:
                yield Disc(-radius*cos(radians(angle)),f.axis+radius*sin(radians(angle)),s.bore/2)


def grid_filter(s,f,outer,pins):
    """Reserve the tool paths, including the caps and the full length of any grid slot."""
    gap=std.MIN_WALL+2*getattr(s,'edge_allow',std.DEFAULT_BEVEL)
    pivot_clear=f.keep+s.bore/2+gap
    clear=s.bore+gap
    start=pi-radians(s.j_end)
    span=radians(s.j_end-s.j_start)
    def safe(y,z,margin):
        if hypot(y,z-f.axis)<pivot_clear+margin:return False
        if outer and s.j_lock==ADJUST and pins:
            return all(moving.distance(y,z-f.axis,R,start,span)>=clear+margin for R in f.radii)
        return all(hypot(y-pin.x,z-pin.y)>=clear+margin for pin in pins)
    def allowed(a,b,c,d):
        length=hypot(c-a,d-b)
        if length<1e-7:return safe(a,b,0.)
        # Half the sample spacing bounds the maximum missed approach.
        count=ceil(length)
        return all(safe(a+(c-a)*i/count,b+(d-b)*i/count,length/(2*count)) for i in range(count+1))
    return allowed


def cut_wall(s,job,f,outer,width,face,along,across,far=None,extra=None,inside=None):
    show_arc=outer and s.j_lock==ADJUST
    pad=std.MIN_WALL+2*getattr(s,'edge_allow',std.DEFAULT_BEVEL)+s.bore/2
    t=s.thickness
    spread=f.outer if outer else f.inner
    origin=far if far is not None else 0.
    def place(shape):
        if far is None:return shape
        if isinstance(shape,Disc):return Disc(origin-shape.x,shape.y,shape.radius)
        def flip(p):return (origin-p[0],p[1])
        return [(flip(a),flip(b) if b else None,flip(c)) for a,b,c in shape]
    if inside:
        need(inside(origin,f.axis,max(f.keep,f.bore/2+pad-s.bore/2)), 'Move the pivot inward to clear the rounded end.')
        if show_arc:
            for R in f.radii:
                arc=tips.Slot(origin,f.axis,R,radians(s.j_start) if far is not None else pi-radians(s.j_end),radians(s.j_end-s.j_start))
                need(all(inside(u,v,pad+.5) for u,v in arc.points()),'Reduce the radius or move the slot away from the rounded end.')
        else:
            for pin in lock_paths(s,f,outer):
                d=place(pin)
                need(inside(d.x,d.y,pad),'Move the locking hole away from the rounded end.')
    if extra:
        primary=grid_filter(s,f,outer,list(lock_paths(s,f,outer)))
        need(all(primary(a,b,a,b) and (not inside or inside(a,b,pad+.5)) for a,b in extra.points()),
             'Separate the two end slots or reduce the radius.')
    for high,tag in ((False,'a'),(True,'b')):
        x=(width-spread)/2+(spread-t if high else 0)
        pins=list(lock_paths(s,f,outer))
        if outer and s.j_side==SIDES[1+int(not high)]:pins=[]
        if outer and s.j_pivot==BEARING:
            supports.mount(job,bearings.seat(vars(s),origin,f.axis),x,t,'YZ',high)
        else:
            job.add('Center',[Disc(origin,f.axis,f.bore/2)],x,t,'YZ')
        job.add('Locking arc' if outer and s.j_lock==ADJUST else 'Locking holes',
                [place(pin) for pin in pins],x,t,'YZ')
        job.probes.append((x+t/2,origin,f.axis,False,'pivot bore'))
        if pins:
            theta=radians(f.angles[0] if f.angles else s.j_start) if outer else pi
            u=f.radii[0]*cos(theta)
            job.probes.append((x+t/2,origin+(u if far is not None else -u),
                               f.axis+f.radii[0]*sin(theta),False,'lock'))
        slotted=s.j_side!=SIDES[1+int(not high)]
        if extra:
            job.add('Center',[Disc(extra.x,extra.y,s.bore/2)],x,t,'YZ')
            job.probes.append((x+t/2,extra.x,extra.y,False,'end pivot'))
            if slotted:
                job.add('Locking arc',[extra.arc(s.bore/2)],x,t,'YZ')
                job.probes.append((x+t/2,*extra.point(extra.start+extra.sweep/2),False,'end lock'))
        if along:
            primary=grid_filter(s,f,outer,pins)
            def allowed(a,b,c,d):
                if inside and not (inside(a,b,pad) and inside(c,d,pad)):return False
                if extra:
                    if slotted and not extra.allows(a,b,c,d,pad+s.bore/2):return False
                    if not slotted:
                        dx,dy=c-a,d-b
                        u=max(0,min(1,((extra.x-a)*dx+(extra.y-b)*dy)/(dx*dx+dy*dy or 1)))
                        if hypot(extra.x-a-u*dx,extra.y-b-u*dy)<pad+s.bore/2:return False
                if far is not None:return primary(origin-a,b,origin-c,d)
                return primary(a,b,c,d)
            face(job,s,tag,along,across,x,t,'YZ',allowed=allowed)


def bottom_range(s,role,y0,y1,first):
    # The wall envelope and pivot are fixed before either web endpoint is set.
    mode = getattr(s,'j_bottom_'+role)
    left, right = y0, y1
    if mode in (CLEAR,TRIMS):
        left = first+s.j_trim_start*s.pitch
        right -= s.j_trim_end*s.pitch
    elif mode in GAPPED:
        steps = getattr(s,'j_open_'+role)
        opening = (steps or 1)*s.pitch
        if mode==BOTH_GAPS:
            left+=opening
            right-=getattr(s,'j_open_end_'+role)*s.pitch
        elif mode==AT_PIVOT:left += opening
        else:right -= opening
    else:
        need(mode==FULL,'Select a bottom plate layout.')
    name = 'Bottom plate' if role=='wall' else role.capitalize()+' bottom'
    need(right-left>=s.pitch-1e-6,
         f'{name} needs at least one pitch. Reduce the opening or trims, or increase the length.')
    return left, right, mode


def web_grid(s,width):
    """Clip the parent plate grid to this web without changing its center phase."""
    mid=width/2
    limit=mid-s.thickness-supports.guard(s)
    offsets=((i-(s.span-1)/2)*s.pitch for i in range(s.span))
    return [mid+x for x in offsets if abs(x)<=limit+1e-7]


def web_cuts(s,job,profile,face,width,height,run,inner):
    cross=web_grid(s,width)
    if not (cross and run):
        name='Inner' if inner else 'Outer'
        reason=('Increase Width in pitches for wall clearance.' if not cross
                else 'Increase bottom length for a full grid position.')
        job.notes.append(f'{name} web left solid. {reason}')
        return
    face(job,s,'main',run,cross,0,s.thickness,'XY',True)
    if profile==BOX:
        face(job,s,'main' if s.box_mirror else 'top',run,cross,height-s.thickness,s.thickness,'XY',True)


def swept_inner(s,job,f,profile,face):
    """Keep both wall ends and the entire web inside the pivot clearance circle."""
    p,t=s.pitch,s.thickness
    host=s.kind if s.j_config==PAIR else s.j_mate
    available=f.axis-t
    if host!=U:
        available=min(available,f.height-f.axis-t)
    radius=available-s.j_swing
    pad=std.MIN_WALL+2*getattr(s,'edge_allow',std.DEFAULT_BEVEL)
    reach=max(f.radii,default=0.)
    need(radius>=max(reach+s.bore/2+pad,f.keep,p/2),
         'Increase Pivot row or wall height, or reduce the locking radius for Rounded 180°.')
    # A flat chord an odd number of pitches wide keeps the center hole and
    # symmetric web holes. Its two corners lie on the limiting circle.
    half=max(.5,floor(.62*radius/p-.5)+.5)*p
    axis=sqrt(max(0.,radius**2-half**2))
    need(axis>=t+max(f.bore/2,s.bore/2)+pad,
         'Increase wall height and center the pivot for Rounded 180°.')
    H=2*axis
    w=f.inner
    a,b,c,d=(-half,0.),(half,0.),(half,H),(-half,H)
    path=[(a,None,b),(b,(radius,axis),c),(c,None,d),(d,(-radius,axis),a)]
    start,stop,_=bottom_range(s,'inner',-half,half,-half)
    web=bearings.rectangle(t,start,w-2*t,stop-start)
    job.stock(web,t)
    for x in (0,w-t):
        job.add('Side wall',[path],x,t,'YZ','join')
    if profile==BOX:
        job.add('Top wall',[web],H-t,t,'XY','join')
    elif profile==C:
        need(2*s.lip+2*t+std.MIN_WALL<w,'Reduce lip width or increase the channel width.')
        for x in (t,w-t-s.lip):
            job.add('Return lip',[bearings.rectangle(x,start,s.lip,stop-start)],H-t,t,'XY','join')
    def inside(y,z,margin):
        return t+margin<=z<=H-margin and hypot(y,z-axis)+margin<=radius+1e-7
    n=floor(radius/p)
    need((2*n+1)**2<=2400,'Reduce the wall height or move the pivot closer to the bottom.')
    along=[i*p for i in range(-n,n+1)]
    across=[axis+y for y in along if inside(0,axis+y,s.bore/2+pad)]
    cut_wall(s,job,replace(f,axis=axis),False,w,face,along,across,inside=inside)
    run=[y for y in along if start+p/2-1e-6<=y<=stop-p/2+1e-6]
    web_cuts(s,job,profile,face,w,H,run,True)
    job.notes.append(f'Inner {profile}. Rounded 180°. Overall length {2*radius:g} mm, height {H:.2f} mm, bottom web {stop-start:g} mm. Swing clearance {s.j_swing:g} mm.')
    return w


def rounded_inner(s,job,f,profile,face,centers):
    if s.j_fit==SWEEP:return swept_inner(s,job,f,profile,face)
    # At 0 degrees the inner member rotates 180 degrees around X. Its
    # local bottom becomes its top in the assembly. Keep local Z >= 0
    # for printing, and rotate about the actual bore of each member.
    p,t,c=s.pitch,s.thickness,s.j_swing
    host=s.kind if s.j_config==PAIR else s.j_mate
    rim=f.height-(0 if host==U else t+c)
    axis=rim-f.axis
    radius=f.axis-t-c
    H=axis+radius
    edge=std.MIN_WALL+2*getattr(s,'edge_allow',std.DEFAULT_BEVEL)
    reach=f.radii[-1] if f.radii else 0.
    required=max(f.bore/2,s.bore/2)+edge
    need(radius>=required and axis-t>=required,
         'Reduce Swing clearance or increase the pivot row and wall height for the bore.')
    if profile!=U:
        need(radius-t>=required,'Raise Pivot row or reduce Swing clearance to clear the inner top wall or lips.')
    end=f.outer_lead if s.j_fit==FLUSH else s.j_length*p-radius
    if end<reach+required-1e-6:
        if s.j_fit==CUSTOM_LENGTH:raise SizeError({'j_length':ceil((reach+required+radius)/p-1e-7)})
        raise ValueError('Move the outer pivot inward to fit the flush arm and lock.')
    n=floor(end/p+.5+1e-7)
    need(n*f.rows<=2400,'Reduce the inner length or wall height.')
    width=f.inner
    # Both radii are cut from the existing wall. The upper arc is
    # concentric with the pin. Its support distance toward the outer
    # floor is radius at every angle from straight to 90 degrees.
    lower=min(radius,axis)
    q=2**-.5
    a,b,d,e=(lower-radius,0.),(end,0.),(end,H),(0.,H)
    u,v=(-radius,axis),(-radius,lower)
    path=[(a,None,b),(b,None,d),(d,None,e),(e,(-radius*q,axis+radius*q),u)]
    if axis>lower+1e-7:path.append((u,None,v))
    path.append((v,(lower-radius-lower*q,lower*(1-q)),a))
    start,stop,mode=bottom_range(s,'inner',0.,end,0.)
    web=bearings.rectangle(t,start,width-2*t,stop-start)
    job.stock(web,t)
    for x in (0,width-t):
        job.add('Side wall',[path],x,t,'YZ','join')
    if profile==BOX:
        job.add('Top wall',[web],H-t,t,'XY','join')
    elif profile==C:
        need(2*s.lip+2*t+std.MIN_WALL<width,'Reduce lip width or increase the channel width.')
        for x in (t,width-t-s.lip):
            job.add('Return lip',[bearings.rectangle(x,start,s.lip,stop-start)],H-t,t,'XY','join')
    along=[i*p for i in range(n) if i*p+required<=end+1e-6]
    # Mirror the outer grid in the straight assembly, excluding any
    # position that falls against a web, a rounded corner or the lock.
    rows=[rim-z for z in reversed(centers(f.rows,p,t))]
    top=H-(t if profile!=U else 0.)
    across=[z for z in rows if t+required<=z<=top-required]
    cut_wall(s,job,replace(f,axis=axis),False,width,face,along,across)
    run=[y for y in along if start+p/2-1e-6<=y<=stop-p/2+1e-6]
    web_cuts(s,job,profile,face,width,H,run,True)
    job.notes.append(f'Inner {profile}. Length {end+radius:g} mm, pivot to end {end:g} mm, height {H:g} mm. Swing clearance {c:g} mm.')
    if host!=U:job.notes.append('Check travel against the outer top or lips.')
    if s.j_lock in (ADJUST,INDEX) and s.j_start<0:
        job.notes.append('Check negative angles against the outer bottom.')
    if s.j_lock==FREE or (s.j_angle if s.j_lock==FIXED else s.j_end)>90:
        job.notes.append('Check clearance beyond 90 degrees.')
    if getattr(s,'bed_limit',None) and max(end+radius,H,width)>s.bed_limit:
        job.notes.append('Check channel size against the print bed.')
    return width


def member(s,job,f,outer,profile,face,centers):
    if not outer and inset(s):return rounded_inner(s,job,f,profile,face,centers)
    p,t,H=s.pitch,s.thickness,f.height
    width,n,far=(f.outer,s.length,s.j_far_outer) if outer else (f.inner,s.j_length,s.j_far_inner)
    single=s.j_config==STD
    if single:far=PLAIN
    lead=f.outer_lead if outer else f.inner_lead
    reverse=single and s.j_where==tips.END
    y0=lead-n*p if reverse else -lead
    end_y=y0+n*p
    role='wall' if single else ('outer' if outer else 'inner')
    mode=getattr(s,'j_bottom_'+role)
    # Both stations at a chained end, the bridge and any caps consume the
    # specified envelope. No automatic stock is appended to either member.
    start_round,stop_round=rounded(s,False),rounded(s,True)
    straight0=y0+(H/2 if start_round else 0)
    straight1=end_y-(H/2 if stop_round else 0)
    y1=end_y
    pin=max(f.bore/2+std.MIN_WALL,(f.radii[-1] if f.radii else 0)+p/2)
    if far!=PLAIN:
        large=far==OUTER
        pivot=end_y-(f.outer_lead if large else f.inner_lead)
        start=pivot-max(f.setback,f.after if large else pin)
        y1=straight1=start-t
    first=max(straight0,f.setback) if mode==CLEAR else straight0
    removed=0
    if mode in (CLEAR,TRIMS):removed=s.j_trim_start+s.j_trim_end
    elif mode in GAPPED:
        removed=getattr(s,'j_open_'+role) or 1
        if mode==BOTH_GAPS:removed+=getattr(s,'j_open_end_'+role)
    # The bottom joins the straight section. A locking hole may sit in a cap.
    deficit=first+p*(1+removed)-straight1
    if not reverse:deficit=max(deficit,(f.after if outer else pin)-y1)
    if deficit>1e-6:
        raise SizeError({'length' if outer else 'j_length':n+ceil(deficit/p-1e-7)})
    web_start,web_end,mode=bottom_range(s,role,straight0,straight1,first)
    if reverse and mode in GAPPED:
        web_start,web_end=straight0+straight1-web_end,straight0+straight1-web_start
    if not single and mode!=CLEAR and not (inset(s) and (profile==U or s.j_fit==SWEEP)):
        job.notes.append(f'{role.capitalize()} bottom may restrict rotation. Check travel before printing.')
    need(n*f.rows<=2400,'Reduce the length or height to keep each side below 2400 grid positions.')
    rect=bearings.rectangle
    web=rect(t,web_start,width-2*t,web_end-web_start)
    job.stock(web,t)
    for x in (0,width-t):
        path=wall_outline(straight0,straight1,H,start_round,stop_round and far==PLAIN)
        job.add('Side wall',[path],x,t,'YZ','join')
    if profile==BOX:
        job.add('Top wall',[web],H-t,t,'XY','join')
    elif profile==C:
        need(2*s.lip+2*t+std.MIN_WALL<width,'Reduce the lip width or increase Width in pitches to keep the C-channel open.')
        for x in (t,width-t-s.lip):
            job.add('Return lip',[rect(x,web_start,s.lip,web_end-web_start)],H-t,t,'XY','join')
    along=[y for y in centers(n,p,y0) if y<=y1-p/2+1e-6]
    across=centers(f.rows,p,t)
    def envelope(a,b,left,right):
        def inside(y,z,margin):
            radius=H/2
            if not (margin<=z<=H-margin):return False
            if left and y<a:return hypot(a-y,z-radius)<=radius-margin
            if right and y>b:return hypot(y-b,z-radius)<=radius-margin
            return (left or y>=a+margin-1e-7) and (right or y<=b-margin+1e-7)
        return inside
    extra=None
    if (single and s.j_where==tips.BOTH) or (not single and outer and far==PLAIN and s.j_other):
        pad=s.bore/2+std.MIN_WALL+2*getattr(s,'edge_allow',std.DEFAULT_BEVEL)
        extra=tips.layout(vars(s),n,f.rows,p,pad,y0,t,True)[0]
    bounds=envelope(straight0,straight1,start_round,stop_round and far==PLAIN)
    cut_wall(s,job,f,outer,width,face,along,across,0. if reverse else None,extra,bounds)
    if far!=PLAIN:
        spread=f.outer if large else f.inner
        bridge=max(width,spread)
        job.add('End bridge',[rect((width-bridge)/2,0,bridge,H)],y1,t,'XZ','join')
        stop=end_y-(H/2 if stop_round else 0)
        need(stop>start,'Choose a rectangular far end to fit the second pivot.')
        for x in ((width-spread)/2,(width+spread)/2-t):
            job.add('Far wall',[wall_outline(start,stop,H,False,stop_round)],x,t,'YZ','join')
        cut_wall(s,job,f,large,width,face,[],across,pivot,inside=envelope(start,stop,False,stop_round))
    run=[y for y in along if web_start+p/2-1e-6<=y<=web_end-p/2+1e-6]
    web_cuts(s,job,profile,face,width,H,run,not outer)
    overall=n*p
    name=profile if single else role.capitalize()+' '+profile
    detail=f'{name} walls {n} × {f.rows}. Length {overall:g}, height {H:g}, bottom {web_end-web_start:g} mm.'
    if mode in GAPPED:detail+=f' {mode}.'
    if extra:detail+=f' End slot radius {extra.radius:g} mm.'
    job.notes.append(detail)
    if getattr(s,'bed_limit',None) and max(overall,H,width+2*f.boss_depth)>s.bed_limit:
        job.notes.append('Check channel size against the print bed.')
    return width


def mirror_member(job):
    """Reflect a whole member along Y, retaining the pivot as the origin."""
    def mirror(shape,axis):
        def flip(pt):return (-pt[0],pt[1]) if axis=='YZ' else (pt[0],-pt[1])
        if isinstance(shape,Disc):return Disc(*flip(shape),shape.radius)
        return [(flip(a),flip(b) if b else None,flip(c)) for a,b,c in shape]
    job.ops=[op._replace(z=-op.z-op.depth) if op.plane=='XZ' else
             op._replace(loops=[mirror(q,op.plane) for q in op.loops]) for op in job.ops]
    job.probes=[(x,-y,z,solid,label) for x,y,z,solid,label in job.probes]


def build(s,job,face,centers):
    s.kind=job.kind
    f=fit(s)
    if s.j_lock==ADJUST and s.j_config!=INNER:
        if s.j_frame!=(0,1):
            job.notes.append(f'Arc turned to fit the pivot ({s.j_start}° to {s.j_end}°).')
        job.notes.append(f'Pivot column {round(f.outer_lead/s.pitch+.5)}, row {round((f.axis-s.thickness)/s.pitch+.5)}. Arc {s.j_end-s.j_start}°, radius {f.radii[0]:g} mm.')
    if s.j_config==STD:
        member(s,job,f,True,job.kind,face,centers)
        job.notes.append(f'{s.j_lock}. Pivot Ø{f.bore:g} mm.')
        return
    if (s.j_config==PAIR and s.j_lock==ADJUST and s.j_start<0<s.j_end
            and s.j_bottom_outer==FULL and s.j_fit!=SWEEP):
        job.notes.append('For clearance in both directions with a full bottom, choose Inner fit > Rounded 180°.')
    x = 0
    for outer in (True,False):
        if s.j_config == (INNER if outer else OUTER):
            continue
        profile = s.j_inner if not outer and s.j_config == PAIR else job.kind
        width = member(s,job,f,outer,profile,face,centers)
        if s.j_direction==tips.END:mirror_member(job)
        pad = (f.outer-width)/2+f.boss_depth
        job.finish(('Outer ' if outer else 'Inner ')+profile,x+pad)
        x += f.outer+2*f.boss_depth+8
    if s.j_sleeves:
        for i,d in enumerate([f.bore]+[s.bore]*len(f.radii)):
            r = d/2+std.MIN_WALL+.5
            depth = f.inner-2*s.thickness
            job.stock(Disc(0,0,r),depth)
            job.add('Center',[Disc(0,0,d/2)],0,depth)
            job.finish('Lock spacer '+str(i) if i else 'Pivot spacer',x+r)
            x += 2*r+5
    job.notes.append(f'{s.j_lock}. Outer width {f.outer:g}, inner {f.inner:g}, side clearance {s.j_gap:g} mm. Pivot Ø{f.bore:g} mm.')
    if s.j_lock == INDEX:
        job.notes.append(f'{len(f.angles)} positions from {f.angles[0]:g}° to {f.angles[-1]:g}°.')
    if s.j_config == PAIR and s.j_view:
        job.notes.append(f'Preview at {preview_angle(vars(s)):g}°. OK creates separate parts.')
