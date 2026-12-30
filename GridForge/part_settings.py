"""Field definitions, settings and validation shared by preview and execution."""
from math import pi

from . import defaults_ui as defaults, extras, finish, gear_fit, gear_ui, gears
from . import geometry as geo, standards as std, workflow as wf
from .standards import FIXED

SPACER_SIZES=('Match plate thickness','Multiple of thickness','Custom length')
LENGTHS = {
    'pitch': 'Hole pitch', 'bore': 'Through diameter', 'thickness': 'Thickness',
    'offset':'Hole offset', 'rib':'Rib width',
    'slot_travel':'Slot travel (0 auto)', 'margin': 'Cutout margin', 'slot_gap': 'Slot end gap',
    'radius': 'Corner radius', 'chamfer': 'Edge chamfer (0 = off)',
    'diameter': 'Spacer OD', 'height': 'Spacer length',
    'head': 'Head pocket diameter', 'flats': 'Pocket across flats', 'depth': 'Pocket depth'}
COUNTS = {'holes': ('Beam positions', 80), 'columns': ('Columns', 40),
          'rows': ('Rows', 20), 'width': ('Width (columns)', 40), 'base_positions': ('Base positions', 17),
          'upright_positions': ('Upright positions', 17),
          'base_first': ('Base first hole', 17), 'upright_first': ('Upright first hole', 17),
          'beam_first': ('First hole', 80), 'first_col': ('First column', 40),
          'last_col': ('Last column (0 auto)',40), 'first_row': ('First row', 20),
          'last_row': ('Last row (0 auto)',20)}


LEG_FIELDS = ['base_pattern','base_direction','upright_pattern','upright_direction']
SAVING_MENU = {geo.PLATE:'plate_saving', geo.BEAM:'beam_saving', geo.ANGLE:'angle_saving'}


def fields(ins):
    k = ins.itemById('kind').selectedItem.name
    seat = ins.itemById('pocket').selectedItem.name if k in (geo.BEAM, geo.PLATE) else geo.PLAIN
    keys = {'bore'}
    single = k == geo.BEAM or (k == geo.PLATE and ins.itemById('rows').value == 1)
    if single:
        keys.add('ends')
    if k == geo.ANGLE or (k == geo.PLATE and not single):
        keys.add('corners')
    if any(ins.itemById(key).selectedItem.name == geo.CUSTOM
           for key in ('ends','corners') if key in keys):
        keys.add('radius')
    if k != geo.SPACER:
        keys.update(('pitch', 'thickness'))
    if k == geo.SPACER:
        keys.add('diameter')
        if wf.selected(ins,'spacer_size')==SPACER_SIZES[2]:keys.add('height')
    if k == geo.BEAM:
        keys.update(('holes','beam_first','beam_pattern'))
    if k == geo.PLATE:
        keys.update(('columns', 'rows', 'first_col', 'last_col', 'plate_pattern'))
        if not single:
            keys.update(('first_row','last_row'))
    if k == geo.ANGLE:
        keys.add('width')
        for leg in ('base','upright'):
            keys.update((leg+'_positions',leg+'_first',leg+'_pattern'))
            pattern=ins.itemById(leg+'_pattern').selectedItem.name
            if pattern!=geo.ALL:
                keys.add(leg+'_direction')
            if pattern==geo.SLOTTED:
                keys.add('slot_gap')
    if k in (geo.BEAM, geo.PLATE):
        keys.add('pocket')
        if seat != geo.PLAIN:
            keys.update(('depth', 'flats' if seat == geo.NUT else 'head'))
    if k in SAVING_MENU:
        slot = ((k == geo.BEAM and ins.itemById('beam_pattern').selectedItem.name == geo.SLOTTED)
                or (k == geo.PLATE and ins.itemById('plate_pattern').selectedItem.name == geo.SLOTTED))
        if k==geo.PLATE and wf.selected(ins,'plate_pattern')==geo.SLOT_ONLY:
            seat=geo.PLAIN
            keys.difference_update(('pocket','depth','head','flats'))
        elif slot:
            keys.add('slot_gap')
        elif k!=geo.ANGLE or any(ins.itemById(leg+'_pattern').selectedItem.name==geo.ALL
                                for leg in ('base','upright')):
            menu = SAVING_MENU[k]
            keys.add(menu)
            if ins.itemById(menu).selectedItem.name == geo.OFFSET:
                keys.update(('offset','rib'))
            elif ins.itemById(menu).selectedItem.name != geo.SOLID:
                keys.add('margin')
    manual=(k==geo.BEAM and wf.selected(ins,'beam_pattern')==geo.MANUAL or
            k==geo.PLATE and wf.selected(ins,'plate_pattern')==geo.MANUAL)
    if manual:
        keys.difference_update(('last_col','last_row','beam_first','first_col','first_row','pocket','depth','head','flats','offset','rib','margin','beam_saving','plate_saving'))
        seat=geo.PLAIN
    if (k==geo.PLATE and wf.selected(ins,'plate_pattern') in (geo.SLOTTED,geo.SLOT_ONLY)
            or k==geo.BEAM and wf.selected(ins,'beam_pattern')==geo.SLOTTED):
        keys.add('slot_travel')
    if k==geo.ANGLE and wf.selected(ins,'mount')==geo.INNER:
        keys.difference_update(('base_first','upright_first'))
    return k, seat, keys


def _gear_settings(ins, c, conf, update, cache, state):
    opts=gear_ui.read(ins,update,True,shared=c['default'])
    nozzle,ow,iw,first,layer,initial=c['printer']
    opts.update(nozzle=nozzle,outer_line=ow,line=iw,initial=first,layer=layer,first_height=initial)
    opts['edge_allow']=max(conf['holes'],conf['slots'],conf['pockets'])
    if c['default']:
        opts.update(mount3=c['d'],hardware3=c['head'],head3=c['head']+std.HEAD_ALLOWANCE,nut3=c['nut']+std.NUT_ALLOWANCE)
        opts.update(grid=c['p'],rack_bore=c['d'],mount1=c['d'],mount2=c['d'],
                    hardware1=c['head'],hardware2=c['head'],head1=c['head']+std.HEAD_ALLOWANCE,head2=c['head']+std.HEAD_ALLOWANCE,
                    nut1=c['nut']+std.NUT_ALLOWANCE,nut2=c['nut']+std.NUT_ALLOWANCE)
        if opts['center']==gears.ROUND:opts['bore']=c['d']
    if c['x1']:opts['bed_limit']=std.BED
    opts,fit_note=gear_ui.choose_sizes(ins,opts,update)
    if update:
        od=wf.child(ins,'gears_main').itemById('gear_od_info')
        text=gears.live_od(opts)
        if od.text!=text:od.text=text
        state['size_fix']=gear_ui.filter_sizes(ins,opts)
    plan=cache.get('gear',opts,lambda:gears.plan(opts)) if cache else gears.plan(opts)
    if not fit_note:fit_note=gear_fit.off_grid_hint(plan,opts)
    if c['x1']:
        stub=opts.get('family')==gears.STUB if opts.get('source')==gears.PRESET else opts.get('stub',False)
        for n in plan.counts:
            if (n+(1.6 if stub else 2))*plan.module>std.BED+gears.EPS:
                raise ValueError(f"{n}T exceeds 256 mm. Choose a smaller size or a custom printer.")
        if opts['kind']==gears.RACK and opts['rack_teeth']*plan.module*pi>std.BED:
            raise ValueError("Rack exceeds 256 mm. Reduce rack teeth or select a custom printer.")
    return dict(kind=gears.PART,gear=opts,plan=plan,fit_note=fit_note)


def _stock_settings(ins, c):
    k,seat,keys=fields(ins)
    s=dict(geo.DEFAULTS,kind=k,pocket=seat,mode=wf.selected(ins,'mode'),
        bore=c['d'],pitch=c['p'],thickness=c['t'],head=c['head']+std.HEAD_ALLOWANCE,flats=c['nut']+std.NUT_ALLOWANCE)
    if c['default']:
        keys.difference_update(('bore','pitch','thickness','head','flats'))
    for key in keys-{'pocket'}:
        obj=ins.itemById(key)
        if key in SAVING_MENU.values():
            s['saving']=obj.selectedItem.name
        elif key in LEG_FIELDS or key in ('ends','corners','beam_pattern','plate_pattern'):
            s[key]=obj.selectedItem.name
        elif key in LENGTHS:
            s[key]=wf.mm(obj)
        else:s[key]=obj.value
    if k==geo.SPACER:
        style=wf.selected(ins,'spacer_size')
        if style!=SPACER_SIZES[2]:
            s['height']=c['t']*(ins.itemById('spacer_count').value if style==SPACER_SIZES[1] else 1)
        clearance=wf.mm(ins.itemById('spacer_clearance'))
        if clearance<0:raise ValueError('Spacer clearance must be zero or positive.')
        s['height']+=clearance
    if k==geo.PLATE:s['slot_axis']=wf.selected(ins,'slot_axis')
    if k==geo.ANGLE:
        s['mount']=wf.selected(ins,'mount')
        s['joint']=wf.selected(ins,'joint')
        for leg in ('base','upright'):
            if s['mount']==geo.INNER:
                s[leg+'_first']=ins.itemById(leg+'_inner').value
            else:
                s[leg+'_stock']=c['t'] if ins.itemById('match').value else wf.mm(ins.itemById(leg+'_stock'))
    if geo.is_manual(s):
        s['layout_text']=ins.itemById('layout_text').value
    if s['saving']==geo.OFFSET or geo.is_manual(s):
        s['mode']=FIXED
    return s


def _check_stock(ins, s, c, conf, cache):
    k=s['kind']
    if c['x1']:
        if k==geo.ANGLE:
            dim=max(s['width']*s['pitch'],*(s[leg+'_positions']*s['pitch']+geo.shift_mm(s,leg) for leg in ('base','upright')))
        elif k==geo.SPACER:dim=max(s['diameter'],s['height'])
        else:dim=s['pitch']*(s['holes'] if k==geo.BEAM else max(s['columns'],s['rows']))
        if dim>std.BED:s['_notes'].append('A dimension exceeds 256 mm. Check orientation and bed fit.')
    s['chamfer']=conf['outside']
    if k == geo.SPACER or s.get('bearing_plate'):
        geo.check(s)
    else:
        # Reuse the plain layout only within this dialog. Each build needs its own origin and names.
        options = {name: s[name] for name in geo.DEFAULTS}
        s['_stock_layout'] = cache.get('stock', options, lambda: geo.plan(options)) if cache else geo.plan(options)
    if s.get('bearing_plate'):
        s['mode']=FIXED
        s['inner_line']=c['printer'][2]
        s['plan']=wf.plate_plan(ins,s,c,cache)
        if c['x1'] and dim<=std.BED and extras.bearings.extent(s['plan'])>std.BED:
            s['_notes'].append('Check the extended plate against the 256 mm build volume.')
    minwall=(s['diameter']-s['bore'])/2 if k==geo.SPACER else (s['pitch']-s['bore'])/2
    if s['pocket']!=geo.PLAIN:
        diameter=s['head'] if s['pocket']==geo.HEAD else 2*s['flats']/3**.5
        minwall=min(minwall,(s['pitch']-diameter)/2)
        s['_notes'].append(f"Pocket {s['head'] if s['pocket']==geo.HEAD else s['flats']:g} mm.")
        conf_max=min((s['thickness']-s['depth'])*.75,conf['holes'])
        if conf_max<conf['holes']:finish.limit(conf,'holes',conf_max,s['_notes'])
    if s['saving']==geo.OFFSET:minwall=min(minwall,s['rib'],s['offset'])
    if minwall<3*c['printer'][2]-.0001:s['_notes'].append('Narrow wall below 3 inner lines.')


def read(ins, state, update=False, active=None):
    """Resolve the settings and validate the plan for the current command."""
    if wf.selected(ins,'kind')!=defaults.GENERAL:wf.revision_target(ins,state)
    cache=state.get("plan_cache")
    k=wf.selected(ins,'kind')
    if k==geo.BEAM and wf.selected(wf.child(ins,'addons'),'ext_beam_type')==extras.frames.ui.BEAM_TYPES[1]:
        k=extras.CRANK
    c=wf.common(ins,update)
    conf=wf.bevel(ins,k,update)
    if k==defaults.GENERAL:return defaults.general_values(ins,c,conf)
    if k==gears.PART:
        s=_gear_settings(ins,c,conf,update,cache,state)
    elif k in extras.TYPES or k==extras.CRANK:
        c.update(edge_allow=max(conf['holes'],conf['slots'],conf['pockets']),outer_bevel=conf['outside'])
        s=wf.other(ins,k,c,update,cache=cache,active=active)
    else:
        s=_stock_settings(ins,c)
    if k==geo.PLATE:
        options=wf.read_fields(ins,k,c,active=active)
        if options.get('tip_mode')!=extras.frames.hinge.tips.OFF:
            s['end_slots']={key:value for key,value in options.items() if key.startswith('tip_')}
        if s.get('end_slots') or ins.itemById('include_mounts').value:s['bearing_plate']=True
    s['edge']=conf
    s['_notes']=finish.prepare(s,conf)
    if k==extras.FLANGE and c['x1']:
        if extras.bearings.extent(s['plan'])>std.BED:s['_notes'].append('Check bearing mount size against the 256 mm build volume.')
    elif (k in extras.TYPES or k==extras.CRANK) and k!=extras.GT2 and c['x1']:
        for part in s['plan'].parts:
            raw=part.ops[0]
            profile=raw.loops[0]
            if isinstance(profile,gears.Disc):size=profile.radius*2
            else:
                pts=[p for a,b,c1 in profile for p in (a,b,c1) if p]
                size=max(max(coords)-min(coords) for coords in zip(*pts))
            if max(size,raw.depth)>std.BED:
                s['_notes'].append('A part dimension exceeds 256 mm. Check build volume.')
    if k in geo.KINDS:
        _check_stock(ins,s,c,conf,cache)
        if k==geo.SPACER:
            cfg=wf.read_fields(ins,k,c,active=active)
            if cfg['spacer_layout']!=extras.frames.SINGLE:
                s['mode']=FIXED
                stock = {name: s[name] for name in ('bore', 'height', 'diameter', 'pitch')}
                def calculate():
                    return extras.frames.spacers(stock, cfg)
                s['plan'] = cache.get('spacers', (stock, cfg), calculate) if cache else calculate()
                if c['x1'] and extras.bearings.extent(s['plan'])>std.BED:
                    s['_notes'].append('The connected pattern exceeds 256 mm. Reduce the count or spacing.')
    defaults.shape(ins,s,c,conf)
    if not update:
        s.pop('_stock_layout', None)
    return s
