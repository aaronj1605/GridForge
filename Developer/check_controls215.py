"""Startup, profile isolation, geometry selection and preview transactions."""
import json
import unittest
from unittest.mock import MagicMock, patch
from check_dialog import gen, wf, extras as e, geo, g, NS, create
from check_feedback29 import controls
import check_options213 as old
from GridForge import fusion_build, standards as std
from GridForge import print_profile as pp, defaults_ui as prefs


class Settings(unittest.TestCase):
    setUp = old.Cases.setUp
    edit = old.Cases.edit
    valid = old.Cases.valid

    def reopen(self):
        self.ins = create(None)
        self.c = {o.id:o for o in controls(self.ins)}
        self.assertEqual(self.c['kind'].listItems.item(0).name, prefs.GENERAL)
        self.assertEqual(self.valid()['kind'], prefs.GENERAL)
        self.assertFalse(self.c['addons'].isVisible)
        self.assertTrue(self.c['profile'].isExpanded)
        self.assertFalse(self.c['retry_view'].isVisible)

    def test_general_page(self):
        self.reopen()
        self.edit('stock', .4)
        self.assertFalse(self.c['print_options'].isVisible)
        self.edit('save_defaults',True)
        self.assertIn('saved',self.c['wheel_result'].text)
        self.edit('kind',geo.ANGLE)
        self.edit('hole_profile',pp.SLIGHT)
        self.edit('bed_angle','Right side down')
        self.edit('orient_part',True)
        s = self.valid()
        self.assertEqual(s['roof']['up'],'-X')
        self.assertEqual(s['thickness'],4)
        self.assertEqual(s['mode'],std.FIXED)
        self.edit('stock',.375)
        self.assertTrue(self.c['override_defaults'].value)
        self.edit('kind',geo.PLATE)
        self.assertEqual(self.valid()['thickness'],4)
        self.assertEqual(self.valid()['roof_count'],0)
        self.edit('kind',geo.ANGLE)
        self.assertEqual(self.valid()['thickness'],3.75)
        self.edit('override_defaults',False)
        self.assertEqual(self.valid()['thickness'],4)
        self.reopen()
        self.assertEqual(self.c['stock'].value,.4)
        self.assertFalse(self.c['orient_part'].value)
        self.edit('restore_defaults',True)
        self.assertEqual(self.c['stock'].value,.3175)
        self.assertEqual(self.c['hole_profile'].selectedItem.name,pp.ROUND)
        args=NS(command=NS(commandInputs=self.ins))
        with patch.object(wf,'generate') as generate:
            gen.Preview().notify(args)
            gen.Execute().notify(args)
            generate.assert_not_called()
        self.reopen()
        self.assertEqual(self.c['stock'].value,.3175)
        self.assertFalse((wf.HERE/'profiles.json').exists())

    def test_old_profile(self):
        old = dict(wf.snapshot(self.ins), kind=geo.SPACER, ext_spacer_layout=e.frames.RING,
                   ext_sp_pads=False, _recipe_version=214)
        wf.restore(self.ins,old)
        self.assertEqual(self.c['ext_spacer_layout'].selectedItem.name,e.frames.WIDE)
        wf.restore(self.ins,dict(old,ext_sp_pads=True))
        self.assertEqual(self.c['ext_spacer_layout'].selectedItem.name,e.frames.RING)
        self.assertEqual(self.c['hole_profile'].selectedItem.name,pp.ROUND)

    def test_local(self):
        self.edit('independent',True)
        self.edit('thickness',.45)
        self.assertEqual(self.valid()['thickness'],4.5)
        self.edit('kind',geo.PLATE)
        self.assertAlmostEqual(self.valid()['thickness'],3.175)
        self.edit('kind',geo.BEAM)
        self.assertEqual(self.valid()['thickness'],4.5)
        self.edit('reset_part',True)
        self.assertAlmostEqual(self.valid()['thickness'],3.175)

    def test_rotations_and_seats(self):
        self.reopen()
        for kind in (geo.BEAM,geo.ANGLE,e.CHANNEL,e.CCHANNEL,e.STEP,e.BOX,e.GUSSET):
            self.edit('kind',kind)
            self.edit('hole_profile',pp.SLIGHT)
            self.valid()
            if kind == geo.ANGLE:
                s=self.valid()
                self.assertEqual(s['roof']['up'],'+Z')
                self.assertAlmostEqual(s['roof']['rise'],.4)
                self.assertAlmostEqual(2*s['roof']['half'],1.395,places=2)
                self.assertEqual(s['roof_count'],2)
        for k in (e.WHEEL,e.FLANGE,e.PULLEY,e.GT2,e.COLLAR,e.COUPLER,g.PART):
            self.edit('kind',k)
            self.assertNotIn('roof_count', self.valid())
            self.assertFalse(self.c['print_options'].isVisible)
        self.edit('kind',e.CHANNEL)
        s=self.valid()
        self.assertGreater(s['roof_count'],0)
        self.edit('hole_profile',pp.ROUND)
        self.assertEqual(self.valid()['roof_count'],0)
        self.assertFalse(any('teardrop' in p[-1] for pt in self.valid()['plan'].parts for p in pt.probes))

    def test_bad_file(self):
        file=wf.HERE/'defaults.json'
        file.write_text('broken')
        self.reopen()
        self.assertIn('defaults.json',self.c['general_help'].text)
        with self.assertRaises(ValueError):
            prefs.save(self.ins,gen._state)
        self.assertEqual(file.read_text(),'broken')

    def test_invalid_roof(self):
        self.reopen()
        self.edit('kind',geo.ANGLE)
        self.edit('hole_profile',pp.CUSTOM)
        self.edit('roof_height',.3)
        self.assertIn('roof rise',self.c['summary'].text)
        self.assertFalse(gen._state['valid'])
        self.edit('roof_height',.06)
        self.valid()

    def test_failure_recovery(self):
        self.edit('kind',geo.PLATE)
        self.edit('plate_pattern',geo.CORNER_ONLY)
        self.edit('columns',7)
        self.edit('pocket',geo.NUT)
        self.edit('preview',True)
        args=NS(command=NS(commandInputs=self.ins))
        with patch.object(wf,'generate',side_effect=[RuntimeError('bad preview'),None]) as generate:
            gen.Preview().notify(args)
            self.assertTrue(gen._state['clear_preview'])
            self.assertNotIn('4 through holes',self.c['summary'].text)
            self.assertIn('bad preview',self.c['wheel_result'].text)
            gen.Preview().notify(args)
            self.assertEqual(generate.call_count,1)
            self.edit('retry_view',True)
            gen.Preview().notify(args)
            self.assertEqual(generate.call_count,2)
            self.assertFalse(self.c['wheel_result'].isVisible)
            self.assertIn('4 through holes',self.c['summary'].text)

    def test_hex(self):
        feature=next(f for f in geo.plan(dict(pocket=geo.NUT)).parts[0].features if f.shape=='hex')
        comp=MagicMock()
        first,fallback=MagicMock(),MagicMock()
        first.profiles.count=fallback.profiles.count=1
        comp.sketches.add.side_effect=[first,fallback]
        history=[]
        def position(*args):
            history.append('position')
        def line(*args):
            history.append('line')
            return True
        first.sketchCurves.sketchLines.addByTwoPoints.side_effect=line
        with patch.object(fusion_build,'locate',side_effect=position):
            fusion_build.draw_outline(first,feature,1,True)
        self.assertEqual(history,['position']*6+['line']*6)
        notes=[]
        with patch.object(fusion_build,'locate',side_effect=RuntimeError('VCS_SKETCH_OVER_CONSTRAINTS')):
            profile,unused=fusion_build.profile(comp,feature,'test',True,notes)
        self.assertIs(profile,fallback)
        first.deleteMe.assert_called_once()
        self.assertEqual(fallback.sketchCurves.sketchLines.addByTwoPoints.call_count,6)
        self.assertIn('fixed hex',notes[0])


if __name__=='__main__':
    unittest.main()
