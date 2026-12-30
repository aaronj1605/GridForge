"""Sample the generated spur-gear faces over a repeating tooth pitch."""
from math import isclose

from gear_solid import cq, g, wire


def check(driver, mate):
    plan = g.plan(dict(kind=g.PAIR, driver=driver, mate=mate, layout=g.MESH))
    left, right = plan.parts
    assert plan.counts == [driver, mate]
    assert isclose(right.x - left.x, plan.module * (driver + mate) / 2)

    # Each tooth has the same profile. Use the generated arcs and placement
    # directly so an incorrect initial phase or spacing fails this check.
    faces = [cq.Face.makeFromWires(wire(part.ops[0].loops[0])) for part in plan.parts]

    def placed(i, step):
        part = plan.parts[i]
        angle = step * 360 / plan.counts[i]
        return faces[i].rotate((0, 0, 0), (0, 0, 1), angle).translate((part.x, part.y, 0))

    distances = [placed(0, i / 8).distance(placed(1, -i / 8)) for i in range(9)]
    # Nominal backlash is 0.20 mm. Check for both interference and excessive separation.
    assert min(distances) > .04 and max(distances) < .15, (driver, mate, distances)
    assert isclose(distances[0], distances[-1], abs_tol=1e-6)
    assert placed(0, 0).distance(placed(1, .5)) < 1e-6, 'Half-tooth error missed'
    print(f'{driver}T/{mate}T, 9 samples, clearance {min(distances):.5f} to {max(distances):.5f} mm', flush=True)


if __name__ == '__main__':
    for counts in ((20, 20), (20, 40), (24, 41)):
        check(*counts)
