"""Mechanical recipe. Lengths are mm. No dependency on Autodesk or CadQuery."""
from collections import namedtuple
from math import isfinite, sqrt
from . import standards as std

BEAM, PLATE, ANGLE, SPACER = KINDS = ( "Beam", "Plate", "90 degree bracket", "Spacer")
PLAIN, HEAD, NUT = SEATS = ("Through only", "Round head pocket", "Hex nut pocket")
FULL, CUSTOM, SQUARE = ENDS = ("Full round", "Custom radius", "Square")
CORNERS = (CUSTOM, SQUARE)
ALL, OUTSIDE, CORNER_ONLY = ROUND_PATTERNS = ("All holes", "Outside only", "Corners only")
INNER,OUTER = MOUNTS = ("Inner", "Outer")
BASE_RUN,UP_RUN,SETBACK,MITER = JOINTS = ("Base under upright","Upright past base","Both set back","Miter / flush")
MANUAL="Custom rows"
END_ONLY = "Ends only"
SLOTTED = "End holes + slot"
SLOT_ONLY = "Slot only"
LEG_PATTERNS = (ALL, SLOTTED, SLOT_ONLY)
LONG, ACROSS = DIRECTIONS = ("Along leg", "Across width")
HORIZONTAL,VERTICAL=PLATE_AXES=('Horizontal','Vertical')
PLATE_PATTERNS = ROUND_PATTERNS + (SLOTTED,SLOT_ONLY,MANUAL)
BEAM_PATTERNS = (ALL, END_ONLY, SLOTTED,MANUAL)
SOLID, OFFSET, CENTER, COLS, ROWS, GRID = PLATE_SAVING = (
    "Solid", "Hole offset", "Open center", "Between columns", "Between rows", "Grid windows")
BETWEEN = "Between holes"
BLANKS = "Skipped positions"
BEAM_SAVING = (SOLID, OFFSET, BETWEEN)
ANGLE_SAVING = (SOLID, OFFSET, BETWEEN, BLANKS)
SAVING = {BEAM:BEAM_SAVING, PLATE:PLATE_SAVING, ANGLE:ANGLE_SAVING, SPACER:(SOLID,)}
DEFAULTS = dict(mount=INNER,joint=BASE_RUN,base_stock=std.STOCK,upright_stock=std.STOCK,layout_text="odd",width=1, base_pattern=ALL, upright_pattern=ALL,
                base_direction=LONG, upright_direction=LONG, base_first=2, upright_first=2, first_col=1, first_row=1, last_col=0, last_row=0, slot_travel=0., beam_first=1,
                slot_axis=HORIZONTAL, plate_pattern=ALL, beam_pattern=ALL, kind=BEAM, saving=SOLID, offset=2.5, rib=2.0, margin=2.0, slot_gap=3.0, ends=FULL, corners=CUSTOM, radius=2.0, chamfer=std.DEFAULT_BEVEL, holes=5, columns=5, rows=4, base_positions=3, upright_positions=3,
                pitch=std.PITCH, bore=std.M5, thickness=std.STOCK, height=std.STOCK,
                diameter=10.0, pocket=PLAIN, head=std.HEAD_OD+std.HEAD_ALLOWANCE, flats=std.NUT_FLATS+std.NUT_ALLOWANCE, depth=1.5)

# A dimension retains both a value for placing the sketch and its Fusion expression.
class Dim:
    def __init__(self, n, expr=None):
        self.n = float(n)
        self.expr = expr if expr is not None else format(self.n, ".12g")

    def _op(self, other, symbol, value):
        other = other if isinstance(other, Dim) else Dim(other)
        return Dim(value(self.n, other.n), f"({self.expr} {symbol} {other.expr})")

    def __add__(self, q):
        return self._op(q, "+", lambda a, b: a + b)

    def __sub__(self, q):
        return self._op(q, "-", lambda a, b: a - b)

    def __mul__(self, q):
        return self._op(q, "*", lambda a, b: a * b)

    def __truediv__(self, q):
        return self._op(q, "/", lambda a, b: a / b)


Param = namedtuple("Param", "name dim units note")
Feature = namedtuple("Feature", "op shape x y a b distance nx ny plane path area", defaults=(None,0.0))
Part = namedtuple("Part", "title features radius chamfer")
Plan = namedtuple("Plan", "params pitch parts")
ONE = Dim(1)
ZERO = Dim(0, "0 mm")


def styles(s):
    kind = s['kind']
    if kind == SPACER:
        return ()
    if kind == BEAM or (kind == PLATE and s['rows'] == 1):
        return (s['ends'],)
    return (s['corners'],)


def shift_mm(s,key):
    if s['mount']!=OUTER:
        return 0.
    cross=(key=='base' and s['joint'] in (UP_RUN,SETBACK)) or (key=='upright' and s['joint'] in (BASE_RUN,SETBACK))
    return s['thickness']+(s['upright_stock' if key=='base' else 'base_stock'] if cross else 0.)

def corner(s,key):
    return shift_mm(s,key)+(s[key+'_first']-.5)*s['pitch']

def bend_clearance(s):
    return min(corner(s,k) for k in ('base','upright'))-s['thickness']

def alignment(s):
    msg=[]
    for key in ('base','upright'):
        a=corner(s,key)
        end=s[key+'_positions']*s['pitch']+shift_mm(s,key)
        msg.append(f"{key.title()} {end:g} mm, first {a:g} mm")
    return " / ".join(msg)+" from outside bend."

def joint_warning(s,head=std.HEAD_OD):
    warnings=[]
    if s['mount']==OUTER:
        for key,cross in [('base','upright'),('upright','base')]:
            clear=corner(s,key)-s['thickness']-s[cross+'_stock']
            row=s[key+'_first']
            if clear < s['bore']/2:
                warnings.append(f"{key.title()} row {row} can drill into the {cross}. Start later.")
            elif clear < head/2:
                warnings.append(f"{key.title()} row {row} can foul the {cross}. Check head clearance or start later.")
        if s['base_first']==s['upright_first']==1:
            warnings.append("Check crossing screws at the bend.")
    return ' '.join(warnings)

def is_manual(s):
    return (s['kind']==BEAM and s['beam_pattern']==MANUAL) or (s['kind']==PLATE and s['plate_pattern']==MANUAL)

def custom_rows(s):
    import re
    n=s['holes'] if s['kind']==BEAM else s['columns']
    nr=1 if s['kind']==BEAM else s['rows']
    raw=s['layout_text'].lower().strip()
    rows=raw.split('|')
    if len(rows)>nr:
        raise ValueError("More patterns than rows.")
    if len(rows)==1:
        rows*=nr
    elif len(rows)==2:
        rows=[rows[j%2] for j in range(nr)]
    elif len(rows)!=nr:
        raise ValueError("Use one repeating row, two alternating rows or one per row.")
    out=[]
    for j,row in enumerate(rows):
        row=row.strip()
        if re.search(r", *,",row):raise ValueError("Missing position between commas.")
        if row in ('-','none'):
            continue
        if not row:
            raise ValueError("Use - for a blank row.")
        if row in ('all','odd','even'):
            tokens=[str(k) for k in range(1,n+1) if row=='all' or k%2==int(row=='odd')]
        elif row.startswith('skip '):
            try:
                omit=[int(i) for i in re.split('[, ]+',row[5:].strip())]
            except ValueError:
                raise ValueError("Use skip followed by column numbers.")
            if any(k<1 or k>n for k in omit):
                raise ValueError("Skipped position is outside this row.")
            tokens=[str(k) for k in range(1,n+1) if k not in omit]
        else:
            tokens=re.split('[, ]+',row)
        taken=set()
        for token in tokens:
            if not re.fullmatch(r'[0-9]+(-[0-9]+)?',token):
                raise ValueError("Use 1,2,3-8,9,10 or odd | even.")
            pair=token.split('-')
            a,b=int(pair[0]),int(pair[-1])
            if not 1<=a<=b<=n or (len(pair)>1 and a==b) or taken.intersection(range(a,b+1)):
                raise ValueError(f"Row {j+1}. Check positions, order and overlaps.")
            taken.update(range(a,b+1))
            out.append((j,a-1,b-1))
    if not out:
        raise ValueError("Keep at least one hole or slot.")
    return out


def blocks(cols, rows, left_skip, bottom_skip, pattern):
    """Disjoint rectangular patterns. Keep dimensions symbolic for Fusion."""
    x0, y0 = Dim(left_skip), Dim(bottom_skip)
    w, h = cols-left_skip, rows-bottom_skip
    if min(w.n,h.n) < 1:
        raise ValueError("The first hole must fit on the part.")
    if pattern in (CORNER_ONLY, END_ONLY):
        xs = [x0, cols-1] if w.n > 1 else [x0]
        ys = [y0, rows-1] if h.n > 1 else [y0]
        return [(x,y,ONE,ONE) for y in ys for x in xs]
    if pattern == ALL or w.n <= 2 or h.n <= 2:
        return [(x0,y0,w,h)]
    # Bottom and top own all four corners. The sides exclude those sites.
    return [(x0, y0, w, ONE), (x0, rows-1, w, ONE),
            (x0, y0+1, ONE, h-2), (cols-1, y0+1, ONE, h-2)]


def round_legs(s):
    return [leg for leg in ("base","upright") if s[leg+"_pattern"]==ALL]


def check_leg(s, leg):
    pat=s[leg+"_pattern"]
    direction=s[leg+"_direction"]
    if pat not in LEG_PATTERNS or direction not in DIRECTIONS:
        raise ValueError("Choose a valid leg pattern and direction.")
    if pat==ALL:
        return
    across=direction==ACROSS
    count=s["width"] if across else s[leg+"_positions"]-s[leg+"_first"]+1
    label="width columns" if across else "positions from the first hole to the tip"
    need=3 if pat==SLOTTED else 2
    if count<need:
        raise ValueError(f"{leg.capitalize()} needs at least {need} {label} for {pat}.")
    if pat==SLOTTED:
        gap=s["slot_gap"]
        if not isfinite(gap) or gap<=0 or (count-1)*s["pitch"]-2*(s["bore"]+gap)<=1e-5:
            raise ValueError(f"Check {leg} slot gap. Use a positive gap that leaves room for a slot.")


def last_col(s):
    return s.get('last_col',0) or s['columns']


def last_row(s):
    return s.get('last_row',0) or s['rows']


def slotted(s):
    return ((s['kind']==BEAM and s['beam_pattern']==SLOTTED) or
            (s['kind']==PLATE and s['plate_pattern'] in (SLOTTED,SLOT_ONLY)))



# Offset windows are bounded by straight ribs and exact circular arcs.
# Each segment stores its start, an optional point on the arc, and its end.
def scallop(bounds, centers, r):
    from math import atan2, cos, sin, hypot, tau
    l,b,h,t = bounds
    eps = 1e-7
    if h-l < .01 or t-b < .01:
        raise ValueError("No opening fits. Reduce rib width or increase pitch.")
    pieces = []
    angles = [[] for _ in centers]
    def clear(x,y,skip=-1):
        return all(i==skip or (x-u)**2+(y-v)**2 >= r*r-eps
                   for i,(u,v) in enumerate(centers))
    def mark(i,x,y):
        u,v = centers[i]
        angles[i].append(atan2(y-v,x-u) % tau)
    def intervals(cuts):
        cuts=sorted(cuts)
        return [(a,c) for a,c in zip(cuts,cuts[1:]) if c-a>1e-9]
    # Split the rectangular boundary at every intersection with a protected disk.
    for x,y,dx,dy,length in [(l,b,1,0,h-l),(h,b,0,1,t-b),(h,t,-1,0,h-l),(l,t,0,-1,t-b)]:
        def along(s):
            return (x+dx*s,y+dy*s)
        cuts=[0,length]
        for i,(u,v) in enumerate(centers):
            s=(u-x)*dx+(v-y)*dy
            disc=r*r-((u-x)*dy-(v-y)*dx)**2
            if disc < -eps:
                continue
            for a in (s-sqrt(max(0,disc)),s+sqrt(max(0,disc))):
                if -eps <= a <= length+eps:
                    a=min(length,max(a,0))
                    cuts.append(a)
                    mark(i,*along(a))
        for a,c in intervals(cuts):
            if clear(*along((a+c)/2)):
                pieces.append((along(a),None,along(c)))
    # Eliminate hidden arcs wherever two offsets overlap.
    for i,(u,v) in enumerate(centers):
        for j in range(i):
            q,w=centers[j]
            dx,dy=q-u,w-v
            d=hypot(dx,dy)
            if d>2*r+eps:
                continue
            s=sqrt(max(0,r*r-d*d/4))/d
            for sign in [-1,1]:
                x,y=(u+q)/2-sign*s*dy,(v+w)/2+sign*s*dx
                if l-eps<=x<=h+eps and b-eps<=y<=t+eps:
                    mark(i,x,y)
                    mark(j,x,y)
    for i,(u,v) in enumerate(centers):
        def point(a):
            return (u+r*cos(a),v+r*sin(a))
        cuts=angles[i]
        if not cuts:
            continue
        for a,c in intervals(cuts+[min(cuts)+tau]):
            mid=point((a+c)/2)
            if l-eps<=mid[0]<=h+eps and b-eps<=mid[1]<=t+eps and clear(*mid,i):
                pieces.append((point(c),mid,point(a)))
    if not pieces or not any(mid for _,mid,_ in pieces):
        raise ValueError("No curved opening fits. Reduce the offset or rib width.")
    # Require one simple loop. Tangencies, open ends and islands are rejected.
    def close(a,b):
        return hypot(a[0]-b[0],a[1]-b[1]) < 1e-5
    path=[pieces.pop()]
    while pieces:
        end=path[-1][2]
        order=[j for j,e in enumerate(pieces) if close(e[0],end)]
        if len(order)!=1 or close(path[0][0],end):
            raise ValueError("Offset splits the opening. Reduce the offset or increase spacing.")
        path.append(pieces.pop(order[0]))
    if not close(path[0][0],path[-1][2]) or any(hypot(a[0]-c[0],a[1]-c[1])<.005 for a,_,c in path):
        raise ValueError("Offset leaves a tiny or open edge. Adjust offset or rib width.")
    return tuple(path)


def offsets(s, outside):
    from math import atan2, hypot, sin
    p,w,m=s['pitch'],s['rib'],s['offset']
    r=outside/2+m
    if not isfinite(m) or m<=.01:
        raise ValueError("Hole offset must be greater than 0.01 mm.")
    if not isfinite(w) or w<=max(s['chamfer'],.01) or w>=p/2-.01:
        raise ValueError("Rib width must exceed the chamfer and stay below half the pitch.")
    k=s['kind']
    windows=[]
    def add(x,y,plane,bounds,centers,nx,ny):
        if nx<1 or ny<1:
            return
        path=scallop(bounds,centers,r)
        # Green's theorem with the signed circular segment added to each chord.
        area=0
        for a,mid,c in path:
            area += (a[0]*c[1]-a[1]*c[0])/2
            if mid:
                theta=4*atan2(2*hypot(mid[0]-(a[0]+c[0])/2,mid[1]-(a[1]+c[1])/2),
                              hypot(a[0]-c[0],a[1]-c[1]))
                area -= r*r*(theta-sin(theta))/2
        if area<.01:
            raise ValueError("Opening too small. Reduce offset or rib width.")
        windows.append((x,y,plane,nx,ny,path,area))
    def strip(x,y,n,vertical,plane='XY',ends=False):
        if n<1:
            return
        span=n*p if ends else p
        if span<=2*r+.01:
            raise ValueError("Offset pads meet across the opening. Reduce offset or increase spacing.")
        # Two continuous side rails, even when the protected pads are small.
        a=min(p/2-w,r*.97)
        repeat=1 if ends else n
        if vertical:
            add(x,y,plane,(-a,0,a,span),[(0,0),(0,span)],1,repeat)
        else:
            add(x,y,plane,(0,-a,span,a),[(0,0),(span,0)],repeat,1)
    if k==ANGLE:
        for leg in round_legs(s):
            plane='XY' if leg=='base' else 'XZ'
            first=s[leg+'_first']
            nx,ny=s['width']-1,s[leg+'_positions']-first
            y=corner(s,leg)
            if not nx:
                strip(0,y,ny,True,plane)
            elif not ny:
                # Keep space at the bend even if only a single row is active.
                a=min(p/2-w,r*.97,y-s['thickness']-w)
                if a<=.01 or p<=2*r+.01:
                    raise ValueError("No room for windows across this leg. Reduce the offset or rib width.")
                add(0,y,plane,(0,-a,p,a),[(0,0),(p,0)],nx,1)
            else:
                if w/sqrt(2)>=r-.01:
                    raise ValueError("Use a narrower rib to expose the hole offset.")
                add(0,y,plane,(w/2,w/2,p-w/2,p-w/2),[(0,0),(p,0),(p,p),(0,p)],nx,ny)
    elif k==BEAM:
        strip(p*(s['beam_first']-1),p,s['holes']-s['beam_first'],False,
              ends=s['beam_pattern']==END_ONLY)
    else:
        x,y=(s['first_col']-1)*p,s['first_row']*p
        nx,ny=last_col(s)-s['first_col'],last_row(s)-s['first_row']
        pattern=s['plate_pattern']
        if not nx or not ny:
            strip(x,y,max(nx,ny),not nx,ends=pattern==CORNER_ONLY)
        else:
            # Every row and column has a continuous rib through the pad centers.
            # For perimeter patterns one larger opening follows all boundary pads.
            cols,rows=(1,1) if pattern==ALL else (nx,ny)
            a,b=cols*p,rows*p
            centers=[(0,0),(a,0),(a,b),(0,b)]
            if pattern==OUTSIDE:
                centers.extend((i*p,v) for i in range(1,cols) for v in (0,b))
                centers.extend((u,j*p) for j in range(1,rows) for u in (0,a))
            if w/sqrt(2)>=r-.01:
                raise ValueError("Use a narrower rib to expose the hole offset.")
            add(x,y,'XY',(w/2,w/2,a-w/2,b-w/2),centers,nx//cols,ny//rows)
    if not windows:
        raise ValueError("Leave at least two active hole positions on one face.")
    return windows


def check_travel(s,maximum):
    requested=s.get('slot_travel',0)
    if requested and not .2<=requested<=maximum+1.e-7:
        upper=int(100*maximum+1e-6)/100
        choices=f'0 for automatic or between 0.20 and {upper:g} mm' if upper>=.20 else '0 for automatic'
        raise ValueError(f'Slot travel must be {choices}. Increase the active span for a longer slot.')


def opening_specs(s, *, windows=None):
    """Check the selected clearances and return the bounding diameter in mm."""
    k = s['kind']
    mode = s["saving"]
    d = s["bore"]
    p = s["pitch"]
    outside = d
    if k in (BEAM,PLATE):
        if s["pocket"] == HEAD:
            outside = s["head"]
        elif s["pocket"] == NUT:
            outside = s["flats"]*2/sqrt(3)
    if mode not in SAVING[k]:
        raise ValueError("Choose a cutout type for this part.")
    if slotted(s):
        if mode != SOLID:
            raise ValueError("Use either the center slot or saving windows.")
        if k==PLATE:
            if s['slot_axis'] not in PLATE_AXES:raise ValueError('Select a slot direction.')
            span=last_row(s)-s['first_row'] if s['slot_axis']==VERTICAL else last_col(s)-s['first_col']
            if s['plate_pattern']==SLOT_ONLY:
                if span<1:raise ValueError('Leave at least two positions in the slot direction.')
                if s['pocket']!=PLAIN:raise ValueError('Slot only has no round holes for pockets.')
                check_travel(s,span*p)
                return outside
        gap = s["slot_gap"]
        if not isfinite(gap) or gap <= 0:
            raise ValueError("Set Slot end gap above 0 mm to separate the slot from both end holes.")
        intervals = s['holes']-s['beam_first'] if k==BEAM else span
        if intervals < 2 or intervals*p - outside - d - 2*gap <= 1e-5:
            minimum = max(3, int((outside + d + 2*gap + 1e-5) / p) + 2)
            axis = "Beam positions" if k == BEAM else ("Rows" if s['slot_axis'] == VERTICAL else "Columns")
            tip = ""
            if intervals >= 2:
                limit = int((intervals*p - outside - d - 1e-5) * 50) / 100
                if limit > 0:
                    tip = f" Or reduce Slot end gap to {limit:g} mm or less."
            raise ValueError(f"{axis} gives {intervals+1} active positions. Use at least {minimum} "
                             f"for a slot with {gap:g} mm at each end.{tip}")
        check_travel(s,intervals*p-outside-d-2*gap)
    if mode == SOLID:
        return outside
    if mode==OFFSET:
        paths = offsets(s, outside)
        if windows is not None:
            windows.extend(paths)
        return outside
    m = s["margin"]
    if not isfinite(m) or m <= 0:
        raise ValueError("Use a positive cutout margin.")
    if k==PLATE:
        w, h = last_col(s)-s['first_col'], last_row(s)-s['first_row']
        sparse = s['plate_pattern']==CORNER_ONLY
        if mode==CENTER and s['plate_pattern']==ALL and min(w,h)>1:
            raise ValueError("For Open center choose Outside only or Corners only first.")
        wide = mode==CENTER or sparse
        gx = (w if wide else min(1,w))*p-outside
        gy = (h if wide else min(1,h))*p-outside
        max_gap = min(gx if mode!=ROWS else s['columns']*p,
                      gy if mode!=COLS else s['rows']*p)
    elif k==BEAM:
        w = s['holes']-s['beam_first']
        span = (w if s['beam_pattern']==END_ONLY else min(w,1))*p
        max_gap = min(span-outside,p)
    elif mode==BETWEEN:
        if not any(s[k+'_first']<s[k+'_positions'] for k in round_legs(s)):
            raise ValueError("At least one leg needs two drilled holes.")
        max_gap = p-d
    else:
        starts = [corner(s,k) for k in round_legs(s) if s[k+'_first']>1]
        if not starts:
            raise ValueError("Skip position 1 on at least one leg to open blank material.")
        max_gap = min(p,min(starts)-d/2-s['thickness'])
    if max_gap <= 1e-5:
        raise ValueError("No space between these holes. Change the pattern or dimensions.")
    if 2*m >= max_gap-1e-5:
        raise ValueError(f"Margin must be below {max_gap/2:.5g} mm for this layout.")
    if mode in (COLS,ROWS,BETWEEN,BLANKS) and m <= s['chamfer']+1e-6:
        raise ValueError("Leave more material than the edge chamfer.")
    return outside


def check(s, *, windows=None):
    k = s['kind']
    if k not in KINDS or s['pocket'] not in SEATS:
        raise ValueError("Unknown part or pocket.")
    def positive(*keys):
        for key in keys:
            n = s[key]
            if not isfinite(n) or n <= 0:
                raise ValueError(key.capitalize() + " must be positive.")
    def count(key, upper, minimum=2):
        if not isinstance(s[key], int) or not minimum <= s[key] <= upper:
            label = {'beam_first': 'First hole', 'first_col': 'First column', 'first_row': 'First row',
                     'base_first': 'Base first hole', 'upright_first': 'Upright first hole'}.get(key, key.capitalize())
            raise ValueError(f"{label} must be a whole number from {minimum} to {upper}.")
    if k == BEAM:
        count("holes", 80)
        count("beam_first", s['holes'], 1)
        if s['beam_pattern'] not in BEAM_PATTERNS:
            raise ValueError("Unknown beam pattern.")
    if k == PLATE:
        count("columns", 40)
        count("rows", 20, 1)
        count("first_col", s['columns'], 1)
        count("first_row", s['rows'], 1)
        for key,maximum,label in [('col',s['columns'],'column'),('row',s['rows'],'row')]:
            end=s.get('last_'+key,0)
            start=s['first_'+key]
            if end and (not isinstance(end,int) or not start<=end<=maximum):
                raise ValueError(f'Last {label} must be 0 for automatic or {start} through {maximum}.')
        if s['plate_pattern'] not in PLATE_PATTERNS:
            raise ValueError("Unknown plate pattern.")
    if k == ANGLE:
        count("width", 40, 1)
        count("base_positions", 17)
        count("upright_positions", 17)
        count("base_first", s["base_positions"], 1)
        count("upright_first", s["upright_positions"], 1)
        if s['mount'] not in MOUNTS:raise ValueError('Select Inner or Outer.')
        if s['mount']==INNER and min(s['base_first'],s['upright_first'])<2:
            raise ValueError("Inner brackets start at position 2 or later.")
        if s['mount']==OUTER:
            positive('base_stock','upright_stock')
            if s['joint'] not in JOINTS:
                raise ValueError("Choose a corner joint.")
    if is_manual(s):
        if s['saving']!=SOLID or s['pocket']!=PLAIN:
            raise ValueError("Use through cuts and Solid with custom rows.")
        custom_rows(s)
    positive('bore')
    p, d, t = s['pitch'], s['bore'], s['thickness']
    c = s['chamfer']
    if not isfinite(c) or c < 0:
        raise ValueError("Use zero for sharp edges or a positive chamfer.")
    if s['ends'] not in ENDS or s['corners'] not in CORNERS:
        raise ValueError("Unknown corner style.")
    if CUSTOM in styles(s):
        positive('radius')
        if s['radius'] >= p/2 - 1e-6:
            raise ValueError("Keep the radius below half the pitch. Use Full round for semicircular ends.")
        if c >= s['radius'] - 1e-6:
            raise ValueError("Make the chamfer smaller than the corner radius.")
    if k != SPACER:
        if 2*c >= t - 1e-6 or 2*c >= p-d-1e-6:
            raise ValueError("Chamfer would reach the opposite bevel or a bolt hole.")
        positive('pitch', 'thickness')
        if d + 1.0 > p:
            raise ValueError("Leave at least 0.5 mm from the bore to an outer edge.")
    if k == SPACER:
        positive('height', 'diameter')
        if 2*c >= min(s['height'], s['diameter']-d) - 1e-6:
            raise ValueError("Reduce the chamfer for the spacer wall or height.")
        if s['diameter'] < d + 1.0:
            raise ValueError("Leave at least 0.5 mm of spacer wall.")
    if k == ANGLE:
        if t >= p * (min(s["base_positions"], s["upright_positions"]) - 0.5):
            raise ValueError("The wall is too thick for this leg length.")
        for leg in ('base','upright'):
            check_leg(s,leg)
        if not round_legs(s) and s['saving']!=SOLID:
            raise ValueError("Window cutouts require at least one leg set to All holes.")
        # A tight bolt-head fit gets a warning. Reject only an actual bore collision.
        if bend_clearance(s) <= d/2 + 1e-6:
            raise ValueError("The bore intersects the other leg. Start later or reduce thickness.")
    if k in (PLATE, BEAM) and s['pocket'] != PLAIN:
        positive('depth')
        if t - s['depth'] < 1.0 - 1e-8:
            limit = int((t - 1 + 1e-8) * 1000) / 1000
            tip = f"Set Pocket depth to at most {limit:g} mm" if limit > 0 else "Select Through only"
            raise ValueError(f"Pocket depth {s['depth']:g} mm leaves less than 1 mm of material. "
                             f"{tip} or increase Thickness to at least {s['depth']+1:g} mm.")
        is_hex = s['pocket'] == NUT
        key = 'flats' if is_hex else 'head'
        positive(key)
        size = s[key]
        if size * (2/sqrt(3) if is_hex else 1) + 2*c >= p - 1e-6:
            raise ValueError("The pocket reaches the edge chamfer. Reduce either size.")
        if size <= d or size * (2/sqrt(3) if is_hex else 1) > p - 1.0:
            raise ValueError("Pocket must exceed the bore and leave at least 0.5 mm to the edge.")


    opening_specs(s, windows=windows)


def plan(settings=None, prefix="GF01_", start_mm=0.0):
    s = {**DEFAULTS, **(settings or {})}
    if s['kind']==SPACER and 'height' not in (settings or {}):s['height']=s['thickness']
    windows = []
    check(s, windows=windows)
    k = s['kind']
    params, parts = [], []
    def parameter(name, value, note, units="mm"):
        dim = Dim(value, prefix + name)
        params.append(Param(dim.expr, dim, units, note))
        return dim

    def count(name, n):
        return parameter(name, n, "Whole number, 2 or more", "")

    bevel = parameter("Chamfer", s['chamfer'], "Outside 45 degree chamfer") if s['chamfer'] else ZERO
    r = parameter("CornerRadius", s['radius'], "Outside plan radius") if CUSTOM in styles(s) else ZERO
    tip = r if s['corners'] == CUSTOM else ZERO
    bore = parameter("Bore", s['bore'], "Finished through diameter")
    if k != SPACER:
        pitch = parameter("Pitch", s['pitch'], "Grid spacing and beam width")
        wall = parameter("Thickness", s['thickness'], "Stock thickness")
    else:
        pitch = Dim(1, "1 mm")  # No pattern on a spacer.
    origin = Dim(start_mm, format(start_mm, ".12g") + " mm")
    # Locate the first fastener column one pitch from the sketch origin.
    x = origin + pitch
    left = origin + pitch / 2
    if k in (BEAM, PLATE) and s['pocket'] != PLAIN:
        if s['pocket'] == NUT:
            relief = parameter("Flats", s['flats'], "Nut pocket across flats")
        else:
            relief = parameter("Head", s['head'], "Round pocket diameter")
        depth = parameter("Depth", s['depth'], "Depth from the underside")

    mode = s['saving']
    if mode not in (SOLID,OFFSET):
        margin = parameter("Margin", s["margin"], "Material from bore or pocket to cutout")
    if (slotted(s) and not (k==PLATE and s['plate_pattern']==SLOT_ONLY)) or (k==ANGLE and SLOTTED in (s["base_pattern"],s["upright_pattern"])):
        gap = parameter("SlotGap", s["slot_gap"], "Space between end hole or recess and slot")
    outside = bore
    if k in (BEAM,PLATE) and s['pocket'] != PLAIN:
        outside = relief if s['pocket']==HEAD else relief * (2/sqrt(3))

    def window(jobs, px, py, width, height, nx=ONE, ny=ONE, plane="XY"):
        if min(width.n,height.n) <= 1e-5 or min(nx.n,ny.n)<1:
            raise ValueError("No room for this opening. Check margin and start positions.")
        jobs.append(Feature("cut","box",px,py,width,height,wall,nx,ny,plane))

    def flat(name, cols, rows, cy):
        style = s['ends'] if rows.n == 1 else s['corners']
        if style == FULL:
            base = Feature("new", "slot", x, cy, pitch*(cols-1), pitch, wall, ONE, ONE, "XY")
        else:
            base = Feature("new", "box", left, cy-pitch/2, pitch*cols, pitch*rows, wall, ONE, ONE, "XY")
        jobs = [base]
        first_x,first_y,pattern = ((s['beam_first']-1,0,s['beam_pattern']) if k==BEAM
                                   else (s['first_col']-1,s['first_row']-1,s['plate_pattern']))
        sx, sy = x+pitch*first_x, cy+pitch*first_y
        # Only limit the cutting pattern. The stock still spans the full plate.
        if k==PLATE and not is_manual(s):
            if s.get('last_col'):cols=Dim(s['last_col'])
            if s.get('last_row'):rows=Dim(s['last_row'])
        dx, dy = cols-(first_x+1), rows-(first_y+1)
        vertical=k==PLATE and s["slot_axis"]==VERTICAL
        if is_manual(s):
            for j,i,end in custom_rows(s):
                jobs.append(Feature("cut","round" if end==i else "slot",x+pitch*i,cy+pitch*j,
                                    bore if end==i else pitch*(end-i),None if end==i else bore,wall,ONE,ONE,"XY"))
            regions=[]
        elif pattern==SLOT_ONLY:
            regions=[]
        elif slotted(s) and vertical:
            regions=[(Dim(first_x),Dim(first_y),cols-first_x,ONE),(Dim(first_x),rows-1,cols-first_x,ONE)]
        elif slotted(s):
            regions = [(Dim(first_x),Dim(first_y),ONE,rows-first_y),
                       (cols-1,Dim(first_y),ONE,rows-first_y)]
        else:
            regions = blocks(cols, rows, first_x, first_y, pattern)
        for ix, iy, nx, ny in regions:
            px = x if not ix.n else x + pitch*ix
            py = cy if not iy.n else cy + pitch*iy
            jobs.append(Feature("cut", "round", px, py, bore, None, wall, nx, ny, "XY"))
            if s['pocket'] != PLAIN:
                shape = "hex" if s['pocket'] == NUT else "round"
                jobs.append(Feature("cut", shape, px, py, relief, None, depth, nx, ny, "XY"))
        if slotted(s):
            # The slot and the end bores share one diameter parameter.
            inset = ZERO if pattern==SLOT_ONLY else (outside + bore)/2 + gap
            span=pitch*(dy if vertical else dx)
            travel=span-inset*2
            requested=s.get('slot_travel',0)
            if requested:
                travel=parameter("SlotTravel",requested,"Distance between the rounded end centers")
                inset=(span-travel)/2
            if vertical:
                jobs.append(Feature("cut","vslot",sx,sy+inset,travel,bore,wall,cols-first_x,ONE,"XY"))
            else:
                jobs.append(Feature("cut","slot",sx+inset,sy,travel,bore,wall,ONE,rows-first_y,"XY"))
        elif mode not in (SOLID,OFFSET):
            pad = outside/2 + margin
            wide = pattern in (CORNER_ONLY,END_ONLY) or mode==CENTER
            span_x, repeat_x = (pitch*dx,ONE) if wide else (pitch,dx)
            span_y, repeat_y = (pitch*dy,ONE) if wide else (pitch,dy)
            wx, wy = span_x-pad*2, span_y-pad*2
            if mode in (COLS,BETWEEN):
                window(jobs,sx+pad,cy-pitch/2+margin,wx,pitch*rows-margin*2,repeat_x)
            elif mode==ROWS:
                window(jobs,left+margin,sy+pad,pitch*cols-margin*2,wy,ONE,repeat_y)
            elif mode in (GRID,CENTER):
                window(jobs,sx+pad,sy+pad,wx,wy,repeat_x,repeat_y)
        parts.append(Part(name, jobs, r if style == CUSTOM else ZERO, bevel))

    if k == ANGLE:
        base = count("BasePositions", s["base_positions"])
        upright = count("UprightPositions", s["upright_positions"])
        cols = parameter("WidthColumns",s["width"],"Bracket width in hole columns","") if s["width"]>1 else ONE
        width = pitch * cols
        off={'base':ZERO,'upright':ZERO}
        if s['mount']==OUTER:
            off={'base':wall,'upright':wall}
            if s['joint'] in (BASE_RUN,SETBACK):
                off['upright']=wall+parameter("BaseStock",s['base_stock'],"Thickness below the upright")
            if s['joint'] in (UP_RUN,SETBACK):
                off['base']=wall+parameter("UprightStock",s['upright_stock'],"Thickness behind the base")
        jobs=[Feature("new","box",left,ZERO,width,pitch*base+off['base'],wall,ONE,ONE,"XY"),
              Feature("join","box",left,ZERO,width,wall,pitch*upright+off['upright'],ONE,ONE,"XY")]
        for key,plane,n in (("base","XY",base),("upright","XZ",upright)):
            first,pat=s[key+"_first"],s[key+"_pattern"]
            y=pitch*(first-.5)+off[key]
            active=n-(first-1)
            if pat!=ALL:
                across=s[key+"_direction"]==ACROSS
                nx,ny=(ONE,active) if across else (cols,ONE)
                span=pitch*((cols-1) if across else (n-first))
                inset=ZERO
                if pat==SLOTTED:
                    inset=bore+gap
                    for dist in (ZERO,span):
                        jobs.append(Feature("cut","round",x+dist if across else x,
                                            y if across else y+dist,bore,None,wall,nx,ny,plane))
                jobs.append(Feature("cut","slot" if across else "vslot",
                                    x+inset if across else x,y if across else y+inset,
                                    span-inset*2,bore,wall,nx,ny,plane))
                continue
            jobs.append(Feature("cut", "round", x, y, bore, None, wall, cols, active, plane))
            if mode==BETWEEN and n.n>first:
                window(jobs,left+margin,y+bore/2+margin,
                       pitch-margin*2,pitch-bore-margin*2,cols,n-first,plane)
            elif mode==BLANKS and first>1:
                window(jobs,left+margin,wall+margin,pitch-margin*2,
                       y-bore/2-wall-margin*2,cols,ONE,plane)
        parts.append(Part("Angle bracket", jobs, tip, bevel))
    if k == PLATE:
        cols = count("Columns", s['columns'])
        rows = ONE if s["rows"] == 1 else count("Rows", s["rows"])
        flat("Plate", cols, rows, pitch)
    if k == BEAM:
        flat("Beam", count("Holes", s['holes']), ONE, pitch)
    if k == SPACER:
        od = parameter("Outside", s['diameter'], "Spacer outside diameter")
        h = parameter("Height", s['height'], "Spacer length")
        sx = origin + od
        sy = od
        parts.append(Part("Spacer", [
            Feature("new", "round", sx, sy, od, None, h, ONE, ONE, "XY"),
            Feature("cut", "round", sx, sy, bore, None, h, ONE, ONE, "XY")], ZERO, bevel))
    if mode==OFFSET:
        for ox,oy,plane,nx,ny,path,area in windows:
            parts[0].features.append(Feature("cut","scallop",x+Dim(ox),Dim(oy),ZERO,ZERO,
                                             wall,Dim(nx),Dim(ny),plane,path,area))
    from . import print_profile
    return print_profile.stock(Plan(params, pitch, parts), s)


def hex_points(f):
    """Flat top, with the two sharp points on the X axis."""
    r = f.a / sqrt(3)
    return [(f.x+r, f.y), (f.x+r/2, f.y+f.a/2), (f.x-r/2, f.y+f.a/2),
            (f.x-r, f.y), (f.x-r/2, f.y-f.a/2), (f.x+r/2, f.y-f.a/2)]

def use_edge(part, first, last, rounding):
    """Choose edges of unperforated stock by their endpoints, in millimeters.
    This runs before bores and pockets, so their rims cannot be selected.
    """
    _, y, z = first
    _, v, w = last
    same_y, same_z = abs(y-v) < 1e-5, abs(z-w) < 1e-5
    if part.features[1].op != "join":
        return not same_z if rounding else same_z
    # L stock spans Y and Z. Round just the four free corners.
    base_len = part.features[0].b.n
    upright_len = part.features[1].distance.n
    thick = part.features[0].distance.n
    if rounding:
        return ((same_y and abs(y-base_len)<1e-5 and not same_z) or
                (same_z and abs(z-upright_len)<1e-5 and not same_y))
    # Bevel outside and inside leg perimeters. Skip the reentrant bend,
    # as well as edge seams between the straight walls and tangent arcs.
    if same_y and same_z:
        return ((abs(y)<1e-5 and abs(z)<1e-5) or
                (abs(y-base_len)<1e-5 and z <= thick+1e-5) or
                (abs(z-upright_len)<1e-5 and y <= thick+1e-5))
    if same_z:
        return abs(z)<1e-5 or abs(z-thick)<1e-5
    if same_y:
        return abs(y)<1e-5 or abs(y-thick)<1e-5
    return False


def inspect_rims(part,pitch,s,inside):
    """Check the built solid, in part coordinates (mm), independently of its sketches."""
    from math import cos, sin, tau
    t=s['thickness']
    d=s['bore']
    depth=s['depth'] if s['kind'] in (BEAM,PLATE) and s['pocket']!=PLAIN else 0
    z=(t+depth)/2
    delta=min(.1, (s['offset'] if s['saving']==OFFSET else s['margin'])/2,
              ((pitch-d)/2-s['chamfer'])/2)
    if s['kind']==ANGLE:
        delta=min(delta,(bend_clearance(s)-d/2)/2)
        if SLOTTED in (s['base_pattern'],s['upright_pattern']):
            delta=min(delta,s['slot_gap']/2)
    if delta<.001:
        raise RuntimeError("Insufficient clearance to verify the bore rims.")
    n=0
    for f in part.features:
        if f.op!='cut' or f.shape!='round' or abs(f.distance.n-t)>1e-6:
            continue
        for i in range(int(f.nx.n)):
            for j in range(int(f.ny.n)):
                x,y=f.x.n+i*pitch,f.y.n+j*pitch
                def xyz(u,v):
                    return (u,v,z) if f.plane=='XY' else (u,z,v)
                n+=1
                if inside(xyz(x,y)):
                    raise RuntimeError(f'Hole {n} is blocked or missing on {f.plane}.')
                if f.path:
                    from .print_profile import direction,tip_tests
                    up=direction(s['roof'],f.plane)
                    for u,v,solid in tip_tests(s['roof'],up,x,y):
                        if inside(xyz(u,v))!=solid:
                            raise RuntimeError(f'Hole {n} roof has too little clearance. Reduce roof rise or choose Round.')
                for a in range(16):
                    u,v=cos(a*tau/16),sin(a*tau/16)
                    if f.path and up[0]*u+up[1]*v>0.0001:continue
                    if not inside(xyz(x+u*(d/2+delta),y+v*(d/2+delta))):
                        raise RuntimeError(f'Hole {n} has an open or missing rim on {f.plane}.')
    if not n and not any(f.shape in ('slot','vslot') and f.op=='cut' for f in part.features):
        raise RuntimeError("No through holes found to verify.")
    return n


def inspect_slots(part,pitch,s,inside):
    # Sample the bore-width passage and surrounding stock, in both leg planes.
    t=s['thickness']/2
    radius=s['bore']/2
    eps=min(.1,(pitch/2-radius-s['chamfer'])/2,radius/2)
    if s['kind']==ANGLE:
        eps=min(eps,(bend_clearance(s)-radius)/2)
        if SLOTTED in (s['base_pattern'],s['upright_pattern']):
            eps=min(eps,s['slot_gap']/2)
    if eps<.001:
        raise RuntimeError("Insufficient edge clearance to check the slots.")
    count=0
    for f in part.features:
        if f.op!='cut' or f.shape not in ('slot','vslot'):
            continue
        for i in range(int(f.nx.n)):
            for j in range(int(f.ny.n)):
                x,y=f.x.n+i*pitch,f.y.n+j*pitch
                length=f.a.n
                def probe(a,b):
                    u,v=(x+a,y+b) if f.shape=='slot' else (x+b,y+a)
                    return inside((u,v,t) if f.plane=='XY' else (u,t,v))
                count+=1
                for a in (0,length/2,length):
                    if probe(a,0) or any(probe(a,k*(radius-eps)) or not probe(a,k*(radius+eps)) for k in (-1,1)):
                        raise RuntimeError(f"Check slot {count} width and side walls on {f.plane}.")
                for a,k in ((0,-1),(length,1)):
                    if f.path:
                        from .print_profile import direction
                        if k==sum(direction(s['roof'],f.plane)):
                            peak=radius+s['roof']['rise']
                            if probe(a+k*(peak-min(eps,s['roof']['rise']/2)),0) or not all(
                                probe(a+k*(peak+d),0) for d in (eps,s['roof']['wall']-.01)):
                                raise RuntimeError(f'Slot {count} roof has too little clearance. Reduce roof rise or choose Round.')
                            continue
                    if probe(a+k*(radius-eps),0) or not probe(a+k*(radius+eps),0):
                        raise RuntimeError(f"Check slot {count} end clearance on {f.plane}.")
    return count


def inspect_pockets(part,pitch,s,inside):
    """Prove the recess is open below the face and material remains above its floor."""
    from math import cos,sin,pi
    count=0
    h,t=s['depth'],s['thickness']
    for f in part.features:
        if f.op!='cut' or f.shape not in ('hex','round') or abs(f.distance.n-h)>1e-6:continue
        hexagon=f.shape=='hex'
        apothem=f.a.n/2
        eps=min(.10,(apothem-s['bore']/2)/3)
        for i in range(int(f.nx.n)):
            for j in range(int(f.ny.n)):
                cx,cy=f.x.n+i*pitch,f.y.n+j*pitch
                count+=1
                def sample(a,r,z):return inside((cx+r*cos(a),cy+r*sin(a),z))
                for k in range(6):
                    a=pi*(k+.5)/3
                    if (sample(a,apothem-eps,h*.90) or not sample(a,apothem+eps,h*.90)
                            or not sample(a,apothem-eps,h+.1*(t-h))):
                        raise RuntimeError(f'Pocket {count} is missing, open or the wrong depth. Check Recess and Pocket depth.')
                    if hexagon and sample(k*pi/3,f.a.n/sqrt(3)-eps,h*.90):
                        raise RuntimeError(f'Nut pocket {count} did not cut all six corners.')
    return count
