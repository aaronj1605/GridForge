"""Shared profile controls, named settings, revision history and optional exports."""
import json, uuid, math
from . import preset_store, standards as std
from .plan_cache import PlanCache
from .preview_solids import PreviewSolids
from pathlib import Path
import adsk.core as core
from . import fusion_output, recipe_migration
from . import bearings as brg,extras,gear_ui,gears,geometry as geo,finish
HERE=Path.home()/'.gridforge'
FIT=('Standard 5.3 mm','Close 5.1 mm','Loose 5.5 mm','Custom')
X1='Bambu X1C 0.4 mm'
ATTR='GridForge'
LEGACY_ATTR='ErectorGenerator23'

def preferences(name):
    # Read a pre-2.16 file only until its GridForge replacement is saved.
    path=HERE/name
    if HERE.name=='.gridforge' and not path.exists():
        old=HERE.with_name('.erector-generator')/name
        if old.is_file():return old
    return path


def load_book(name):
    path=preferences(name)
    book,source=preset_store.load(path)
    return book,source if path==HERE/name else None

PROFILES='profile'
FILES='output'
def num(ins,key,title,mm):
    return ins.addValueInput(key,title,'mm',core.ValueInput.createByReal(mm/10))
def flag(ins,key,label,default=False):
    return ins.addBoolValueInput(key,label,True,'',default)
def visible(o,b):
    if o.isVisible!=bool(b):o.isVisible=bool(b)
def group(ins,key,label,state=False):
    obj=ins.addGroupCommandInput(key,label)
    obj.isExpanded=state
    return obj.children
def child(ins,key):
    return ins.itemById(key).children
def mm(obj):
    if not obj.isValidExpression:raise ValueError('Check '+obj.name)
    return obj.value*10
def selected(ins,k):
    obj=ins.itemById(k)
    item=obj.selectedItem
    if not item:raise ValueError('Select '+obj.name+'.')
    return brg.choice_value(k,item.name)
OUTPUT_SWITCHES=('make_wheel','make_tire')

def wheel_switches(ins):
    # Top-level switches stay available while the dimensions group is collapsed.
    for key in OUTPUT_SWITCHES:
        flag(ins,'ext_'+key,extras.FIELDS[key][0],extras.DEFAULTS[key]).isVisible=False
    match=ins.addBoolValueInput('copy_bearing','Copy bearing holes',False,'',False)
    try:match.text='Copy bearing holes'
    except (AttributeError,RuntimeError):pass
    match.isVisible=False

def shared_setup(ins,choices):
    shared=group(ins,PROFILES,'Shared dimensions and printer')
    choices(shared,'printer','Profile',(X1,'Custom'))
    for k,n,v in [('pitch_global','Grid pitch',std.PITCH),('stock','Default thickness',std.STOCK),
                  ('head_actual','Bolt head OD',std.HEAD_OD),('nut_actual','Nut across flats',std.NUT_FLATS),
                  ('tool_size','Nozzle',std.X1C.nozzle),('outer_w','Outer wall line',std.X1C.outer),('inner_w','Inner wall line',std.X1C.inner),
                  ('first_w','First layer line',std.X1C.first),('layer_h','Layer height',std.X1C.layer),('initial_h','Initial layer height',std.X1C.initial)]:
        num(shared,k,n,v)
    summary=shared.addTextBoxCommandInput('profile_info','','',3,True)
    summary.isFullWidth=True
    flag(shared,'independent','Override local dimensions').tooltip='Show per-part bores, pocket sizes and available stock or grid controls. When checked, local values take priority over shared settings.'
    choices(ins,'fit','M5 fit',FIT)
    num(ins,'fit_bore','Custom M5 clearance',std.M5)


def pattern_setup(ins):
    ins.addStringValueInput('layout_text','Positions by row','odd').tooltip='Example 1,2,3-8,9,10. Use | to alternate rows. Use skip 2,4, odd, even, all or - for blank.'
    detail=ins.addTextBoxCommandInput('pattern_note','','A number drills a hole. 3-8 cuts a slot. Use odd | even for alternating rows.',2,True)
    detail.isFullWidth=True

def setup(ins,choices):
    choices(ins,'mount','Bracket position',geo.MOUNTS)
    choices(ins,'joint','Corner joint',geo.JOINTS)
    flag(ins,'match','Both pieces use default thickness',True).tooltip='Clear to use different base and upright thicknesses. The bracket wall is counted separately.'
    num(ins,'base_stock','Base piece thickness',std.STOCK)
    num(ins,'upright_stock','Upright piece thickness',std.STOCK)
    msg=ins.addTextBoxCommandInput('joint_note','','',4,True)
    msg.isFullWidth=True
    for leg in ('base','upright'):
        ins.addIntegerSpinnerCommandInput(leg+'_inner',leg.title()+' first position',2,17,1,2)
    ext=group(ins,'addons','Part dimensions',True)
    for k,(title,kind) in extras.FIELDS.items():
        if k in OUTPUT_SWITCHES:continue
        v=extras.DEFAULTS[k]
        if kind=='mm':num(ext,'ext_'+k,title,v)
        elif kind=='text':ext.addStringValueInput('ext_'+k,title,v)
        elif kind=='bool':flag(ext,'ext_'+k,title,v)
        elif isinstance(kind[0],int):ext.addIntegerSpinnerCommandInput('ext_'+k,title,*kind,1,v)
        else:
            choices(ext,'ext_'+k,title,kind)
            if k=='box_side':ext.itemById('ext_'+k).listItems.item(kind.index(v)).isSelected=True
            if k=='gt_make':ext.itemById('ext_gt_make').listItems.item(kind.index(extras.timing.ONE)).isSelected=True
    for key,tip in extras.motor.HELP.items():ext.itemById('ext_'+key).tooltip=tip
    for key,tip in extras.frames.HINT.items():ext.itemById('ext_'+key).tooltip=tip
    for key,tip in {
        'ring_steps1':'At 0 degrees each step equals one plate pitch along X or Y. At 45 degrees a step moves one pitch on both axes.',
        'tap':'Plain pilot in the far ear. Set 0 for a starting diameter, or enter a measured value. No threads are modeled.',
        'lock_fit':'Radial clearance added to the mating tire profile. Print a fit test before making a set.',
        'spacing':'Standard uses the plate pitch with 1, 2 or 4 locations. For more locations or arbitrary angles select Custom spacing.',
        'align_spokes':'The first arc row sets a bridge direction. Custom arc rows share this direction. Disable to set every start angle.',
        'pulley_center':'Square and hex bores use the shaft diameter as the dimension across flats.',
        'bolt_n':'A coupler has two shaft ends. One screw per end makes two screws total.',
        'arm_grid':'Use 2 or 4 axial arms on a standard plate. Choose Custom spacing to allow other angles.',
        'groove_cut':'Automatic uses all available width after the two lip allowances and any flat bottom.',
        'shaft_fit':'Add this amount to the shaft diameter once. Set 0 for nominal diameter.',
        'shaft':'Set the shaft bore independently of the M5 bolt holes. Use Exact bore for a finished CAD diameter.',
        'reach':'Distance from the shaft axis to the first hole or start of a slot. Zero selects the nearest clear grid position.',
        'arm_length':'Distance from shaft axis to outer tip. Zero leaves half a pitch beyond the last center.',
        'mount_pitch':'Zero uses the common grid. Other values change arm spacing and automatic bolt radius increments.',
        'travel':'Distance between centers of the rounded slot ends. Each arm or flange location gets one slot.',
        'seat_fit':'Added once to the bearing outside diameter. Print a test before using a tight fit.',
        'shoulder':'Check the rear opening against the inner race. A zero selects the calculated opening.',
        'flare':'The full belt track stays flat. Each 45° transition adds its radial rise to the overall width.',
        'belt':'Width between the starts of the flanges. Include any desired running clearance.',
        'mount_drill':'Clearance diameter for motor or servo screws only. Zero uses the selected template.',
        'ear_span':'Horizontal screw spacing. Check a micro servo with calipers before printing.',
        'throw':'Distance from the shaft center to the link pin center.',
        **extras.timing.TIPS
    }.items():ext.itemById('ext_'+key).tooltip=tip

def plate_setup(ins,choices):
    flag(ins,'include_mounts','Include bearing mounts')
    g=group(ins,'bearing_options','Bearing layout',True)
    g.addIntegerSpinnerCommandInput('bearing_count','Bearing count',1,brg.MAX_COUNT,1,1)
    flag(g,'bearing_shared','Use same bearing specifications for all',True)
    flag(g,'bearing_extend','Extend plate around bearings',True).tooltip='Add material only around projecting housings. Clear to reject any overhang.'
    num(g,'bearing_gap','Extra clearance',.25).tooltip='Additional radial space between the housing and fastener envelope.'
    choices(g,'bearing_policy','Affected slots',brg.POLICIES)
    for i in range(1,brg.MAX_COUNT+1):
        pre=f'b{i}_'
        a=group(ins,'bearing_group_'+str(i),'Bearing '+str(i),True)
        choices(a,pre+'place','Position',brg.PLACES)
        a.itemById(pre+'place').tooltip='Auto centers one bearing or spaces several along the longer side at whole grid intervals.'
        choices(a,pre+'corner','Origin corner',brg.CORNERS)
        for key,title,init in [('x','X from corner',10.),('y','Y from corner',12.)]:
            num(a,pre+key,title,init).tooltip='Measured inward from the original plate bounds before fillets or extensions.'
        for key,title,maximum in [('col','Column',40),('row','Row',20)]:
            a.addIntegerSpinnerCommandInput(pre+key,title,1,maximum,1,1).tooltip='Count from lower left starting at 1. Between uses the space above and right of this point.'
        choices(a,pre+'seat','Bearing',('608',)+tuple(k for k in extras.BEARINGS if k!='608')+('Custom',))
        for key in brg.SPEC[1:]:
            num(a,pre+key,extras.FIELDS[key][0],extras.DEFAULTS[key])
        a.itemById(pre+'seat_fit').tooltip='Added once to OD. Positive values make the seat larger.'
        a.itemById(pre+'shoulder').tooltip='Rear opening diameter. Zero calculates it from the bearing.'

def layout(ins,k):
    count=0
    supported=k==geo.PLATE or gusset_bearings(ins,k) or frame_bearings(ins,k)
    enabled=supported and ins.itemById('include_mounts').value
    visible(ins.itemById('include_mounts'),supported)
    visible(ins.itemById('bearing_options'),enabled)
    if enabled:
        g=child(ins,'bearing_options')
        visible(g.itemById('bearing_extend'),not frame_bearings(ins,k))
        count=g.itemById('bearing_count').value
        shared=g.itemById('bearing_shared').value
        visible(g.itemById('bearing_shared'),count>1)
        visible(g.itemById('bearing_policy'),k==geo.PLATE and selected(ins,'plate_pattern') in (geo.SLOTTED,geo.SLOT_ONLY,geo.MANUAL))
    for i in range(1,brg.MAX_COUNT+1):
        parent=ins.itemById('bearing_group_'+str(i))
        visible(parent,enabled and i<=count)
        if not enabled or i>count:continue
        a=parent.children
        pre=f'b{i}_'
        mode=selected(a,pre+'place')
        for key in ('col','row'):visible(a.itemById(pre+key),mode in (brg.GRID,brg.BETWEEN))
        for key in ('corner','x','y'):visible(a.itemById(pre+key),mode==brg.OFFSET)
        custom=selected(a,pre+'seat')=='Custom'
        for key in brg.SPEC:
            visible(a.itemById(pre+key),(i==1 or not shared) and (custom or key not in brg.SPEC[1:4]))
    return enabled

def frame_bearings(ins,k):
    if k==extras.BOX:
        addons=child(ins,'addons')
        return (selected(addons,'ext_j_config')==extras.frames.hinge.STD
                and not addons.itemById('ext_j_wall').value)
    return k==extras.GUSSET and selected(child(ins,'addons'),'ext_gusset_shape')==extras.frames.BRACE

def gusset_bearings(ins,k):
    f=extras.frames
    return k==extras.GUSSET and selected(child(ins,'addons'),'ext_gusset_shape') in (f.TRI,f.FREE)

def bearing_entries(ins):
    g=child(ins,'bearing_options')
    entries=[]
    for i in range(1,g.itemById('bearing_count').value+1):
        pre=f'b{i}_'
        a=child(ins,'bearing_group_'+str(i))
        mode=selected(a,pre+'place')
        entry=dict(place=mode)
        if mode==brg.OFFSET:
            entry.update(corner=selected(a,pre+'corner'),x=mm(a.itemById(pre+'x')),y=mm(a.itemById(pre+'y')))
        if mode in (brg.GRID,brg.BETWEEN):
            entry.update(col=a.itemById(pre+'col').value,row=a.itemById(pre+'row').value)
        if i==1 or not g.itemById('bearing_shared').value:
            spec=dict(seat=selected(a,pre+'seat'))
            for key in brg.SPEC[1:]:
                if key in brg.SPEC[1:4] and spec['seat']!='Custom':continue
                spec[key]=mm(a.itemById(pre+key))
        entries.append(dict(entry,**spec))
    return entries

def plate_plan(ins,s,c,cache=None):
    g=child(ins,'bearing_options')
    entries=bearing_entries(ins) if ins.itemById('include_mounts').value else []
    args=(s,entries,g.itemById('bearing_extend').value,selected(g,'bearing_policy'),
          mm(g.itemById('bearing_gap')),c['head'],c['nut'])
    if cache:return cache.get('plate',args,lambda:brg.plate(*args))
    return brg.plate(*args)

def end_setup(ins,choices,state,des):
    bevel=group(ins,'bevel','Chamfers')
    choices(bevel,'side','Chamfer faces',finish.SIDES)
    flag(bevel,'link','Link chamfers to outside size')
    flag(bevel,'auto','Reduce or skip if necessary',True)
    for key,(title,mm0) in finish.DIMS.items():num(bevel,'bev_'+key,title,mm0)
    out=group(ins,FILES,'Copies and export')
    out.addIntegerSpinnerCommandInput('copies','Copies',1,20,1,1)
    hint=out.addTextBoxCommandInput('revision_hint','',
        'Use one copy for a revision. Preview appears beside the original. OK builds at the saved position and hides the previous build.',4,True)
    hint.isFullWidth=True
    hint.isVisible=False
    flag(out,'report','Show volume and solid mass after build')
    choices(out,'format','Export',('Off','STL','STEP','STL + STEP'))
    config=child(ins,'settings')
    _preset_choices(ins,choices,state,config)
    choices(config,'revision','Prior build',tuple(['New']+list(state['saved'])))
    flag(config,'supersede','Revise in place and hide previous build')
    config.addStringValueInput('save_as','Save new preset as','')
    flag(config,'remember','Save as Last used after OK',True)

def start_setup(ins,choices,state,des):
    state.clear()
    state.update(book={},saved={},busy=False,plan_cache=PlanCache(),preview_solids=PreviewSolids())
    supported=set(geo.KINDS+(gears.PART,)+extras.TYPES+(extras.CRANK,'Flanged bearing holder','Wheel','Tire'))
    batches={}
    root=des.rootComponent
    def collect(body,local):
        try:
            value=body.attributes.itemByName(ATTR,'recipe') or body.attributes.itemByName(LEGACY_ATTR,'recipe')
            if not value:return
            item=json.loads(value.value)
            if item['settings'].get('kind') not in supported:return
            token=item['batch']
            if token not in batches:batches[token]=(item,[],local)
            batches[token][1].append(body)
        except Exception:return
    for b in root.bRepBodies:collect(b,False)
    for occ in root.occurrences:
        if not occ.isLightBulbOn or getattr(occ,'isReferencedComponent',False):continue
        for b in occ.component.bRepBodies:
            if b.isLightBulbOn:collect(b,True)
    for i,(item,bodies,local) in enumerate(batches.values(),1):
        if len(bodies)==item['n']:
            state['saved'][str(i)+'  '+item['name']]=(item,bodies,local)
    group(ins,'settings','Presets and revisions')
    state['supported']=supported


def _preset_choices(ins,choices,state,config):
    state['initial']=snapshot(ins)
    file=HERE/'profiles.json'
    try:
        data,source=load_book(file.name)
        # Preserve unrelated retired recipes on disk, but keep them off the menu.
        active={k:v for k,v in data.items() if v['kind'] in state['supported']}
        hidden={k:v for k,v in data.items() if k not in active}
        preset_store.check_fields(active,state['initial'])
        state.update(book=active,hidden_book=hidden,source=source)
    except (OSError,ValueError,RecursionError) as exc:
        state['read_error']=(f'Could not load {file}. {exc} Back up and repair or rename that file, '
                             'then reopen GridForge.')
        config.addTextBoxCommandInput('preset_warning','',state['read_error'],5,True).isFullWidth=True
    choices(config,'recall','Load settings',tuple(['Current','Factory defaults']+list(state['book'])))


# Navigation controls, buttons and output settings do not belong in recipes.
_TRANSIENT = frozenset({
    'part_family', 'channel_type', 'save_defaults', 'restore_defaults', 'settings',
    'copy_bearing', 'retry_view', 'reset_part', 'apply_fix', 'copy_circle', FILES, 'preview', 'preview_delay'
})
_RECIPE_GROUPS = frozenset({'addons', 'bevel', 'print_options', PROFILES, 'bearing_options'})


def enumerate_inputs(ins):
    for field in ins:
        key = field.id
        if key in _TRANSIENT or key in ins.form.read_only:
            continue
        if key in _RECIPE_GROUPS or key.startswith(('gears_', 'bearing_group_')):
            yield from enumerate_inputs(field.children)
        else:
            yield field


def snapshot(ins):
    data={'_recipe_version':recipe_migration.SCHEMA_VERSION}
    for o in enumerate_inputs(ins):
        if hasattr(o,'selectedItem'):
            if o.selectedItem:data[o.id]=brg.choice_value(o.id,o.selectedItem.name)
        elif hasattr(o,'value'):
            data[o.id]=o.value
    return data

def restore(ins,data,prior_build=False):
    data = recipe_migration.upgrade(data, prior_build)
    for o in enumerate_inputs(ins):
        if o.id not in data:continue
        v=data[o.id]
        if o.id.startswith('gear_select'):
            # A restored count might have been filtered out for the previous gear.
            catalog=list(gear_ui.FIELDS[o.id[5:]][2])
            if v in catalog:gear_ui.populate(o,catalog,v)
            continue
        if o.id in ('gear_fit_driver','gear_fit_mate'):
            # Revalidate the stored label once the full set of inputs has been restored.
            gear_ui.populate(o,[v],v)
            continue
        if hasattr(o,'selectedItem'):
            v=brg.choice_label(o.id,v)
            for i in range(o.listItems.count):
                a=o.listItems.item(i)
                if a.name==v:
                    a.isSelected=True
                    break
        else:o.value=v

def control(ins,state,changed=None):
    c=child(ins,'settings')
    if changed=='recall':
        c.itemById('revision').listItems.item(0).isSelected=True
        key=selected(c,'recall')
        if key!='Current':
            data=state['book'].get(key,state['initial'])
            if key=='Factory defaults':data=dict(data,kind=selected(ins,'kind'))
            restore(ins,data)
    prev=state['saved'].get(selected(c,'revision'))
    if changed=='revision':
        c.itemById('supersede').value=False
        if prev:restore(ins,prev[0]['settings'],prior_build=True)
    if not (prev and prev[2]) and c.itemById('supersede').value:c.itemById('supersede').value=False
    visible(c.itemById('supersede'),prev and prev[2])
    visible(c.itemById('revision'),bool(state['saved']))
    visible(child(ins,FILES).itemById('revision_hint'),c.itemById('supersede').value)

def revision_target(ins,state):
    menu=child(ins,'settings')
    prev=state['saved'].get(selected(menu,'revision'))
    if not (prev and prev[2] and menu.itemById('supersede').value):
        return None
    if child(ins,FILES).itemById('copies').value!=1:
        raise ValueError('Use one copy when revising. Clear Revise in place to make several copies.')
    return prev


def common(ins,update):
    g=child(ins,PROFILES)
    fit=selected(ins,'fit')
    x1=selected(g,'printer')==X1
    default=not g.itemById('independent').value
    if update:
        visible(ins.itemById('fit_bore'),ins.itemById('fit').isVisible and fit==FIT[-1])
        for k in ('tool_size','outer_w','inner_w','first_w','layer_h','initial_h'):visible(g.itemById(k),not x1)
    d=mm(ins.itemById('fit_bore')) if fit==FIT[-1] else std.M5_FITS[FIT.index(fit)]
    grid,stock,head,nut=(mm(g.itemById(k)) for k in ('pitch_global','stock','head_actual','nut_actual'))
    printer=std.X1C if x1 else tuple(mm(g.itemById(k)) for k in ('tool_size','outer_w','inner_w','first_w','layer_h','initial_h'))
    if min(d,grid,stock,head,nut,*printer)<=0 or max(printer[4:])>.8*printer[0]+.0001:
        raise ValueError('Check positive profile dimensions and layer heights.')
    if d>=min(nut,head):
        raise ValueError("The hardware must be wider than its clearance hole.")
    if update:
        g.itemById('profile_info').text=(f"Nozzle {printer[0]:g}, outer / inner lines {printer[1]:g} / {printer[2]:g}, first line {printer[3]:g} mm. "
                                      f"Layers {printer[4]:g} / {printer[5]:g} mm. Pockets Ø{head+std.HEAD_ALLOWANCE:g} and {nut+std.NUT_ALLOWANCE:g} mm across flats.")
    return dict(d=d,p=grid,t=stock,head=head,nut=nut,printer=printer,default=default,x1=x1)

def bevel(ins,kind,update):
    group=child(ins,'bevel')
    linked=group.itemById('link').value
    conf=dict(auto=group.itemById('auto').value,side=selected(group,'side'))
    for key in finish.DIMS:
        o=group.itemById('bev_'+key)
        if update:visible(o,not linked or key=='outside')
        conf[key]=conf['outside'] if linked and key!='outside' else mm(o)
    return conf

def active_fields(ins,k,overrides=None):
    """Read the selectors that lead to visible options, including nested menus."""
    g=child(ins,'addons')
    modes=dict(overrides or {})
    while True:
        if k in (extras.PLATE,extras.WHEEL) and 'disk_rows' in modes:
            modes['circles']=modes['disk_rows']
        keys=extras.active_fields(k,modes)
        if k in (extras.PLATE,extras.WHEEL) and 'circles' in keys:
            keys.remove('circles')
            keys.add('disk_rows')
        pending=[key for key in keys if key not in modes and extras.FIELDS[key][1]!='mm']
        if not pending:
            return keys
        for key in pending:
            typ=extras.FIELDS[key][1]
            o=(ins if key in OUTPUT_SWITCHES else g).itemById('ext_'+key)
            if typ in ('bool','text') or isinstance(typ[0],int):
                modes[key]=o.value
            else:
                modes[key]=brg.choice_value(o.id,o.selectedItem.name) if o.selectedItem else extras.DEFAULTS[key]


def update_fields(ins,k):
    g=child(ins,'addons')
    keys=active_fields(ins,k)
    if 'shaft_now' in keys or 'shaft_next' in keys:
        mode=selected(g,'ext_shaft')
        if mode==extras.CUSTOM_SHAFT:value=g.itemById('ext_shaft_diameter').value
        elif mode==extras.EXACT:value=g.itemById('ext_axle').value
        elif mode in extras.running.SIZES:value=float(mode.split()[0])/10
        else:value=.5
        for key in ('shaft_now','shaft_next'):
            if key not in keys:continue
            if key=='shaft_next':
                other=selected(g,'ext_second')
                if other in extras.running.SIZES:value=float(other.split()[0])/10
            field=g.itemById('ext_'+key)
            if abs(field.value-value)>1e-8:field.value=value
    hidden=set()
    if k in (extras.GT2,extras.PULLEY) and not g.itemById('ext_tuning').value:
        # Keep non-default or invalid dimensions visible even in the short form.
        for key in ('gt_side','gt_play','gt_widen','gt_rise','gt_lip','hub_od','hub_length'):
            if key not in keys:continue
            o=g.itemById('ext_'+key)
            if o.isValidExpression and abs(o.value*10-extras.DEFAULTS[key])<1.e-8:hidden.add(key)
    for key in extras.FIELDS:
        if key not in OUTPUT_SWITCHES:
            visible(g.itemById('ext_'+key),key in keys and key not in hidden)
    return keys

def status(ins,message=''):
    item=ins.itemById('wheel_result')
    if message and item.text!=message:item.text=message
    visible(item,bool(message))

def read_fields(ins,k,c,overrides=None,active=None):
    g=child(ins,'addons')
    s=dict(kind=k,pitch=c['p'],bore=c['d'],thickness=c['t'],head_od=c['head'])
    if active is None:active=active_fields(ins,k,overrides)
    for key,(_,typ) in extras.FIELDS.items():
        if key not in active:continue
        if overrides and key in overrides:
            s[key]=overrides[key]
            continue
        o=(ins if key in OUTPUT_SWITCHES else g).itemById('ext_'+key)
        if typ=='mm':s[key]=mm(o)
        elif typ in ('bool','text') or isinstance(typ[0],int):s[key]=o.value
        else:s[key]=selected(g,'ext_'+key)
    if 'disk_rows' in s:s['circles']=s.pop('disk_rows')
    return s

def other(ins,k,c,update,overrides=None,cache=None,active=None):
    s=read_fields(ins,k,c,overrides,active)
    if k in extras.frames.BENT and selected(child(ins,'print_options'),'hole_profile')!='Round':
        s['force_faces']=True
    if k==extras.MOTOR and s.get('mp_t'):
        s['thickness']=s['mp_t']
    if (gusset_bearings(ins,k) or frame_bearings(ins,k)) and ins.itemById('include_mounts').value:
        bearing=child(ins,'bearing_options')
        s.update(gusset_entries=bearing_entries(ins),bearing_extend=bearing.itemById('bearing_extend').value,
                 bearing_gap=mm(bearing.itemById('bearing_gap')))
        if frame_bearings(ins,k):s['frame_entries']=s.pop('gusset_entries')
    s['inner_line']=c['printer'][2]
    s['edge_allow']=c['edge_allow']
    if k in extras.frames.hinge.PROFILES:extras.frames.hinge.normalize(s)
    s['outer_bevel']=c['outer_bevel']
    s['bed_limit']=std.BED if c['x1'] else None
    if k==extras.GT2:
        s['line']=c['printer'][1]
        s['nozzle']=c['printer'][0]
    def calculate():
        options=dict(s)
        if k==extras.WHEEL:options['wheel_rows']=[]
        plan=extras.plan(k,options)
        return plan,tuple(options.get('wheel_rows',()))
    plan,rows=cache.get('accessory',s,calculate) if cache else calculate()
    s['plan']=plan
    if k==extras.WHEEL:s['wheel_rows']=list(rows)
    return s

def copy_bearing(ins,prior=None):
    """One-time transfer. No links to existing bodies and no write on a failed fit."""
    c=common(ins,False)
    conf=bevel(ins,extras.WHEEL,False)
    c.update(edge_allow=max(conf['holes'],conf['slots'],conf['pockets']),outer_bevel=conf['outside'])
    stored={}
    for key,val in (prior or {}).items():
        name=key[4:]
        if name in extras.FIELDS:
            stored[name]=val*10 if extras.FIELDS[name][1]=='mm' else val
    holder=other(ins,extras.FLANGE,c,False,stored)
    changes,radius,source=brg.mounting_rows(holder['plan'],c['p'],holder.get('arm_grid',extras.patterns.GRID))
    group=child(ins,'addons')
    old_od=mm(group.itemById('ext_wheel_od'))
    wall=std.mounting_wall(c['printer'][2],c['edge_allow'])
    need=radius+max(c['head']/2,c['d']/2+wall)
    if group.itemById('ext_spoked').value:
        need+=wall+mm(group.itemById('ext_rim_mm'))
    if old_od/2<need-1e-7:
        changes['wheel_od']=math.ceil(2*(need+.2)/c['p']-1e-8)*c['p']
    # Preflight all requested changes before touching the dialog.
    trial=other(ins,extras.WHEEL,c,False,changes)
    wheel=trial['plan'].parts[0]
    target=[h for op in wheel.ops if op.label=='Mounting circles' for h in op.loops]
    if len(source)!=len(target) or not all(any(math.hypot(x-h.x,y-h.y)<1.e-6 for h in target) for x,y in source):
        raise ValueError('Cannot reproduce all bearing positions. The wheel settings have been left unchanged.')
    writes=[]
    for key,value in changes.items():
        obj=group.itemById('ext_'+key)
        typ=extras.FIELDS[key][1]
        if typ=='mm':
            writes.append((obj,'value',obj.value,value/10))
        elif isinstance(typ[0],int):
            writes.append((obj,'value',obj.value,value))
        else:
            item=next(obj.listItems.item(i) for i in range(obj.listItems.count) if obj.listItems.item(i).name==value)
            writes.append((obj,'selectedItem',obj.selectedItem,item))
    def apply(obj,key,x):
        if key=='selectedItem':x.isSelected=True
        else:obj.value=x
    try:
        for obj,key,old,new in writes:apply(obj,key,new)
    except Exception:
        for obj,key,old,new in reversed(writes):apply(obj,key,old)
        raise
    info=f"Copied {len(source)} positions from {holder['seat']} {holder['housing'].lower()}."
    shaft=brg.seat(holder).inner
    center=next(op.loops[0] for op in wheel.ops if op.label=='Center')
    if trial.get('pulley_center')==extras.timing.SEAT:
        info+=' The wheel retains its own bearing seat.'
    elif hasattr(center,'radius'):
        bore=2*center.radius
        if bore<shaft-1.e-6:
            info+=f" Check shaft sizing. Bearing ID {shaft:g} mm, wheel bore {bore:g} mm."
    else:
        info+=' Check the shaft profile and fit separately.'
    if 'wheel_od' in changes:info+=f" Wheel OD grew from {old_od:g} to {changes['wheel_od']:g} mm."
    if holder.get('mount_pattern')==brg.SLOTS:info+=' Used the inner ends of the slots.'
    return info

def save_book(ins,state):
    group=child(ins,'settings')
    label=group.itemById('save_as').value.strip()
    auto=group.itemById('remember').value
    if not (label or auto):return
    if state.get('read_error'):
        raise ValueError(state['read_error'])
    if label in state.get('hidden_book',{}):
        raise ValueError('An older part already uses this name. Choose a different preset name.')
    if label in ('Last used','Current','Factory defaults'):
        raise ValueError('Choose a different preset name.')
    data=snapshot(ins)
    book=state['book'].copy()
    if auto:book['Last used']=data
    if label:book[label]=data
    combined={**state.get('hidden_book',{}),**book}
    source=preset_store.save(HERE/'profiles.json',combined,state['source'])
    state.update(book=book,source=source)


def pivot_scope(ins):
    """Never show a previous member after switching the profile or output."""
    hinge=extras.frames.hinge
    kind=selected(ins,'kind')
    if kind not in hinge.PROFILES:return None
    controls=child(ins,'addons')
    mode=selected(controls,'ext_j_config')
    if mode==hinge.STD and not controls.itemById('ext_j_wall').value:return None
    inner=selected(controls,'ext_j_inner') if mode==hinge.PAIR else None
    posed=mode==hinge.PAIR and controls.itemById('ext_j_view').value
    return (kind,mode,inner,posed,child(ins,FILES).itemById('copies').value)


def generate(ins,des,state,settings,builder,preview=False):
    out=child(ins,FILES)
    copies=out.itemById('copies').value
    prev=revision_target(ins,state)
    solids=state.get('preview_solids') if preview else None
    if solids is not None:
        key=solids.key(settings,copies)
        if solids.show(des,settings,key):return
        noted=len(settings.get('_notes',[]))
    # Keep preview away from the original. Cancel must leave its visibility alone.
    if prev and not preview:
        settings['_origin']=prev[0]['origin']
    up=settings.get('orient_up')
    made=[]
    for j in range(copies):
        batch=builder(settings)
        if preview and settings.get('j_view') and settings.get('j_config')==extras.frames.hinge.PAIR:
            angle=extras.frames.hinge.preview_angle(settings)
            batch[1]=fusion_output.pose_channel(batch[1],settings,angle)
            for i in range(2,len(batch)):
                batch[i]=fusion_output.pose_tube(batch[i],settings,angle,i)
        elif up:
            rotated=[]
            for body in batch:
                cursor=rotated[-1].boundingBox.maxPoint.x+1.27 if rotated else None
                rotated.append(fusion_output.lay(body,up,cursor))
            batch=rotated
        if not preview:
            recipe=dict(settings=snapshot(ins),batch=uuid.uuid4().hex,n=len(batch),
                        origin=settings['_placed'],name=batch[0].name)
            for b in batch:b.attributes.add(ATTR,'recipe',json.dumps(recipe,separators=(',',':')))
        made.extend(batch)
    if solids is not None:solids.keep(key,made,settings.get('_notes',[])[noted:],pivot_scope(ins))
    if prev and not preview:
        for b in prev[1]:b.isLightBulbOn=False
    if not preview:
        msg=list(dict.fromkeys(settings.get('_notes',[])))
        try:save_book(ins,state)
        except Exception as exc:msg.append('Settings were not saved. '+str(exc))
        fmt=selected(out,'format')
        pending=[]
        if fmt!='Off':
            try:msg.append(fusion_output.export(des,made,fmt,pending))
            except Exception as exc:msg.append('Export failed. '+str(exc))
        vol=sum(b.volume for b in made)
        report=f'{len(made)} connected bodies. {vol:.2f} cm³, {1.24*vol:.1f} g solid at 1.24 g/cm³.'
        core.Application.get().log(report)
        if msg or out.itemById('report').value:
            text='\n'.join([report]+msg)
            if pending:
                state['step_job']=(pending,text,std.TITLE)
            else:
                core.Application.get().userInterface.messageBox(text,std.TITLE)
