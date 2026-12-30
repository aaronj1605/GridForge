"""Regression tests for the floating dialog and temporary preview bodies."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

import check_controls218 as controls
from check_dialog import gen, g, geo, extras, wf
from GridForge import preview_refresh, preview_solids


class PreviewTests(unittest.TestCase):
    edit = controls.MenuTests.edit
    valid = controls.MenuTests.valid

    def setUp(self):
        controls.MenuTests.setUp(self)
        self.addCleanup(gen.Finish().notify, NS())
        self.edit('preview_delay', 'Immediate')
        self.edit('kind', g.PART)
        self.edit('preview', True)
        self.cmd = gen._state['dialog_fit'].command
        self.app = gen.core.Application.get()
        self.des = MagicMock()
        self.root = self.des.rootComponent
        self.base = self.root.features.baseFeatures.add.return_value
        self.base.bodies = [MagicMock()]
        self.cache = gen._state['preview_solids']
        self.manager = preview_solids.fusion.TemporaryBRepManager.get()
        self.manager.copy.side_effect = lambda body: MagicMock()
        self.addCleanup(setattr, self.manager.copy, 'side_effect', None)
        self.built = []

    def build(self, settings):
        self.built.append(settings['plan'].counts[0])
        settings['_placed'] = 0
        body = MagicMock()
        body.name = 'Preview gear'
        body.volume = 1.0
        return [body]

    def generate(self, preview=True):
        wf.generate(self.ins, self.des, gen._state, self.valid(), self.build, preview)

    def test_spokes_resize_after_event(self):
        fit = gen._state['dialog_fit']
        self.assertTrue(self.ins.panels['basic'].isExpanded)
        spokes = self.ins.panels['web']
        with patch.object(self.app, 'fireCustomEvent', return_value=False) as fire, \
             patch.object(self.app, 'activeViewport', NS(height=900)) as viewport:
            self.cmd.setDialogSize.reset_mock()
            for expanded, available, height in [(True, 900, 620), (False, 550, 465)]:
                spokes.isExpanded = expanded
                viewport.height = available
                gen.Changed().notify(NS(input=spokes, inputs=self.ins))
                self.cmd.setDialogSize.assert_not_called()
                fire.assert_called_with(fit.name, '')
                fit.notify(NS())
                self.cmd.setDialogSize.assert_called_once_with(535, height)
                self.cmd.setDialogSize.reset_mock()
        gen.Finish().notify(NS())
        fit.notify(NS())
        self.cmd.setDialogSize.assert_not_called()
        self.assertNotIn('preview_solids', gen._state)

    def test_false_event_result_can_still_deliver(self):
        job = gen._state['preview_job']
        with patch.object(self.app, 'fireCustomEvent', return_value=False):
            job.request()
            stale = job.pending
            job.request()
            job.notify(NS(additionalInfo=stale))
            self.cmd.doExecutePreview.assert_not_called()
            job.notify(NS(additionalInfo=job.pending))
            self.cmd.doExecutePreview.assert_called_once()

    def test_reuse_edit_refresh_and_ok(self):
        self.generate()
        self.generate()
        self.assertEqual(self.built, [48])
        self.assertEqual(self.base.bodies[0].name, 'Preview gear')
        self.edit('gear_source', g.CUSTOM)
        self.edit('gear_teeth', 64)
        self.generate()
        self.generate()
        self.assertEqual(self.built, [48, 64])
        self.edit('retry_view', True)
        self.generate()
        with patch.object(wf, 'save_book'):
            self.generate(preview=False)
        self.assertEqual(self.built, [48, 64, 64, 64])

    def test_invalid_pivot_shows_last_valid_until_recovery(self):
        hinge=extras.frames.hinge
        self.edit('part_family','Channels')
        self.edit('ext_j_config',hinge.OUTER)
        def builder(settings):
            body=MagicMock()
            body.name='Outer pivot'
            return [body]
        def preview():
            event=NS(command=self.cmd)
            job=gen._state['preview_job']
            if job.waiting:
                self.cmd.doExecutePreview.side_effect=lambda:gen.Preview().notify(event)
                job.notify(NS(additionalInfo=job.pending))
            else:
                gen.Preview().notify(event)
            self.assertFalse(event.isValidResult)
        with patch.object(gen,'design',return_value=self.des), patch.object(gen,'build',side_effect=builder) as build:
            preview()
            self.assertEqual(build.call_count,1)
            self.edit('ext_j_column',1)
            self.edit('ext_j_row',1)
            self.assertFalse(gen._state['valid'])
            self.assertIn('last valid preview',self.ins.joint_note.text)
            self.assertTrue(gen.preview_ready())
            preview()
            self.root.bRepBodies.add.assert_not_called()
            group=self.root.customGraphicsGroups.add.return_value
            group.addBRepBody.assert_called_once()
            self.assertFalse(group.isSelectable)
            self.assertEqual(build.call_count,1)
            ev=NS(command=self.cmd,inputs=self.ins)
            gen.Validate().notify(ev)
            self.assertFalse(ev.areInputsValid)
            gen.Execute().notify(ev)
            self.assertTrue(ev.executeFailed)
            self.assertEqual(build.call_count,1)
            self.edit('ext_j_shape',hinge.tips.QUARTER)
            self.edit('ext_j_radius_steps',1)
            self.assertTrue(gen._state['valid'])
            self.assertFalse(gen._state.get('hold_preview'))
            preview()
            self.assertEqual(build.call_count,2)
            self.edit('ext_j_shape',hinge.tips.HALF)
            self.assertTrue(gen._state['hold_preview'])
            self.edit('ext_j_config',hinge.PAIR)
            self.assertFalse(gen._state.get('hold_preview'))
            preview()
            self.root.bRepBodies.add.assert_not_called()
            self.assertIsNone(self.cache._overlay)
            self.edit('part_family',geo.PLATE)
            self.valid()
            self.assertFalse(self.ins.joint_note.isVisible)
            self.assertFalse(self.ins.joint_apply.isVisible)

    def test_pivot_cache_failure_does_not_confirm_old_geometry(self):
        hinge=extras.frames.hinge
        self.edit('part_family','Channels')
        self.edit('ext_j_config',hinge.OUTER)
        with patch.object(gen,'design',return_value=self.des), patch.object(gen,'build',return_value=[MagicMock()]) as build:
            gen.Preview().notify(NS(command=self.cmd))
            self.edit('ext_j_radius_steps',4)
            self.assertTrue(gen._state['hold_preview'])
            self.root.customGraphicsGroups.add.return_value.isValid=False
            self.root.customGraphicsGroups.add.return_value.addBRepBody.return_value=None
            gen.Preview().notify(NS(command=self.cmd))
            self.assertFalse(gen._state.get('hold_preview'))
            self.assertIn('Preview paused',self.ins.joint_note.text)
            self.assertTrue(self.ins.joint_apply.isVisible)
            self.assertFalse(gen._state['valid'])
            self.assertEqual(build.call_count,1)
            self.edit('ext_j_radius_steps',1)
            job=gen._state['preview_job']
            self.cmd.doExecutePreview.side_effect=lambda:gen.Preview().notify(NS(command=self.cmd))
            job.notify(NS(additionalInfo=job.pending))
            self.assertEqual(build.call_count,2)
            self.valid()

    def test_multiple_copies_and_missing_body(self):
        self.generate()
        self.edit('copies', 2)
        self.generate()
        self.assertEqual(len(self.built), 3)
        # Simulate Fusion returning one body after inserting two.
        self.generate()
        self.base.deleteMe.assert_called_once()
        self.assertEqual(len(self.built), 5)
        self.base.bodies = [MagicMock(), MagicMock()]
        self.generate()
        self.assertEqual(len(self.built), 5)

    def test_copy_failure_is_optional(self):
        self.manager.copy.side_effect = RuntimeError('no temporary copy')
        self.generate()
        self.generate()
        self.assertEqual(self.built, [48, 48])
        self.root.features.baseFeatures.add.assert_not_called()

    def test_cleanup_failure_blocks_duplicate_preview(self):
        self.generate()
        self.root.bRepBodies.add.return_value = None
        self.base.deleteMe.return_value = False
        with self.assertRaisesRegex(RuntimeError, 'clear the incomplete preview'):
            self.generate()
        self.base.finishEdit.assert_called_once()
        self.assertEqual(self.built, [48])

    def test_failed_edit_falls_back_to_build(self):
        self.generate()
        self.base.startEdit.return_value = False
        self.generate()
        self.root.bRepBodies.add.assert_not_called()
        self.base.deleteMe.assert_called_once()
        self.assertEqual(self.built, [48, 48])

    def test_plain_keys_for_all_defaults(self):
        for kind in geo.KINDS + (g.PART,) + extras.TYPES:
            with self.subTest(kind=kind):
                self.edit('kind', kind)
                key = self.cache.key(self.valid(), 1)
                self.assertIsNotNone(key)
                self.assertEqual(key, self.cache.key(self.valid(), 1))
                self.assertNotEqual(key, self.cache.key(self.valid(), 2))
        self.assertIsNone(self.cache.key({'unsupported': object()}, 1))


if __name__ == '__main__':
    unittest.main()
