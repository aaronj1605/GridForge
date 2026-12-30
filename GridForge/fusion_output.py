"""Orient bodies for printing and export individual files through Fusion."""
from datetime import datetime
import math
from pathlib import Path
import re

import adsk.core as core
import adsk.fusion as fusion
from .preview_refresh import Later


# Axis and quarter-turns that send the selected print direction to +Z.
_ROTATIONS = {
    '+Y': ((1, 0, 0), 1), '-Y': ((1, 0, 0), -1),
    '+X': ((0, 1, 0), -1), '-X': ((0, 1, 0), 1),
    '+Z': ((1, 0, 0), 0), '-Z': ((1, 0, 0), 2),
}


def turn(up, x, y, z):
    """Map a point into print coordinates before placing it on the bed."""
    return {
        '+Y': (x, -z, y), '-Y': (x, z, -y),
        '+X': (-z, y, x), '-X': (z, y, -x),
        '+Z': (x, y, z), '-Z': (x, -y, -z),
    }[up]


def lay(body, up, cursor=None):
    """Return the moved body, retaining Fusion's native centimeter units."""
    vec = core.Vector3D.create
    matrix = core.Matrix3D.create()
    bounds = body.boundingBox
    axis, quarter = _ROTATIONS[up]
    # Quarter-turns only permute or reverse axes, so two opposite corners suffice.
    points = [turn(up, p.x, p.y, p.z) for p in (bounds.minPoint, bounds.maxPoint)]
    x, y, z = map(min, zip(*points))
    left = bounds.minPoint.x
    if cursor is not None:
        left = max(left, cursor)
    delta = (left - x, bounds.minPoint.y - y, -z)
    if not quarter and all(abs(d) < 1e-7 for d in delta):
        return body
    if quarter:
        origin = core.Point3D.create(0, 0, 0)
        matrix.setToRotation(quarter * math.pi / 2, vec(*axis), origin)
    matrix.translation = vec(*delta)
    return _move(body,matrix)


def pivot_height(settings, index=0):
    # The pivot can be on any wall row, including when the wall grew to fit.
    return next(z for _,y,z,_,tag in settings['plan'].parts[index].probes
                if tag=='pivot bore' and abs(y)<1e-6)


def pose_channel(body, settings, angle):
    # The trimmed inner channel has a different local pivot height.
    outer, inner = settings['plan'].parts[:2]
    t = settings['thickness']
    h = pivot_height(settings)/10
    moving_h = pivot_height(settings,1)/10
    shift = (outer.x+t+settings['j_gap']-inner.x)/10
    sign=-1 if settings.get('j_direction')=='End' else 1
    rotation = math.radians(180-sign*angle)
    vec = core.Vector3D.create
    matrix = core.Matrix3D.create()
    matrix.setToRotation(rotation,vec(1,0,0),core.Point3D.create(0,0,0))
    matrix.translation = vec(shift,moving_h*math.sin(rotation),h-moving_h*math.cos(rotation))
    return _move(body,matrix)


def pose_tube(body, settings, angle, index):
    # Tubes are printed along Z. The assembly locates them along X,
    # spanning only the space between the two inner cheek surfaces.
    outer = settings['plan'].parts[0]
    tube = settings['plan'].parts[index]
    radius = 0 if index==2 else settings['j_radius']+(index-3)*settings['pitch']
    t = settings['thickness']
    h = pivot_height(settings)
    theta = math.radians(angle)
    start = settings['_placed']+outer.x+2*t+settings['j_gap']
    vec = core.Vector3D.create
    matrix = core.Matrix3D.create()
    matrix.setToRotation(math.pi/2,vec(0,1,0),core.Point3D.create(0,0,0))
    sign=-1 if settings.get('j_direction')=='End' else 1
    matrix.translation = vec(start/10,-sign*radius*math.cos(theta)/10,
                             (settings['_placed']+tube.x+h+radius*math.sin(theta))/10)
    return _move(body,matrix)


def _move(body, matrix):
    group = core.ObjectCollection.create()
    group.add(body)
    moves = body.parentComponent.features.moveFeatures
    spec = moves.createInput2(group)
    spec.defineAsFreeMove(matrix)
    feature = moves.add(spec)
    if not feature:
        raise RuntimeError("Could not orient the part.")
    return feature.bodies.item(0) if feature.bodies.count else body


def _stl(manager, body, stem):
    spec = manager.createSTLExportOptions(body, stem + '.stl')
    if hasattr(spec, 'unitType'):
        spec.unitType = fusion.DistanceUnits.MillimeterDistanceUnits
    fine = body.name.startswith(('TPU belt', 'Wrap jig'))
    spec.surfaceDeviation = .000045 if fine else .0006
    spec.normalDeviation = .045 if fine else .07
    if not manager.execute(spec):
        return 'STL export failed.'


def _isolated(component):
    return component.bRepBodies.count == 1 and not component.occurrences.count


def _step(manager, component, stem):
    if not _isolated(component):
        raise RuntimeError('Could not isolate the part for STEP.')
    spec = manager.createSTEPExportOptions(stem + '.step', component)
    if not spec or not manager.execute(spec):
        raise RuntimeError('STEP export failed.')


def export(des, bodies, fmt, pending):
    """Copy shared bodies now. Original Fusion handles can expire on command exit."""
    folder = Path.home() / 'GridForgeExports' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    folder.mkdir(parents=True, exist_ok=False)
    messages = [str(folder)]
    for index, body in enumerate(bodies, 1):
        name = re.sub('[^a-zA-Z0-9_-]+', '-', body.name)
        stem = str(folder / f'{index:02d}-{name}')
        if 'STL' in fmt:
            try:
                error = _stl(des.exportManager, body, stem)
                if error:
                    raise RuntimeError(error)
            except Exception as exc:
                messages.append(f'{index:02d} STL failed. {exc}')
        if 'STEP' in fmt:
            try:
                component = body.parentComponent
                if _isolated(component):
                    _step(des.exportManager, component, stem)
                else:
                    snapshot = fusion.TemporaryBRepManager.get().copy(body)
                    if not snapshot:
                        raise RuntimeError('Could not copy body.')
                    pending.append((snapshot, body.name, stem))
            except Exception as exc:
                messages.append(f'{index:02d} STEP failed. {exc}')
    return '\n'.join(messages)


_jobs = set()


def _write_copies(app, copies):
    """Use only a new scratch document and export one component per solid."""
    previous = app.activeDocument
    scratch = None
    errors = []
    try:
        scratch = app.documents.add(core.DocumentTypes.FusionDesignDocumentType)
        if not scratch or scratch == previous:
            scratch = None
            raise RuntimeError('Could not create a temporary design.')
        design = scratch.products.itemByProductType('DesignProductType')
        intents = getattr(fusion, 'DesignIntentTypes', None)
        if intents and design.designIntent != intents.HybridDesignIntentType:
            design.designIntent = intents.HybridDesignIntentType
        design.designType = fusion.DesignTypes.DirectDesignType
        root = design.rootComponent
        for snapshot, name, stem in copies:
            try:
                # Each fresh child is isolated even if a previous export failed.
                child = root.occurrences.addNewComponent(core.Matrix3D.create()).component
                body = child.bRepBodies.add(snapshot)
                if not body:
                    raise RuntimeError('Could not add the solid to the temporary design.')
                body.name = name
                child.name = Path(stem).name
                _step(design.exportManager, child, stem)
            except Exception as exc:
                errors.append(f'{Path(stem).name}.step failed. {exc}')
    except Exception as exc:
        errors.append(f'Could not prepare {len(copies)} STEP file(s). {exc}')
    finally:
        if scratch is not None:
            try:
                if scratch.close(False) is False:
                    raise RuntimeError('Close the temporary export design without saving.')
            except Exception as exc:
                errors.append(f'Could not close the temporary export design. {exc}')
            try:
                if previous and previous.isValid and app.activeDocument != previous:
                    previous.activate()
            except Exception as exc:
                errors.append(f'Could not reactivate the source design. {exc}')
    return errors


class _StepJob(Later):
    """Fusion document operations must occur outside the command transaction."""
    def __init__(self, copies, report, title):
        super().__init__(None, 'GridForgeStep_')
        self.copies, self.report, self.title = copies, report, title

    def finish(self, errors):
        _jobs.discard(self)
        self.dispose()
        self.copies = []
        self.app.userInterface.messageBox('\n'.join([self.report] + errors), self.title)

    def notify(self, args):
        if self not in _jobs:
            return
        _jobs.remove(self)
        try:
            errors = _write_copies(self.app, self.copies)
        except Exception as exc:
            errors = ['Deferred STEP export failed. ' + str(exc)]
        self.finish(errors)


def schedule_steps(copies, report, title):
    job = _StepJob(copies, report, title)
    _jobs.add(job)
    try:
        job.fire()
    except Exception as exc:
        job.finish(['Could not schedule STEP export. ' + str(exc)])


def stop_exports():
    for job in tuple(_jobs):
        job.finish(['GridForge stopped before STEP export could run.'])
