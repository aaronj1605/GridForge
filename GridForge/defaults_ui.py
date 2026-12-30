"""Global defaults, session overrides and orientation-aware mounting holes."""
from . import workflow as wf, session_ui, extras, geometry as geo, print_profile as pp
from . import finish, preset_store, orientation

GENERAL = 'General Settings'
ACTIONS = ('save_defaults', 'restore_defaults')
FRAME = orientation.PARTS
SHARED = set('fit fit_bore pitch_global stock head_actual nut_actual printer tool_size outer_w inner_w first_w layer_h initial_h mode radius ends corners side link auto'.split())
SHARED.update('bev_'+k for k in finish.DIMS)


LOCAL = {'independent','bore','pitch','thickness','head','flats','gear_bore','gear_grid'}


def actions(ins):
    msg = ins.addTextBoxCommandInput('general_help', '',
        'Set defaults here, then select a part above. Save defaults keeps them for future sessions. '
        'OK on this page saves and closes without building a part.', 4, True)
    msg.isFullWidth = True
    for key, title in zip(ACTIONS, ('Save defaults', 'Restore factory defaults')):
        obj = ins.addBoolValueInput(key, title, False, '', False)
        try: obj.text = title
        except (AttributeError, RuntimeError): pass
    wf.flag(ins, 'override_defaults', 'Override defaults for this part').tooltip = (
        'Keep a separate set of shared values for this part type while this dialog is open. Clear to use General Settings.')


def create(ins, choices):
    orientation.create(ins,choices)


def capture(ins, local=False):
    fields = session_ui.inputs(ins)
    values = {}
    for k in (SHARED | LOCAL if local else SHARED):
        if k not in fields:continue
        o = fields[k]
        values[k] = o.selectedItem.name if hasattr(o,'selectedItem') else o.value
    return values


def apply(ins, values):
    fields = session_ui.inputs(ins)
    for key, val in values.items():
        if key in fields and (key in SHARED or key in LOCAL):
            o = fields[key]
            if hasattr(o,'selectedItem') or o.value != val or not getattr(o,'isValidExpression',True):
                session_ui.select(o, val)


def init(ins, state):
    factory = capture(ins)
    state.update(factory=factory, global_profile=factory.copy(), local_profiles={}, defaults_source=None)
    try:
        data, source = wf.load_book('defaults.json')
        if (source is not None or data) and (set(data) != {'Global'} or data['Global']['kind'] != GENERAL):
            raise ValueError('Unrecognized defaults file.')
        preset_store.check_fields(data, factory)
        apply(ins, data.get('Global', {}))
        state.update(global_profile=capture(ins), defaults_source=source)
    except (OSError, ValueError, TypeError, RecursionError, RuntimeError) as exc:
        apply(ins, factory)
        state['defaults_error'] = 'Could not read defaults.json. Back up and rename the file before saving. '+str(exc)
        ins.itemById('general_help').text = state['defaults_error']


def save(ins, state):
    if state.get('defaults_error'):
        raise ValueError(state['defaults_error'])
    profile = capture(ins)
    data = {'Global': dict(profile, kind=GENERAL)}
    state['defaults_source'] = preset_store.save(wf.HERE/'defaults.json', data, state['defaults_source'])
    state['global_profile'] = profile


def change(ins, state, key):
    old, k = state.get('shown_kind'), wf.selected(ins, 'kind')
    orientation.change(ins,state,key,old,k)
    check = ins.itemById('override_defaults')
    local = state['local_profiles']
    if key == 'restore_defaults':
        apply(ins, state['factory'])
        state['global_profile'] = state['factory'].copy()
        return 'Factory settings loaded. Save defaults to keep them.'
    if key == 'reset_part' or (key == 'override_defaults' and not check.value):
        local.pop(k, None)
        check.value = False
        apply(ins, state['global_profile'])
        apply(ins, {k:state['initial'][k] for k in LOCAL if k in state['initial']})
    if key == 'kind' and old != k:
        if old == GENERAL or not check.value:
            state['global_profile'] = capture(ins)
        else:
            local[old] = capture(ins, local=True)
        check.value = k in local
        if not check.value:
            apply(ins, {name:state['initial'][name] for name in LOCAL if name in state['initial']})
        apply(ins, local.get(k, state['global_profile']))
    if key in ('recall','revision'):
        name = wf.selected(wf.child(ins,'settings'), key)
        if name not in ('Current','New'):
            if k == GENERAL:
                state['global_profile'] = capture(ins)
            else:
                check.value = True
    if key in SHARED or key in LOCAL:
        if k == GENERAL:
            state['global_profile'] = capture(ins)
        elif not check.value:
            check.value = True


def layout(ins, k, switching):
    general = k == GENERAL
    for key in (*ACTIONS, 'general_help'):
        wf.visible(ins.itemById(key), general)
    for key in ('override_defaults', 'reset_part'):
        wf.visible(ins.itemById(key), not general)
    out = wf.child(ins, wf.FILES)
    for key in ('copies','report','format'):
        wf.visible(out.itemById(key), not general)
    if general:
        wf.visible(out.itemById('revision_hint'), False)
    for key in ('save_as','remember','supersede'):
        if key != 'supersede' or general:
            wf.visible(wf.child(ins,'settings').itemById(key), not general)
    group = wf.child(ins, wf.PROFILES)
    if switching:
        ins.itemById(wf.PROFILES).isExpanded = general
    wf.visible(group.itemById('independent'), not general)
    orientation.layout(ins,k)
    custom=group.itemById('independent').value
    uses_stock=k in FRAME and (not custom or k in extras.TYPES)
    if k==extras.MOTOR and wf.child(ins,'addons').itemById('ext_mp_t').value:uses_stock=False
    if k==geo.SPACER:uses_stock=wf.selected(ins,'spacer_size')!='Custom length'
    wf.visible(group.itemById('stock'),general or uses_stock or k==extras.PLATE)
    wf.visible(ins.itemById('fit'),general or not custom or k in extras.TYPES)


def general_values(ins, c, conf):
    if wf.mm(ins.itemById('radius')) < 0 or not all(0 <= conf[key] < 100 for key in finish.DIMS):
        raise ValueError('Check the corner radius and chamfer sizes. Use 0 to disable.')
    if c['d'] >= c['p']:
        raise ValueError('Grid pitch must exceed the hole diameter.')
    note = f"Grid {c['p']:g} mm. Stock {c['t']:g} mm. Clearance Ø{c['d']:g} mm."
    return dict(kind=GENERAL, note=note)


def shape(ins, s, c, conf):
    k = s['kind']
    if k not in FRAME:
        return
    cfg = orientation.configure(ins,s,c,conf)
    s['roof_count']=0
    if not cfg:
        return
    count = 0
    if 'plan' in s:
        if k==geo.PLATE and s['pocket']!=geo.PLAIN and pp.direction(cfg,'XY'):
            raise ValueError('Choose Round for sideways recessed holes or set Recess to Through only.')
        s['plan'], count = pp.sections(s['plan'], cfg, s['thickness'], bearing_plate=(k==geo.PLATE))
    elif k in geo.KINDS:
        s['roof'] = cfg
        model = pp.stock(s['_stock_layout'], s) if '_stock_layout' in s else geo.plan(s)
        s['_stock_layout'] = model
        for name,plane in cfg['faces'].items():
            n=sum(int(f.nx.n*f.ny.n) for part in model.parts for f in part.features
                  if f.plane==plane and f.path and f.shape!='scallop')
            if n:cfg['counts'][name]=n
            count+=n
        if count:
            if s['pocket'] != geo.PLAIN:
                raise ValueError('For sideways recessed holes choose Round under Horizontal holes or set Recess to Through only.')
            room = s['pitch']/2-cfg['r']
            if s['saving'] == geo.OFFSET:
                room = min(room, s['offset'])
            if room < cfg['wall']+cfg['rise']-.00001:
                raise ValueError(f"Allow {cfg['wall']+cfg['rise']:.2f} mm around holes or choose Round.")
            s['mode'] = 'Fixed size'
    s['roof_count'] = count
    if count:
        names=', '.join(f'{name} ({n})' for name,n in cfg['counts'].items())
        s['print_note']+=f"Relief on {names}. Rise {cfg['rise']:.2f} mm."
        s['_notes'].append(f"Teardrop relief. Up {cfg['up']}, rise {cfg['rise']:.2f} mm.")
    else:
        s['print_note']+='No eligible openings on the selected faces.'
        s['_notes'].append(f"No eligible sideways holes for print up {cfg['up']}.")
