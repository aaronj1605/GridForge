"""Cross-check face choices against material in the actual solid. Distances in mm."""
from check_edges import build, save, bevel, check_extras, geo, g, extras as e
from check_dialog import create, gen, wf, Path, TemporaryDirectory, NS
from GridForge import print_profile as pp, orientation as orient
import sys


def configured(kind, edits):
    ins=create(kind)
    for key,val in edits:
        field=ins.fields[key]
        gen.session_ui.select(field,val)
        gen.Changed().notify(NS(input=field.native,inputs=ins.native))
    assert gen._state['valid'],ins.fields['summary'].text
    return gen.values(ins)


def check_box(bed,axis,selected,manual=False,folder=None):
    edits=[('ext_length',3),('ext_span',2),('bed_box',bed),('hole_profile',pp.SLIGHT),('orient_part',True)]
    if manual:
        edits.append(('roof_scope',orient.MANUAL))
        for index in range(4):
            edits.append((('roof_bottom','roof_top','roof_left','roof_right')[index],index in selected))
    s=configured(e.BOX,edits)
    assert s['orient_up']==axis
    part=s['plan'].parts[0]
    raw=check_extras.build(part)
    g.inspect(part,raw.isInside)
    solid=bevel(raw,part,s,['holes'])
    g.inspect(part,solid.isInside)
    p,t=12.7,3.175
    a=t+p/2
    b=p/2
    w=t*2+2*p
    centers=((a,b,t/2),(a,b,w-t/2),(t/2,b,a),(w-t/2,b,a))
    assert s['roof_count']==6*len(selected),s['print_note']
    up='XYZ'.index(axis[1])
    for face,c in enumerate(centers):
        assert not solid.isInside(c)
        for j in ([0,1] if face<2 else [1,2]):
            for sign in (1,-1):
                probe=list(c)
                probe[j]+=sign*2.9
                expected=(face in selected and j==up and sign==(1 if axis[0]=='+' else -1))
                assert solid.isInside(tuple(probe))!=expected,(bed,face,probe,s['print_note'])
    if folder:
        if axis=='+Y':
            solid=solid.rotate((0,0,0),(1,0,0),90).translate((0,w,0))
        save(solid,folder,'Box-'+('single-wall' if manual else 'upright' if axis=='+Y' else 'side'))
    print('Verified',s['print_note'])


def other_parts():
    for k in (e.CCHANNEL,e.CHANNEL,e.STEP):
        s=configured(k,[('hole_profile',pp.FULL),('bed_step' if k==e.STEP else 'bed_channel','Upright'),
                        ('roof_scope',orient.MANUAL),('roof_upper' if k==e.STEP else 'roof_left',False)])
        part=s['plan'].parts[0]
        solid=check_extras.build(part)
        g.inspect(part,solid.isInside)
        assert s['roof_count']>0
        for op in part.ops:
            if op.label=='Holes':
                if k==e.STEP:round_wall=op.plane=='XY' and op.z>0
                else:round_wall=op.plane=='YZ' and op.z==0
                assert isinstance(op.loops[0],pp.Disc)==round_wall
    s=configured(e.BOX,[('ext_length',3),('ext_span',2),('ext_face_edit',True),
                        ('ext_a_layout',geo.SLOT_ONLY),('roof_slots',True),('hole_profile',pp.SLIGHT)])
    part=s['plan'].parts[0]
    raw=check_extras.build(part)
    g.inspect(part,raw.isInside)
    assert s['roof_count']==16,s['print_note']
    for axis,bed in [(geo.VERTICAL,'Front edge down'),(geo.HORIZONTAL,'Right edge down')]:
        s=configured(geo.PLATE,[('columns',7),('rows',6),('first_row',2),('last_row',5),
                                 ('first_col',2),('last_col',6),('plate_pattern',geo.SLOTTED),
                                 ('slot_axis',axis),('slot_travel',1.75),('bed_flat',bed),
                                 ('hole_profile',pp.SLIGHT),('roof_slots',True)])
        count=5 if axis==geo.VERTICAL else 4
        plan=geo.plan(s)
        solid=build(plan)[0]
        part=plan.parts[0]
        assert geo.inspect_rims(part,s['pitch'],s,solid.isInside)==count*2
        assert geo.inspect_slots(part,s['pitch'],s,solid.isInside)==count
        assert abs(part.features[-1].a.n-17.5)<1.e-6
        assert s['roof_count']==3*count
        bb=solid.BoundingBox()
        assert abs(bb.xlen-7*12.7)<1e-5 and abs(bb.ylen-6*12.7)<1e-5


if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else None
    with TemporaryDirectory() as temp:
        wf.HERE=Path(temp)
        for bed,axis in orient.BEDS['box']:
            selected={'+Y':range(4),'-Y':range(4),'+Z':(2,3),'-Z':(2,3),'+X':(0,1),'-X':(0,1)}[axis]
            check_box(bed,axis,selected,folder=out if axis in ('+Y','+Z') else None)
        check_box('Upright','+Y',[3],True,out)
        other_parts()
