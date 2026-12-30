"""Create stock fields, arrange controls and format part summaries."""
import adsk.core as core

from . import menus, session_ui, defaults_ui as defaults, extras, gear_ui, gears, geometry as geo, workflow as wf
from .part_settings import COUNTS, LEG_FIELDS, LENGTHS, SAVING_MENU, SPACER_SIZES, fields
from .standards import FIXED, PARAMETRIC


# Keep the recipe key independent of the two visible selectors. A new part
# must not change which channels belong to the drop-down.
CHANNELS = extras.frames.hinge.PROFILES + (extras.STEP,)
BASE_PARTS = (defaults.GENERAL,) + geo.KINDS + (gears.PART,)
FAMILIES = BASE_PARTS + ('Channels',) + tuple(k for k in extras.TYPES if k not in CHANNELS)


def select_family(ins):
    family = wf.selected(ins, 'part_family')
    kind = wf.selected(ins, 'channel_type') if family == 'Channels' else family
    session_ui.select(ins.itemById('kind'), kind)


def create_controls(ins, choices, state, design):
    choices(ins, 'kind', 'Part', BASE_PARTS + extras.TYPES)
    ins.itemById('kind').isVisible = False
    choices(ins, 'part_family', 'Part', FAMILIES)
    choices(ins, 'channel_type', 'Channel type', CHANNELS)
    ins.itemById('channel_type').tooltip = (
        'Choose a profile. U, C and box channels also support nested pivots.'
    )
    wf.flag(ins, 'preview', 'Live preview', session_ui.preview_default())
    choices(ins, 'preview_delay', 'Preview delay', session_ui.PREVIEW_DELAYS)
    session_ui.select(ins.itemById('preview_delay'), session_ui.preview_delay_default())
    status = ins.addTextBoxCommandInput('wheel_result', '', ' ', 6, True)
    status.isFullWidth = True
    status.isVisible = False
    session_ui.actions(ins)
    ins.begin()
    defaults.actions(ins)
    wf.wheel_switches(ins)
    wf.start_setup(ins, choices, state, design)
    state['root_inputs'] = ins
    wf.setup(ins, choices)
    defaults.create(ins, choices)
    create_stock_inputs(ins, choices)
    wf.pattern_setup(ins)
    wf.plate_setup(ins, choices)
    gear_ui.create(ins)
    ins.addTextBoxCommandInput('compatibility', '', ' ', 4, True).isFullWidth = True
    wf.shared_setup(ins, choices)
    wf.end_setup(ins, choices, state, design)
    ins.addTextBoxCommandInput('summary', '', ' ', 9, True).isFullWidth = True


def create_stock_inputs(ins, choices):
    choices(ins, 'mode', 'Build mode', (PARAMETRIC, FIXED))
    for key, (label, high) in COUNTS.items():
        minimum = 0 if key.startswith('last_') else 1
        if key in ('base_positions', 'upright_positions', 'holes', 'columns'):
            minimum = 2
        initial = 1 if key in ('base_first', 'upright_first') else geo.DEFAULTS[key]
        ins.addIntegerSpinnerCommandInput(key, label, minimum, high, 1, initial)
    for leg in ('base','upright'):
        choices(ins,leg+'_pattern',leg.capitalize()+' pattern ('+('XY' if leg=='base' else 'XZ')+')',geo.LEG_PATTERNS)
        choices(ins,leg+'_direction',leg.capitalize()+' slot direction',geo.DIRECTIONS)
    choices(ins, 'plate_pattern', 'Plate pattern', geo.PLATE_PATTERNS)
    choices(ins,'slot_axis','Slot direction',geo.PLATE_AXES)
    choices(ins,'spacer_size','Spacer length',SPACER_SIZES)
    ins.addIntegerSpinnerCommandInput('spacer_count','Plate thicknesses',1,80,1,2)
    wf.num(ins,'spacer_clearance','Extra length',0.)
    choices(ins, 'beam_pattern', 'Beam pattern', geo.BEAM_PATTERNS)
    for part, menu in SAVING_MENU.items():
        choices(ins, menu, 'Filament saving', geo.SAVING[part])
    choices(ins, 'ends', 'Single-row ends', geo.ENDS)
    choices(ins, 'corners', 'Plate / tip corners', geo.CORNERS)
    for key, label in LENGTHS.items():
        if key == 'head':
            choices(ins, 'pocket', 'Recess', geo.SEATS)
        ins.addValueInput(key, label, 'mm', core.ValueInput.createByReal(geo.DEFAULTS[key]/10))


def arrange(ins, state):
    k=wf.selected(ins,'kind')
    channel=k in CHANNELS
    session_ui.select(ins.itemById('part_family'),'Channels' if channel else k)
    if channel:session_ui.select(ins.itemById('channel_type'),k)
    wf.visible(ins.itemById('channel_type'),channel)
    general=k==defaults.GENERAL
    defaults.layout(ins,k,state.get('shown_kind')!=k)
    wf.visible(ins.itemById('retry_view'),not general and ins.itemById('preview').value)
    wf.visible(ins.itemById('preview_delay'), ins.itemById('preview').value)
    if state.get('shown_kind')!=k:
        state['shown_kind']=k
        state.pop('view_fitted',None)
    gear=k==gears.PART
    extra=k in extras.TYPES
    angle=k==geo.ANGLE
    outer=angle and wf.selected(ins,'mount')==geo.OUTER
    manual=(k==geo.BEAM and wf.selected(ins,'beam_pattern')==geo.MANUAL or
            k==geo.PLATE and wf.selected(ins,'plate_pattern')==geo.MANUAL)
    for key in ('joint','match'):wf.visible(ins.itemById(key),outer)
    for key in ('base_stock','upright_stock'):wf.visible(ins.itemById(key),outer and not ins.itemById('match').value)
    for key in ('base_inner','upright_inner'):wf.visible(ins.itemById(key),angle and not outer)
    wf.visible(ins.itemById('mount'),angle)
    wf.visible(ins.itemById('joint_note'),angle)
    wf.visible(ins.itemById('pattern_note'),manual)
    wf.visible(ins.itemById('layout_text'),manual)
    wheel=k==extras.WHEEL
    for switch in wf.OUTPUT_SWITCHES:wf.visible(ins.itemById('ext_'+switch),wheel)
    wf.visible(ins.itemById('copy_bearing'),wheel and ins.itemById('ext_make_wheel').value)
    expanded=extra or k in (geo.SPACER,geo.BEAM,geo.PLATE)
    wf.visible(ins.itemById('addons'),expanded)
    active=wf.update_fields(ins,k) if expanded else None
    arm=k==geo.BEAM and 'arm' in active
    if arm:
        for key in ('pattern_note','layout_text'):wf.visible(ins.itemById(key),False)
    wf.visible(ins.itemById('copy_circle'),k==geo.SPACER)
    if k==extras.BOX:
        wf.visible(wf.child(ins,'addons').itemById('ext_box_side'),'box_side' in active and ins.itemById('include_mounts').value)
    linked=k==geo.SPACER and wf.selected(wf.child(ins,'addons'),'ext_spacer_layout')!=extras.frames.SINGLE
    mounted=wf.layout(ins,k)
    if k==geo.PLATE and len(active)>1:mounted=True
    wf.visible(ins.itemById('slot_axis'),k==geo.PLATE and wf.selected(ins,'plate_pattern') in (geo.SLOT_ONLY,geo.SLOTTED))
    for key in ('spacer_size','spacer_clearance'):wf.visible(ins.itemById(key),k==geo.SPACER)
    wf.visible(ins.itemById('spacer_count'),k==geo.SPACER and wf.selected(ins,'spacer_size')==SPACER_SIZES[1])
    keys=set()
    if general:keys={'ends','corners','radius'}
    elif not gear and not extra and not arm:
        k,seat,keys=fields(ins)
        if not wf.child(ins,wf.PROFILES).itemById('independent').value:
            keys.difference_update(('bore','pitch','thickness','head','flats'))
    wf.visible(ins.itemById('mode'),not (gear or extra or arm or linked or manual or mounted or 'offset' in keys))
    for key in list(LENGTHS)+list(COUNTS)+list(SAVING_MENU.values())+LEG_FIELDS+['pocket','ends','corners','beam_pattern','plate_pattern']:
        wf.visible(ins.itemById(key),key in keys)
    gear_ui.show_groups(ins,gear)
    wf.visible(ins.itemById('compatibility'),gear or k==extras.GT2)
    return k, mounted, active


def _gear_summary(ins,s):
    layout=s['plan']
    rows=gears.compatible(layout,s['gear'])
    labels=[]
    for n,mates in rows:
        line=', '.join(str(z)+'T/'+str(gap) for z,gap in mates[:12])
        if len(mates)>12:line+=' ...'
        labels.append(str(n)+'T to '+(line or 'no on-grid match'))
    ins.itemById('compatibility').text=s.get('fit_note') or ("Tooth matches / grid spaces. Check hubs separately.\n"+'\n'.join(labels))
    return layout.text+' '+' '.join(layout.warnings+s['_notes'])+' Fixed size.'


def _accessory_summary(ins,s):
    k=s['kind']
    if k==extras.WHEEL:
        if not s['make_wheel']:
            message='Tire only. Select Generate wheel to add mounting holes or slots.'
        elif not s.get('circles'):
            message='No mounting rows. Choose 1 or more to add holes or slots to the wheel.'
        else:
            message='\n'.join(s['wheel_rows'])
        if s['make_wheel']:
            label='Wheel and tire' if s['make_tire'] else 'Wheel only'
            message=label+f". Wheel OD {s['wheel_od']:g} mm. "+message
        wf.status(ins,message)
    if k==extras.GT2:
        parts=s['plan'].parts
        ins.itemById('compatibility').text='Separate parts in mm. '+' / '.join(p.name for p in parts)
    return s['plan'].text+' '+' '.join(s['_notes'])+' Fixed size.'


def _stock_summary(ins,s):
    k,seat=s['kind'],s['pocket']
    outer=k==geo.ANGLE and s['mount']==geo.OUTER
    features = s['_stock_layout'].parts[0].features if k != geo.SPACER else []
    p,t=s['pitch'],s['thickness']
    if k == geo.ANGLE:
        jobs=features[2:]
        note=f"Width {s['width']*p:g} mm. "
        for key,plane in [('base','XY'),('upright','XZ')]:
            end=s[key+'_positions']*p+geo.shift_mm(s,key)
            holes=int(sum(f.nx.n*f.ny.n for f in jobs if f.plane==plane and f.shape=='round'))
            slot=next((f for f in jobs if f.plane==plane and f.shape in ('slot','vslot')),None)
            items=[]
            if holes:
                items.append(str(holes)+(' hole' if holes==1 else ' holes'))
            if slot:
                n=int(slot.nx.n*slot.ny.n)
                items.append(str(n)+(' slot' if n==1 else ' slots')+f' {slot.a.n+slot.b.n:g} x {slot.b.n:g} mm')
            note+=f"{key.capitalize()} {end:g} mm ({', '.join(items)}). "
        if s['saving']!=geo.SOLID and len(geo.round_legs(s))==1:
            note+="Windows on "+geo.round_legs(s)[0]+" only. "
        ins.itemById('joint_note').text=geo.alignment(s)+(" Check both stock thicknesses for alignment." if outer else " Inner starts at 2. Slots follow this limit.")
        note+=' '+geo.joint_warning(s,wf.mm(wf.child(ins,wf.PROFILES).itemById('head_actual')))
    elif k == geo.SPACER:
        note = f"Length {s['height']:g} mm. Wall {(s['diameter'] - s['bore'])/2:g} mm."
    else:
        cols, rows = (s['holes'], 1) if k == geo.BEAM else (s['columns'], s['rows'])
        cuts = features[1:]
        total = int(sum(f.nx.n*f.ny.n for f in cuts if f.shape=='round' and f.distance.n==t))
        note = f"{cols*p:g} x {rows*p:g} x {t:g} mm. {total} through hole" + ("s." if total!=1 else ".")
        if k==geo.PLATE and s['plate_pattern']==geo.OUTSIDE:
            if min(geo.last_col(s)-s['first_col']+1,geo.last_row(s)-s['first_row']+1)<3:
                note += " No interior sites on this grid."
        if seat != geo.PLAIN:
            note += f" Pockets underneath. Floor {t-s['depth']:g} mm."
    if geo.is_manual(s):
        note+=f" Slots: {sum(a!=b for j,a,b in geo.custom_rows(s))}."
    if geo.slotted(s):
        slot = features[-1]
        note += f" Slots: {int(slot.nx.n*slot.ny.n)}. Each {slot.a.n+slot.b.n:g} x {slot.b.n:g} mm."
    elif s['saving']==geo.OFFSET:
        cuts=[f for f in features if f.shape=='scallop']
        removed=sum(f.area*f.nx.n*f.ny.n*t for f in cuts)
        note+=f" Offset windows: {int(sum(f.nx.n*f.ny.n for f in cuts))}. Removed {removed/1000:.2f} cm³."
        if min(s['rib'],s['offset'])<1:
            note+=' Thin material under 1 mm.'
        if seat==geo.PLAIN and s['bore']/2+s['offset']<wf.mm(wf.child(ins,wf.PROFILES).itemById('head_actual'))/2:
            note+=' The bolt head may overhang a cutout.'
    elif s['saving'] != geo.SOLID:
        windows = [f for f in features if f.op=='cut' and f.shape=='box']
        removed = sum(f.a.n*f.b.n*f.nx.n*f.ny.n*t for f in windows)
        number = int(sum(f.nx.n*f.ny.n for f in windows))
        note += f" Cutouts: {number}. Removed volume {removed/1000:.2f} cm³."
        if len(windows)==1:
            w = windows[0]
            note += f" Each {w.a.n:g} x {w.b.n:g} mm."
    if k==geo.ANGLE:
        note+=' Checks all holes and slots at build.'
    elif s['saving']!=geo.SOLID:
        note+=' On build: check one solid and every hole rim.'
    note+=f" Ø{s['bore']:g} mm. "+' '.join(s['_notes'])
    if s['mode'] == FIXED:
        note += ' Fixed size. Regenerate to resize.'
    return note


def summary(ins, kind, mounted, settings):
    if kind == defaults.GENERAL:
        return settings['note']
    if kind == gears.PART:
        return _gear_summary(ins, settings)
    if kind in extras.TYPES or mounted or 'plan' in settings:
        return _accessory_summary(ins, settings)
    return _stock_summary(ins, settings)


def show_settings(ins, state, kind, mounted, settings):
    if 'print_note' in settings:
        wf.child(ins, 'print_options').itemById('print_summary').text = settings['print_note']
    if kind != defaults.GENERAL:
        session_ui.remember_pattern(state, kind, settings)
    if kind != extras.WHEEL:
        wf.status(ins)
    if settings.get('j_frame', (0, 1)) != (0, 1) and settings.get('j_config') != extras.frames.hinge.INNER:
        state['pivot_note'] = (
            f"Arc turned to fit ({settings['j_start']}° to {settings['j_end']}°). Pivot and radius unchanged."
        )
    return summary(ins, kind, mounted, settings)


def pivot_error(ins, state, note, hold=None):
    prefix = 'OK disabled. Any visible part is the last valid preview. ' if hold else 'Preview paused. '
    state.update(pivot_note=prefix + note, hold_preview=hold)
    wf.status(ins, state['pivot_note'])


def show_error(ins, state, exc):
    if ins.itemById('compatibility').isVisible:
        ins.itemById('compatibility').text = ' '
    wf.child(ins, 'print_options').itemById('print_summary').text = 'Preview paused. Check the message above.'
    error = str(exc)
    fix = getattr(exc, 'joint_fix', None)
    note = session_ui.offer(ins, state, error, fix)
    if fix or ins.locations.get(ins.last_edit) == 'joint' or any(
            term in error.lower() for term in menus.PIVOT_MESSAGES):
        state['pivot_error'] = note
        scope = wf.pivot_scope(ins) if ins.itemById('preview').value else None
        cache = state.get('preview_solids')
        pivot_error(ins, state, note, scope if cache and cache.can_restore(scope) else None)
    else:
        wf.status(ins, 'OK and preview paused. ' + note)
    return note


def preview_success(ins, state, settings, before):
    status = ins.itemById('summary')
    if 'before_failure' in state:
        status.text = state.pop('before_failure')
    extra = ' '.join(dict.fromkeys(settings.get('_notes', [])[before:]))
    if extra and extra not in status.text:
        status.text += ' ' + extra
    if state.pop('preview_failed', False):
        if settings['kind'] == extras.WHEEL:
            _accessory_summary(ins, settings)
        else:
            wf.status(ins)
        if ins.panels['joint'].isVisible:
            ins.pivot_feedback(state.get('pivot_note', ''))


def preview_failure(ins, state, exc):
    state['preview_failed'] = True
    state.pop('hold_preview', None)
    message = str(exc)
    if 'over_constrain' in message.lower() or 'over constrain' in message.lower():
        message = 'Fusion could not constrain this sketch. Set Build mode to Fixed size to retry. ' + message
    state.setdefault('before_failure', ins.itemById('summary').text)
    ins.itemById('summary').text = 'Preview incomplete. No part was confirmed.'
    wf.status(ins, 'Preview failed. ' + message + ' Edit the settings or choose Refresh preview.')
    if ins.panels['joint'].isVisible:
        ins.pivot_feedback('Preview failed. ' + message, state.get('fix'))
