"""Measure real openings, tire walls, screw entrances and auto-selected pulleys."""
from collections import Counter
from math import isclose
from pathlib import Path
import sys
import unittest

from check_edges import geo, extras as ex, g, check_extras, surface, bevel, finish, save
from GridForge import bearings as b, running as run, timing

OUTPUT = None


def config(kind, **opts):
    return dict(kind=kind, pitch=12.7, thickness=3.175, bore=5.3, **opts)


def finished(part, settings, tags=()):
    raw = check_extras.build(part)
    g.inspect(part, raw.isInside)
    result = bevel(raw, part, settings, tags)
    g.inspect(part, result.isInside)
    return raw, result


class SolidChecks(unittest.TestCase):
    def test_collar_entrances(self):
        for kind, screws in ((ex.COLLAR, 1), (ex.COUPLER, 2)):
            for shape in run.SHAPES:
                for fasten in run.FASTEN:
                    with self.subTest(kind=kind, shape=shape, fasten=fasten):
                        s = config(kind, clamp_shape=shape, fasten=fasten, shaft='8 mm')
                        s['plan'] = ex.plan(kind, s)
                        part = s['plan'].parts[0]
                        raw = check_extras.build(part)
                        cfg = {k:v for k, (_,v) in finish.DIMS.items()}
                        cfg.update(side=finish.BOTH, auto=True)
                        finish.prepare(s, cfg)
                        tags = Counter(k for k, edge in finish.rim_edges(surface(raw), part, s, 0, 0, cfg))
                        captive = fasten == run.FASTEN[1]
                        self.assertEqual(tags['holes'], screws if captive else 2*screws)
                        self.assertEqual(tags['pockets'], 6*screws if captive else 0)
                        obj = bevel(raw, part, s, ['holes','bore'])
                        g.inspect(part, obj.isInside)
                        if shape == run.SHAPES[2] and captive and kind == ex.COLLAR:
                            save(obj, OUTPUT, 'Collar-8mm-captive')

    def test_bearing_plate(self):
        for vertical in (False, True):
            for policy, count in ((b.SPLIT, 8), (b.LONGEST, 4), (b.REMOVE, 0)):
                with self.subTest(vertical=vertical, policy=policy):
                    cols, rows, x, y = (4,7,25.60,44.45) if vertical else (7,4,44.45,25.60)
                    s = dict(geo.DEFAULTS, kind=geo.PLATE, columns=cols, rows=rows,
                             plate_pattern=geo.SLOT_ONLY, slot_axis=geo.VERTICAL if vertical else geo.HORIZONTAL)
                    entry = dict(place=b.OFFSET, x=x, y=y, corner=b.CORNERS[0], seat='608')
                    s['plan'] = b.plate(s, [entry], policy=policy)
                    part = s['plan'].parts[0]
                    raw, obj = finished(part, s, ['slots'] if count else [])
                    for shape in (raw, obj):
                        base = next(face for face in shape.Faces() if face.geomType()=='PLANE'
                                    and face.normalAt().z<-.999 and abs(face.Center().z)<1e-5)
                        self.assertEqual(len(base.innerWires())-1, count)
                        if policy == b.SPLIT:
                            edge = 'xmax' if vertical else 'ymax'
                            first = [w for w in base.innerWires() if getattr(w.BoundingBox(), edge) < 12.7]
                            self.assertEqual(len(first), 2)
                            actual = first[0].distance(first[1])
                            self.assertAlmostEqual(actual, 2.15 if shape is raw else 1.35, places=5)
                    self.assertIn(f'{count} slots from 4', s['plan'].text)
                    if policy == b.SPLIT and not vertical:
                        save(obj, OUTPUT, 'Plate-7x4-608-slots')

    def test_smooth_tire(self):
        for adjustment in (-.4,.1,1.,2.):
            with self.subTest(adjustment=adjustment):
                s = config(ex.WHEEL, make_wheel=False, make_tire=True, tread=1.35, tyre_fit=adjustment)
                s['plan'] = ex.plan(ex.WHEEL, s)
                raw, obj = finished(s['plan'].parts[0],s)
                radii = sorted(f._geomAdaptor().Radius() for f in obj.Faces() if f.geomType()=='CYLINDER')
                self.assertAlmostEqual(radii[0],25.4+adjustment/2)
                self.assertAlmostEqual(radii[-1]-radii[0],1.35)
                if adjustment == .1:
                    save(obj, OUTPUT, 'Tire-wall-1.35mm')

    def test_timing_match(self):
        s = config(ex.GT2, gt_make=timing.PAIR, gt_method=timing.MATCH, gt_spaces=3,
                   circles=1, circle_target='Driven')
        plan = s['plan'] = timing.plan(s)
        self.assertEqual(plan.counts, [33,66])
        for i, part in enumerate(plan.parts):
            raw, obj = finished(part, s, ['holes'] if i else [])
            self.assertTrue(isclose(raw.Volume(), timing.expected_volume(part), rel_tol=2e-6))
            self.assertEqual(sum(len(op.loops) for op in part.ops if op.label=='Mounting circles'), 4*i)
            save(obj, OUTPUT, 'GT2-'+str(plan.counts[i])+'T')


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--export':
        OUTPUT = Path(sys.argv[2])
        del sys.argv[1:3]
    unittest.main(verbosity=2)
