"""Grid-anchored end slots shared by flat plates and channel walls."""
from dataclasses import dataclass
from math import pi, radians, sin, cos, hypot, ceil
from . import moving, patterns, standards as std
from .profiles import Disc, Section, need, shift

HALF, QUARTER, CUSTOM = SHAPES = ('Half circle (180°)', 'Quarter circle (90°)', 'Custom arc')
OFF, START, END, BOTH = ENDS = ('None', 'Start', 'End', 'Both ends')


def register(field):
    field('tip_mode','End pivot slots',ENDS,OFF,'Start is the first column. End is the last column. Each slot swings toward its own end.')
    for prefix, name in [('tip_a_', 'Start'), ('tip_b_', 'End')]:
        def add(key,label,typ,value,help_text):
            field(prefix+key,name+' '+label,typ,value,help_text)
        add('shape','slot',SHAPES,HALF,'Preset arcs turn inward at the grid boundary. Custom angles keep their direction.')
        add('col','pivot column (0 auto)',(0,100),0,'Count from this end. Zero puts the pivot one radius from the last hole.')
        add('row','pivot row (0 center)',(0,100),0,'Count from the first row. Zero centers a half circle.')
        add('steps','radius (pitches)',(1,40),1,'One pitch spans three rows for a half circle. Two span five.')
        add('lo','first angle (deg)',(-180,179),0,'Zero points toward this end. Positive angles turn toward higher rows.')
        add('hi','last angle (deg)',(-179,180),90,'The last angle must be above the first.')


def fields(c,second=False):
    mode=END if second else c['tip_mode']
    keys=set() if second else {'tip_mode'}
    for end,prefix in ((START,'tip_a_'),(END,'tip_b_')):
        if mode not in (BOTH,end):continue
        keys.update(prefix+k for k in ('shape','col','row','steps'))
        if c[prefix+'shape']==CUSTOM:keys.update((prefix+'lo',prefix+'hi'))
    return keys


def limits(shape,lo,hi):
    if shape==HALF:return -90,90
    if shape==QUARTER:return 0,90
    need(0 < hi-lo <= 270,'Choose a sweep greater than 0 and at most 270 degrees.')
    return lo,hi


def extrema(lo,hi):
    return [lo,hi]+[a for a in range(-360,361,90) if lo<a<hi]


def orient(shape,lo,hi,cols,rows,col,row,reach):
    """Keep a manual pivot fixed. Turn a preset only if its normal sweep runs
    off the grid and another orientation can fit. Custom angles are literal.
    The last two values map the preview angle to the physical locking pin.
    """
    lo,hi=limits(shape,lo,hi)
    normal=(lo,hi,0,1)
    if shape==CUSTOM or not (col or row):return normal
    # At col/row zero the fitter can place that coordinate anywhere.
    left=(col or cols)-1>=reach
    right=cols-(col or 1)>=reach
    up=rows-(row or 1)>=reach
    down=(row or rows)-1>=reach
    if shape==QUARTER:
        if not (left or right) or not (up or down):return normal
        if left:return normal if up else (-90,0,0,-1)
        return (90,180,180,-1) if up else (-180,-90,-180,1)
    vertical=up and down and rows>=2*reach+1
    if vertical and left:return normal
    if vertical and right:return (90,270,180,-1)
    if row and left and right and cols>=2*reach+1:
        if up:return (0,180,90,1)
        if down:return (-180,0,-90,1)
    return normal


class PivotError(ValueError):
    """Only offer to move coordinates the user explicitly set."""
    def __init__(self,issues):
        super().__init__(' '.join(text for key,text in issues))
        self.joint_fix={'ext_'+key:0 for key,text in issues}


def check_position(axes):
    issues=[]
    for key,title,n,low,high in axes:
        if not n:continue
        if low<=high and not low<=n<=high:
            valid=str(low) if high==low else f'{low} to {high}'
            issues.append((key,f'Set {title} to {valid} or 0 for auto.'))
        elif low>high and n<low:
            issues.append((key,f'{title} needs more room. Use 0 for auto or reduce the radius.'))
    if issues:raise PivotError(issues)


@dataclass(frozen=True)
class Slot:
    x: float
    y: float
    radius: float
    start: float
    sweep: float

    def arc(self,r):
        return shift(patterns.arc_slot(self.radius,r,self.start+self.sweep/2,self.sweep),self.x,self.y)

    def point(self,a):
        return (self.x+self.radius*cos(a),self.y+self.radius*sin(a))

    def distance(self,x,y):
        dx,dy=x-self.x,y-self.y
        return min(hypot(dx,dy),moving.distance(dx,dy,self.radius,self.start,self.sweep))

    def allows(self,a,b,c,d,clear):
        length=hypot(c-a,d-b)
        n=max(1,ceil(length))
        return all(self.distance(a+(c-a)*i/n,b+(d-b)*i/n)>=clear+length/(2*n)-1e-7 for i in range(n+1))

    def points(self):
        n=max(1,ceil(self.sweep*self.radius))
        yield self.x,self.y
        for i in range(n+1):yield self.point(self.start+self.sweep*i/n)


def layout(cfg,cols,rows,p,pad,x0=0.,y0=0.,second=False):
    mode=END if second else cfg['tip_mode']
    cuts=[]
    for end,key in ((START,'tip_a_'),(END,'tip_b_')):
        if mode not in (end,BOTH):continue
        def get(k,default=0):return cfg.get(key+k,default)
        R=get('steps')*p
        reach=ceil((R+pad)/p-.5-1e-7)
        lo,hi,_,_=orient(get('shape'),get('lo'),get('hi'),cols,rows,get('col'),get('row'),reach)
        a=extrema(lo,hi)
        need(R>=2*pad,'Increase the end slot radius to clear the pivot.')
        def cells(delta):return max(1,ceil((delta+pad)/p+.5-1e-7))
        toward=cells(max(R*cos(radians(v)) for v in a))
        away=cells(max(-R*cos(radians(v)) for v in a))
        below=cells(max(-R*sin(radians(v)) for v in a))
        above=cells(max(R*sin(radians(v)) for v in a))
        check_position(((key+'col',end+' pivot column',get('col'),toward,cols-away+1),
                        (key+'row',end+' pivot row',get('row'),below,rows-above+1)))
        col=get('col') or toward
        row=get('row') or max(below,min((rows+1)//2,rows-above+1))
        need(col>=toward and col+away-1<=cols and row>=below and row+above-1<=rows,
             f'{end} slot needs at least {toward+away-1} columns and {below+above-1} rows. Check pivot position or reduce radius.')
        x=x0+(col-.5 if end==START else cols-col+.5)*p
        y=y0+(row-.5)*p
        path=Slot(x,y,R,pi-radians(hi) if end==START else radians(lo),radians(hi-lo))
        for other in cuts:
            need(all(other.distance(*pt)>=2*pad+.5 for pt in path.points()),'Move the two end slots apart or reduce a radius.')
        cuts.append(path)
    return cuts


def plate(s,ops,checks,seats,rad):
    p,t,r=s['pitch'],s['thickness'],s['bore']/2
    pad=r+std.MIN_WALL+2*max(s.get('edge',{}).get(k,std.DEFAULT_BEVEL) for k in ('slots','holes'))
    cuts=layout(s['end_slots'],s['columns'],s['rows'],p,pad)
    w,h=s['columns']*p,s['rows']*p
    for cut in cuts:
        for x,y in cut.points():
            u,v=abs(x-w/2)-w/2+rad,abs(y-h/2)-h/2+rad
            need(rad-hypot(max(0,u),max(0,v))-min(max(u,v),0)>=pad+.5,'Move the slot away from the plate corner or reduce its radius.')
        need(all(cut.distance(b.x,b.y)>=b.boss+pad for b in seats),'Move the bearing or the end slot to avoid overlap.')
        ops.append(Section('cut','Center',0,t,[Disc(cut.x,cut.y,r)]))
        ops.append(Section('cut','Locking arc',0,t,[cut.arc(r)]))
        checks.append((cut.x,cut.y,t/2,False,'pivot bore'))
        for i in range(3):checks.append((*cut.point(cut.start+cut.sweep*i/2),t/2,False,'lock'))
    return cuts
