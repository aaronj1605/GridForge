"""Exercise event routing without simulating a physical pointer or keyboard."""
import unittest
from queue import Queue
from threading import get_ident
from unittest.mock import MagicMock, patch

import check_controls218 as controls
from check_channels222 import Inputs, table, j
from check_dialog import NS, create, gen, geo, wf, extras, g


class EditEvents(unittest.TestCase):
    edit = controls.MenuTests.edit
    valid = controls.MenuTests.valid
    reset = controls.MenuTests.reset

    def setUp(self):
        with patch.object(Inputs, 'addTableCommandInput', table, create=True):
            controls.MenuTests.setUp(self)
        self.addCleanup(gen.Finish().notify, NS())
        self.edit('part_family', geo.PLATE)
        self.edit('preview', True)
        self.job = gen._state['preview_job']
        self.fit = gen._state['dialog_fit']

    def notify(self, control):
        gen.Changed().notify(NS(input=control, inputs=self.ins.native))

    def test_repeated_numbers_and_table_events_leave_preview_alone(self):
        basic = self.ins.panels['basic'].children
        pending = self.job.pending
        self.assertIsNotNone(pending)
        before = wf.snapshot(self.ins)
        with patch.object(gen, 'refresh') as refresh, patch.object(self.fit, 'request') as resize:
            for _ in range(10):
                for key in ('ui_row_columns', 'ui_caption_columns', 'columns', 'rows', 'stock'):
                    self.notify(basic.itemById(key))
                self.notify(self.c['summary'])
                self.notify(self.c['retry_view'])  # release event
            refresh.assert_not_called()
            resize.assert_not_called()
        self.assertEqual(pending, self.job.pending)
        self.assertFalse(self.c['override_defaults'].value)
        self.assertEqual(wf.snapshot(self.ins), before)

    def test_unchanged_visible_numbers_on_every_part(self):
        for kind in geo.KINDS + (g.PART,) + extras.TYPES:
            with self.subTest(kind=kind):
                self.edit('kind', kind)
                self.valid()
                before = wf.snapshot(self.ins)
                expected = self.c['summary'].text
                visible = [key for key in self.ins.numeric if self.ins.fields[key].sent]
                self.assertTrue(visible)
                with patch.object(gen, 'refresh') as refresh, patch.object(self.fit, 'request') as resize:
                    for key in visible:
                        self.notify(self.ins.fields[key].native)
                    refresh.assert_not_called()
                    resize.assert_not_called()
                self.assertEqual(wf.snapshot(self.ins), before)
                self.assertEqual(self.c['summary'].text, expected)

    def test_spinner_real_changes_and_reset(self):
        self.edit('part_family', 'Channels')
        self.edit('ext_j_config', j.OUTER)
        height = self.c['ext_rise'].native
        for _ in range(10):
            self.notify(height)
        self.assertNotIn(j.U, gen._state.get('height_edits', set()))
        with patch.object(gen, 'refresh', wraps=gen.refresh) as refresh:
            self.edit('ext_rise', 6)
            self.notify(height)
            self.assertEqual(refresh.call_count, 1)
            self.edit('ext_rise', 5)
            self.assertEqual(refresh.call_count, 2)
        self.assertIn(j.U, gen._state['height_edits'])
        self.reset('basic')
        self.notify(height)
        self.assertNotIn(j.U, gen._state['height_edits'])
        self.edit('ext_j_config', j.PAIR)
        self.assertEqual(self.valid()['rise'], 5)

    def test_validity_and_expression_changes_are_edits(self):
        stock = self.c['stock'].native
        stock.expression = '3.175 mm'
        gen.refresh(self.ins)
        self.notify(stock)
        self.assertFalse(self.c['override_defaults'].value)
        stock.expression = '6.35 mm / 2'
        self.notify(stock)
        self.assertTrue(self.c['override_defaults'].value)
        stock.isValidExpression = False
        self.notify(stock)
        self.assertFalse(gen._state['valid'])
        self.assertIsNone(self.job.pending)
        stock.isValidExpression = True
        self.notify(stock)
        self.assertAlmostEqual(self.valid()['thickness'], 3.175)
        self.assertIsNotNone(self.job.pending)

    def test_position_edits_and_restored_values(self):
        self.edit('include_mounts', True)
        self.edit('b1_place', 'Grid position')
        self.edit('b1_col', 2)
        self.edit('b1_row', 2)
        saved = wf.snapshot(self.ins)
        expected = self.valid()['plan'].text
        self.edit('b1_col', 3)
        self.assertNotEqual(expected, self.valid()['plan'].text)
        wf.restore(self.ins, saved)
        gen.refresh(self.ins)
        with patch.object(gen, 'refresh') as refresh:
            self.notify(self.c['b1_col'])
            refresh.assert_not_called()
        self.assertEqual(expected, self.valid()['plan'].text)
        self.edit('b1_col', 3)
        self.assertNotEqual(expected, self.valid()['plan'].text)

    def test_display_events_leave_queued_preview_and_resize_once(self):
        self.fit.command.setDialogSize.reset_mock()
        initial = self.job.pending
        for key in self.ins.read_only:
            self.notify(self.c[key])
        for key in ('basic', 'advanced', 'basic'):
            self.notify(self.ins.panels[key])
        for _ in range(3):
            self.fit.notify(NS())
        self.fit.command.setDialogSize.assert_called_once()
        self.assertEqual(self.job.pending, initial)

    def test_preview_retry_removes_stale_error(self):
        self.edit('part_family', 'Channels')
        self.edit('ext_j_config', j.OUTER)
        self.edit('ext_j_column', 1)
        note = self.ins.joint_note.text
        self.assertIn('turned', note)
        event = NS(command=self.fit.command)
        with patch.object(wf, 'generate', side_effect=[RuntimeError('failed'), None]) as build:
            self.fit.command.doExecutePreview.side_effect=lambda:gen.Preview().notify(event)
            self.job.notify(NS(additionalInfo=self.job.pending))
            self.assertIn('failed', self.ins.joint_note.text)
            gen.Preview().notify(event)  # rollback
            gen.Preview().notify(event)
            self.assertEqual(build.call_count, 2)
            self.assertEqual(self.ins.joint_note.text, note)
            self.assertFalse(self.c['wheel_result'].isVisible)
        self.edit('part_family', extras.WHEEL)
        text = self.c['wheel_result'].text
        with patch.object(wf, 'generate', side_effect=[RuntimeError('failed'), None]):
            for _ in range(3):
                gen.Preview().notify(event)
        self.assertEqual(self.c['wheel_result'].text, text)

    def test_failed_input_does_not_leave_an_enabled_command(self):
        with patch.object(gen.session_ui, 'edit_special', side_effect=RuntimeError('interrupted')):
            self.c['columns'].value = 6
            self.notify(self.c['columns'])
        self.assertIsNone(self.job.pending)
        ev = NS(inputs=self.ins, command=self.fit.command)
        gen.Validate().notify(ev)
        self.assertFalse(ev.areInputsValid)
        with patch.object(wf, 'generate') as generate:
            gen.Execute().notify(ev)
            self.assertTrue(ev.executeFailed)
            generate.assert_not_called()
        self.edit('columns', 5)
        self.assertEqual(self.valid()['columns'], 5)

    def test_cancel_discards_delayed_callbacks(self):
        self.fit.request()
        token = self.job.pending
        command = self.fit.command
        command.setDialogSize.reset_mock()
        gen.Finish().notify(NS())
        self.job.notify(NS(additionalInfo=token))
        self.fit.notify(NS())
        self.notify(self.c['columns'])
        self.assertFalse(gen._state)
        self.assertFalse(gen._live)
        command.doExecutePreview.assert_not_called()
        command.setDialogSize.assert_not_called()


class PreviewDelay(unittest.TestCase):
    edit = controls.MenuTests.edit
    valid = controls.MenuTests.valid

    def setUp(self):
        with patch.object(Inputs, 'addTableCommandInput', table, create=True):
            controls.MenuTests.setUp(self)
        self.addCleanup(gen.Finish().notify, NS())
        self.edit('part_family', geo.PLATE)
        self.edit('preview', True)
        self.job = gen._state['preview_job']
        self.cmd = self.job.command
        self.event = NS(command=self.cmd, executeFailed=False)
        self.cmd.doExecutePreview.side_effect = self.preview
        self.edit('preview_delay', '2 seconds')

    def preview(self):
        gen.Preview().notify(self.event)
        self.assertFalse(self.event.isValidResult)
        return True

    def expire(self, token):
        self.job.notify(NS(additionalInfo=token))

    def test_burst_and_queued_old_events(self):
        with patch.object(gen.preview_refresh, 'Timer', side_effect=lambda *a: MagicMock()) as timers, \
                patch.object(wf, 'generate') as build:
            stale = []
            for i in range(6, 16):
                last = self.job._timer
                self.edit('columns', i)
                if last is not None:
                    last.cancel.assert_called_once()
                self.preview()  # automatic Fusion notification while the timer is armed
                self.assertTrue(self.job.waiting)
                self.assertTrue(self.c['summary'].text.startswith('Preview pending.'))
                self.assertEqual(timers.call_args.args[0], 2)
                stale.append(self.job.pending)
            current = stale.pop()
            for token in stale:
                self.expire(token)
            gen.Changed().notify(NS(input=self.c['columns']))
            gen.Changed().notify(NS(input=self.ins.panels['basic']))
            self.assertEqual(timers.call_count, 10)
            self.assertEqual(self.job.pending, current)
            build.assert_not_called()
            self.expire(current)
            self.expire(current)
            build.assert_called_once()
            self.assertEqual(build.call_args.args[3]['columns'], 15)
            self.assertNotIn('Preview pending.', self.c['summary'].text)

    def test_cached_body_during_wait_and_manual_refresh(self):
        des, body = MagicMock(), MagicMock()
        body.name = 'Plate'
        base = des.rootComponent.features.baseFeatures.add.return_value
        base.bodies = [MagicMock()]
        with patch.object(gen, 'design', return_value=des), \
                patch.object(gen, 'build', return_value=[body]) as build:
            self.preview()
            self.edit('rows', 6)
            stale = self.job.pending
            self.preview()
            self.assertEqual(build.call_count, 1)
            des.rootComponent.customGraphicsGroups.add.return_value.addBRepBody.assert_called_once()
            des.rootComponent.bRepBodies.add.assert_not_called()
            self.edit('retry_view', True)
            self.assertFalse(self.job.waiting)
            self.preview()
            self.expire(stale)
            self.assertEqual(build.call_count, 2)
            self.assertEqual(build.call_args.args[0]['rows'], 6)

    def test_preference_is_global_and_independent_of_recipes(self):
        self.assertNotIn('preview_delay', wf.snapshot(self.ins))
        self.edit('reset_part', True)
        self.edit('part_family', geo.BEAM)
        self.assertFalse(self.job.waiting)
        self.assertEqual(wf.selected(self.ins, 'preview_delay'), '2 seconds')
        self.edit('preview', False)
        self.assertFalse(self.c['preview_delay'].sent)
        new = create(None)
        self.assertFalse(new.itemById('preview').value)
        self.assertEqual(wf.selected(new, 'preview_delay'), '2 seconds')
        (wf.HERE / 'preview_delay.txt').write_bytes(b'bad input')
        self.assertEqual(wf.selected(create(None), 'preview_delay'), 'Immediate')

    def test_setting_changes_reschedule_and_immediate_flushes(self):
        with patch.object(gen.preview_refresh, 'Timer') as timer, patch.object(wf, 'generate') as build:
            self.edit('rows', 7)
            for label, seconds in (('0.5 seconds', .5), ('1 second', 1), ('3 seconds', 3), ('5 seconds', 5)):
                old = self.job.pending
                self.edit('preview_delay', label)
                self.assertEqual(timer.call_args.args[0], seconds)
                self.expire(old)
                self.preview()
                build.assert_not_called()
            self.edit('preview_delay', 'Immediate')
            self.assertFalse(self.job.waiting)
            self.preview()
            build.assert_called_once()

    def test_preview_off_cancel_and_reopen(self):
        self.edit('rows', 6)
        token = self.job.pending
        self.edit('preview', False)
        self.expire(token)
        self.assertIsNone(self.job.pending)
        self.edit('preview', True)
        self.assertFalse(self.job.waiting)
        self.edit('rows', 8)
        token = self.job.pending
        gen.Finish().notify(NS())
        new = create()
        self.expire(token)
        self.assertFalse(self.job.waiting)
        self.cmd.doExecutePreview.assert_not_called()
        self.assertIs(gen._state['root_inputs'], new)

    def test_ok_uses_latest_without_waiting(self):
        self.edit('columns', 8)
        token = self.job.pending
        with patch.object(wf, 'generate') as build:
            gen.Execute().notify(self.event)
            self.expire(token)
            self.assertFalse(self.event.executeFailed)
            build.assert_called_once()
            self.assertEqual(build.call_args.args[3]['columns'], 8)
            self.assertEqual(len(build.call_args.args), 5)  # final build, no preview flag
            self.assertFalse(self.job.waiting)

    def test_invalid_cancels_and_correction_rearms(self):
        self.edit('rows', 6)
        token = self.job.pending
        self.c['stock'].isValidExpression = False
        self.edit('stock', 0.3)
        self.assertFalse(gen._state['valid'])
        self.assertIsNone(self.job.pending)
        self.expire(token)
        self.cmd.doExecutePreview.assert_not_called()
        self.c['stock'].isValidExpression = True
        self.edit('stock', 0.4)
        self.assertTrue(self.job.waiting)
        self.assertEqual(self.valid()['thickness'], 4)

    def test_worker_only_posts_and_main_thread_previews(self):
        events = Queue()
        main = get_ident()
        def post(name, token):
            if name == self.job.name:
                events.put((get_ident(), token))
        with patch.object(self.job.app, 'fireCustomEvent', side_effect=post), \
                patch.object(wf, 'generate') as build:
            self.edit('preview_delay', '0.5 seconds')
            self.preview()
            build.reset_mock()
            self.edit('rows', 7)
            sender, token = events.get(timeout=5)
            self.assertNotEqual(sender, main)
            build.assert_not_called()
            self.assertEqual(token, self.job.pending)
            self.expire(token)
            build.assert_called_once()


if __name__ == '__main__':
    unittest.main()
