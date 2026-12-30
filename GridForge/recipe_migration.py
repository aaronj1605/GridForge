"""Upgrade settings from old presets and saved parts before applying controls."""
from . import bearings as brg, extras, gears, geometry as geo, standards as std

# Change only when the saved settings format changes, not on every release.
SCHEMA_VERSION = 218


def upgrade(data, prior_build=False):
    """Return a separate mapping. Prior builds retain their original fit and shape."""
    from . import orientation

    data = dict(data)
    if 'ext_j_config' not in data:
        # Old custom arms ended at the last arc plus the two extensions.
        if data.get('kind')==extras.ANGLE and data.get('ext_angle_size')==extras.frames.LARGE:
            data['ext_length']=2
    hinge=extras.frames.hinge
    if 'ext_j_config' in data and 'ext_j_shape' not in data and (
            data['ext_j_config']!=hinge.STD or data.get('ext_j_wall')):
        data.update(ext_j_shape=hinge.tips.CUSTOM,ext_j_units=hinge.MM)
        # Retain the old sweep and explicit trims. Length values are now final.
        if data.get('ext_j_trim_start') or data.get('ext_j_trim_end'):
            data.setdefault('ext_j_bottom_wall',hinge.TRIMS)
    # Beta 2 stored the joint type but did not have individual wall controls.
    for key,(_,typ,value) in extras.frames.EXTRA.items():
        if key.startswith(('j_','tip_')):
            data.setdefault('ext_'+key, value/10 if typ=='mm' else value)
    if data.get('gear_kind') in ('Spur gear','Spur pair'):
        data['gear_kind']=gears.SINGLE if data['gear_kind']=='Spur gear' else gears.PAIR
    version = data.get("_recipe_version", 0)
    if version<218:
        orientation.migrate(data)
        data.update(last_col=0,last_row=0,slot_travel=0.)
    if version<216:
        for key,v in extras.motor.DEFAULTS.items():
            data.setdefault('ext_'+key,v/10 if extras.motor.FIELDS[key][1]=='mm' else v)
    if version<215:
        data.update(hole_profile='Round',build_up='Automatic',roof_slots=False,roof_height=.04,roof_angle=45)
    if version<213:
        for key,(_,typ,v) in extras.frames.EXTRA.items():
            data.setdefault('ext_'+key,v/10 if typ=='mm' else v)
    # Restore pre-2.11 built geometry with its original sharp corners. On a new
    # build an older preset uses the new default instead of the previous edit.
    for field in ('ext_window_fillet','gear_window_fillet'):
        data.setdefault(field,0. if prior_build else gears.DEFAULTS['window_fillet']/10)
    if 'spacer_size' not in data:
        legacy=data.get('kind')
        data.update(spacer_size='Custom length' if legacy==geo.SPACER else 'Match plate thickness',
                    spacer_count=2,spacer_clearance=0.,slot_axis=geo.HORIZONTAL,
                    ext_gt_lines=extras.timing.BACKING[-1] if legacy==extras.GT2 else extras.timing.BACKING[0],
                    gear_spacing='Custom spacing' if legacy==gears.PART else 'Standard grid',
                    gear_align_spokes=True,gear_bridge=.3)
        for key,(_,typ,v) in {**extras.ADDED,**extras.patterns.FIELDS}.items():
            data.setdefault('ext_'+key,v/10 if typ=='mm' else v)
        if legacy in ('Wheel','Tire',extras.PLATE):
            qty=data.get('ext_qty',8)
            data.update(ext_disk_rows=int(bool(qty)),ext_ring_qty1=max(1,qty),
                        ext_ring_pcd1=data.get('ext_pcd',3.81),ext_spacing='Custom spacing')
            if legacy!='Circular plate':
                data.update(kind=extras.WHEEL,ext_make_wheel=legacy=='Wheel',ext_make_tire=legacy=='Tire')
        if legacy in (extras.FLANGE,'Flanged bearing holder'):data['ext_arm_grid']='Custom spacing'
    # Preserve manual dimensions from 2.8 while splitting radial and arc inputs.
    for row in ('1','2','3'):
        tag='ext_ring_'
        if tag+'arc'+row in data:continue
        previous=data.get(tag+'travel'+row,.4)
        mode=data.get(tag+'pattern'+row)
        data[tag+'arc'+row]=previous if mode==gears.ARC else .4
        data[tag+'travel'+row]=previous if mode==gears.SLOTS else 0.
    if data.get('kind')=='Flanged bearing holder':
        data['kind']=extras.FLANGE
        data.setdefault('ext_mount_radius',data.get('pitch_global',1.27)/2)
    if 'include_mounts' not in data:
        data['include_mounts']=False
        for k,(_,typ,v) in brg.STANDALONE.items():data.setdefault('ext_'+k,v/10 if typ=='mm' else v)
    if not isinstance(data.get('ext_gt_wrap'),bool):
        data['ext_gt_wrap']=data.get('ext_gt_wrap')=='Yes'
    if 'gear_fit_od' not in data:
        data=dict(data,gear_fit_od=False,gear_find_mate=False,gear_compare=False,
                  gear_fit_spaces=0,gear_make_pair=False,gear_od_a=4.5,gear_od_b=6.5,
                  gear_fit_driver='Automatic',gear_fit_mate='Automatic')
    if 'ext_seat' in data and 'ext_shaft' not in data:
        # Keep the old geometry only for the saved part, not every new accessory.
        kind=data.get('kind')
        shaft_part='shaft' in extras.KEYS.get(kind,'').split()
        data=dict(data,ext_shaft=extras.EXACT if shaft_part and data.get('independent') else extras.FOLLOW,
                  ext_flare=extras.SQUARE if kind==extras.PULLEY else extras.UPPER,ext_flange_rise=.2,
                  ext_gusset_radius=0. if kind==extras.GUSSET else .2,
                  ext_mount=extras.GENERIC if kind==extras.MOTOR else extras.STEPPER,
                  ext_mount_drill=0.,ext_arm=extras.GRID if kind==extras.CRANK else extras.PIN,ext_shoulder=0.)
        for key,(_,typ) in extras.FIELDS.items():
            value=extras.DEFAULTS[key]
            data.setdefault('ext_'+key,value/10 if typ=='mm' else value)
    # 2.11 and earlier measured smooth tread from the wheel, before the ID fit.
    # Fusion stores lengths in cm. Preserve prior bodies' OD where the wall is safe.
    if (prior_build and version<212 and data.get('kind')==extras.WHEEL
            and data.get('ext_make_tire',True) and not data.get('ext_lock',False)):
        wall=data.get('ext_tread',extras.DEFAULTS['tread']/10)
        fit=data.get('ext_tyre_fit',extras.DEFAULTS['tyre_fit']/10)
        data['ext_tread']=max(std.MIN_WALL/10,wall-fit/2)
    if version<214:
        for key,(_,typ,value) in extras.frames.ui.NEW.items():
            data.setdefault('ext_'+key,value/10 if typ=='mm' else value)
        if data.get('kind') in (extras.WHEEL,extras.PLATE):
            data['ext_pulley_center']='Round'
            if data.get('kind')==extras.PLATE:data['ext_shaft']=extras.FOLLOW
        if prior_build:
            data['ext_rib_layout']=geo.SOLID
            data['ext_arc_expand']=False
        if data.get('ext_spacer_layout')==extras.frames.RING:
            data['ext_sp_unit1']=extras.frames.ui.PCD
            if prior_build:data['ext_spacer_layout']=extras.frames.POLYGON
    if version==214 and data.get('ext_spacer_layout')==extras.frames.RING and not data.get('ext_sp_pads',False):
        data['ext_spacer_layout']=extras.frames.WIDE
    if data.get('kind')==extras.CRANK:
        data=dict(data,kind=geo.BEAM,ext_beam_type=extras.frames.ui.BEAM_TYPES[1])
    orientation.restore_faces(data)
    return data
