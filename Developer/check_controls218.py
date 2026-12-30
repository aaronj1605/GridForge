"""Exercise the native panel tree and actual field change events in mock Fusion."""
import json
import unittest
from unittest.mock import patch, MagicMock
from check_dialog import geo, gen, extras as e, g, wf, NS, create
import check_options213 as old
from GridForge import fusion_build, fusion_output, recipe_migration
from GridForge import print_profile as pp, orientation as orient


class MenuTests(unittest.TestCase):
    setUp=old.Cases.setUp
    valid=old.Cases.valid

    def edit(self,key,value):
        panel=self.ins.locations[key]
        inputs=self.ins.panels[panel].children if panel else self.ins.native
        obj=inputs.itemById(key)
        gen.session_ui.select(obj,value)
        gen.Changed().notify(NS(input=obj,inputs=inputs))
        self.assertNotIn('Check inputs.',self.c['summary'].text)

    def reset(self,panel):
        inputs=self.ins.panels[panel].children
        button=inputs.itemById('reset_ui_'+panel)
        button.value=True
        gen.Changed().notify(NS(input=button,inputs=inputs))
        self.assertFalse(button.value)

    def panels(self):
        return [key for key,node in self.ins.panels.items() if node.isVisible]

    def visible(self,panel):
        return [key for key,node in self.ins.panels[panel].children.items.items()
                if node.isVisible and not key.startswith('reset_ui_')]

    def test_reset_is_local(self):
        self.edit('kind',geo.PLATE)
        self.edit('columns',9)
        self.edit('rows',6)
        self.edit('plate_pattern',geo.CORNER_ONLY)
        self.edit('pocket',geo.NUT)
        self.edit('depth',.12)
        for kind in (geo.BEAM,geo.SPACER,geo.ANGLE,e.MOTOR,g.PART):
            self.edit('kind',kind)
            self.edit('reset_part',True)
            self.valid()
            self.edit('kind',geo.PLATE)
            s=self.valid()
            self.assertEqual((s['columns'],s['rows'],s['plate_pattern'],s['pocket']),
                             (9,6,geo.CORNER_ONLY,geo.NUT),kind)
            self.assertAlmostEqual(s['depth'],1.2)
        self.edit('reset_part',True)
        s=self.valid()
        self.assertEqual((s['columns'],s['rows'],s['pocket']),(5,4,geo.PLAIN))

    def test_pockets_and_teardrops(self):
        self.edit('kind',geo.BEAM)
        self.edit('holes',8)
        self.edit('bed_flat','Front edge down')
        self.edit('hole_profile',pp.FULL)
        self.assertEqual(self.valid()['roof_count'],8)
        self.edit('kind',geo.PLATE)
        self.edit('pocket',geo.NUT)
        self.valid()
        self.edit('kind',geo.BEAM)
        self.assertEqual(self.valid()['roof_count'],8)
        self.assertEqual(self.valid()['pocket'],geo.PLAIN)
        self.edit('kind',geo.PLATE)
        self.assertEqual(self.valid()['pocket'],geo.NUT)
        self.edit('reset_part',True)
        self.edit('kind',geo.BEAM)
        self.assertEqual(self.valid()['roof_count'],8)

    def test_slot_and_bearing_isolation(self):
        self.edit('kind',geo.PLATE)
        self.edit('columns',10)
        self.edit('rows',7)
        self.edit('plate_pattern',geo.SLOTTED)
        self.edit('slot_travel',1.4)
        self.edit('include_mounts',True)
        self.edit('bearing_count',2)
        self.edit('bearing_shared',False)
        self.edit('b2_seat','688ZZ')
        self.valid()
        self.edit('kind',geo.BEAM)
        self.edit('beam_pattern',geo.SLOTTED)
        self.assertEqual(self.valid()['slot_travel'],0.)
        self.edit('slot_travel',.7)
        self.edit('kind',e.BOX)
        self.edit('reset_part',True)
        self.edit('kind',geo.PLATE)
        self.assertEqual(self.valid()['slot_travel'],14.)
        self.assertEqual(wf.bearing_entries(self.ins)[1]['seat'],'688ZZ')
        self.edit('kind',geo.BEAM)
        self.assertEqual(self.valid()['slot_travel'],7.)

    def test_flat_teardrop_guidance(self):
        self.edit('kind',geo.PLATE)
        self.edit('hole_profile',pp.CUSTOM)
        self.assertEqual(self.valid()['roof_count'],0)
        self.assertIn('Front edge down',self.c['print_summary'].text)
        self.assertIn('Teardrops inactive',self.c['summary'].text)
        self.assertNotIn('roof_height',self.visible('print'))
        self.edit('bed_flat','Front edge down')
        self.assertIn('roof_height',self.visible('print'))
        self.assertEqual(self.valid()['roof_count'],20)
        self.assertNotIn('Teardrops inactive',self.c['summary'].text)

    def test_retry_after_event_attach_failure(self):
        app=gen.core.Application.get()
        first,second=MagicMock(),MagicMock()
        first.add.return_value=False
        cmd=MagicMock()
        job=gen.preview_refresh.IdlePreview(cmd,lambda:True,self.fail)
        with patch.object(app,'registerCustomEvent',side_effect=[first,second]), \
             patch.object(app,'unregisterCustomEvent') as remove:
            job.request()
            self.assertIsNone(job.event)
            remove.assert_called_once_with(job.name)
            job.request()
            second.add.assert_called_once_with(job)
            job.notify(NS(additionalInfo=job.pending))
            cmd.doExecutePreview.assert_called_once()
            job.dispose()

    def test_native_retry_restores_summary(self):
        self.edit('kind',geo.PLATE)
        self.edit('preview',True)
        original=self.c['summary'].text
        args=NS(command=NS(commandInputs=self.ins))
        with patch.object(wf,'generate',side_effect=[RuntimeError('interrupted'),None]) as build:
            for _ in range(3):
                gen.Preview().notify(args)
            self.assertEqual(build.call_count,2)
            self.assertFalse(self.c['wheel_result'].isVisible)
            self.assertEqual(self.c['summary'].text,original)

    def test_stock_offsets_calculated_once(self):
        self.edit('kind', geo.PLATE)
        self.edit('plate_pattern', geo.OUTSIDE)
        self.edit('plate_saving', geo.OFFSET)
        with patch.object(geo, 'offsets', wraps=geo.offsets) as calculate:
            self.edit('columns', 10)
            self.assertNotIn('_stock_layout', self.valid())
            gen.values(self.ins)
            self.assertEqual(calculate.call_count, 1)
            self.edit('rows', 6)
            self.assertEqual(self.valid()['rows'], 6)
            self.assertEqual(calculate.call_count, 2)

    def test_orientation_does_not_change_cached_layout(self):
        self.edit('kind', geo.PLATE)
        self.edit('hole_profile', pp.SLIGHT)
        self.edit('bed_flat', 'Front edge down')
        self.assertEqual(self.valid()['roof_count'], 20)
        self.edit('bed_flat', 'Bottom face down')
        plain = gen.values(self.ins, True)['_stock_layout']
        self.assertFalse(any(f.path for f in plain.parts[0].features))
        self.edit('bed_flat', 'Front edge down')
        self.assertEqual(self.valid()['roof_count'], 20)
        self.assertFalse(any(f.path for f in plain.parts[0].features))

    def test_pocket_and_slot_limits(self):
        self.edit('kind', geo.BEAM)
        self.edit('pocket', geo.NUT)
        self.edit('depth', .25)
        self.assertIn('2.175 mm', self.c['summary'].text)
        self.assertTrue(self.ins.panels['advanced'].isExpanded)
        self.edit('depth', .2175)
        self.valid()
        self.edit('pocket', geo.PLAIN)
        self.edit('beam_pattern', geo.SLOTTED)
        self.edit('holes', 3)
        self.edit('slot_gap', .8)
        self.assertIn('at least 4', self.c['summary'].text)
        self.assertIn('7.39 mm', self.c['summary'].text)
        self.edit('slot_gap', .739)
        self.valid()

    def test_spacer_cache_geometry_and_retry(self):
        self.edit('kind', geo.SPACER)
        with patch.object(e.frames, 'spacers', wraps=e.frames.spacers) as calculate:
            self.edit('ext_spacer_layout', e.frames.GRID)
            original = self.valid()['plan']
            self.assertEqual(calculate.call_count, 1)
            self.edit('diameter', 1.4)
            self.assertIn('Grid steps to at least 2', self.c['summary'].text)
            with self.assertRaises(ValueError):
                gen.values(self.ins)
            self.edit('ext_sp_steps', 2)
            self.assertIsNot(original, self.valid()['plan'])

    def test_all_parts(self):
        ids=[]
        for k in geo.KINDS+(g.PART,)+e.TYPES:
            self.edit('kind',k)
            self.valid()
            groups=self.panels()
            self.assertEqual(groups[0],'basic',k)
            self.assertTrue(self.visible('basic'),k)
            self.assertEqual([key for key in groups if self.ins.panels[key].isExpanded],['basic'],k)
            self.assertEqual(groups[-2:],['print','export'],k)
            self.assertEqual('hole_profile' in self.visible('print'),k in orient.PARTS,k)
            for key in groups:self.assertTrue(self.visible(key),key)
        for key,item in self.ins.native.items.items():
            ids.append(key)
            if hasattr(item,'children'):ids.extend(item.children.items)
        self.assertEqual(len(ids),len(set(ids)))
        self.edit('kind',gen.defaults.GENERAL)
        self.assertIn('printer',self.visible('print'))
        self.assertNotIn('hole_profile',self.visible('print'))
        self.edit('save_defaults',True)
        saved=json.loads((wf.HERE/'defaults.json').read_text())['Global']
        self.assertFalse(any(key.startswith(('roof_','bed_','orient_','hole_profile')) for key in saved))

    def test_read_only_labels(self):
        for item in (self.ins.panels['basic'],self.ins.fields['roof_left'].native):
            with self.assertRaises(AttributeError):
                item.name='rename'
        for kind,field,bed,expected in (
                (e.BOX,'bed_box','Upright',{'Top','Bottom','Left','Right'}),
                (e.BOX,'bed_box','Bottom face down',{'Left','Right'}),
                (e.BOX,'bed_box','Left side down',{'Top','Bottom'}),
                (e.CHANNEL,'bed_channel','Upright',{'Left','Right','Web'}),
                (e.CCHANNEL,'bed_channel','Upright',{'Left','Right','Web','Return lips'}),
                (e.STEP,'bed_step','Upright',{'Lower flange','Upper flange','Web'}),
                (geo.ANGLE,'bed_angle','Right side down',{'Base','Upright'}),
                (e.GUSSET,'bed_brace','Front edge down',{'Base','Upright'})):
            self.edit('kind',kind)
            if kind==e.GUSSET:self.edit('ext_gusset_shape',e.frames.BRACE)
            self.edit(field,bed)
            self.edit('hole_profile',pp.SLIGHT)
            self.edit('roof_scope',orient.MANUAL)
            self.valid()
            labels={self.ins.fields[key].native.name for key in self.visible('print')
                    if key in orient.FACE_FIELDS.values()}
            self.assertEqual(labels,expected,(kind,bed))

    def test_previous_manual_wall_recipe(self):
        for kind,bed,selected in ((e.BOX,'bed_box','Top'),(e.CHANNEL,'bed_channel','Left'),
                                  (e.STEP,'bed_step','Upper flange')):
            old=wf.snapshot(self.ins)
            for key in orient.FACE_FIELDS.values():old.pop(key)
            old.update(kind=kind,hole_profile=pp.SLIGHT,roof_scope=orient.MANUAL,
                       roof_face0=False,roof_face1=True,roof_face2=False,roof_face3=False)
            old[bed]='Upright'
            wf.restore(self.ins,old)
            gen.refresh(self.ins)
            self.assertIn('Relief on '+selected+' (',self.valid()['print_note'])
            checks=[self.ins.fields[key].native.name for key in self.visible('print')
                    if key in orient.FACE_FIELDS.values() and self.ins.fields[key].value]
            self.assertEqual(checks,[selected])

    def test_plate(self):
        self.edit('kind',geo.PLATE)
        self.assertEqual(self.panels(),['basic','pattern','joint','bearing','advanced','print','export'])
        self.assertEqual(self.visible('basic')[:2],['columns','rows'])
        self.assertCountEqual(self.visible('pattern'),['first_col','first_row','last_col','last_row','plate_pattern'])
        self.assertEqual(self.valid()['plate_pattern'],geo.ALL)
        self.assertIn('20 through holes',self.c['summary'].text)
        self.edit('columns',7)
        self.edit('first_col',2)
        self.edit('last_col',5)
        self.edit('first_row',2)
        self.edit('last_row',3)
        self.assertIn('8 through holes',self.c['summary'].text)
        self.edit('plate_pattern',geo.CORNER_ONLY)
        self.assertIn('4 through holes',self.c['summary'].text)
        self.edit('plate_pattern',geo.SLOT_ONLY)
        self.assertCountEqual(self.visible('pattern'),['first_col','first_row','last_col','last_row','plate_pattern','slot_axis','slot_travel'])
        self.assertNotIn('pocket',self.visible('advanced'))
        self.edit('slot_travel',1.8)
        self.assertIn('23.3 x 5.3 mm',self.c['summary'].text)
        self.edit('slot_travel',80.)
        self.assertFalse(gen._state['valid'])
        validation=NS(inputs=self.ins.native)
        gen.Validate().notify(validation)
        self.assertFalse(validation.areInputsValid)
        self.assertTrue(self.ins.panels['pattern'].isExpanded)
        self.edit('apply_fix',True)
        self.assertEqual(self.valid()['slot_travel'],0.)
        self.reset('pattern')
        self.assertEqual(self.valid()['plate_pattern'],geo.ALL)
        self.assertEqual(self.valid()['last_col'],0)
        self.edit('last_col',5)
        self.edit('columns',4)
        self.assertFalse(gen._state['valid'])
        self.assertTrue(self.ins.panels['pattern'].isExpanded)
        self.edit('apply_fix',True)
        self.assertEqual(self.valid()['last_col'],0)
        self.reset('pattern')
        self.assertEqual(self.valid()['first_col'],1)
        self.assertIn('16 through holes',self.c['summary'].text)

    def test_box(self):
        self.edit('kind',e.BOX)
        self.assertIn('printer',self.visible('print'))
        self.assertEqual(self.visible('print')[:4],['bed_box','orient_part','hole_profile','print_summary'])
        self.edit('hole_profile',pp.SLIGHT)
        self.assertEqual(self.valid()['roof_count'],60)
        self.assertIn('Top (15)',self.c['print_summary'].text)
        self.edit('roof_scope',orient.MANUAL)
        self.edit('roof_right',False)
        self.assertEqual(self.valid()['roof_count'],45)
        self.edit('bed_box','Bottom face down')
        self.assertEqual(self.valid()['roof_count'],15)
        self.assertNotIn('roof_bottom',self.visible('print'))
        self.assertIn('Left (15)',self.c['print_summary'].text)
        self.edit('roof_left',False)
        self.assertEqual(self.valid()['roof_count'],0)
        self.edit('roof_scope',orient.AUTO)
        self.assertEqual(self.valid()['roof_count'],30)
        self.assertNotIn('orient_up',self.valid())
        self.edit('orient_part',True)
        self.assertEqual(self.valid()['orient_up'],'+Z')
        self.edit('bed_box','Right side down')
        self.assertEqual(self.valid()['orient_up'],'-X')
        self.assertNotIn('roof_left',self.visible('print'))
        self.edit('hole_profile',pp.CUSTOM)
        self.edit('roof_height',.07)
        self.assertIn('0.70 mm',self.c['print_summary'].text)
        data=wf.snapshot(self.ins)
        self.assertNotIn('print_summary',data)
        self.edit('kind',geo.PLATE)
        self.assertEqual(self.valid()['roof_count'],0)
        self.edit('bed_flat','Right edge down')
        self.edit('hole_profile',pp.FULL)
        self.assertEqual(self.valid()['roof_count'],20)
        self.edit('kind',gen.defaults.GENERAL)
        self.edit('kind',e.BOX)
        self.assertEqual(self.valid()['orient_up'],'-X')
        self.assertIn('0.70 mm',self.c['print_summary'].text)
        self.reset('print')
        self.assertNotIn('orient_up',self.valid())
        self.assertEqual(self.valid()['roof_count'],0)
        self.edit('kind',geo.PLATE)
        self.assertEqual(self.valid()['roof_count'],20)
        wf.restore(self.ins,data)
        gen.refresh(self.ins)
        self.assertEqual(self.valid()['roof_count'],30)
        self.assertEqual(self.valid()['orient_up'],'-X')

    def test_old_recipes(self):
        for k,flat,axis in [(e.BOX,False,'+Z'),(geo.ANGLE,True,'-X'),(e.CHANNEL,True,'+Y')]:
            old=dict(wf.snapshot(self.ins),kind=k,_recipe_version=217,_lay_flat=flat,
                     build_up='Automatic',hole_profile=pp.SLIGHT)
            wf.restore(self.ins,old)
            gen.refresh(self.ins)
            s=self.valid()
            self.assertIn(axis,s['print_note'])
            self.assertEqual(s.get('orient_up'),axis if flat else None)

    def test_slot_axis(self):
        self.edit('kind',geo.PLATE)
        self.edit('plate_pattern',geo.SLOT_ONLY)
        self.edit('hole_profile',pp.SLIGHT)
        self.assertNotIn('roof_slots',self.visible('print'))
        self.edit('bed_flat','Left edge down')
        self.assertIn('roof_slots',self.visible('print'))
        self.assertEqual(self.valid()['roof_count'],0)
        self.edit('roof_slots',True)
        self.assertEqual(self.valid()['roof_count'],4)
        self.edit('slot_axis',geo.VERTICAL)
        self.assertEqual(self.valid()['roof_count'],0)
        self.edit('bed_flat','Back edge down')
        self.assertEqual(self.valid()['roof_count'],5)

    def test_preserve_z_and_pivot(self):
        self.edit('kind',e.STEP)
        self.edit('ext_rise',5)
        self.edit('bed_step','Upright')
        baseline=self.valid()['plan'].parts[0]
        expected=sum(len(op.loops) for op in baseline.ops if op.label=='Holes')
        self.edit('hole_profile',pp.SLIGHT)
        self.assertEqual(self.valid()['roof_count'],expected)
        self.edit('kind',e.ANGLE)
        self.edit('bed_flat','Front edge down')
        self.edit('hole_profile',pp.SLIGHT)
        s=self.valid()
        self.assertGreater(s['roof_count'],0)
        for part in s['plan'].parts:
            pivot=next(op for op in part.ops if op.label=='Holes').loops[0]
            self.assertEqual(pivot,pp.Disc(0,0,2.65))

    def test_export_settings(self):
        manager = MagicMock()
        design = NS(exportManager=manager)
        single = NS(bRepBodies=NS(count=1), occurrences=NS(count=0))
        multiple = NS(bRepBodies=NS(count=2), occurrences=NS(count=0))
        items = [NS(name='TPU belt 1', parentComponent=single),
                 NS(name='Beam / copy', parentComponent=multiple)]
        options = [NS(unitType=None), NS(unitType=None)]
        manager.createSTLExportOptions.side_effect = list(options)
        with patch.object(fusion_output.Path, 'home', return_value=wf.HERE):
            pending = []
            report = fusion_output.export(design, items, 'STL + STEP', pending)
        self.assertEqual(manager.execute.call_count, 3)
        self.assertEqual([o.surfaceDeviation for o in options], [.000045, .0006])
        self.assertEqual([o.normalDeviation for o in options], [.045, .07])
        self.assertTrue(all(o.unitType == fusion_output.fusion.DistanceUnits.MillimeterDistanceUnits
                            for o in options))
        manager.createSTEPExportOptions.assert_called_once()
        step_path, component = manager.createSTEPExportOptions.call_args.args
        self.assertTrue(step_path.endswith('01-TPU-belt-1.step'))
        self.assertIs(component, single)
        self.assertNotIn('failed', report)
        self.assertEqual(len(pending), 1)
        self.assertTrue(pending[0][-1].endswith('02-Beam-copy'))

    def test_recipe_input_stays_intact(self):
        old = dict(kind='Wheel', ext_qty=6, ext_pcd=3.7)
        original = old.copy()
        updated = recipe_migration.upgrade(old, prior_build=True)
        self.assertEqual(old, original)
        self.assertEqual(updated['kind'], e.WHEEL)
        self.assertEqual(updated['ext_ring_qty1'], 6)
        self.assertEqual(updated['ext_ring_pcd1'], 3.7)
        self.assertEqual(wf.snapshot(self.ins)['_recipe_version'], 218)

    def test_build_delegates_plan_with_current_design(self):
        design = object()
        settings = {'plan': object()}
        with patch.object(gen, 'design', return_value=design), \
             patch.object(fusion_build.gear_build, 'build', return_value=['body']) as build:
            self.assertEqual(gen.build(settings), ['body'])
            build.assert_called_once_with(design, settings['plan'], settings)

    def test_orient(self):
        for name,axis in orient.BEDS['box']:
            up=[0,0,0]
            up['XYZ'.index(axis[1])]=1 if axis[0]=='+' else -1
            self.assertEqual(fusion_output.turn(axis,*up),(0,0,1))
            body=MagicMock()
            bb=body.boundingBox
            bb.minPoint=NS(x=2,y=1,z=-3)
            bb.maxPoint=NS(x=4,y=6,z=8)
            with patch.object(fusion_output.core.Vector3D,'create',side_effect=lambda *a:a):
                m=fusion_output.core.Matrix3D.create.return_value
                m.reset_mock()
                fusion_output.lay(body,axis)
                a=fusion_output.turn(axis,2,1,-3)
                b=fusion_output.turn(axis,4,6,8)
                self.assertEqual(tuple(min(i,j)+d for i,j,d in zip(a,b,m.translation)),(2,1,0))
                self.assertEqual(m.setToRotation.called,axis!='+Z')
                if axis!='+Z':
                    angle,vector,_=m.setToRotation.call_args.args
                    rotation=round(angle*2/fusion_output.math.pi)
                    expect={'+X':((0,1,0),-1),'-X':((0,1,0),1),'+Y':((1,0,0),1),'-Y':((1,0,0),-1),'-Z':((1,0,0),2)}
                    self.assertEqual((vector,rotation),expect[axis])


if __name__=='__main__':
    unittest.main()
