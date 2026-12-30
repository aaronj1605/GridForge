"""Replay the Beta 10 reports with Fusion event and document doubles."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch
from pathlib import Path
from tempfile import TemporaryDirectory
from check_dialog import gen, wf, create
from check_channels222 import j, Inputs, table
import check_controls218 as controls
from GridForge import fusion_output as output


class LiveEdits(unittest.TestCase):
    edit = controls.MenuTests.edit
    valid = controls.MenuTests.valid

    def setUp(self):
        with patch.object(Inputs, 'addTableCommandInput', table, create=True):
            controls.MenuTests.setUp(self)
        self.addCleanup(gen.Finish().notify, NS())
        self.edit('part_family', 'Channels')
        self.edit('preview', True)
        self.job = gen._state['preview_job']
        self.cmd = self.job.command
        self.ev = NS(command=self.cmd)
        self.cmd.doExecutePreview.side_effect = self.render

    def render(self):
        gen.Preview().notify(self.ev)
        return True

    def expire(self, token=None):
        self.job.notify(NS(additionalInfo=token or self.job.pending))

    def test_immediate_spinner(self):
        self.assertEqual(wf.selected(self.ins,'preview_delay'), '1 second')
        self.edit('preview_delay','Immediate')
        with patch.object(gen.preview_refresh,'Timer') as timer, patch.object(wf,'generate') as build:
            self.edit('ext_length',5)
            self.edit('ext_length',6)
            self.render()
            self.assertEqual(timer.call_args.args[0], .40)
            self.assertEqual(self.c['ext_length'].value,6)
            build.assert_not_called()
            self.expire()
            self.assertEqual(build.call_count,1)
            self.assertEqual(build.call_args.args[3]['length'],6)
            self.edit('ext_length',7)
            stale=self.job.pending
            self.edit('ext_length',8)
            self.expire(stale)
            self.expire()
            self.assertEqual(build.call_count,2)
            self.assertEqual(build.call_args.args[3]['length'],8)
        gen.Finish().notify(NS())
        self.assertEqual(wf.selected(create(),'preview_delay'),'Immediate')

    def test_missing_native_notification_after_invalid_input(self):
        self.edit('preview_delay','Immediate')
        self.edit('ext_j_config',j.OUTER)
        des=MagicMock()
        root=des.rootComponent
        root.features.baseFeatures.add.return_value.bodies=[MagicMock()]
        with patch.object(gen,'design',return_value=des), patch.object(gen,'build',return_value=[MagicMock()]), \
             patch.object(gen.preview_refresh,'Timer'):
            self.render()
            self.edit('ext_j_column',99)
            self.assertFalse(gen._state['valid'])
            self.assertIn('last valid preview',self.ins.joint_note.text)
            group=root.customGraphicsGroups.add.return_value
            group.addBRepBody.assert_called_once()
            self.assertIsNone(self.job.pending)
            self.edit('ext_j_column',0)
            self.valid()
            self.cmd.doExecutePreview.side_effect=None
            self.cmd.doExecutePreview.return_value=True
            self.expire()
            self.assertIsNotNone(self.job.pending)
            self.assertFalse(self.job.waiting)
            self.cmd.doExecutePreview.side_effect=self.render
            self.expire()
            group.deleteMe.assert_called_once()
            root.bRepBodies.add.assert_called_once()
            self.assertIsNone(self.job.pending)
            self.assertNotIn('last valid',self.ins.joint_note.text)
            self.assertNotIn('pending',self.c['summary'].text)

    def test_recovery_does_not_outlive_dialog(self):
        self.edit('ext_j_config',j.OUTER)
        self.edit('ext_j_column',99)
        self.assertNotIn('last valid preview',self.ins.joint_note.text)
        self.edit('ext_j_column',0)
        self.cmd.doExecutePreview.side_effect=None
        self.cmd.doExecutePreview.return_value=False
        self.expire()
        token=self.job.pending
        self.assertIsNotNone(token)
        gen.Finish().notify(NS())
        self.expire(token)
        self.cmd.doExecutePreview.assert_called_once()

    def test_rounded_sweep_control(self):
        self.edit('ext_j_config',j.PAIR)
        self.edit('ext_j_fit',j.SWEEP)
        cfg=self.valid()
        self.assertIn('Rounded 180°',cfg['plan'].text)
        self.assertEqual(cfg['j_fit'],j.SWEEP)
        self.assertEqual(cfg['j_bottom_outer'],j.FULL)
        self.assertFalse(self.c['ext_j_length'].isVisible)



class StepCopies(unittest.TestCase):
    def setUp(self):
        self.addCleanup(output.stop_exports)
        self.source=MagicMock()
        self.temp=MagicMock()
        self.app=MagicMock(activeDocument=self.source)
        self.app.documents.add.return_value=self.temp
        self.des=self.temp.products.itemByProductType.return_value
        self.parts=[MagicMock() for _ in range(3)]
        for child in self.parts:
            child.bRepBodies.count=1
            child.occurrences.count=0
        self.des.rootComponent.occurrences.addNewComponent.side_effect=[NS(component=c) for c in self.parts]
        self.copies=[(object(), 'Part', f'{k:02d}-Part') for k in range(1,4)]

    def test_defer_until_destroy_and_isolate_each_copy(self):
        with TemporaryDirectory() as d, patch.object(output.Path,'home',return_value=Path(d)), \
             patch.object(output.core.Application,'get',return_value=self.app):
            root=NS(bRepBodies=NS(count=4),occurrences=NS(count=0))
            bodies=[NS(name='Grid',parentComponent=root) for _ in range(3)]
            manager=MagicMock()
            pending=[]
            report=output.export(NS(exportManager=manager),bodies,'STL + STEP',pending)
            self.assertEqual(len(pending),3)
            self.assertEqual(manager.createSTLExportOptions.call_count,3)
            manager.createSTEPExportOptions.assert_not_called()
            gen._state['step_job']=(pending,report,'GridForge')
            gen.Finish().notify(NS())
            self.app.documents.add.assert_not_called()
            self.app.userInterface.messageBox.assert_not_called()
            job,=output._jobs
            job.notify(NS())
            job.notify(NS())
            self.temp.close.assert_called_once_with(False)
            self.source.close.assert_not_called()
            calls=self.des.exportManager.createSTEPExportOptions.call_args_list
            self.assertEqual(len(calls),3)
            for k,(step,child) in enumerate(zip(calls,self.parts),1):
                self.assertEqual(step.args,(str(Path(report)/f'{k:02d}-Grid.step'),child))
                child.bRepBodies.add.assert_called_once_with(pending[k-1][0])
            self.assertFalse(output._jobs)
            self.app.userInterface.messageBox.assert_called_once()

    def test_partial_failure_is_reported_and_does_not_mix_parts(self):
        self.des.exportManager.execute.side_effect=[True, RuntimeError('translator'),True]
        errors=output._write_copies(self.app,self.copies)
        self.assertEqual(errors,['02-Part.step failed. translator'])
        self.assertEqual(self.des.exportManager.execute.call_count,3)
        self.temp.close.assert_called_once_with(False)
        self.source.close.assert_not_called()

    def test_refuse_to_change_source(self):
        self.app.documents.add.return_value=self.source
        self.assertTrue(output._write_copies(self.app,self.copies))
        self.source.close.assert_not_called()
        self.source.products.itemByProductType.assert_not_called()


if __name__=='__main__':
    unittest.main()
