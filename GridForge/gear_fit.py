"""Selection of printable spur gears by tooth-tip envelope, count and grid distance."""
from collections import namedtuple
from functools import lru_cache
from types import SimpleNamespace
from math import floor,ceil,pi,sin,cos,sqrt
from . import gears as g, standards as std

AUTO='Automatic'
EMPTY='No match'
NEW={'fit_od':False,'find_mate':False,'make_pair':False,'compare':False,
     'od_a':45.,'od_b':65.,'fit_spaces':0,'fit_driver':AUTO,'fit_mate':AUTO}
Pick=namedtuple('Pick','family module count od mate od2 spaces')
def requested(s):
    return s.get('kind') in (g.SINGLE,g.PAIR) and (s.get('fit_od') or s.get('find_mate'))

def driver_label(row):
    family=row.family if row.family else 'Custom'
    return f'{row.count}T | {row.od:.3f} mm OD | {family}'

def mate_label(row):
    return f'{row.mate}T | {row.od2:.3f} mm OD | {row.spaces} spaces'

def _valid_pair(t,u,m):
    center=t.rp+u.rp
    a=sqrt(t.ra**2-t.rb**2)
    b=sqrt(u.ra**2-u.rb**2)
    return max(a,b)<center*sin(g.ANGLE) and (a+b-center*sin(g.ANGLE))/(pi*m*cos(g.ANGLE))>=1.1

def _member(cfg,n,driven):
    # Use the production geometry checks, including bores, mounting holes, webs, print rules and seats.
    target=cfg.get('ring_target','Both')
    o=dict(cfg,kind=g.SINGLE,teeth=n,sizing=g.COUNTS)
    if driven:o['face']=cfg.get('face2',g.DEFAULTS['face2'])
    if target not in ('Both','Driven' if driven else 'Driver'):o['rings']=0
    g.plan(o)

def _teeth(cfg):
    s=SimpleNamespace(**{**g.DEFAULTS,**cfg})
    preset=s.source==g.PRESET
    m,rules=g.limits(s)
    stub=s.family==g.STUB if preset else s.stub
    counts=g.CATALOG[s.family][1] if preset else range(18,121)
    out={}
    for n in counts:
        try:t=g.tooth(n,m,s.backlash,rules,stub)
        except ValueError:continue
        if t.tip>=s.initial and 2*t.ra<=cfg.get('bed_limit',float('inf'))+g.EPS:out[n]=t
    return m,out

def _module_hint(cfg,driver,spacing,limit):
    # Keep the user's tooth count. Examine possible exact modules nearest to the input.
    s=SimpleNamespace(**{**g.DEFAULTS,**cfg})
    m,_=g.limits(s)
    options=[]
    for mate in range(18,121):
        ideal=m*(driver+mate)/(2*s.grid)
        steps=[spacing] if spacing else sorted({max(1,floor(ideal)),max(1,ceil(ideal))})
        for step in steps:
            proposed=2*s.grid*step/(driver+mate)
            if .5<=proposed<=8 and abs(proposed-m)>1e-8:
                options.append((abs(m-proposed),mate,step,proposed))
    for _,mate,step,proposed in sorted(options):
        trial=dict(cfg,source=g.CUSTOM,system=g.MANUAL,module=proposed,kind=g.PAIR,
                   sizing=g.COUNTS,driver=driver,mate=mate,stub=s.family==g.STUB if s.source==g.PRESET else s.stub)
        try:
            q=SimpleNamespace(**{**g.DEFAULTS,**trial})
            _,rules=g.limits(q)
            od=2*g.tooth(driver,proposed,q.backlash,rules,q.stub).ra
            od2=2*g.tooth(mate,proposed,q.backlash,rules,q.stub).ra
            if od2>limit+g.EPS or max(od,od2)>cfg.get('bed_limit',float('inf'))+g.EPS:continue
            g.plan(trial)
        except ValueError:continue
        return (f'Keep {driver}T by setting Custom / Enter module to {2*step*s.grid:.9g} mm / {driver+mate} '
                f'({proposed:.8f} mm) for {mate}T at {step} spaces. Driver OD {od:.3f} mm. Both gears need this module.')
    return ''

def search(settings):
    """Return only feasible combinations. Never mutate the source inputs."""
    cfg={**g.DEFAULTS,**NEW,**settings}
    # Neither the current dropdown labels nor the output layout affect membership.
    return _search(tuple(sorted((k,v) for k,v in cfg.items() if k not in ('fit_driver','fit_mate','make_pair','layout'))))

@lru_cache(maxsize=16)
def _search(key):
    cfg=dict(key)
    s=SimpleNamespace(**cfg)
    by_od=s.fit_od
    pair=s.kind==g.PAIR or s.find_mate
    fixed=s.driver if s.kind==g.PAIR else s.teeth
    spacing=s.fit_spaces if pair else 0
    limit_a=s.od_a if by_od else float('inf')
    limit_b=s.od_b if pair and by_od and s.od_b else float('inf')
    g.need(limit_a>0 and limit_b>0,'Use a positive outside diameter. Driven limit 0 means no cap.')
    families=g.FAMILIES if by_od and s.source==g.PRESET and s.compare else [s.family]
    exact=[]
    fallback=[]
    problems=[]
    for family in families:
        current=dict(cfg,family=family)
        name=family if s.source==g.PRESET else ''
        try:m,available=_teeth(current)
        except ValueError as e:
            problems.append(str(e))
            continue
        passed={}
        def valid(n,second):
            idx=n,second
            if idx not in passed:
                try:
                    _member(current,n,second)
                    passed[idx]=True
                except ValueError as exc:
                    if len(problems)<4:problems.append(str(exc))
                    passed[idx]=False
            return passed[idx]
        for n,t in available.items():
            if not pair:
                if valid(n,False):
                    row=Pick(name,m,n,2*t.ra,0,0.,0)
                    (exact if row.od<=limit_a+g.EPS else fallback).append(row)
                continue
            if spacing:
                z=round(2*s.grid*spacing/m-n)
                mates=[z] if z in available else []
            else:mates=available
            for z in mates:
                u=available[z]
                grid=(n+z)*m/(2*s.grid)
                if abs(grid-round(grid))>1.e-6 or round(grid)<1:continue
                if not _valid_pair(t,u,m):continue
                if not valid(n,False) or not valid(z,True):continue
                row=Pick(name,m,n,2*t.ra,z,2*u.ra,round(grid))
                if (by_od or n==fixed) and row.od<=limit_a+g.EPS and row.od2<=limit_b+g.EPS:
                    exact.append(row)
                else:fallback.append(row)
    if exact:
        exact.sort(key=lambda q:(-q.od,q.family,q.count,q.spaces,q.mate))
        return tuple(exact),''
    message='No on-grid pair fits.' if pair else 'No gear fits.'
    if fallback:
        def score(r):
            inc=max(0,r.od-limit_a)+max(0,r.od2-limit_b)
            return (inc,0 if by_od else abs(r.count-fixed),r.od+r.od2,r.mate)
        q=min(fallback,key=score)
        fam=q.family+' ' if q.family else ''
        msg=f'Try {fam}{q.count}T (OD {q.od:.4f} mm)'
        if pair:msg+=f' with {q.mate}T (OD {q.od2:.4f} mm) at {q.spaces} spaces'
        message+=' '+msg+'.'
    elif not by_od and pair and s.source==g.CUSTOM:
        try:hint=_module_hint(cfg,fixed,spacing,limit_b)
        except ValueError as e:hint=str(e)
        message+=' '+(hint or (problems[0] if problems else 'Try a different grid distance or module.'))
    elif problems:message+=' '+problems[0]
    else:message+=' Try a different tooth family, spacing or print mode.'
    return (),message+' No inputs changed.'

def resolve(settings,choose):
    """Resolve the two dependent lists. The caller owns UI and persistence."""
    opts=dict(settings)
    if not requested(opts):return opts,''
    rows,message=search(opts)
    od=opts.get('fit_od')
    pair=opts['kind']==g.PAIR or opts.get('find_mate')
    if not rows:
        if od:choose('fit_driver',[])
        if pair:choose('fit_mate',[])
        raise ValueError(message)
    if od:
        names=list(dict.fromkeys(driver_label(r) for r in rows))
        selected=choose('fit_driver',names)
        rows=[r for r in rows if driver_label(r)==selected]
    if pair:
        mates=[mate_label(r) for r in rows]
        selected=choose('fit_mate',mates)
        rows=[r for r in rows if mate_label(r)==selected]
    g.need(rows,'Select one of the current matches.')
    q=rows[0]
    if q.family:opts['family']=q.family
    opts.update(teeth=q.count,driver=q.count,sizing=g.COUNTS)
    summary=f'{driver_label(q)}'
    if pair:
        opts['mate']=q.mate
        if opts['kind']==g.PAIR or opts.get('make_pair'):opts['kind']=g.PAIR
        summary+=f'\nMate {mate_label(q)} ({q.spaces*opts.get("grid",std.PITCH):g} mm).'
    summary+='\nCreates '+('both gears.' if opts['kind']==g.PAIR else 'one gear.')
    return opts,summary

def off_grid_hint(plan,settings):
    if settings['kind']!=g.PAIR or settings.get('source')!=g.CUSTOM or len(plan.counts)!=2:return ''
    a,b=plan.counts
    steps=(a+b)*plan.module/(2*settings.get('grid',std.PITCH))
    if abs(steps-round(steps))<=1e-6:return ''
    query=dict(settings,fit_od=False,find_mate=True,driver=a,od_b=0.,fit_spaces=0)
    rows,msg=search(query)
    if rows:
        q=min(rows,key=lambda r:abs(r.mate-b))
        return f'Keep {a}T. Nearest driven choice {q.mate}T at {q.spaces} spaces (OD {q.od2:.3f} mm). No inputs changed.'
    return msg
