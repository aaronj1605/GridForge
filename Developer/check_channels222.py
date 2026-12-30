"""Channel layout, preset compatibility, pivot placement and joint validation."""
from math import sin, cos, radians
import unittest
from unittest.mock import patch, MagicMock
from check_dialog import create, gen, wf, geo, extras as e, Inputs, NS
import check_controls218 as controls
from GridForge import articulated as j, fusion_output, print_profile, recipe_migration


def table(target, key, label, count, ratio):
    control = target.add(key,None,label)
    control.columnRatio = ratio
    control.cells = {}
    def add(value,r,c):
        assert r==0 and 0<=c<count and c not in control.cells
        assert value.id in target.items
        control.cells[c]=value
    control.addCommandInput = add
    control.removeInput = lambda r,c: control.cells.pop(c)
    return control


class ChannelTests(unittest.TestCase):
    setUp = controls.MenuTests.setUp
    edit = controls.MenuTests.edit
    valid = controls.MenuTests.valid
    panels = controls.MenuTests.panels
    visible = controls.MenuTests.visible
    reset = controls.MenuTests.reset

    def test_rows(self):
        with patch.object(Inputs,'addTableCommandInput',table,create=True):
            self.ins=create(geo.PLATE)
            self.c=self.ins.fields
            preview=self.ins.native.itemById('ui_row_preview')
            self.assertEqual([v.id for v in preview.cells.values()],['ui_caption_preview','preview','retry_view','reset_part'])
            self.assertTrue(preview.isVisible)
            self.edit('preview',False)
            self.assertEqual(preview.columnRatio.split(':')[2],'0')
            self.edit('preview',True)
            self.assertNotIn('0',preview.columnRatio.split(':'))
            dims=self.ins.panels['basic'].children.itemById('ui_row_columns')
            self.assertTrue(dims.isVisible)
            self.edit('columns',7)
            self.assertEqual(self.valid()['columns'],7)
            self.edit('part_family','Channels')
            self.assertFalse(dims.isVisible)
            self.edit('channel_type',j.BOX)
            sizes=self.ins.panels['basic'].children.itemById('ui_row_ext_length')
            self.assertEqual(sizes.columnRatio.split(':')[-2:],['0','0'])
            self.edit('ext_box_square',False)
            self.assertNotIn('0',sizes.columnRatio.split(':'))
            self.assertTrue(all(not key.startswith('ui_') for key in wf.snapshot(self.ins)))

    def test_row_fallback(self):
        def incomplete(*args):
            row=table(*args)
            add=row.addCommandInput
            row.addCommandInput=lambda v,r,c: False if c==1 else add(v,r,c)
            return row
        with patch.object(Inputs,'addTableCommandInput',incomplete,create=True):
            form=create(geo.PLATE)
            row=form.native.itemById('ui_row_preview')
            self.assertFalse(row.cells)
            self.assertFalse(row.isVisible)
            self.assertTrue(form.fields['preview'].native.isVisible)

    def test_switch_and_legacy(self):
        self.edit('part_family','Channels')
        self.assertEqual(self.valid()['kind'],j.U)
        self.assertFalse(self.c['kind'].native.isVisible)
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_length',7)
        self.edit('ext_j_length',9)
        self.edit('ext_j_inner',j.C)
        self.edit('ext_j_view',True)
        self.edit('ext_j_pose',75)
        self.assertIn('75°',self.valid()['plan'].text)
        data=wf.snapshot(self.ins)
        self.assertEqual(data['kind'],j.U)
        self.assertTrue({'part_family','channel_type'}.isdisjoint(data))
        for kind in (j.BOX,j.C,e.STEP):
            self.edit('channel_type',kind)
            s=self.valid()
            self.assertEqual(s['kind'],kind)
            self.assertEqual(len(s['plan'].parts),1)
            self.assertEqual('ext_j_config' in self.visible('basic'),kind!=e.STEP)
        self.edit('channel_type',j.U)
        self.assertEqual(self.valid()['j_length'],9)
        legacy={k:v for k,v in data.items() if not k.startswith('ext_j_')}
        legacy.update(kind=j.BOX,ext_length=3)
        wf.restore(self.ins,legacy)
        gen.refresh(self.ins)
        self.assertEqual(self.valid()['j_config'],j.STD)
        self.assertEqual(wf.selected(self.ins,'channel_type'),j.BOX)
        wf.restore(self.ins,data)
        gen.refresh(self.ins)
        s=self.valid()
        self.assertEqual((s['length'],s['j_length'],s['j_inner']),(7,9,j.C))
        self.edit('reset_part',True)
        self.assertEqual(self.valid()['j_config'],j.STD)

    def test_arm_length(self):
        self.edit('part_family',e.ANGLE)
        self.edit('ext_length',8)
        self.edit('ext_angle_size',e.frames.LARGE)
        self.assertIn('ext_length',self.visible('basic'))
        self.assertIn('Arm overall 101.6 mm',self.valid()['plan'].text)
        self.edit('ext_ap_out',e.frames.PLATE)
        self.assertNotIn('ext_length',self.visible('basic'))
        self.edit('ext_ap_out',e.frames.ARM)
        self.assertEqual(self.valid()['length'],8)
        self.edit('ext_length',2)
        self.assertIn('extended',self.valid()['plan'].text)
        data={k:v for k,v in wf.snapshot(self.ins).items() if not k.startswith('ext_j_')}
        data['ext_length']=10
        self.assertEqual(recipe_migration.upgrade(data)['ext_length'],2)
        self.assertEqual(data['ext_length'],10)

    def test_bearings_and_index(self):
        self.edit('part_family','Channels')
        self.edit('channel_type',j.BOX)
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_j_units',j.MM)
        self.edit('ext_length',15)
        self.edit('ext_j_length',15)
        self.edit('ext_rise',12)
        self.edit('ext_j_pivot',j.BEARING)
        self.edit('ext_seat','608')
        self.edit('ext_j_lock',j.INDEX)
        self.edit('ext_j_step','5')
        self.assertFalse(gen._state['valid'])
        self.assertIn('First locking radius',self.c['wheel_result'].text)
        self.edit('apply_fix',True)
        self.assertGreater(self.valid()['j_radius'],80)
        self.edit('ext_j_radius',9.)
        self.edit('ext_j_view',True)
        self.edit('ext_j_pose',43)
        self.assertEqual(j.preview_angle(self.valid()),45.)
        self.edit('ext_j_step','22.5')
        self.edit('ext_j_pose',25)
        self.assertEqual(j.preview_angle(self.valid()),22.5)
        self.edit('ext_j_lock',j.FREE)
        self.assertNotIn('ext_j_radius',self.visible('joint'))
        self.edit('ext_j_sleeves',True)
        self.assertEqual(len(self.valid()['plan'].parts),3)
        self.edit('ext_j_config',j.INNER)
        self.assertNotIn('j_view',self.valid())
        self.assertEqual(len(self.valid()['plan'].parts),2)
        self.edit('ext_j_length',30)
        self.edit('ext_j_bottom_inner',j.CLEAR)
        self.edit('ext_j_offset',j.MM)
        self.edit('ext_j_mm',.5)
        self.assertIn('Automatic',self.c['wheel_result'].text)
        self.edit('apply_fix',True)
        self.assertEqual(self.valid()['j_offset'],j.AUTO)

    def test_grid_after_width_edit(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_length',5)
        self.edit('ext_j_length',5)
        self.edit('ext_rise',5)
        for width,rows in ((3,1),(4,2),(2,0),(3,1)):
            self.edit('ext_span',width)
            plan=self.valid()['plan']
            outer,inner=plan.parts
            def centers(part,mid):
                return {(round(d.x-mid,6),round(d.y,6)) for op in part.ops
                        if op.plane=='XY' and op.label=='Holes' for d in op.loops}
            a=centers(outer,6.35*width+3.175)
            b=centers(inner,6.35*width-.3)
            self.assertEqual(len(a),5*width)
            self.assertEqual(len(b),5*rows)
            self.assertTrue(b<=a)
            if not rows:self.assertIn('Inner web left solid',plan.text)

    def test_mixed_faces(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_j_inner',j.BOX)
        self.edit('hole_profile',print_profile.SLIGHT)
        self.assertEqual(self.valid()['roof_count'],sum(len(op.loops) for part in self.valid()['plan'].parts for op in part.ops if op.label=='Holes'))
        self.edit('bed_box','Bottom face down')
        self.assertEqual(self.valid()['roof_count'],sum(len(op.loops) for part in self.valid()['plan'].parts for op in part.ops if op.label=='Holes' and op.plane=='YZ'))

    def test_spacer_placement(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_j_view',True)
        self.edit('ext_j_sleeves',True)
        self.edit('ext_j_tracks',2)
        self.assertFalse(gen._state['valid'])
        self.edit('apply_fix',True)
        cfg=self.valid()
        cfg['_placed']=124.8
        h=3.5*cfg['pitch']+cfg['thickness']
        bodies=[MagicMock() for part in cfg['plan'].parts]
        with patch.object(fusion_output,'_move') as move,patch.object(fusion_output.core.Vector3D,'create',side_effect=lambda *v:v):
            wf.generate(self.ins,gen.design(),{'saved':{}},cfg,lambda _:list(bodies),True)
            self.assertEqual(move.call_count,4)
            for index,r in enumerate((0.,25.4,38.1),2):
                fusion_output.pose_tube(bodies[index],cfg,90,index)
                x,y,z=move.call_args.args[1].translation
                self.assertAlmostEqual(x*10-cfg['_placed'],2*cfg['thickness']+cfg['j_gap'])
                self.assertAlmostEqual(y,0)
                self.assertAlmostEqual(z*10-cfg['_placed']-cfg['plan'].parts[index].x,h+r)

    def test_pose_only_during_preview(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_j_view',True)
        cfg=self.valid()
        bodies=[NS(name=k,volume=1,attributes=MagicMock()) for k in ('Outer','Inner')]
        def build(options):
            options['_placed']=0
            return list(bodies)
        with patch.object(fusion_output,'pose_channel',return_value=bodies[1]) as pose,patch.object(wf,'save_book'):
            wf.generate(self.ins,gen.design(),{'saved':{}},cfg,build,True)
            pose.assert_called_once_with(bodies[1],cfg,45)
            wf.generate(self.ins,gen.design(),{'saved':{}},cfg,build,False)
            self.assertEqual(pose.call_count,1)
        for a in (0,45,90):
            with patch.object(fusion_output,'_move') as move,patch.object(fusion_output.core.Vector3D,'create',side_effect=lambda *v:v):
                fusion_output.pose_channel(bodies[1],cfg,a)
                matrix=move.call_args.args[1]
                dx,dy,dz=matrix.translation
                h=(2.5*cfg['pitch']+cfg['thickness'])/10
                b=radians(180-a)
                self.assertAlmostEqual(dy-h*sin(b),0)
                self.assertAlmostEqual(dz+h*cos(b),h)
                outer,inner=cfg['plan'].parts
                self.assertAlmostEqual(inner.x+10*dx-outer.x,cfg['thickness']+cfg['j_gap'])


    def test_slotted_walls(self):
        self.edit('part_family','Channels')
        self.assertIn('ext_j_wall',self.visible('basic'))
        self.edit('ext_j_wall',True)
        self.edit('ext_j_shape',j.tips.QUARTER)
        self.edit('ext_j_column',4)
        self.edit('ext_rise',3)
        self.edit('ext_j_bottom_wall',j.TRIMS)
        plan=self.valid()['plan']
        self.assertEqual(len(plan.parts),1)
        def cuts(label,plane):
            return [op.loops for op in self.valid()['plan'].parts[0].ops if op.plane==plane and op.label==label]
        for label in ('Side wall','Locking arc','Center','Holes'):
            self.assertEqual(len(cuts(label,'YZ')),2,label)
        for row in cuts('Holes','YZ'):
            self.assertEqual({(round(d.x/12.7+4),round((d.y-9.525)/12.7+1)) for d in row},
                 {(1,1),(3,1),(5,1),(1,2),(4,2),(5,2),(1,3),(2,3),(5,3)})
        self.assertEqual(len(cuts('Holes','XY')[0]),15)
        self.edit('ext_j_side',j.SIDES[1])
        self.assertEqual(len(cuts('Locking arc','YZ')),1)
        self.edit('ext_j_trim_start',1)
        self.edit('ext_j_trim_end',1)
        self.assertEqual(len(cuts('Holes','XY')[0]),9)
        self.edit('ext_face_edit',True)
        self.edit('ext_pair_faces',False)
        self.edit('ext_b_layout',geo.SOLID)
        self.assertEqual(len(cuts('Holes','YZ')),1)
        self.edit('ext_length',11)
        self.edit('ext_j_column',6)
        self.edit('ext_j_tips',j.TIPS[3])
        self.assertEqual(len(cuts('Side wall','YZ')),2)

    def test_trimmed_pivot(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_length',5)
        self.edit('ext_span',2)
        self.edit('ext_j_shape',j.tips.QUARTER)
        self.edit('ext_rise',3)
        self.edit('ext_j_length',7)
        self.edit('ext_j_bottom_outer',j.FULL)
        self.edit('ext_j_bottom_inner',j.FULL)
        old=wf.snapshot(self.ins)
        self.edit('ext_j_fit',j.FLUSH)
        self.assertIn('ext_j_fit',self.visible('basic'))
        self.assertIn('ext_j_swing',self.visible('joint'))
        self.assertNotIn('ext_j_length',self.visible('basic'))
        self.assertNotIn('ext_j_far_inner',self.visible('joint'))
        self.edit('ext_j_gap',.045)
        self.edit('ext_j_swing',.055)
        cfg=self.valid()
        self.assertAlmostEqual(cfg['j_gap'],.45)
        self.assertAlmostEqual(cfg['j_swing'],.55)
        self.assertIn('pivot to end 31.75',cfg['plan'].text)
        self.assertNotIn('restrict rotation',cfg['plan'].text)
        outer,inner=cfg['plan'].parts
        for a in (0,45,90):
            with patch.object(fusion_output,'_move') as move,patch.object(fusion_output.core.Vector3D,'create',side_effect=lambda *v:v):
                fusion_output.pose_channel(NS(),cfg,a)
                x,y,z=move.call_args.args[1].translation
                self.assertAlmostEqual(x*10,outer.x+3.175+.45-inner.x)
                self.assertAlmostEqual(y*10,34.925*sin(radians(180-a)))
                self.assertAlmostEqual(z*10,9.525-34.925*cos(radians(180-a)))
        rounded=wf.snapshot(self.ins)
        self.edit('ext_j_fit',j.CUSTOM_LENGTH)
        self.assertIn('ext_j_length',self.visible('basic'))
        self.assertIn('Length 88.9 mm, pivot to end 83.1',self.valid()['plan'].text)
        self.edit('ext_j_length',2)
        self.assertFalse(gen._state['valid'])
        self.edit('ext_j_config',j.INNER)
        self.edit('ext_j_fit',j.FLUSH)
        self.assertEqual(self.valid()['plan'].parts[0].ops,inner.ops)
        wf.restore(self.ins,{k:v for k,v in old.items() if k not in ('ext_j_fit','ext_j_swing','ext_j_mate')})
        gen.refresh(self.ins)
        self.assertEqual(self.valid()['j_fit'],j.ORIGINAL)
        wf.restore(self.ins,rounded)
        gen.refresh(self.ins)
        self.assertAlmostEqual(self.valid()['j_swing'],.55)

    def test_bottom_controls(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_length',5)
        self.edit('ext_span',2)
        self.edit('ext_j_shape',j.tips.QUARTER)
        self.edit('ext_rise',3)
        self.edit('ext_j_length',7)
        def lengths():
            parts=self.valid()['plan'].parts
            return [round(op.loops[0][2][0][1]-op.loops[0][0][0][1],3)
                    for part in parts for op in part.ops if op.label=='Stock']
        self.assertEqual(lengths(),[63.5,88.9])
        self.assertNotIn('ext_j_open_outer',self.visible('joint'))
        self.edit('ext_j_bottom_outer',j.FULL)
        self.assertEqual(lengths(),[63.5,88.9])
        self.edit('ext_j_bottom_inner',j.FULL)
        self.assertEqual(lengths(),[63.5,88.9])
        self.assertNotIn('ext_j_trim_start',self.visible('pattern'))
        self.assertIn('restrict rotation',self.valid()['plan'].text)
        self.edit('ext_j_bottom_outer',j.OPPOSITE)
        self.edit('ext_j_bottom_inner',j.AT_PIVOT)
        self.assertEqual(lengths(),[50.8,76.2])
        self.assertIn('ext_j_open_outer',self.visible('joint'))
        self.edit('ext_j_open_outer',1)
        self.edit('ext_j_open_inner',2)
        self.assertEqual(lengths(),[50.8,63.5])
        saved=wf.snapshot(self.ins)
        self.edit('ext_j_open_outer',8)
        self.assertFalse(gen._state['valid'])
        self.edit('ext_j_bottom_outer',j.FULL)
        self.assertEqual(lengths(),[63.5,63.5])
        wf.restore(self.ins,saved)
        gen.refresh(self.ins)
        self.assertEqual(lengths(),[50.8,63.5])
        old={k:v for k,v in saved.items() if not k.startswith(('ext_j_bottom_', 'ext_j_open_'))}
        wf.restore(self.ins,old)
        gen.refresh(self.ins)
        self.assertEqual(lengths(),[63.5,88.9])
        self.edit('ext_j_config',j.INNER)
        self.assertNotIn('ext_j_bottom_outer',self.visible('joint'))
        self.assertIn('ext_j_bottom_inner',self.visible('joint'))
        self.edit('ext_j_config',j.OUTER)
        self.assertNotIn('ext_j_bottom_inner',self.visible('joint'))
        self.edit('ext_j_config',j.STD)
        self.edit('ext_j_wall',True)
        self.edit('ext_length',5)
        self.edit('ext_j_bottom_wall',j.TRIMS)
        self.edit('ext_j_trim_end',1)
        self.assertEqual(lengths(),[50.8])
        self.edit('ext_j_bottom_wall',j.FULL)
        self.assertEqual(lengths(),[63.5])
        self.edit('ext_j_bottom_wall',j.OPPOSITE)
        self.assertEqual(lengths(),[50.8])

    def test_exact_lengths_and_pivot_spacing(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        default=self.valid()
        self.assertEqual((default['length'],default['rise'],default['j_length']),(5,5,5))
        self.assertEqual((default['j_start'],default['j_end'],default['j_radius']),(-90,90,25.4))
        self.assertEqual((default['j_bottom_outer'],default['j_bottom_inner']),(j.FULL,j.FULL))
        self.assertIn('Pivot column 3, row 3',default['plan'].text)
        def stock(plan):
            return [tuple(round(pt[0][1],3) for pt in op.loops[0]) for part in plan.parts
                    for op in part.ops if op.label=='Stock']
        def side_count(plan):
            return sum(len(op.loops) for op in plan.parts[0].ops if op.label=='Holes' and op.plane=='YZ')
        self.assertEqual(stock(default['plan']),[(-31.75,-31.75,31.75,31.75)]*2)
        self.edit('ext_j_radius_steps',1)
        smaller=self.valid()
        self.assertEqual(smaller['j_radius'],12.7)
        self.assertEqual(stock(smaller['plan']),stock(default['plan']))
        self.assertGreater(side_count(smaller['plan']),side_count(default['plan']))
        self.edit('ext_j_radius_steps',3)
        self.assertFalse(gen._state['valid'])
        self.assertEqual(self.c['ext_length'].value,5)
        self.edit('apply_fix',True)
        self.assertEqual(self.valid()['rise'],7)
        self.edit('ext_j_shape',j.tips.CUSTOM)
        self.edit('ext_j_start',-45)
        self.edit('ext_j_end',55)
        self.assertIn('Arc 100°',self.valid()['plan'].text)
        self.edit('ext_j_bottom_inner',j.BOTH_GAPS)
        self.edit('ext_j_open_end_inner',2)
        self.assertIn('bottom 25.4 mm',self.valid()['plan'].text)
        self.edit('ext_j_direction',j.tips.END)
        self.assertTrue(self.valid()['plan'].parts)
        self.edit('ext_j_length',2)
        self.assertFalse(gen._state['valid'])
        self.assertEqual(self.c['ext_j_length'].value,2)

    def test_short_two_row_channel(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_rise',2)
        self.assertFalse(gen._state['valid'])
        self.assertEqual(self.c['ext_length'].value,5)
        self.edit('ext_j_shape',j.tips.QUARTER)
        self.edit('ext_j_radius_steps',1)
        self.assertEqual(self.valid()['plan'].text.count('walls 5 × 2. Length 63.5'),2)
        self.edit('ext_j_bottom_outer',j.CLEAR)
        if not gen._state['valid']:self.edit('apply_fix',True)
        self.assertEqual(self.valid()['j_bottom_outer'],j.CLEAR)

    def test_plate_slots_and_independent_ends(self):
        self.edit('kind',geo.PLATE)
        self.edit('columns',10)
        self.edit('rows',5)
        self.edit('ext_tip_mode',j.tips.BOTH)
        self.edit('ext_tip_b_steps',2)
        self.edit('ext_tip_a_row',2)
        self.edit('ext_tip_a_shape',j.tips.CUSTOM)
        self.edit('ext_tip_a_lo',-30)
        self.edit('ext_tip_a_hi',60)
        def centers():
            return [(round(d.x,3),round(d.y,3)) for op in self.valid()['plan'].parts[0].ops
                    if op.label=='Center' for d in op.loops]
        self.assertEqual(centers(),[(19.05,19.05),(95.25,31.75)])
        snapshot=wf.snapshot(self.ins)
        self.edit('ext_tip_mode',j.tips.END)
        self.assertEqual(centers(),[(95.25,31.75)])
        self.edit('ext_tip_b_col',1)
        self.assertEqual(centers(),[(120.65,31.75)])
        self.edit('ext_tip_b_col',11)
        self.assertFalse(gen._state['valid'])
        wf.restore(self.ins,snapshot)
        gen.refresh(self.ins)
        self.assertEqual(len(centers()),2)
        self.reset('joint')
        self.assertNotIn('end_slots',self.valid())
        self.assertEqual(self.valid()['columns'],10)

    def test_nested_profiles_keep_envelope(self):
        for outer in j.PROFILES:
            for inner in j.PROFILES:
                for n,m in ((5,5),(6,4),(10,7)):
                    cfg=dict(kind=outer,pitch=12.7,thickness=3.175,bore=5.3,j_inner=inner,j_config=j.PAIR,
                             length=n,j_length=m,j_bottom_outer=j.BOTH_GAPS,j_bottom_inner=j.OPPOSITE)
                    plan=e.plan(outer,cfg)
                    for part,span in zip(plan.parts,(n,m),strict=True):
                        wall=next(op for op in part.ops if op.label=='Side wall')
                        ys=[a[0] for a,b,c in wall.loops[0]]
                        self.assertAlmostEqual(max(ys)-min(ys),span*12.7)

    def test_outer_pivot_solid_corner(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.OUTER)
        self.edit('ext_face_edit',True)
        self.edit('ext_pair_faces',True)
        self.edit('ext_main_layout',geo.ALL)
        self.edit('ext_a_layout',geo.SOLID)
        self.edit('ext_j_column',1)
        self.edit('ext_j_row',1)
        self.assertFalse(gen._state['valid'])  # a semicircle cannot fit in a corner
        self.assertTrue(self.ins.joint_apply.isVisible)
        self.edit('ext_j_shape',j.tips.QUARTER)
        self.edit('ext_j_radius_steps',1)
        cfg=self.valid()
        self.assertEqual((cfg['length'],cfg['span'],cfg['rise']),(5,3,5))
        self.assertEqual((cfg['j_column'],cfg['j_row'],cfg['j_radius']),(1,1,12.7))
        self.assertEqual((cfg['j_start'],cfg['j_end']),(90,180))
        self.assertTrue(self.ins.joint_note.isVisible)
        self.assertFalse(self.ins.joint_apply.isVisible)
        self.assertIn('turned',self.ins.joint_note.text)
        ops=cfg['plan'].parts[0].ops
        self.assertEqual([op.label for op in ops if op.plane=='YZ' and op.label!='Side wall'],
                         ['Center','Locking arc']*2)
        self.assertEqual([len(op.loops) for op in ops if op.plane=='XY' and op.label=='Holes'],[15])
        self.edit('ext_j_units',j.MM)
        self.assertAlmostEqual(self.valid()['j_radius'],12.7)
        self.edit('ext_j_radius',2.54)
        self.edit('ext_j_units',j.GRID)
        self.assertEqual(self.valid()['j_radius_steps'],2)
        self.edit('ext_j_radius_steps',1)
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_j_view',True)
        for pose in (0,30,45,90):
            self.edit('ext_j_pose',pose)
            self.assertEqual(j.preview_angle(self.valid()),180-pose)
        self.edit('ext_j_config',j.INNER)
        self.assertNotIn('j_column',self.valid())
        self.assertFalse(self.ins.joint_note.isVisible)
        self.edit('ext_j_config',j.OUTER)
        self.edit('ext_j_shape',j.tips.CUSTOM)
        self.assertFalse(gen._state['valid'])
        self.assertTrue(self.ins.joint_apply.isVisible)
        self.assertEqual(gen._state['fix'],{'ext_j_column':0})
        btn=self.ins.joint_apply
        btn.value=True
        gen.Changed().notify(NS(input=btn,inputs=self.ins.panels['joint'].children))
        cfg=self.valid()
        self.assertEqual((cfg['j_column'],cfg['j_row'],cfg['j_start'],cfg['j_end']),(0,1,0,90))
        self.assertFalse(self.ins.joint_apply.isVisible or self.ins.joint_note.isVisible or btn.value)
        self.edit('ext_j_column',1)
        self.edit('ext_j_start',90)
        self.assertFalse(gen._state['valid'])
        self.edit('ext_j_end',180)
        self.assertEqual(self.valid()['j_frame'],(0,1))
        self.edit('ext_j_lock',j.FREE)
        self.assertNotIn('j_start',self.valid())
        self.edit('ext_j_lock',j.ADJUST)
        self.assertEqual(self.valid()['j_end'],180)
        self.reset('joint')
        self.assertEqual(self.valid()['j_shape'],j.tips.HALF)
        self.assertFalse(self.ins.joint_note.isVisible)
        self.assertTrue(all(not k.startswith('ui_') for k in wf.snapshot(self.ins)))

    def test_quarter_grid_and_mirrored_ends(self):
        # Every station of the five-by-five walls can hold either radius.
        for profile in j.PROFILES:
            for end in (j.tips.START,j.tips.END):
                for radius in (1,2):
                    for col in range(1,6):
                        for row in range(1,6):
                            cfg=dict(kind=profile,pitch=12.7,bore=5.3,thickness=3.175,
                                     length=5,rise=5,span=3,j_config=j.OUTER,j_direction=end,
                                     j_lock=j.ADJUST,j_shape=j.tips.QUARTER,j_column=col,
                                     j_row=row,j_radius_steps=radius)
                            j.normalize(cfg)
                            plan=e.plan(profile,cfg)
                            self.assertEqual(cfg['j_end']-cfg['j_start'],90)
                            self.assertIn(f'Pivot column {col}, row {row}.',plan.text)
                            self.assertEqual(sum(op.label=='Locking arc' for op in plan.parts[0].ops),2)
                            for a in (0,45,90):
                                theta=radians(j.preview_angle(dict(cfg,j_pose=a)))
                                self.assertTrue(.99999<=col-radius*cos(theta)<=5.00001)
                                self.assertTrue(.99999<=row+radius*sin(theta)<=5.00001)

    def test_pivot_reset_clears_hidden_settings(self):
        self.edit('part_family','Channels')
        for profile in j.PROFILES:
            self.edit('channel_type',profile)
            self.edit('ext_j_config',j.OUTER)
            self.edit('ext_j_radius_steps',4)
            self.assertFalse(gen._state['valid'])
            self.edit('ext_j_lock',j.FREE)
            self.assertNotIn('j_radius_steps',self.valid())
            self.reset('joint')
            self.assertEqual(self.valid()['j_radius_steps'],2)
            self.assertFalse(self.ins.joint_note.isVisible)
            self.edit('ext_rise',2)
            self.edit('ext_j_config',j.PAIR)
            self.assertEqual(self.c['ext_rise'].value,2)
            self.assertFalse(gen._state['valid'])
            self.edit('ext_j_shape',j.tips.QUARTER)
            self.edit('ext_j_radius_steps',1)
            self.assertEqual(self.valid()['rise'],2)
            self.edit('ext_j_config',j.STD)
            self.edit('ext_j_config',j.OUTER)
            self.assertEqual(self.valid()['rise'],2)
            self.edit('reset_part',True)
            self.edit('ext_j_config',j.PAIR)
            self.assertEqual(self.valid()['rise'],5)

    def test_inward_half_and_plate_corner_roundtrip(self):
        self.edit('part_family','Channels')
        self.edit('ext_j_config',j.OUTER)
        for col,row,limits in [(1,3,(90,270)),(3,1,(0,180)),(3,5,(-180,0)),(5,3,(-90,90))]:
            self.edit('ext_j_column',col)
            self.edit('ext_j_row',row)
            s=self.valid()
            self.assertEqual((s['j_start'],s['j_end']),limits)
            self.assertEqual(s['j_radius'],25.4)
        self.edit('ext_j_column',1)
        self.edit('ext_j_row',1)
        self.edit('ext_j_shape',j.tips.QUARTER)
        self.edit('ext_j_radius_steps',1)
        expected=self.valid()['plan'].text
        recipe=wf.snapshot(self.ins)
        self.edit('part_family',geo.PLATE)
        self.edit('ext_tip_mode',j.tips.START)
        self.edit('ext_tip_a_shape',j.tips.QUARTER)
        self.edit('ext_tip_a_col',1)
        self.edit('ext_tip_a_row',1)
        self.assertTrue(self.valid()['plan'].parts)
        self.edit('ext_tip_a_shape',j.tips.CUSTOM)
        self.assertFalse(gen._state['valid'])
        self.assertEqual(gen._state['fix'],{'ext_tip_a_col':0})
        self.edit('apply_fix',True)
        self.valid()
        wf.restore(self.ins,recipe)
        gen.refresh(self.ins)
        self.assertEqual(self.valid()['plan'].text,expected)
        self.assertEqual(self.valid()['j_frame'],(180,-1))

    def test_gear_types(self):
        from GridForge import gears
        for _ in range(2):
            self.edit('part_family',gears.PART)
            menu=self.c['gear_kind'].listItems
            labels=[menu.item(i).name for i in range(menu.count)]
            self.assertEqual(tuple(labels),gears.TYPES)
            self.assertEqual(len(set(labels)),5)
            self.edit('part_family','Channels')
        for legacy,new in [('Spur gear',gears.SINGLE),('Spur pair',gears.PAIR)]:
            self.assertEqual(recipe_migration.upgrade(dict(gear_kind=legacy))['gear_kind'],new)

if __name__=='__main__':
    unittest.main()
