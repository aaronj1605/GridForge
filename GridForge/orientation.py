"""Per-part print setup. All face names refer to the unrotated model."""
from . import geometry as geo, extras as e, print_profile as pp, workflow as wf, session_ui

GROUP = 'print_options'
PARTS = (geo.BEAM, geo.PLATE, geo.ANGLE, e.GUSSET, e.ANGLE, e.MOTOR,
         e.CHANNEL, e.CCHANNEL, e.STEP, e.BOX)
AUTO, MANUAL = 'Automatic', 'Choose faces'
# Axis pointing away from the bed in original coordinates. Order sets the default.
END = (('Upright', '+Y'), ('Upside down', '-Y'))
SIDE = (('Left side down', '+X'), ('Right side down', '-X'))
BOTTOM = (('Bottom face down', '+Z'), ('Top face down', '-Z'))
BEDS = {
    'box': END + BOTTOM + SIDE,
    'channel': (('Web down', '+Z'), ('Open side down', '-Z')) + SIDE + END,
    'step': (('Lower flange down', '+Z'), ('Upper flange down', '-Z')) + SIDE + END,
    'angle': (('Base down', '+Z'), ('Base tip down', '-Z'), ('Upright face down', '+Y'),
              ('Upright tip down', '-Y')) + SIDE,
    'brace': (('Base down', '+Z'), ('Base tip down', '-Z'), ('Upright face down', '+X'),
              ('Upright tip down', '-X'), ('Front edge down', '+Y'), ('Back edge down', '-Y')),
    'flat': BOTTOM + (('Left edge down', '+X'), ('Right edge down', '-X'),
                       ('Front edge down', '+Y'), ('Back edge down', '-Y')),
}
FACES = {
    'box': (('Bottom','XY'),('Top','XY'),('Left','YZ'),('Right','YZ')),
    'channel': (('Web','XY'),('Left','YZ'),('Right','YZ')),
    'step': (('Lower flange','XY'),('Upper flange','XY'),('Web','YZ')),
    'angle': (('Base','XY'),('Upright','XZ')),
    'brace': (('Base','XY'),('Upright','YZ'),('Support','XZ')),
    'flat': (('Face','XY'),),
}
EXTRA = ('Return lips','XY')

# Create each selectable face once. A flat plate has no manual wall selector.
FACE_FIELDS = {
    'Bottom':'roof_bottom', 'Top':'roof_top', 'Left':'roof_left', 'Right':'roof_right',
    'Web':'roof_web', 'Return lips':'roof_lips', 'Lower flange':'roof_lower',
    'Upper flange':'roof_upper', 'Base':'roof_base', 'Upright':'roof_upright',
    'Support':'roof_support',
}


def family(kind,brace):
    if kind==e.GUSSET and brace:return 'brace'
    return {e.BOX:'box', e.STEP:'step', e.CHANNEL:'channel', e.CCHANNEL:'channel',
            geo.ANGLE:'angle'}.get(kind,'flat')


def choices_for(kind,shape):
    faces=FACES[shape]
    return faces+(EXTRA,) if kind==e.CCHANNEL else faces


def restore_faces(data):
    """Read the indexed checkboxes of a saved 2.18 recipe by its original part type."""
    if not any('roof_face'+str(i) in data for i in range(4)):
        return
    kind=data.get('kind')
    shape=family(kind,data.get('ext_gusset_shape')==e.frames.BRACE)
    faces=choices_for(kind,shape)
    old={name:data.get('roof_face'+str(i),True) for i,(name,_) in enumerate(faces)}
    for name,key in FACE_FIELDS.items():
        data.setdefault(key,old.get(name,True))


def create(ins,choices):
    g=wf.group(ins,GROUP,'Print orientation and teardrops')
    for shape,items in BEDS.items():
        key='bed_'+shape
        choices(g,key,'Print orientation',tuple(name for name,_ in items))
        g.itemById(key).tooltip=('Choose the face or end resting on the bed. Upright points the tube length up. '
                                 'Use Orient generated part to rotate the model, or match this pose in your slicer.')
    wf.flag(g,'orient_part','Orient generated part for printing').tooltip=(
        'Rotate the preview and finished bodies to the selected bed face. Clear to keep assembly coordinates and rotate in the slicer.')
    choices(g,'hole_profile','Horizontal holes',pp.MODES)
    g.itemById('hole_profile').tooltip=(
        'Slight adds up to 0.40 mm over the opening. Full makes a pointed roof. Vertical holes and precision seats keep their shape.')
    choices(g,'roof_scope','Apply to',(AUTO,MANUAL))
    g.itemById('roof_scope').tooltip='Automatic selects every wall with horizontal holes. Choose faces to limit relief to specific walls.'
    for name,key in FACE_FIELDS.items():
        wf.flag(g,key,name,True).tooltip='Add relief to eligible holes on this face. Other faces are independent.'
    g.addIntegerSpinnerCommandInput('roof_angle','Roof angle (degrees)',25,65,1,45).tooltip='Slope from horizontal. A steeper roof allows more rise.'
    wf.num(g,'roof_height','Roof rise',.40).tooltip='Added height above the round opening. Bolt clearance stays open.'
    wf.flag(g,'roof_slots','Include upright slot ends').tooltip=(
        'Relieve the upper end of straight slots parallel to print up. Crosswise and curved slots keep their shape.')
    msg=g.addTextBoxCommandInput('print_summary','',' ',4,True)
    msg.isFullWidth=True
    msg.tooltip='Shows which walls have relief and which original axis points toward the top of the print.'


def remember(ins,state,kind):
    if kind in PARTS:
        group=wf.child(ins,GROUP)
        state.setdefault('print_by_kind',{})[kind]={
            o.id:o.selectedItem.name if hasattr(o,'selectedItem') else o.value
            for o in wf.enumerate_inputs(group)}


def change(ins,state,key,old,kind):
    if key!='reset_part' and (key!='kind' or old==kind):return
    records=state.setdefault('print_by_kind',{})
    group=wf.child(ins,GROUP)
    if key=='kind':remember(ins,state,old)
    if key=='reset_part':records.pop(kind,None)
    if kind in PARTS:
        values=records.get(kind,state['initial'])
        for o in wf.enumerate_inputs(group):
            session_ui.select(o,values[o.id])


def migrate(data):
    k=data.get('kind')
    shape=family(k,data.get('ext_gusset_shape')==e.frames.BRACE)
    old_flat=data.get('_lay_flat',False) and k in (geo.ANGLE,*e.frames.BENT)
    up=data.get('build_up','Automatic')
    if up=='Automatic':
        up=('-X' if k==geo.ANGLE else '+Y') if old_flat else '+Z'
    data.update(roof_scope=AUTO,orient_part=bool(old_flat))
    data.setdefault('hole_profile',pp.ROUND)
    data.setdefault('roof_angle',45)
    data.setdefault('roof_slots',False)
    data.setdefault('roof_height',.04)
    for name,items in BEDS.items():
        data['bed_'+name]=next((n for n,a in items if name==shape and a==up),items[0][0])
    for i in range(4):data['roof_face'+str(i)]=True


def selection(ins,k):
    g=wf.child(ins,GROUP)
    shape=family(k,k==e.GUSSET and wf.selected(wf.child(ins,'addons'),'ext_gusset_shape')==e.frames.BRACE)
    bed=wf.selected(g,'bed_'+shape)
    up=dict(BEDS[shape])[bed]
    faces=choices_for(k,shape)
    if k in e.frames.hinge.PROFILES:
        addons=wf.child(ins,'addons')
        mode=wf.selected(addons,'ext_j_config')
        if mode!=e.frames.hinge.STD:
            # A box on either member adds a fourth perforated face. Both
            # use the same axes even when the outer member is open.
            box=k==e.BOX or (mode==e.frames.hinge.PAIR and wf.selected(addons,'ext_j_inner')==e.BOX)
            if box and shape!='box':
                shape,faces='box',FACES['box']
                bed=wf.selected(g,'bed_box')
                up=dict(BEDS[shape])[bed]
            elif not box:faces=FACES['channel']
    return g,shape,bed,up,faces


def layout(ins,k):
    available=k in PARTS and not (k==geo.BEAM and
        wf.selected(wf.child(ins,'addons'),'ext_beam_type')==e.frames.ui.BEAM_TYPES[1])
    wf.visible(ins.itemById(GROUP),available)
    if not available:return
    g,shape,bed,up,faces=selection(ins,k)
    for name in BEDS:wf.visible(g.itemById('bed_'+name),name==shape)
    mode=wf.selected(g,'hole_profile')
    enabled=mode!=pp.ROUND
    multi=len(faces)>1
    manual=multi and wf.selected(g,'roof_scope')==MANUAL
    wf.visible(g.itemById('roof_scope'),enabled and multi)
    eligible={name for name,plane in faces if up[1] in plane}
    for name,key in FACE_FIELDS.items():
        wf.visible(g.itemById(key),enabled and manual and name in eligible)
    wf.visible(g.itemById('roof_slots'),enabled and any(up[1] in plane for _,plane in faces))
    # Keep the chosen profile, but only offer adjustments that can affect a cut.
    active = any(not manual or g.itemById(FACE_FIELDS[name]).value for name in eligible)
    for key in ('roof_height', 'roof_angle'):
        wf.visible(g.itemById(key), mode == pp.CUSTOM and active)


def configure(ins,s,c,conf):
    k=s['kind']
    g,shape,bed,up,faces=selection(ins,k)
    if g.itemById('orient_part').value:s['orient_up']=up
    s['print_note']=f'{bed}. Original {up} points up. ' if 'orient_up' in s else f'{bed}. Print up {up} in slicer. '
    mode=wf.selected(g,'hole_profile')
    if mode==pp.ROUND:
        s['print_note']+='Round holes.'
        return None
    possible=[(name,plane) for name,plane in faces if up[1] in plane]
    if not possible:
        hint = 'Teardrops inactive. All holes are vertical and stay round. Set Print orientation to Front edge down for upright printing.'
        s['print_note'] = hint + ' Current setting: ' + bed + '.'
        s['_notes'].append(hint)
        return None
    manual=len(faces)>1 and wf.selected(g,'roof_scope')==MANUAL
    selected={name:plane for name,plane in possible if not manual or g.itemById(FACE_FIELDS[name]).value}
    if not selected:
        hint = 'Teardrops inactive. Select a face or set Apply to Automatic.'
        s['print_note'] += hint
        s['_notes'].append(hint)
        return None
    height=wf.mm(g.itemById('roof_height')) if mode==pp.CUSTOM else .4
    cfg=pp.roof(mode,up,s['bore'],g.itemById('roof_angle').value,height,
                g.itemById('roof_slots').value,c['printer'][2],max(conf['holes'],conf['slots']))
    cfg.update(family=shape,faces=selected,counts={})
    return cfg
