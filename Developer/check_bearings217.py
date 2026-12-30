"""Check the displayed dimensions, stored codes and size of each bearing cut."""
import unittest
from check_dialog import gen, wf, extras as e, geo, g
import check_options213 as old
from GridForge import bearings as b, timing as t


LABELS={
    '625':'625 (5 ID × 16 OD × 5 W)',
    '626':'626 (6 ID × 19 OD × 6 W)',
    '678ZZ':'678ZZ (8 ID × 12 OD × 3.5 W)',
    '688ZZ':'688ZZ (8 ID × 16 OD × 5 W)',
    '608':'608 (8 ID × 22 OD × 7 W)',
    '6000':'6000 (10 ID × 26 OD × 8 W)',
    '6001':'6001 (12 ID × 28 OD × 8 W)',
}
NEW={'678ZZ':(12,3.5),'688ZZ':(16,5)}


class BearingMenus(unittest.TestCase):
    setUp=old.Cases.setUp
    edit=old.Cases.edit
    valid=old.Cases.valid

    def test_all_labels_and_defaults(self):
        fields=['gear_bearing','ext_gt_brg','ext_seat']+[f'b{i}_seat' for i in range(1,b.MAX_COUNT+1)]
        for key in fields:
            obj=self.c[key]
            choices=[obj.listItems.item(i).name for i in range(obj.listItems.count)]
            self.assertCountEqual(choices,[*LABELS.values(),'Custom'],key)
            self.assertEqual(choices[-1],'Custom')
            self.assertEqual(obj.selectedItem.name,LABELS['608' if key.startswith('b') else '625'])
            for code,label in LABELS.items():
                gen.session_ui.select(obj,code)
                self.assertEqual(obj.selectedItem.name,label)
                self.assertEqual(wf.snapshot(self.ins)[key],code)
        self.assertEqual(b.choice_label('recall','608'),'608')
        self.assertEqual(b.choice_value('recall',LABELS['608']),LABELS['608'])

    def check_seats(self,*codes):
        plan=self.valid()['plan']
        seats=[op for op in plan.parts[0].ops if op.label in ('Seat','Bearing seat')]
        self.assertEqual(len(seats),len(codes))
        for op,code in zip(seats,codes):
            od,width=NEW[code]
            self.assertAlmostEqual(op.depth,width)
            self.assertAlmostEqual(2*op.loops[0].radius,od+.15)

    def test_mixed_plate(self):
        self.edit('kind',geo.PLATE)
        self.edit('columns',9)
        self.edit('rows',5)
        self.edit('include_mounts',True)
        self.edit('bearing_count',2)
        self.edit('b1_seat',LABELS['678ZZ'])
        self.check_seats('678ZZ','678ZZ')
        self.edit('bearing_shared',False)
        self.edit('b2_seat',LABELS['688ZZ'])
        self.check_seats('678ZZ','688ZZ')
        self.edit('kind',e.FLANGE)
        self.edit('ext_seat','688ZZ')
        self.edit('kind',geo.PLATE)
        self.check_seats('678ZZ','688ZZ')
        self.edit('kind',e.FLANGE)
        self.check_seats('688ZZ')

    def test_all_part_families(self):
        for part,control,setup in [
            (e.FLANGE,'ext_seat',{}),
            (e.PULLEY,'ext_seat',dict(ext_pulley_center=t.SEAT)),
            (e.PLATE,'ext_seat',dict(stock=1.,ext_disk_rows=0,ext_pulley_center=t.SEAT)),
            (e.WHEEL,'ext_seat',dict(ext_disk_rows=0,ext_pulley_center=t.SEAT,ext_make_tire=False)),
            (e.GT2,'ext_gt_brg',dict(ext_gt_make=t.ONE,ext_gt_a='48',ext_gt_bore=t.SEAT)),
            (g.PART,'gear_bearing',dict(gear_kind=g.SINGLE,gear_face=.9,gear_center=g.SEAT)),
            (e.GUSSET,'b1_seat',dict(ext_span=6,include_mounts=True)),
        ]:
            with self.subTest(part=part):
                self.edit('kind',part)
                for key,value in setup.items():self.edit(key,value)
                self.assertTrue(self.c[control].isVisible)
                for code in NEW:
                    self.edit(control,LABELS[code])
                    self.check_seats(code)
                    self.assertEqual(wf.snapshot(self.ins)[control],code)

    def test_legacy_and_custom(self):
        cfg=dict(wf.snapshot(self.ins),kind=e.FLANGE,_recipe_version=216,ext_seat='608',
                 gear_bearing='6001',ext_gt_brg='626',b1_seat='625')
        wf.restore(self.ins,cfg,True)
        gen.refresh(self.ins)
        self.assertEqual(self.valid()['seat'],'608')
        for key in ('ext_seat','gear_bearing','ext_gt_brg','b1_seat'):
            self.assertEqual(self.c[key].selectedItem.name,LABELS[cfg[key]])
        self.edit('ext_seat','Custom')
        self.assertTrue(self.c['ext_bearing_width'].isVisible)
        self.edit('ext_bearing_width',.415)
        self.assertAlmostEqual(self.valid()['bearing_width'],4.15)
        self.edit('ext_seat',LABELS['678ZZ'])
        self.assertFalse(self.c['ext_bearing_width'].isVisible)
        self.check_seats('678ZZ')
        self.edit('ext_seat_fit',0.)
        entry=self.valid()['plan'].parts[0]
        cut=next(op for op in entry.ops if op.label=='Seat')
        self.assertAlmostEqual(cut.loops[0].radius,6.)


if __name__=='__main__':
    unittest.main()
