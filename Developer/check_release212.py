"""Behavior checks for the 2.12 review fixes. Mock input lengths are in cm."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, MagicMock

from check_dialog import create, gen, wf, extras as ex, geo, NS
from check_feedback29 import controls
from GridForge import bearings, timing, preset_store


class DialogChecks(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        old = wf.HERE
        self.addCleanup(setattr, wf, 'HERE', old)
        wf.HERE = Path(directory.name)
        self.ins = create()
        self.fields = {item.id: item for item in controls(self.ins)}
        self.default = wf.snapshot(self.ins)

    def tearDown(self):
        gen.Finish().notify(NS())

    def edit(self, **values):
        wf.restore(self.ins, dict(self.default, **values))
        gen.refresh(self.ins)
        return gen.values(self.ins)

    def valid(self):
        args = NS(inputs=self.ins)
        gen.Validate().notify(args)
        return args.areInputsValid

    def test_stock_is_independent(self):
        for thickness, pitch in ((.08, 1.27), (.3175, .8), (.4, 1.27)):
            with self.subTest(stock=thickness, grid=pitch):
                out = self.edit(kind=ex.WHEEL, stock=thickness, pitch_global=pitch,
                                ext_make_wheel=False, ext_make_tire=True)
                self.assertEqual([p.name for p in out['plan'].parts], ['Tire'])
        for thickness in (.08, .1, .3175):
            out = self.edit(kind=ex.WHEEL, stock=thickness, ext_make_tire=False, bev_outside=.08)
            self.assertAlmostEqual(out['edge']['outside'], .8)
        self.assertAlmostEqual(self.edit(kind=geo.PLATE, stock=.4)['thickness'], 4.)
        self.assertAlmostEqual(self.edit(kind=geo.SPACER, stock=.4)['height'], 4.)

    def test_smooth_wall(self):
        for adjustment in (.1, 1., 2., -.4):
            with self.subTest(fit=adjustment):
                s = self.edit(kind=ex.WHEEL, ext_make_wheel=False, ext_make_tire=True,
                              ext_tread=.135, ext_tyre_fit=adjustment/10)
                outer, cut = s['plan'].parts[0].ops
                self.assertAlmostEqual(cut.loops[0].radius, 25.4 + adjustment/2)
                self.assertAlmostEqual(outer.loops[0].radius - cut.loops[0].radius, 1.35)
        with self.assertRaises(ValueError):
            self.edit(kind=ex.WHEEL, ext_tread=.134)

    def test_prior_tire(self):
        old = dict(self.default, kind=ex.WHEEL, ext_make_wheel=False,
                   ext_make_tire=True, ext_tread=.5, ext_tyre_fit=.01)
        old.pop('_recipe_version', None)
        wf.restore(self.ins, old, prior_build=True)
        prior = gen.values(self.ins)['plan'].parts[0]
        self.assertAlmostEqual(prior.ops[0].loops[0].radius, 30.4)
        current = wf.snapshot(self.ins)
        wf.restore(self.ins, current, prior_build=True)
        self.assertEqual(current, wf.snapshot(self.ins))
        self.assertAlmostEqual(gen.values(self.ins)['plan'].parts[0].ops[0].loops[0].radius, 30.4)

    def test_gt2_search(self):
        settings = dict(kind=ex.GT2, ext_gt_make=timing.PAIR, ext_gt_method=timing.MATCH,
                        ext_gt_spaces=3, ext_circles=1, ext_circle_target='Driven')
        plan = self.edit(**settings)['plan']
        self.assertEqual(plan.counts, [33, 66])
        self.assertIn('38.040', plan.text)
        self.assertIn('-0.060', plan.text)
        self.assertEqual(plan.text.count('4 holes'), 1)
        self.assertEqual(self.edit(**dict(settings, ext_circles=0))['plan'].counts, [26, 52])
        with self.assertRaises(ValueError):
            self.edit(**dict(settings, ext_circle_target='Both'))
        with self.assertRaises(ValueError):
            self.edit(**dict(settings, ext_gt_method=timing.MANUAL, ext_gt_a='Custom',
                             ext_gt_n=26, ext_gt_b='Custom', ext_gt_m=52))

    def test_narrow_slot_bridge(self):
        for vertical in (False, True):
            with self.subTest(vertical=vertical):
                x, y = (2.56, 4.445) if vertical else (4.445, 2.56)
                s = self.edit(kind=geo.PLATE, columns=4 if vertical else 7, rows=7 if vertical else 4,
                              plate_pattern=geo.SLOT_ONLY, slot_axis=geo.VERTICAL if vertical else geo.HORIZONTAL,
                              include_mounts=True, b1_place=bearings.OFFSET, b1_x=x, b1_y=y, b1_seat='608')
                paths = next(o.loops for o in s['plan'].parts[0].ops if o.label=='Arc slot')
                self.assertEqual(len(paths), 8)
                def extent(path):
                    pts = [pt[int(vertical)] for edge in path for pt in edge if pt]
                    return min(pts), max(pts)
                left, right = map(extent, paths[:2])
                self.assertGreaterEqual(right[0] - left[1] - 2*s['edge']['slots'], 1.35-1e-6)

    def revision(self):
        body = NS(isLightBulbOn=True)
        gen._state['saved']['1 Beam'] = ({'origin':0., 'settings':self.default}, [body], True)
        self.fields['revision'].listItems.add('1 Beam', True)
        wf.control(self.ins, gen._state, 'revision')
        self.fields['supersede'].value = True
        return body

    def test_revision_copy_count(self):
        self.revision()
        self.fields['copies'].value = 2
        gen.refresh(self.ins)
        self.assertFalse(self.valid())
        self.assertIn('one copy', self.fields['summary'].text.lower())
        self.fields['copies'].value = 1
        gen.refresh(self.ins)
        self.assertTrue(self.valid())
        self.fields['copies'].value = 2
        self.fields['supersede'].value = False
        self.assertTrue(self.valid())

    def test_preview_cancel(self):
        prior = self.revision()
        self.fields['preview'].value = True
        args = NS(command=NS(commandInputs=self.ins), executeFailed=False)
        with patch.object(gen, 'build', return_value=[]):
            gen.Preview().notify(args)
        self.assertFalse(args.executeFailed)
        gen.Finish().notify(NS())
        self.assertTrue(prior.isLightBulbOn)

    def test_bad_file_is_untouched(self):
        path = wf.HERE / 'profiles.json'
        for broken in ('[1,2]', '{"Last used":{"kind":"Beam","stock":"broken"}}',
                       '{"A":{"kind":"Beam","stock":1e999}}', '{"B":{"kind":"Beam","data":[]}}',
                       '{"Last used":{"kind":"Beam","stock":null}}', '{"C":{}}', '{"Good":{"kind":"Beam"},"Other":23}', '{incomplete',
                       '{"a":{"kind":"Beam"},"a":{"kind":"Plate"}}'):
            with self.subTest(broken=broken):
                path.write_text(broken, encoding='utf-8')
                ins = create()
                with self.assertRaises(ValueError):
                    wf.save_book(ins, gen._state)
                self.assertEqual(path.read_text(encoding='utf-8'), broken)

    def test_concurrent_preset_edit(self):
        path = wf.HERE / 'profiles.json'
        original = json.dumps({'From another session': self.default})
        path.write_text(original, encoding='utf-8')
        with self.assertRaises(ValueError):
            wf.save_book(self.ins, gen._state)
        self.assertEqual(path.read_text(encoding='utf-8'), original)

    def test_failed_preset_replace(self):
        file = wf.HERE / 'profiles.json'
        wf.save_book(self.ins, gen._state)
        original = file.read_bytes()
        self.fields['save_as'].value = 'Test'
        with patch.object(preset_store.os, 'replace', side_effect=OSError('read-only')):
            with self.assertRaises(OSError):
                wf.save_book(self.ins, gen._state)
        self.assertEqual(file.read_bytes(), original)
        self.assertEqual(list(wf.HERE.iterdir()), [file])
        self.assertNotIn('Test', gen._state['book'])
        wf.save_book(self.ins, gen._state)
        self.assertIn('Test', json.loads(file.read_bytes()))

    def test_revise_at_origin(self):
        prior = self.revision()
        self.fields['remember'].value = False
        gen._state['saved']['1 Beam'][0]['origin'] = 36.75
        new = NS(volume=3., name='Revised', attributes=MagicMock())
        origins = []
        def builder(settings):
            origins.append(settings.get('_origin'))
            settings['_placed'] = settings.get('_origin', 99.)
            return [new]
        def generate(fn, preview=False):
            wf.generate(self.ins, gen.design(), gen._state, gen.values(self.ins), fn, preview)
        generate(builder, True)
        self.assertTrue(prior.isLightBulbOn)
        new.attributes.add.assert_not_called()
        with self.assertRaises(RuntimeError):
            generate(MagicMock(side_effect=RuntimeError('failed build')))
        self.assertTrue(prior.isLightBulbOn)
        generate(builder)
        self.assertEqual(origins, [None, 36.75])
        self.assertFalse(prior.isLightBulbOn)
        data = json.loads(new.attributes.add.call_args[0][-1])
        self.assertEqual(data['origin'], 36.75)
        self.assertEqual(data['settings']['_recipe_version'], 218)

    def test_slot_limits(self):
        # Insufficient room for two slots, a short left piece and three close intervals.
        for original in [[(0,2), (4,7)], [(0,.95),(1,20)], [(0,12),(12.2,15),(15.2,40)]]:
            result = bearings.separate_ends(original, 7.45)
            for start, end in result:
                self.assertGreaterEqual(end-start, .9-1e-8)
                self.assertTrue(any(a <= start and end <= b for a,b in original))
            for pair, next_pair in zip(result, result[1:]):
                self.assertGreaterEqual(next_pair[0]-pair[1], 7.45-1e-8)
        self.assertEqual(bearings.separate_ends([(0,2),(4,7)],7.45),[(4,7)])
        self.assertEqual(len(bearings.separate_ends([(0,.95),(1,20)],7.45)),2)

    def test_cache_update_after_changing_bearing(self):
        inputs = dict(kind=geo.PLATE, columns=7, rows=4, plate_pattern=geo.SLOT_ONLY,
                      include_mounts=True, b1_place=bearings.OFFSET, b1_x=4.445, b1_y=2.56,
                      b1_seat='608')
        with patch.object(bearings, 'plate', wraps=bearings.plate) as plan:
            self.edit(**inputs)
            self.assertTrue(self.valid())
            self.assertEqual(plan.call_count, 1)
            self.fields['b1_y'].value = 2.54
            self.assertTrue(self.valid())
            self.assertEqual(plan.call_count, 2)
            self.fields['bev_slots'].value = .03
            self.assertTrue(self.valid())
            self.assertEqual(plan.call_count, 3)

    def test_complete_drive(self):
        s = dict(gt_make=timing.SET, gt_method=timing.MATCH, gt_spaces=3,
                 circles=1, circle_target='Driven')
        for wrap in (False, True):
            plan = timing.plan(dict(s, gt_wrap=wrap))
            self.assertEqual(plan.counts, [33, 66])
            self.assertEqual(len(plan.parts), 4 if wrap else 3)
            self.assertIn('89T', plan.parts[2].name)
            self.assertEqual(plan.text.count('4 holes'), 1)

    def test_cached_plan(self):
        field = self.fields['kind']
        next(field.listItems.item(i) for i in range(field.listItems.count)
             if field.listItems.item(i).name == ex.WHEEL).isSelected = True
        with patch.object(ex, 'plan', wraps=ex.plan) as plan:
            gen.Changed().notify(NS(input=field, inputs=self.ins))
            self.assertTrue(self.valid())
            self.assertTrue(gen.preview_ready())
            with patch.object(gen, 'build', return_value=[]):
                event = NS(command=NS(commandInputs=self.ins), executeFailed=False)
                gen.Preview().notify(event)
                self.assertFalse(event.executeFailed)
            self.assertEqual(plan.call_count, 1)
            self.fields['ext_wheel_od'].value = 6.35
            self.assertAlmostEqual(gen.values(self.ins)['wheel_od'], 63.5)
            self.assertEqual(plan.call_count, 2)
            self.fields['ext_wheel_od'].isValidExpression = False
            self.assertFalse(self.valid())
            self.fields['ext_wheel_od'].isValidExpression = True
            self.assertTrue(self.valid())
            gen.values(self.ins)['_notes'].append('transient')
            fresh = gen.values(self.ins)
            self.assertNotIn('transient', fresh['_notes'])
            self.assertEqual(fresh['wheel_rows'][0].count('4 holes'), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
