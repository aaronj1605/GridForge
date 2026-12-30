"""GridForge branding, control order, motor options and 2.15 compatibility."""
import json
import unittest

from check_dialog import gen, wf, extras as e, geo, NS, create, Inputs
from check_feedback29 import controls
import check_options213 as old
from GridForge import motor_mount as m, defaults_ui as prefs


class Tests(unittest.TestCase):
    setUp = old.Cases.setUp
    edit = old.Cases.edit
    valid = old.Cases.valid
    invalid = old.Cases.invalid

    def test_matching_box(self):
        self.edit('kind',e.BOX)
        keys=list(wf.child(self.ins,'addons').items)
        i=keys.index('ext_span')
        self.assertEqual(keys[i:i+3],['ext_span','ext_rise','ext_box_square'])
        self.edit('ext_span',4)
        self.edit('ext_rise',3)
        self.edit('ext_box_square',True)
        self.assertFalse(self.c['ext_rise'].isVisible)
        self.valid()
        self.edit('ext_box_square',False)
        self.assertTrue(self.c['ext_rise'].isVisible)
        self.assertEqual(self.c['ext_rise'].value,3)
        self.valid()

    def test_edit_motor(self):
        self.edit('kind',e.MOTOR)
        self.assertIn('4 holes, 0 slots',self.valid()['plan'].text)
        self.assertFalse(self.c['ext_mp_cols'].isVisible)
        self.edit('ext_mp_size',m.CUSTOM)
        self.assertTrue(self.c['ext_mp_cols'].isVisible)
        self.edit('ext_mp_t',.4)
        self.edit('ext_mp_r',.3)
        self.edit('ext_mp_pattern',geo.OUTSIDE)
        self.edit('ext_mp_slide',True)
        self.edit('ext_mp_axis',geo.HORIZONTAL)
        self.edit('ext_mp_travel',.6)
        s=self.valid()
        self.assertEqual(s['thickness'],4.)
        self.assertIn('28 holes, 0 slots',s['plan'].text)
        self.assertIn('±3 mm',s['plan'].text)
        self.edit('ext_mp_slide',False)
        self.edit('ext_mp_pattern',geo.SLOT_ONLY)
        self.edit('ext_mp_dir',geo.VERTICAL)
        self.edit('ext_mp_distance',2.8)
        self.assertIn('0 holes, 4 slots',self.valid()['plan'].text)
        self.edit('ext_mp_distance',30.)
        self.invalid('Frame slot travel')
        self.edit('ext_mp_at',m.OFFSET)
        self.assertTrue(self.c['ext_mp_corner'].isVisible)
        self.edit('ext_mp_at',m.GRID)
        self.assertFalse(self.c['ext_mp_corner'].isVisible)
        self.edit('ext_mp_col',4)
        self.edit('ext_mp_pattern',geo.ALL)
        self.assertIn('38 holes',self.valid()['plan'].text)
        self.edit('ext_mp_pattern',geo.MANUAL)
        self.assertTrue(self.c['ext_mp_custom'].isVisible)
        self.edit('ext_mp_custom','1,2-8,9 | odd')
        self.valid()
        self.edit('reset_part',True)
        self.assertIn('4 holes, 0 slots',self.valid()['plan'].text)
        self.assertEqual(self.c['ext_mp_t'].value,0.)
        self.assertEqual(self.c['ext_mp_col'].value,5)

    def test_recover(self):
        self.edit('kind',e.MOTOR)
        self.edit('ext_mp_size',m.CUSTOM)
        self.edit('ext_mp_cols',2)
        self.invalid('Plate size')
        self.edit('ext_mount',e.DC)
        self.edit('ext_dc','Pololu 25D')
        self.edit('ext_mp_slide',True)
        self.valid()
        self.edit('ext_mp_travel',.2)
        self.invalid('1.75')
        self.assertEqual(self.c['ext_mp_axis'].selectedItem.name,geo.HORIZONTAL)
        self.assertTrue(self.c['ext_mp_slide'].value)
        self.edit('ext_mount',e.SERVO)
        self.edit('ext_servo','FEETECH FS90-C')
        self.invalid('Switch Motor travel direction')
        self.assertEqual(self.c['ext_mp_axis'].selectedItem.name,geo.VERTICAL)

    def test_restore_previous_recipe(self):
        self.edit('kind',e.MOTOR)
        before=self.valid()['plan'].text
        recipe={k:v for k,v in wf.snapshot(self.ins).items() if not k.startswith('ext_mp_')}
        recipe['_recipe_version']=215
        self.edit('ext_mp_size',m.CUSTOM)
        self.edit('ext_mp_pattern',geo.ALL)
        self.edit('ext_mp_slide',True)
        wf.restore(self.ins,recipe)
        self.assertEqual(self.valid()['plan'].text,before)
        self.assertEqual(wf.snapshot(self.ins)['_recipe_version'],218)

    def test_migrate(self):
        wf.HERE=wf.HERE/'.gridforge'
        legacy=wf.HERE.with_name('.erector-generator')
        legacy.mkdir()
        files={'profiles.json':json.dumps({'Old beam':{'kind':geo.BEAM}}),
               'defaults.json':json.dumps({'Global':{'kind':prefs.GENERAL,'stock':.4}}),
               'preview.txt':'off'}
        for k,v in files.items():(legacy/k).write_text(v)
        self.ins=create(None)
        self.c={o.id:o for o in controls(self.ins)}
        self.assertEqual(self.c['stock'].value,.4)
        self.assertIn('Old beam',gen._state['book'])
        self.assertFalse(gen.session_ui.preview_default())
        self.edit('stock',.45)
        prefs.save(self.ins,gen._state)
        self.edit('kind',geo.BEAM)
        self.c['save_as'].value='New beam'
        wf.save_book(self.ins,gen._state)
        gen.session_ui.remember_preview(True)
        self.assertTrue(gen.session_ui.preview_default())
        self.assertEqual(wf.load_book('defaults.json')[0]['Global']['stock'],.45)
        self.assertTrue({'New beam','Old beam'}<=set(wf.load_book('profiles.json')[0]))
        for k,v in files.items():self.assertEqual((legacy/k).read_text(),v)

    def test_prior_body(self):
        data={'settings':{'kind':geo.BEAM},'batch':'A','n':1,'name':'Beam'}
        def attr(group,name):
            if group==wf.LEGACY_ATTR and name=='recipe':
                return NS(value=json.dumps(data))
        body=NS(attributes=NS(itemByName=attr))
        state={}
        wf.start_setup(Inputs(),gen.choices,state,NS(rootComponent=NS(bRepBodies=[body],occurrences=[])))
        self.assertEqual(next(iter(state['saved'].values()))[0],data)

    def test_templates(self):
        for key,group,table in [('stepper',e.STEPPER,e.STEPPERS),('servo',e.SERVO,e.SERVOS),
                                 ('dc',e.DC,e.MOTORS),('custom',e.GENERIC,[None])]:
            for model in table:
                for pattern in m.PATTERNS:
                    for axis in (geo.PLATE_AXES if pattern in (geo.SLOT_ONLY,geo.SLOTTED) else [geo.VERTICAL]):
                        with self.subTest(mount=group,model=model,style=pattern,axis=axis):
                            cfg=dict(pitch=12.7,bore=5.3,thickness=3.175,mount=group,
                                     mp_pattern=pattern,mp_dir=axis,mp_slide=True)
                            if model:cfg[key]=model
                            plan=e.plan(e.MOTOR,cfg)
                            self.assertEqual(len(plan.parts),1)
                            self.assertIn('motor travel',plan.text)


if __name__=='__main__':
    unittest.main()
