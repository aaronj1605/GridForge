"""Check rapid channel spinner edits, validation and stale preview events."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import check_beta11 as prev
from check_dialog import gen, wf
from check_channels222 import j


class RapidEdits(unittest.TestCase):
    edit = prev.LiveEdits.edit
    valid = prev.LiveEdits.valid
    render = prev.LiveEdits.render
    expire = prev.LiveEdits.expire

    def setUp(self):
        prev.LiveEdits.setUp(self)
        self.edit('preview_delay', 'Immediate')
        timer = patch.object(gen.preview_refresh, 'Timer')
        self.timer = timer.start()
        self.addCleanup(timer.stop)
        generator = patch.object(wf, 'generate')
        self.build = generator.start()
        self.addCleanup(generator.stop)

    def test_click_reported_by_parent_row(self):
        with patch.object(gen.part_dialog, 'arrange', wraps=gen.part_dialog.arrange) as layout:
            self.edit('ext_length', 6)
            stale = self.job.pending
            self.c['ext_length'].value = 7
            gen.Changed().notify(NS(input=NS(id='ui_row_ext_length')))
            self.assertNotEqual(stale, self.job.pending)
            self.expire(stale)
            self.build.assert_not_called()
            self.expire()
            self.assertEqual(self.build.call_count, 1)
            self.assertEqual(self.build.call_args.args[3]['length'], 7)
            self.assertIsNone(self.job.pending)
            layout.assert_not_called()

    def test_value_changed_without_notification(self):
        self.edit('ext_length', 6)
        self.c['ext_length'].value = 7
        self.expire()
        self.assertTrue(self.job.waiting)
        self.build.assert_not_called()
        self.expire()
        self.assertEqual(self.build.call_count, 1)
        self.assertEqual(self.build.call_args.args[3]['length'], 7)

    def test_duplicate_event_does_not_increment(self):
        self.edit('ext_length', 6)
        pending = self.job.pending
        self.edit('ext_length', 6)
        gen.Changed().notify(NS(input=NS(id='ui_row_ext_length')))
        self.assertEqual(self.job.pending, pending)
        self.expire()
        self.assertEqual(self.build.call_count, 1)
        self.assertEqual(self.build.call_args.args[3]['length'], 6)

    def test_invalid_length_recovers(self):
        self.edit('ext_j_config', j.PAIR)
        self.edit('ext_length', 2)
        self.assertFalse(gen._state['valid'])
        self.edit('ext_length', 5)
        self.valid()
        self.expire()
        self.assertEqual(self.build.call_args.args[3]['length'], 5)

    def test_inner_length_uses_selected_delay(self):
        self.edit('ext_j_config', j.PAIR)
        self.edit('preview_delay', '1 second')
        self.edit('ext_j_length', 6)
        first = self.job.pending
        self.edit('ext_j_length', 7)
        self.assertEqual(self.timer.call_args.args[0], 1)
        self.expire(first)
        self.build.assert_not_called()
        self.expire()
        self.assertEqual(self.build.call_count, 1)
        cfg = self.build.call_args.args[3]
        self.assertEqual((cfg['length'], cfg['j_length']), (5, 7))

    def test_turning_off_preview_cancels_late_value(self):
        self.edit('ext_length', 6)
        self.c['ext_length'].value = 7
        self.expire()
        pending = self.job.pending
        self.edit('preview', False)
        self.expire(pending)
        self.build.assert_not_called()
        self.assertIsNone(self.job.pending)
        self.assertEqual(gen._checked_settings(self.ins)['length'], 7)


if __name__ == '__main__':
    unittest.main()
