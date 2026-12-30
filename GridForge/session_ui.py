"""Per-dialog defaults, explicit corrections and preview preferences."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from . import bearings as brg, workflow as wf, extras, gears, geometry as geo, gear_ui

# Keep the last transferable geometry for the duration of this add-in run.
_last_pattern=None
PREVIEW_DELAYS = {
    'Immediate': 0, '0.5 seconds': 0.5, '1 second': 1, '2 seconds': 2,
    '3 seconds': 3, '5 seconds': 5,
}
ACTIONS = {
    'copy_circle': ('Copy last pattern','Copy mounting circles from the last wheel, bearing mount, circular plate, pulley or gear while this add-in is running.'),
    'retry_view': ('Refresh preview', 'Skip the delay, rebuild the preview now and fit the camera to the scene.'),
    'apply_fix': ('Apply recommended fix', 'Apply the change described in the error, then recheck this part.'),
    'reset_part': ('Reset this part', 'Restore factory part dimensions and chamfers. Keep the shared printer, hardware and preview preference.'),
}


def preview_default():
    try:
        return wf.preferences('preview.txt').read_text(encoding='utf8').strip() != 'off'
    except OSError:
        return True


def preview_delay_default():
    try:
        label = wf.preferences('preview_delay.txt').read_text(encoding='utf8').strip()
    except FileNotFoundError:
        return '1 second'
    except (OSError, UnicodeError):
        return 'Immediate'
    return label if label in PREVIEW_DELAYS else 'Immediate'


def _save_preference(name, text):
    wf.HERE.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=wf.HERE,delete=False) as f:
        temp=Path(f.name)
        f.write(text.encode('utf8'))
    try:
        temp.replace(wf.HERE/name)
    finally:
        temp.unlink(missing_ok=True)


def remember_preview(on):
    _save_preference('preview.txt', 'on' if on else 'off')


def remember_delay(label):
    _save_preference('preview_delay.txt', label)


def actions(ins):
    for key,(label,helptext) in ACTIONS.items():
        btn=ins.addBoolValueInput(key,label,False,'',False)
        try:btn.text=label
        except (AttributeError,RuntimeError):pass
        btn.tooltip=helptext
        btn.isVisible=key not in ('apply_fix','copy_circle')


def select(obj,value):
    if hasattr(obj,'selectedItem'):
        value=brg.choice_label(obj.id,value)
        if obj.selectedItem and obj.selectedItem.name==value:return
        for i in range(obj.listItems.count):
            choice=obj.listItems.item(i)
            if choice.name==value:
                choice.isSelected=True
                return
        raise ValueError('This option is unavailable. Reset this part.')
    obj.value=value


def inputs(ins):
    return {o.id:o for o in wf.enumerate_inputs(ins)}


# Ordinary stock controls live on the same Fusion form. Each part owns its
# values even for fields hidden by the current pattern. Shared defaults and
# print orientation have separate lifetimes in defaults_ui and orientation.
_SAVING = {'offset', 'rib', 'margin', 'slot_gap'}
_FLAT = _SAVING | {'pocket', 'depth', 'layout_text', 'slot_travel'}
_STOCK = {
    geo.BEAM: _FLAT | {'holes', 'beam_first', 'beam_pattern', 'beam_saving'},
    geo.PLATE: _FLAT | {'columns', 'rows', 'first_col', 'last_col', 'first_row',
                        'last_row', 'plate_pattern', 'plate_saving', 'slot_axis'},
    geo.ANGLE: _SAVING | {'mount', 'joint', 'match', 'width', 'angle_saving'} |
               {leg+'_'+key for leg in ('base', 'upright')
                for key in ('positions', 'first', 'inner', 'stock', 'pattern', 'direction')},
    geo.SPACER: {'diameter', 'height', 'spacer_size', 'spacer_count', 'spacer_clearance'},
}
_SEAT_PARTS = (geo.PLATE, extras.GUSSET, extras.BOX)
_SEAT_PREFIXES = ('bearing_',) + tuple(f'b{i}_' for i in range(1, brg.MAX_COUNT+1))


def _part_keys(kind, initial):
    keys = set(_STOCK.get(kind, ()))
    if kind in _SEAT_PARTS:
        keys.update(key for key in initial if key == 'include_mounts' or key.startswith(_SEAT_PREFIXES))
    return keys


def _remember_part(ins, state, kind):
    keys = _part_keys(kind, state['initial'])
    if not keys:
        return
    record = {}
    for key in keys:
        field = ins.fields[key]
        if hasattr(field, 'selectedItem'):
            if field.selectedItem:
                record[key] = brg.choice_value(key, field.selectedItem.name)
        else:
            record[key] = field.value
    state.setdefault('part_edits', {})[kind] = record


def _load_part(ins, state, kind):
    initial = state['initial']
    record = state.get('part_edits', {}).get(kind, {})
    for key in _part_keys(kind, initial):
        field = ins.fields[key]
        value = record.get(key, initial[key])
        if hasattr(field, 'selectedItem') or field.value != value or not getattr(field, 'isValidExpression', True):
            select(field, value)


def switch(ins,state,changed):
    kind=wf.selected(ins,'kind')
    old=state.get('shown_kind')
    if changed in ('recall','revision'):
        # A recalled recipe replaces its destination. Keep other in-session edits.
        _remember_part(ins,state,old)
        state.pop('rows_by_kind',None)
        return
    if changed!='kind' or old==kind:return
    _remember_part(ins,state,old)
    _load_part(ins,state,kind)
    shared=(*extras.TYPES,geo.SPACER,geo.BEAM,geo.PLATE)
    rows=state.setdefault('rows_by_kind',{})
    common={'pulley_center','pulley_flat','dual','seat_depth','hub_od','hub_length','shaft','axle','shaft_diameter','shaft_fit','length','span','rise','lip','wall','seat','seat_fit','bearing_id',
            'bearing_od','bearing_width','shoulder','split','shaft_len','gusset_radius','tuning',
            *extras.running.FIELDS,*extras.frames.EXTRA,'disk_rows',*extras.patterns.FIELDS}
    names=['ext_'+key for key in common if key not in wf.OUTPUT_SWITCHES]
    group=wf.child(ins,'addons')
    if old in shared:
        rows[old]={}
        for key in names:
            obj=group.itemById(key)
            rows[old][key]=wf.selected(group,key) if hasattr(obj,'selectedItem') else obj.value
    if kind in shared:
        data=rows.get(kind,state['initial'])
        for key in names:
            obj=group.itemById(key)
            if hasattr(obj,'selectedItem') or obj.value!=data[key] or not getattr(obj,'isValidExpression',True):
                select(obj,data[key])


def reset(ins,state):
    initial = state['initial']
    k = wf.selected(ins, 'kind')
    state.get('part_edits', {}).pop(k, None)
    state.get('height_edits',set()).discard(k)
    keys = _part_keys(k, initial)
    if k in extras.TYPES:
        keys.update('ext_'+name for name in wf.active_fields(ins,k))
        keys.update('ext_'+name for name in extras.active_fields(k,{}))
        if k in (extras.WHEEL,extras.PLATE):
            keys.add('ext_disk_rows')
    if k in (*extras.frames.hinge.PROFILES,geo.PLATE):
        keys.update(key for key in initial if key.startswith('ext_tip_'))
    if k in extras.frames.hinge.PROFILES:
        keys.update(key for key in initial if key.startswith('ext_j_'))
        keys.update(('ext_length','ext_lip','ext_rise'))
    if k==extras.ANGLE:
        keys.add('ext_length')
    if k==extras.MOTOR:
        keys.update(key for key in initial if key.startswith('ext_mp_'))
    if k==geo.BEAM:
        keys.add('ext_beam_type')
        keys.update('ext_'+name for name in extras.active_fields(extras.CRANK,{}))
    if k==geo.SPACER:
        keys.update(key for key in initial if key.startswith(('ext_sp_','ext_spacer_')))
    if k == extras.GT2:
        # Clear optional hub and mounting rows even when only the belt is shown.
        keys.update('ext_'+name for name in
                    ('circles','gt_hub','gt_bore','gt_a','gt_width','gt_n','gt_m','gt_second'))
    if k == extras.MOTOR:
        keys.difference_update(('ext_mount','ext_servo','ext_stepper','ext_dc'))
    if k == gears.PART:
        # Gear dropdowns may need rebuilding from a filtered catalog.
        current = wf.snapshot(ins)
        current.update({key: value for key, value in initial.items()
                        if key.startswith('gear_') and key != 'gear_kind'})
        wf.restore(ins, current)
        return
    for key in initial:
        if key in keys:
            select(ins.fields[key], initial[key])


def offer(ins,state,message,joint_fix=None):
    k=wf.selected(ins,'kind')
    fix={}
    text=message.lower()
    if joint_fix:
        fix=joint_fix
    elif 'one copy' in text:
        fix={'copies':1}
    elif 'roof rise' in text or 'roof angle' in text:
        fix={'hole_profile':'Slight teardrop','roof_height':.04,'roof_angle':45}
    elif 'sideways recessed holes' in text:
        fix={'hole_profile':'Round'}
    elif k in (geo.BEAM,geo.PLATE) and 'slot travel must' in text:
        fix={'slot_travel':0.}
    elif k==geo.PLATE and ('last column must' in text or 'last row must' in text):
        fix={'last_col' if 'last column' in text else 'last_row':0}
    elif k==gears.PART and state.get('size_fix') and any(w in text for w in ('root diameter','more teeth','tooth root','tip ')):
        fix=state['size_fix']
    elif k==extras.GT2 and ('bearing too large' in text or 'hub must' in text):
        fix={'ext_gt_hub':extras.timing.HUB_OFF,'ext_gt_bore':extras.timing.SHAFT,'ext_gt_second':0.}
    elif k==extras.MOTOR and 'motor travel' in text:
        if 'switch motor travel direction' in text:
            fix={'ext_mp_axis':geo.HORIZONTAL if 'to horizontal' in text else geo.VERTICAL}
        else:
            fix={'ext_mp_slide':False}
    elif k==extras.MOTOR and 'frame slot travel' in text:
        fix={'ext_mp_distance':0.}
    elif k==extras.MOTOR and 'plate size' in text:
        fix={'ext_mp_size':extras.motor.AUTO,'ext_mp_at':extras.motor.CENTER,'ext_mp_r':0.}
    elif k==extras.MOTOR and any(word in text for word in ('screw hole','screw holes','ear centers')):
        fix={'ext_mount_drill':0.,'ext_ear_span':0.}
    elif k==extras.BOX and 'crosses the split' in text:
        fix={'ext_box_split':extras.frames.ui.SPLITS[0]}
    elif k in (extras.COLLAR,extras.COUPLER) and 'body width of at least' in text:
        fix={'ext_clamp_width':0.}
    elif k==extras.STEP and 'no usable positions' in text:
        fix={'ext_z_low':2,'ext_z_high':2,'ext_rise':4}
    elif k==gears.PART and 'tip ' in text and wf.selected(wf.child(ins,'gears_main'),'gear_source')==gears.PRESET:
        fam=wf.selected(wf.child(ins,'gears_main'),'gear_family')
        if fam!=gears.BIG:fix={'gear_family':gears.BIG}
    elif any(x in text for x in ('row ', 'rows ', 'circle ', 'ring ', 'mounting circle','mounting row','grid takes')):
        if k==gears.PART:
            modular=wf.selected(wf.child(ins,'gears_main'),'gear_kind')==gears.MODULAR
            if modular:
                fix={'gear_stackrings':1,'gear_spacing':extras.patterns.GRID,'gear_steps1':1,
                     'gear_qty1':4,'gear_rotate1':0,'gear_pattern1':gears.HOLES,'gear_seat1':gears.PLAIN,
                     'gear_center':gears.ROUND,'gear_hub':0.,'gear_boss':0.}
            else:fix={'gear_rings':0}
        elif k in (extras.WHEEL,extras.PLATE):fix={'ext_disk_rows':0}
        elif k in (extras.PULLEY,extras.GT2):fix={'ext_circles':0}
    elif k in (geo.BEAM,extras.CRANK) and 'pin' in text:
        fix={'ext_arm_brg':'None','ext_pin_d':0.,'ext_arm':extras.PIN,'ext_length':5,'ext_shaft':extras.FOLLOW}
    if fix and 'copies' not in fix:
        data=wf.snapshot(ins)
        if all(data.get(key)==v for key,v in fix.items()):fix={}
    if fix:
        group='gears_mount' if k==gears.PART else wf.FILES if 'copies' in fix else 'addons'
        ins.itemById(group).isExpanded=True
        if 'gear_family' in fix:ins.itemById('gears_main').isExpanded=True
        if fix==state.get('size_fix'):
            ins.itemById('gears_main').isExpanded=True
            label='Set '+', '.join(gear_ui.TEETH[key.split('_')[-1]]+' to '+(v if isinstance(v,str) else str(v)+'T') for key,v in fix.items())+'. Check the new ratio.'
        elif joint_fix and set(fix)<= {'ext_j_column','ext_j_row','ext_tip_a_col','ext_tip_a_row','ext_tip_b_col','ext_tip_b_row'}:
            label='Use automatic placement for the affected pivot coordinates.'
        elif joint_fix and set(fix)<= {'ext_length','ext_rise','ext_j_length'}:
            titles={'ext_length':'Length','ext_rise':'Height','ext_j_length':'Inner length'}
            label='Set '+', '.join(f'{titles[key]} to {value}' for key,value in fix.items())+' pitches.'
        elif 'ext_j_radius_steps' in fix:label=f"Set radius to {fix['ext_j_radius_steps']} pitches."
        elif 'ext_j_radius' in fix:label=f"Set First locking radius to {fix['ext_j_radius']*10:g} mm."
        elif 'ext_j_offset' in fix:label='Set Bottom setback to Automatic.'
        elif 'hole_profile' in fix:label='Set Horizontal holes to '+fix['hole_profile']+'.'
        elif 'slot_travel' in fix:label='Set Slot travel to 0 to use the available span.'
        elif 'last_col' in fix:label='Set Last column to 0 to follow the final column.'
        elif 'last_row' in fix:label='Set Last row to 0 to follow the final row.'
        elif 'gear_family' in fix:label='Switch Tooth family to Heavy. Check gear diameters and center spacing.'
        elif 'ext_box_split' in fix:label='Choose Closed to keep the bearing seats intact.'
        elif 'ext_clamp_width' in fix:label='Set Body width to 0 for automatic sizing.'
        elif 'ext_z_low' in fix:label='Use two pitches per flange and four pitches of height.'
        elif 'ext_gt_bore' in fix:label='Use M5 fit on both ends and turn off the hub.'
        elif 'copies' in fix:label='Set Copies to 1.'
        elif k in (geo.BEAM,extras.CRANK):label='Use End pin, five pitches and M5 fit.'
        elif 'ext_mp_axis' in fix:label='Switch Motor travel direction to '+fix['ext_mp_axis']+'.'
        elif 'ext_mp_slide' in fix:label='Turn off motor travel.'
        elif 'ext_mp_size' in fix:label='Use automatic plate size, a centered motor and square corners.'
        elif 'ext_mp_distance' in fix:label='Set frame slot travel to 0 for the longest available runs.'
        elif k==extras.MOTOR:label='Set screw and ear overrides to 0 (automatic).'
        elif 'gear_stackrings' in fix:label='Use a round bore, automatic hub, no extension and one grid row of four holes.'
        elif 'gear_rings' in fix:label='Set mounting circles to 0 to remove the optional bolt pattern.'
        else:label='Set Mounting rows to 0 to remove the optional bolt pattern.'
        if (label.split(' to remove')[0] not in message and
                not (joint_fix and '0 for auto' in message)):
            message+=' Recommended fix. '+label
    state['fix']=fix
    wf.visible(ins.itemById('apply_fix'),bool(fix))
    return message


def correct(ins,state):
    controls=inputs(ins)
    controls['copies']=wf.child(ins,wf.FILES).itemById('copies')
    for key,value in state.get('fix',{}).items():
        select(controls[key],value)


def edit_special(ins,key,state):
    group=wf.child(ins,'addons')
    def field(name):return group.itemById('ext_'+name)
    kind=wf.selected(ins,'kind')
    joint=extras.frames.hinge
    if kind in joint.PROFILES and key=='ext_rise':
        state.setdefault('height_edits',set()).add(kind)
    if kind in joint.PROFILES and key=='ext_j_units':
        # Both length inputs use Fusion's internal cm. Keep the same physical
        # radius when going to mm, and use the nearest pitch when snapping back.
        pitch=wf.child(ins,wf.PROFILES).itemById('pitch_global')
        steps,radius=field('j_radius_steps'),field('j_radius')
        if pitch.isValidExpression and pitch.value>0:
            if wf.selected(group,'ext_j_units')==joint.MM:
                radius.value=steps.value*pitch.value
            elif radius.isValidExpression:
                steps.value=max(1,min(40,int(radius.value/pitch.value+.5)))
    if kind in joint.PROFILES and key in ('ext_j_config','ext_j_wall'):
        active=wf.selected(group,'ext_j_config')!=joint.STD or field('j_wall').value
        # Use the five-row default only on entry. Never change a height
        # already chosen by the user when switching between outputs.
        if (active and not field('j_lock').sent and kind not in state.get('height_edits',())
                and field('rise').value==2 and wf.selected(group,'ext_j_lock')==joint.ADJUST
                and wf.selected(group,'ext_j_shape')==joint.tips.HALF):
            field('rise').value=5
    if kind in (extras.COLLAR,extras.COUPLER) and key in ('ext_shaft_now','ext_shaft_next'):
        first=key=='ext_shaft_now'
        v=field(key[4:])
        if v.isValidExpression:
            field('shaft_diameter' if first else 'second_od').value=v.value
            select(field('shaft' if first else 'second'),extras.CUSTOM_SHAFT)
    if kind==geo.SPACER and key.startswith('ext_sp_count') and field(key[4:]).value not in (2,4):
        if wf.selected(group,'ext_sp_grid')!=extras.patterns.GRID:return
        diagonal=field('sp_diag').value
        pitch=wf.child(ins,wf.PROFILES).itemById('pitch_global').value
        for j in range(1,4):
            i=str(j)
            steps=field('sp_radius' if j==1 else 'sp_steps'+i).value
            a=field('sp_rot' if j==1 else 'sp_rot'+i)
            radius,angle=extras.frames.spacer_rings.grid_circle(pitch,steps,a.value,diagonal)
            select(field('sp_unit'+i),extras.frames.ui.MM)
            field('sp_rad'+i).value=radius
            field('sp_pcd' if j==1 else 'sp_pcd'+i).value=radius*2
            if diagonal:a.value=angle
        select(field('sp_grid'),extras.patterns.CUSTOM)


def remember_pattern(state,k,s):
    global _last_pattern
    if k not in (extras.PLATE,extras.WHEEL,extras.GT2,extras.PULLEY,extras.FLANGE,gears.PART):return
    try:
        data=extras.frames.spacer_rings.capture(s['plan'],k==extras.FLANGE)
    except (ValueError,TypeError,KeyError,AttributeError,IndexError) as err:
        state['circle_copy']=(k,None,str(err))
    else:
        if data:
            _last_pattern=(k,data,'')
            state['circle_copy']=_last_pattern


def copy_pattern(ins,state):
    src,data,err=state.get('circle_copy',_last_pattern or ('',None,''))
    if not data:raise ValueError(err or 'Set a mounting row on a gear, wheel, circular plate, pulley or bearing mount in this dialog first.')
    group=wf.child(ins,'addons')
    for key,v in data.items():
        select(group.itemById('ext_'+key),v/10 if extras.FIELDS[key][1]=='mm' else v)
    return 'Copied mounting pattern from '+src+'.'
