"""Mock Fusion input objects. Run outside Fusion. No active Fusion session needed."""
from unittest.mock import MagicMock
from types import SimpleNamespace as NS
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json,types
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
adsk=sys.modules['adsk']=types.ModuleType('adsk')
adsk.core=sys.modules['adsk.core']=MagicMock()
adsk.fusion=sys.modules['adsk.fusion']=MagicMock()
for name in ['CustomEventHandler','CommandEventHandler','CommandCreatedEventHandler','ValidateInputsEventHandler','InputChangedEventHandler']:
    setattr(adsk.core,name,object)
adsk.core.ValueInput.createByReal=lambda x:x
from GridForge import part_settings
from GridForge import GridForge as gen,geometry as geo, workflow as wf, gear_ui as ui, gears as g,extras
class Entry:
    def __init__(self,ob,label):
        self.name=label
        self.parent=ob
    @property
    def isSelected(self):return self.parent.selectedItem is self
    @isSelected.setter
    def isSelected(self,v):
        if v:self.parent.selectedItem=self
class CommandInput(NS):
    """Fusion assigns names at construction. Later assignments must fail."""
    @property
    def name(self):return self._label

class Inputs:
    def __init__(self):self.items={}
    @property
    def count(self):return len(self.items)
    def item(self,i):return list(self.items.values())[i]
    def add(self,key,value,label):
        assert key not in self.items
        o=CommandInput(id=key,_label=label,value=value,isValidExpression=True,isVisible=True,text='')
        self.items[key]=o
        return o
    def addDropDownCommandInput(self,key,label,style):
        ob=self.add(key,None,label)
        items=[]
        ob.selectedItem=None
        def additem(name,selected):
            x=Entry(ob,name)
            items.append(x)
            ob.listItems.count=len(items)
            if selected:x.isSelected=True
        def clear():
            items.clear()
            ob.selectedItem=None
            ob.listItems.count=0
        ob.listItems=NS(add=additem,count=0,item=lambda i:items[i],clear=clear)
        return ob
    def addIntegerSpinnerCommandInput(self,key,label,low,high,step,init):
        assert low<=init<=high,(key,init)
        obj=self.add(key,init,label)
        obj.lo=low
        return obj
    def addValueInput(self,key,label,unit,init):return self.add(key,init,label)
    def addTextBoxCommandInput(self,key,label,initial,*args):return self.add(key,initial,label)
    def addStringValueInput(self,key,label,initial):return self.add(key,initial,label)
    def addGroupCommandInput(self,tag,label):
        item=self.add(tag,None,label)
        item.children=Inputs()
        return item
    def addBoolValueInput(self,tag,label,box,icons,val):return self.add(tag,val,label)
    def itemById(self,key):return self.items[key]
def create(select=geo.BEAM):
    args=MagicMock()
    ins=args.command.commandInputs=Inputs()
    gen.design=lambda:NS(rootComponent=NS(bRepBodies=[],occurrences=[]))
    gen.Create().notify(args)
    ins=gen._state['root_inputs']
    adsk.core.Application.get().userInterface.messageBox.assert_not_called()
    if select:
        obj=ins.itemById('kind')
        gen.session_ui.select(obj,select)
        gen.Changed().notify(NS(input=obj,inputs=ins))
    return ins
def test():
    ins=create()
    def obj(k):
        if k in ins.items:return ins.itemById(k)
        for child in ins.items.values():
            if hasattr(child,'children') and k in child.children.items:return child.children.itemById(k)
        raise KeyError(k)
    def change(invalid=False,**opts):
        for key,val in opts.items():
            f=obj(key)
            if isinstance(val,str) and hasattr(f,'selectedItem'):
                gen.session_ui.select(f,val)
            else:f.value=val
        # A grouped input event can supply only its sibling controls.
        local=next((a.children for a in ins.items.values() if hasattr(a,'children') and f.id in a.children.items),ins)
        if opts:gen.Changed().notify(NS(input=f,inputs=local))
        ev=NS(inputs=local)
        gen.Validate().notify(ev)
        assert ev.areInputsValid!=invalid,(opts,obj('summary').text)
        if not invalid:return gen.values(ins)
    data=wf.snapshot(ins)
    json.dumps(data)
    assert all(o.selectedItem for o in wf.enumerate_inputs(ins) if hasattr(o,'selectedItem'))
    from GridForge import patterns as pat, running as run, bearings as brg
    t=extras.timing
    s=change(kind=geo.SPACER)
    assert abs(s['height']-3.175)<1e-6 and not obj('height').isVisible
    assert abs(change(stock=.4,spacer_count=3,spacer_clearance=.01,spacer_size=part_settings.SPACER_SIZES[1])['height']-12.1)<1.e-6
    s=change(spacer_size=part_settings.SPACER_SIZES[-1],height=.9)
    assert obj('height').isVisible and abs(s['height']-9.1)<1.e-6
    wf.restore(ins,data)
    for axis,n in [(geo.HORIZONTAL,7),(geo.VERTICAL,4)]:
        s=change(kind=geo.PLATE,rows=7,columns=4,slot_axis=axis,plate_pattern=geo.SLOT_ONLY)
        assert obj('slot_axis').isVisible and not obj('pocket').isVisible and not obj('slot_gap').isVisible
        assert f'Slots: {n}' in obj('summary').text
        change(plate_pattern=geo.SLOTTED)
        assert obj('slot_gap').isVisible
    s=change(plate_pattern=geo.SLOT_ONLY,include_mounts=True)
    assert obj('bearing_policy').isVisible and 'slots' in s['plan'].text
    wf.restore(ins,data)
    s=change(kind=extras.WHEEL)
    assert len(s['plan'].parts)==2 and obj('ext_make_wheel').value and obj('ext_make_tire').value
    s=change(ext_make_wheel=False,ext_lock=True)
    assert [p.name for p in s['plan'].parts]==['Tire'] and not obj('ext_shaft').isVisible and not obj('ext_disk_rows').isVisible
    change(True,ext_make_tire=False)
    s=change(ext_make_wheel=True)
    assert [p.name for p in s['plan'].parts]==['Wheel'] and not obj('ext_tread').isVisible
    change(ext_make_tire=True,ext_lock_shape=run.TOOTH[1],ext_disk_rows=0)
    assert not obj('ext_ring_qty1').isVisible
    s=change(kind=extras.COUPLER,ext_shaft='5 mm',ext_second='8 mm',ext_clamp_shape=run.SHAPES[2],ext_fasten=run.FASTEN[3])
    assert obj('ext_chop').isVisible and obj('ext_lead').isVisible and obj('ext_pilot').isVisible
    assert '8.15' in s['plan'].text and '5.15' in s['plan'].text
    change(kind=extras.COLLAR,ext_fasten=run.FASTEN[2])
    assert obj('ext_tap').isVisible and not obj('ext_second').isVisible
    wf.restore(ins,data)
    s=change(kind=extras.PLATE,ext_groove=True,ext_disk_rows=2,ext_ring_pattern2=g.ARC,ext_outside=7.)
    assert obj('ext_slope').value==45 and obj('ext_ring_size2').isVisible and not obj('ext_ring_pcd1').isVisible
    change(True,ext_ring_qty2=6)
    s=change(ext_spacing=pat.CUSTOM,ext_ring_size2=pat.DEG)
    assert 'off the plate grid' in s['plan'].text and obj('ext_ring_sweep2').isVisible
    assert obj('ext_ring_pcd1').isVisible and not obj('ext_ring_steps1').isVisible
    change(kind=extras.PULLEY,ext_pulley_center=t.SEAT,ext_dual=True)
    assert obj('ext_seat').isVisible and not obj('ext_shaft').isVisible
    wf.restore(ins,data)
    change(True,kind=extras.FLANGE,ext_arms=3)
    change(ext_arm_grid=pat.CUSTOM)
    assert obj('ext_reach').isVisible
    s=change(kind=extras.GT2,ext_gt_make=t.BELT)
    assert 'Backing 0.42' in s['plan'].text and not obj('ext_gt_t').isVisible
    s=change(ext_gt_lines=t.BACKING[1],printer='Custom',outer_w=.045)
    assert 'Backing 0.9' in s['plan'].text
    s=change(ext_gt_lines=t.BACKING[-1],ext_gt_t=.063)
    assert 'Backing 0.63' in s['plan'].text and obj('ext_gt_t').isVisible
    change(ext_gt_make=t.ONE,ext_gt_a='64',ext_circles=1,ext_ring_pattern1=g.ARC)
    assert obj('ext_ring_size1').isVisible
    s=change(ext_gt_bore=t.SQ,ext_gt_dia=.5)
    assert obj('ext_gt_dia').isVisible and '5.15 across flats' in s['plan'].text
    s=change(ext_gt_bore=t.HEX,ext_gt_dia=.4)
    assert obj('ext_gt_dia').isVisible and '4.15 across flats' in s['plan'].text
    wf.restore(ins,data)
    s=change(kind=g.PART,gear_kind=g.SINGLE,gear_source=g.CUSTOM,gear_teeth=80,gear_rings=3,gear_pattern3=g.ARC)
    assert obj('gear_steps3').isVisible and obj('gear_size3').isVisible and 'Row 3 travel' in s['plan'].text
    legacy={k:v for k,v in data.items() if k not in ('spacer_size','ext_make_wheel','ext_make_tire','ext_gt_lines')}
    for name in ('Wheel','Tire'):
        wf.restore(ins,dict(legacy,kind=name,ext_qty=8,ext_pcd=3.81))
        s=change(kind=extras.WHEEL)
        assert [p.name for p in s['plan'].parts]==[name]
    wf.restore(ins,data)
    print('2.8 control visibility, placement, migrations and separate outputs passed.')
    for typ in geo.KINDS:
        for poc in geo.SEATS:
            settings=change(kind=typ,pocket=poc)
            assert abs(settings['bore']-5.3)<1e-5
            geo.plan(settings)
    for typ in extras.TYPES:
        s=change(kind=typ)
        assert s['plan'].parts and s['bore']==5.3
    t=extras.timing
    s=change(kind=extras.GT2)
    assert len(s['plan'].parts)==1 and s['plan'].counts==[24]
    s=change(ext_gt_make=t.SET)
    assert len(s['plan'].parts)==3 and s['plan'].counts==[24,48]
    assert not obj('ext_gt_wrap').value and not obj('ext_gt_slip').isVisible
    assert len(change(ext_gt_wrap=True)['plan'].parts)==4 and obj('ext_gt_slip').isVisible
    change(ext_gt_wrap=False)
    assert '63.540' in obj('summary').text and obj('compatibility').isVisible
    assert obj('ext_gt_a').isVisible and not obj('ext_gt_n').isVisible
    s=change(ext_gt_method=t.MATCH,ext_gt_size=t.LENGTH,ext_gt_length=20.)
    assert s['plan'].counts==[24,48] and not obj('ext_gt_a').isVisible
    change(True,ext_gt_length=20.1)
    s=change(ext_gt_length=20.,ext_gt_make=t.PAIR)
    assert len(s['plan'].parts)==2 and not obj('ext_gt_back').isVisible
    s=change(ext_gt_make=t.BELT,ext_gt_size=t.COUNT,ext_gt_count=60,ext_gt_back=t.COMBINED)
    assert obj('ext_gt_cords').isVisible and not obj('ext_gt_bore').isVisible
    assert len(s['plan'].parts)==1 and '120 mm' in s['plan'].text
    assert len(change(ext_gt_wrap=True)['plan'].parts)==2 and obj('ext_gt_slip').isVisible
    s=change(ext_gt_make=t.KIT)
    assert len(s['plan'].parts)==3 and obj('ext_gt_travel').isVisible and not obj('ext_gt_free').isVisible
    s=change(ext_gt_idler='Toothed')
    assert obj('ext_gt_free').isVisible and not obj('ext_gt_od').isVisible
    s=change(ext_gt_make=t.ONE,ext_gt_bore=t.SEAT,ext_gt_brg='608',ext_gt_a=t.CUSTOM,ext_gt_n=48)
    assert '22.15' in s['plan'].text and obj('ext_gt_n').isVisible
    change(True,ext_gt_n=16)
    s=change(ext_gt_make=t.JIG)
    assert len(s['plan'].parts)==1 and obj('ext_gt_slip').isVisible and not obj('ext_gt_back').isVisible
    for mode in t.OUTPUTS:
        wf.restore(ins,data)
        s=change(kind=extras.GT2,ext_gt_make=mode)
        assert s['plan'].parts and s['gt_make']==mode
    wf.restore(ins,data)
    s=change(kind=extras.FLANGE,ext_seat='Custom',ext_bearing_id=.8,ext_bearing_od=1.6,ext_bearing_width=.5)
    assert obj('ext_bearing_od').isVisible and '16.15' in s['plan'].text
    change(True,ext_bearing_od=.7)
    change(ext_seat='608')
    assert not obj('ext_bearing_od').isVisible
    from GridForge import bearings as b
    s=change(ext_arms=2,ext_per_arm=2)
    assert len(s['plan'].parts[0].ops[-1].loops)==4
    change(ext_housing=b.BARE)
    assert not obj('ext_arms').isVisible and not obj('ext_per_arm').isVisible
    change(ext_housing=b.ARMS,ext_mount_pattern=b.SLOTS)
    assert obj('ext_travel').isVisible and not obj('ext_per_arm').isVisible
    s=change(kind=geo.PLATE,columns=4,rows=7,include_mounts=True,bearing_count=2)
    assert '25.4, 19.05' in s['plan'].text and '25.4, 69.85' in s['plan'].text
    s=change(bearing_count=1,b1_place=b.OFFSET)
    assert '24 of 28' in obj('summary').text and not obj('mode').isVisible
    change(True,bearing_extend=False)
    change(bearing_extend=True)
    change(bearing_count=2,b2_place=b.OFFSET,b2_corner=b.CORNERS[-1])
    assert not obj('b2_seat').isVisible and obj('b2_corner').isVisible
    s=change(bearing_shared=False,b2_seat='Custom',b2_bearing_od=1.6,b2_bearing_width=.5)
    assert obj('b2_bearing_od').isVisible and '16.15' in s['plan'].text
    cfg=wf.snapshot(ins)
    change(plate_pattern=geo.SLOTTED,b2_seat='625')
    assert obj('bearing_policy').isVisible and not obj('b2_bearing_od').isVisible
    wf.restore(ins,cfg)
    assert wf.snapshot(ins)==cfg
    old=dict(kind='Flanged bearing holder',ext_seat='608',ext_gt_wrap='Yes')
    wf.restore(ins,old)
    change(kind=extras.FLANGE)
    assert obj('ext_gt_wrap').value is True and not obj('include_mounts').value
    wf.restore(ins,data)
    s=change(kind=extras.COLLAR,ext_shaft=extras.CUSTOM_SHAFT,ext_shaft_diameter=.8)
    assert obj('ext_shaft_diameter').isVisible and '8.15' in s['plan'].text
    s=change(ext_shaft=extras.EXACT,ext_axle=.76)
    assert obj('ext_axle').isVisible and '7.6' in s['plan'].text
    assert not obj('ext_shaft_fit').isVisible
    s=change(kind=extras.PULLEY,ext_flare=extras.BOTH,ext_shaft=extras.FOLLOW)
    assert obj('ext_flange_rise').isVisible and '16.2' in s['plan'].text
    s=change(kind=geo.BEAM,ext_beam_type=extras.frames.ui.BEAM_TYPES[1],ext_arm=extras.THROW,ext_throw=1.8)
    assert '36 mm' in s['plan'].text and not obj('ext_length').isVisible
    s=change(kind=extras.MOTOR)
    assert obj('ext_stepper').isVisible and 'NEMA 17' in s['plan'].text
    change(ext_stepper='NEMA 11')
    obj('ext_mount_drill').isValidExpression=False
    change(True,ext_mount=extras.SERVO)
    assert obj('ext_servo').isVisible and not obj('ext_stepper').isVisible
    obj('ext_mount_drill').isValidExpression=True
    s=change(ext_mount=extras.SERVO)
    assert obj('ext_servo').isVisible and not obj('ext_stepper').isVisible and '2.2' in s['plan'].text
    change(True,ext_mount_drill=.53)
    s=change(ext_mount=extras.DC,ext_mount_drill=0.)
    assert obj('ext_dc').isVisible and not obj('ext_ear_span').isVisible
    s=change(ext_mount=extras.GENERIC)
    assert obj('ext_bolt_span').isVisible and not obj('ext_dc').isVisible
    s=change(kind=extras.GUSSET,ext_gusset_radius=.3)
    assert 'radius 3 mm' in s['plan'].text
    legacy=dict(data,kind=extras.PULLEY,independent=True,ext_axle=.83)
    del legacy['ext_shaft']
    wf.restore(ins,legacy)
    gen.refresh(ins)  # A recalled recipe updates the active family before the next edit.
    cfg=change(kind=extras.PULLEY)
    assert cfg['shaft']==extras.EXACT and cfg['flare']==extras.SQUARE and '8.3' in cfg['plan'].text
    assert obj('ext_arm').selectedItem.name==extras.PIN and obj('ext_gusset_radius').value==.2
    assert obj('ext_mount').selectedItem.name==extras.STEPPER
    for kind,key,expected in [(extras.MOTOR,'ext_mount',extras.GENERIC),(extras.CRANK,'ext_arm',extras.GRID)]:
        wf.restore(ins,dict(legacy,kind=kind))
        assert obj(key).selectedItem.name==expected
    wf.restore(ins,dict(legacy,kind=extras.GUSSET))
    assert obj('ext_gusset_radius').value==0
    wf.restore(ins,data)
    change(kind=geo.ANGLE)
    assert not obj('base_first').isVisible and obj('base_inner').lo==2
    assert obj('base_inner').isVisible and not obj('joint').isVisible
    change(base_positions=10,upright_positions=2,base_pattern=geo.SLOTTED,width=3)
    change(upright_pattern=geo.SLOT_ONLY,upright_direction=geo.ACROSS)
    for j in geo.JOINTS:
        s=change(mount=geo.OUTER,joint=j)
        assert s['base_first']==1 and obj('base_first').isVisible and not obj('base_inner').isVisible
        assert geo.alignment(s) in obj('joint_note').text
        assert not obj('base_stock').isVisible
    s=change(joint=geo.BASE_RUN,match=False,base_stock=.4,upright_stock=.6,base_first=1,upright_first=2)
    assert obj('base_stock').isVisible and abs(geo.corner(s,'upright')-26.225)<1e-6
    change(kind=geo.BEAM,beam_pattern=geo.MANUAL,layout_text="1,2-4,5")
    change(True,layout_text="1,2-4,4")
    change(kind=geo.PLATE,plate_pattern=geo.MANUAL,layout_text="odd | even")
    for fit,d in zip(wf.FIT,(5.3,5.1,5.5,5.24)):
        assert abs(change(fit=fit,fit_bore=.524)['bore']-d)<1e-5
    wf.restore(ins,data)
    assert data==wf.snapshot(ins)
    # 2.6 dynamic sizing. Check actual command creation, dropdown selection and regeneration.
    s=change(kind=g.PART,gear_source=g.CUSTOM,gear_kind=g.SINGLE,gear_teeth=24,gear_find_mate=True)
    assert s['plan'].counts==[24] and obj('gear_fit_mate').isVisible
    mates=obj('gear_fit_mate').listItems
    assert [int(mates.item(i).name.split('T')[0]) for i in range(mates.count)]==[36,56,76,96,116]
    s=change(gear_fit_mate=mates.item(1).name,gear_make_pair=True)
    assert s['plan'].counts==[24,56] and s['gear']['kind']==g.PAIR
    saved=wf.snapshot(ins)
    s=change(gear_fit_spaces=3)
    assert s['plan'].counts==[24,36] and '38.1 mm' in s['fit_note']
    s=change(gear_kind=g.PAIR,gear_fit_od=True,gear_od_a=3.4,gear_od_b=4.9)
    assert s['plan'].counts==[24,36] and not obj('gear_driver').isVisible
    assert '33.020 mm' in obj('gear_fit_driver').selectedItem.name
    change(True,gear_od_a=3.2)
    assert 'No inputs changed' in obj('summary').text
    assert obj('gear_od_a').value==3.2
    s=change(gear_od_a=4.1,gear_od_b=6.2,gear_source=g.PRESET,gear_compare=True)
    assert obj('gear_fit_driver').listItems.count>=2 and not obj('gear_family').isVisible
    name=obj('gear_fit_driver').listItems.item(1).name
    s=change(gear_fit_driver=name)
    assert name.endswith(s['gear']['family'])
    wf.restore(ins,saved)
    s=change(kind=g.PART)
    assert s['plan'].counts==[24,56]
    change(True,gear_system=g.MANUAL,gear_module=.13)
    assert 'Keep 24T' in obj('summary').text and obj('gear_module').value==.13
    s=change(gear_find_mate=False,gear_kind=g.PAIR,gear_driver=24,gear_mate=40,gear_system=g.NORMAL)
    assert s['plan'].counts==[24,40] and '36T' in s['fit_note']
    old={k:v for k,v in data.items() if not k.startswith('gear_fit_')}
    wf.restore(ins,old)
    assert wf.snapshot(ins)==data
    print('Diameter, driver, mate, preset restoration and reverse sizing passed.')
    for fam in g.FAMILIES:
        for k in g.TYPES:
            s=change(kind=g.PART,gear_kind=k,gear_family=fam)
            assert abs(s['plan'].module-12.7/g.CATALOG[fam][0])<1e-6
            assert g.compatible(s['plan'],s['gear'])[0][1]
            assert not obj('gear_bore').isVisible and not obj('gear_grid').isVisible
            assert obj('compatibility').isVisible
            print(fam,k,s['plan'].counts)
    s=change(gear_kind=g.PAIR,gear_source=g.CUSTOM,gear_sizing=g.RATIO)
    assert s['plan'].counts==[20,40]
    change(gear_kind=g.SINGLE,gear_center=g.SEAT,gear_mode=g.FLAT)
    change(gear_kind=g.STACK,gear_center=g.ROUND,gear_stages=3)
    change(gear_center=g.HEX,independent=True)
    assert obj('gear_bore').isVisible
    change(kind=geo.BEAM,save_as='Used')
    wf.save_book(ins,gen._state)
    reopened=create(None)
    assert wf.selected(reopened,'kind')==gen.defaults.GENERAL
    gen.session_ui.select(wf.child(reopened,'settings').itemById('recall'),'Last used')
    wf.control(reopened,gen._state,'recall')
    gen.refresh(reopened)
    assert wf.snapshot(reopened)==wf.snapshot(ins)
    old=wf.HERE/'profiles.json'
    removed=dict(data,kind='Archived retired part')
    old.write_text(json.dumps({'Old recipe':removed,'Last used':removed}))
    blank=create()
    assert wf.snapshot(blank)['kind']==data['kind']
    assert not gen._state['book']
    wf.save_book(blank,gen._state)
    assert json.loads(old.read_text())['Old recipe']==removed
    print('Saved and restored',len(data),'fields. Dialog checks passed.')
if __name__=='__main__':
    with TemporaryDirectory() as d:
        wf.HERE=Path(d)
        test()
