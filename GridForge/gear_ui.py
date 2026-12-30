"""Fusion UI. Every field in a group is addressed using that group's children."""
from math import radians,degrees
import adsk.core as core
from . import bearings as brg, gears as g, gear_fit as fit, patterns, standards as std

GROUPS=[
    ('main','Gear type and sizes',True),
    ('center','Center, bearings and hub',False),
    ('mount','Circular mounting patterns',False),
    ('web','Spokes and windows',False),
    ('print','Printer and design limits',False)]
FIELDS={}
def field(section,key,label,kind='mm',helptext=''):
    FIELDS[key]=(section,label,kind,helptext)
field('main','kind','Gear type',g.TYPES)
field('main','source','Gear sizing',(g.PRESET,g.CUSTOM))
field('main','family','Tooth family',g.FAMILIES)
field('main','stub','Stub teeth','bool')
field('main','mode','Printability',g.MODES,
      'Support-free checks flat printing. Heavy duty increases the limits. Select Heavy teeth for thicker tips.')
field('main','system','Tooth size',g.SYSTEMS,'Use the same module, 20 degree pressure angle and backlash on mating gears.')
field('main','grid','Grid pitch')
field('main','module','Module')
field('main','backlash','Pair backlash','mm','Total tangential backlash at the pitch circle. Half is assigned to each member.')
field('main','fit_od','Size by outside diameter','bool','Use the largest allowed tooth-tip diameter. Choose a result from the list.')
field('main','compare','Compare preset families','bool','Include each matching pair from the same tooth family.')
field('main','find_mate','Find compatible mating gear','bool','Hold the first tooth count fixed unless sizing by diameter.')
field('main','make_pair','Build both gears','bool','Off keeps the selected mate as a reference only.')
field('main','od_a','Max driver OD','mm','Outside diameter across the tooth tips, including addendum.')
field('main','od_b','Max driven OD (0 open)','mm','Maximum outside diameter of the mating gear. Set to zero for any size.')
field('main','fit_spaces','Grid spaces (0 any)',(0,120))
field('main','fit_driver','Available gear',(fit.AUTO,))
field('main','fit_mate','Compatible mate',(fit.AUTO,))
field('main','sizing','Pair sizing',g.PAIR_MODES)
field('main','spaces','Axle grid spaces',(1,120))
field('main','ratioA','Driver turns',(1,120))
field('main','ratioB','Driven turns',(1,120))
field('main','layout','Layout',g.LAYOUTS,'Meshed preview is for assembly checks. Print each part separately.')
field('main','stages','Stages',(2,3))
field('main','teeth','Teeth',(18,120))
field('main','driver','Driver teeth',(18,120))
field('main','stack1','Lower teeth',(18,120))
field('main','face','Gear width','mm','Axial tooth thickness of the first gear. The center extension is additional.')
field('main','space1','Stage 1 to 2 gap')
field('main','mate','Driven teeth',(18,120))
field('main','stack2','Stage 2 teeth',(18,120))
field('main','rack_teeth','Rack teeth',(4,160))
field('main','face2','Second width','mm','Face width of the driven gear, second stage or rack.')
field('main','space2','Stage 2 to 3 gap')
field('main','stack3','Stage 3 teeth',(18,120))
field('main','face3','Third width')
field('main','rack_back','Rack back width')
field('main','rpm','Input RPM',(0,100000))
field('main','rack_holes','Rack grid holes','bool')
field('main','rack_bore','Rack hole diameter')
field('center','center','Axle interface',g.CENTERS)
field('center','bore','Bore or across flats','mm','Diameter on round, D and keyed axles. Across flats on hex and square axles.')
field('center','flat','Flat depth')
field('center','key_w','Keyway width')
field('center','key_d','Keyway depth')
field('center','bearing','Bearing',tuple(g.BEARINGS)+(g.CUSTOM,))
field('center','bearing_id','Bearing ID')
field('center','bearing_od','Bearing OD')
field('center','bearing_w','Bearing width')
field('center','fit','Seat OD adjustment','mm','Added to the full outside diameter. Positive values make the fit looser. Test with your printer.')
field('center','relief','Shoulder ID (0 auto)','mm','Check the shoulder opening against the inner ring and seals of your bearing.')
field('center','hub','Hub OD (0 auto)','mm','Reserved center diameter. With solid faces it is visible if the extension is positive.')
field('center','boss','Top extension','mm','Height above the uppermost face. A taller hub can accommodate deeper bearing seats.')
field('mount','rings','Bolt circles',(0,3))
field('mount','stackrings','Shared bolt circles',(1,3))
field('mount','ring_target','Apply circles to',('Both','Driver','Driven'))
field('mount','spacing','Mount spacing',patterns.MODES)
field('mount','align_spokes','Auto-align spokes','bool')
field('mount','bridge','Minimum bridge')
for i in ('1','2','3'):
    for name,label,kind,hint in [
        ('pattern','pattern',g.PATTERNS,''),
        ('qty','count',(1,48),'Standard grid accepts 1, 2 or 4 positions.'),
        ('steps','grid steps',(1,30),'One pitch in X or Y. A diagonal step uses one pitch on both axes.'),
        ('size','slot sizing',patterns.SIZES,''),
        ('sweep','travel angle','deg','Center travel along the arc.'),
        ('pcd','circle diameter','mm','Diameter through hole centers, not the bolt hole size.'),
        ('mount','hole / slot size','mm',''),
        ('rotate','start angle','deg','Measured counterclockwise from the X axis.'),
        ('travel','slot travel','mm','Distance between rounded end centers.'),
        ('hardware','head clearance OD','mm','Outside diameter reserved around each hole. Set 0 to disable the hardware envelope.'),
        ('seat','recess',g.RECESSES,'Top side only. On a modular stack only the top gear gets pockets.'),
        ('head','head pocket OD','mm',''),
        ('nut','nut across flats','mm',''),
        ('depth','pocket depth','mm','')]:
        field('mount',name+i,'Ring '+i+' '+label,kind,hint)
field('web','web','Gear body',g.WEBS)
field('web','windows','Spokes / windows',(3,24))
field('web','spoke','Spoke width (0 auto)','mm','Minimum material between lightening windows. Spoke styles use the width at the hub.')
field('web','rim','Rim width (0 auto)')
field('web','window_fillet','Window fillet (0 off)')
field('web','web_angle','Window start angle','deg')
field('print','outer_line','Outer line')
field('print','initial','First layer line')
field('print','nozzle','Nozzle diameter')
field('print','line','Line width (0 auto)','mm','Auto uses 1.125 times nozzle size. Enter the actual extrusion width from your slicer when available.')
field('print','layer','Layer height')
field('print','wall','Minimum wall')
field('print','tip','Minimum tooth tip')
field('print','base','Minimum floor')
field('print','min_rim','Minimum rim')
field('print','strict','Check flat printing','bool')

TEETH={'teeth':'Teeth','driver':'Driver','mate':'Driven','stack1':'Stage 1','stack2':'Stage 2','stack3':'Stage 3'}
def preset_id(family,which):
    return 'select'+str(g.FAMILIES.index(family))+'_'+which
for family in g.FAMILIES:
    for which,label in TEETH.items():
        field('main',preset_id(family,which),label,tuple(f"{n}T" for n in g.CATALOG[family][1]))
field('main','rack_preset','Rack teeth',tuple(str(n)+'T' for n in (8,12,16,20,24,32,40,48,64,80)))
UI_DEFAULTS=dict(g.DEFAULTS,**fit.NEW,stack3=40,spacing=patterns.GRID,align_spokes=True,source=g.PRESET,rpm=60,system=g.NORMAL,tip=2*std.X1C.outer,line=std.X1C.inner,rack_preset='16T')
for family in g.FAMILIES:
    counts=g.CATALOG[family][1]
    for which,i in zip(TEETH,[1,0,1,2,1,0]):
        n=counts[i] if family!=g.BIG else [20,40,60][i]
        if which=='stack3':n=counts[1] if family!=g.BIG else 20
        UI_DEFAULTS[preset_id(family,which)]=str(n)+'T'

def key_id(key):
    return 'gear_'+key

def group_id(section):
    return 'gears_'+section

def create(ins):
    children={}
    for section,label,expanded in GROUPS:
        group=ins.addGroupCommandInput(group_id(section),label)
        group.isExpanded=expanded
        group.isVisible=False
        children[section]=group.children
    for key,(section,label,kind,hint) in FIELDS.items():
        dest=children[section]
        tag=key_id(key)
        val=UI_DEFAULTS.get(key,1)
        if kind=='bool':
            obj=dest.addBoolValueInput(tag,label,True,'',bool(val))
        elif kind in ('mm','deg'):
            raw=radians(val) if kind=='deg' else val/10
            obj=dest.addValueInput(tag,label,kind,core.ValueInput.createByReal(raw))
        elif isinstance(kind[0],int):
            obj=dest.addIntegerSpinnerCommandInput(tag,label,kind[0],kind[1],1,val)
        else:
            obj=dest.addDropDownCommandInput(tag,label,core.DropDownStyles.TextListDropDownStyle)
            if key=='kind':
                # Keep a single entry per operation even if Fusion retained the list.
                populate(obj,list(dict.fromkeys(kind)),val)
            else:
                for choice in kind:
                    obj.listItems.add(brg.choice_label(tag,choice),choice==val)
        if hint:
            obj.tooltip=hint
    od=children['main'].addTextBoxCommandInput('gear_od_info','',' ',2,True)
    od.isFullWidth=True
    od.tooltip='Outside diameter over the tooth tips, rounded up to 0.01 mm. Geometry keeps full precision.'

def show_groups(ins,state):
    for section,_,_ in GROUPS:
        # The print controls have their own visibility rule in read().
        if state and section=='print':continue
        obj=ins.itemById(group_id(section))
        if obj.isVisible!=state:
            obj.isVisible=state

def read(ins,update=False,x1=True,shared=False):
    groups={section:ins.itemById(group_id(section)).children for section,_,_ in GROUPS}
    def entry(key):
        return groups[FIELDS[key][0]].itemById(key_id(key))
    def dropdown(key):
        return brg.choice_value(key_id(key),entry(key).selectedItem.name)
    typ=dropdown('kind')
    visible={'kind','mode','system','grid','backlash','face','center','hub','boss','web','nozzle','line','layer'}
    visible.update(('source','outer_line','initial'))
    if dropdown('system')==g.MANUAL:
        visible.add('module')
    if dropdown('mode')==g.CUSTOM:
        visible.update(('wall','tip','base','min_rim','strict'))
    if typ==g.SINGLE:
        visible.add('teeth')
    if typ in (g.PAIR,g.RACK):
        visible.update(('layout','face2'))
    if typ==g.PAIR:
        visible.add('sizing')
        if dropdown('sizing')==g.RATIO:
            visible.update(('spaces','ratioA','ratioB'))
        else:
            visible.update(('driver','mate'))
    if typ==g.RACK:
        visible.update(('driver','rack_teeth','rack_back','rack_holes'))
        if entry('rack_holes').value:
            visible.add('rack_bore')
    if typ in (g.STACK,g.MODULAR):
        visible.update(('stages','stack1','stack2','face2','space1'))
        if entry('stages').value==3:
            visible.update(('stack3','face3','space2'))
    center=dropdown('center')
    if center in (g.SEAT,g.DUAL):
        visible.update(('bearing','fit','relief'))
        if dropdown('bearing')==g.CUSTOM:
            visible.update(('bearing_id','bearing_od','bearing_w'))
    else:
        visible.add('bore')
        if center==g.DFLAT:
            visible.add('flat')
        if center==g.KEY:
            visible.update(('key_d','key_w'))
    counter='stackrings' if typ==g.MODULAR else 'rings'
    visible.add(counter)
    rings=entry(counter).value
    if rings and typ==g.PAIR:
        visible.add('ring_target')
    if rings:visible.update(('spacing','align_spokes'))
    for n in range(1,rings+1):
        i=str(n)
        visible.update(k+i for k in ('pattern','qty','steps' if dropdown('spacing')==patterns.GRID else 'pcd','mount','rotate','hardware'))
        if dropdown('pattern'+i)==g.ARC:
            visible.update(('size'+i,'bridge'))
            size=dropdown('size'+i)
            if size!=patterns.AUTO:visible.add(('sweep' if size==patterns.DEG else 'travel')+i)
        elif dropdown('pattern'+i)==g.SLOTS:
            visible.add('travel'+i)
        else:
            visible.add('seat'+i)
            seat=dropdown('seat'+i)
            if seat!=g.PLAIN:
                visible.add('depth'+i)
                visible.add(('head' if seat==g.HEAD else 'nut')+i)
    if dropdown('web')!=g.SOLID:
        visible.update(('windows','spoke','rim','web_angle'))
        if dropdown('web')!=g.LIGHT:visible.add('window_fillet')
    preset=dropdown('source')==g.PRESET
    if typ!=g.SINGLE:
        visible.add('rpm')
    if preset:
        visible.difference_update(('system','module','sizing','spaces','ratioA','ratioB'))
        visible.add('family')
        if typ==g.PAIR:
            visible.update(('driver','mate'))
        if 'rack_teeth' in visible:
            visible.remove('rack_teeth')
            visible.add('rack_preset')
        for name in set(TEETH).intersection(visible):
            visible.remove(name)
            visible.add(preset_id(dropdown('family'),name))
    else:
        visible.add('stub')
    if typ in (g.SINGLE,g.PAIR):
        visible.add('fit_od')
        od=entry('fit_od').value
        if typ==g.SINGLE or not od:visible.add('find_mate')
        looking=od or entry('find_mate').value
        pair=typ==g.PAIR or entry('find_mate').value
        if looking:
            visible.difference_update(('sizing','spaces','ratioA','ratioB','mate'))
            for family in g.FAMILIES:visible.discard(preset_id(family,'mate'))
            if od:
                visible.difference_update(('driver','teeth'))
                visible.update(('od_a','fit_driver'))
                for family in g.FAMILIES:
                    for name in ('driver','teeth'):visible.discard(preset_id(family,name))
                if preset:
                    visible.add('compare')
                    if entry('compare').value:visible.discard('family')
                if pair:visible.add('od_b')
            elif typ==g.PAIR:
                visible.add(preset_id(dropdown('family'),'driver') if preset else 'driver')
            if pair:
                visible.update(('fit_spaces','fit_mate','face2'))
                if typ==g.SINGLE:
                    visible.add('make_pair')
                    if entry('make_pair').value:visible.update(('layout','rpm'))
    if x1:
        visible.difference_update(('line','nozzle','outer_line','initial','layer'))
    if shared:
        visible.difference_update(('grid','rack_bore','mount1','mount2','hardware1','hardware2','head1','head2','nut1','nut2','mount3','hardware3','head3','nut3'))
        if center==g.ROUND:visible.discard('bore')
    if update:
        group=ins.itemById(group_id('print'))
        show=not x1 or dropdown('mode')==g.CUSTOM
        if group.isVisible!=show:group.isVisible=show
        for key in FIELDS:
            obj=entry(key)
            if obj.isVisible!=(key in visible):
                obj.isVisible=key in visible
    s={}
    for key in visible:
        obj=entry(key)
        kind=FIELDS[key][2]
        if kind in ('mm','deg'):
            if not obj.isValidExpression:
                raise ValueError('Check '+FIELDS[key][1]+'.')
            value=degrees(obj.value) if kind=='deg' else obj.value*10
        elif kind=='bool' or isinstance(kind[0],int):
            value=obj.value
        else:
            value=dropdown(key)
        s['rings' if key=='stackrings' else key]=value
    if preset:
        s.setdefault('family',dropdown('family'))
        for name in TEETH:
            slot=preset_id(s['family'],name)
            if slot in s:
                s[name]=int(s.pop(slot)[:-1])
        if 'rack_preset' in s:
            s['rack_teeth']=int(s.pop('rack_preset')[:-1])
    if x1:
        s.update(nozzle=std.X1C.nozzle,layer=std.X1C.layer,line=std.X1C.inner,outer_line=std.X1C.outer,initial=std.X1C.first)
    return s


def populate(obj,names,selected):
    labels=names or [fit.EMPTY]
    if selected not in labels:selected=labels[0]
    items=obj.listItems
    if items.count==len(labels) and all(items.item(i).name==v for i,v in enumerate(labels)):
        if not obj.selectedItem or obj.selectedItem.name!=selected:
            items.item(labels.index(selected)).isSelected=True
    else:
        items.clear()
        for name in labels:items.add(name,name==selected)
    return selected

def choose_sizes(ins,settings,update):
    def choose(key,choices):
        obj=ins.itemById(group_id('main')).children.itemById(key_id(key))
        label=obj.selectedItem.name if obj.selectedItem else fit.AUTO
        if update:return populate(obj,choices,label)
        if not choices:return fit.EMPTY
        if label not in choices:
            raise ValueError('Refresh the gear options and select a valid size.')
        return label
    return fit.resolve(settings,choose)

def filter_sizes(ins,opts):
    """Limit manual catalog choices to gears with room for the center and rows.
    Preserve the current choice so edits never silently change the ratio.
    """
    if opts.get('fit_od') or opts.get('find_mate'):return {}
    preset=opts.get('source')==g.PRESET
    if not preset and opts.get('kind')!=g.MODULAR:return {}
    s=g.SimpleNamespace(**{**g.DEFAULTS,**opts})
    group=ins.itemById(group_id('main')).children
    family=s.family
    m,rules=g.limits(s)
    _,shaft,_=g.bore_profile(s,rules)
    hub=s.hub/2 if s.hub else max(6.35,shaft+rules.wall,3*rules.wall)
    patterns.spread_grid(s,rules,hub if s.boss else shaft)
    pads=patterns.pads(s,rules)
    band=max([hub]+[p.reach+max(p.keep,p.radius+rules.rim) for p in pads])
    changes={}
    for name in TEETH:
        if not preset and not name.startswith('stack'):continue
        if not preset:
            if int(name[-1])>s.stages:continue
            # Offer the closest usable tooth count without editing the spinner.
            for n in range(getattr(s,name),121):
                try:t=g.tooth(n,m,s.backlash,rules,s.stub)
                except ValueError:continue
                if t.rf+1e-7>=band and t.tip>=s.initial:
                    if n!=getattr(s,name):changes[key_id(name)]=n
                    break
            continue
        obj=group.itemById(key_id(preset_id(family,name)))
        if not obj.isVisible or not obj.selectedItem:continue
        label=obj.selectedItem.name
        include=s.kind!=g.PAIR or s.ring_target=='Both' or (s.ring_target=='Driver')==(name=='driver')
        choices=[]
        for n in g.CATALOG[family][1]:
            try:t=g.tooth(n,m,s.backlash,rules,family==g.STUB)
            except ValueError:continue
            if t.rf+1e-7 >= (band if include else hub) and t.tip>=s.initial:
                choices.append(str(n)+'T')
        if choices and label not in choices:
            changes[obj.id]=choices[0]
            choices.insert(0,label)
        populate(obj,choices or list(FIELDS[preset_id(family,name)][2]),label)
    if changes:
        trial=dict(opts)
        for key,v in changes.items():
            trial[key.split('_')[-1]]=int(v[:-1]) if isinstance(v,str) else v
        try:g.plan(trial)
        except ValueError:return {}
    return changes
