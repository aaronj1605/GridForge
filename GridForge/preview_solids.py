"""Show the last finished preview again when nothing about the part has changed.

Fusion discards the preview and asks for another one after every dialog event,
including opening or closing a section. OK never uses these copies.
"""
import adsk.core as core
import adsk.fusion as fusion

from .plan_cache import _key


class PreviewSolids:
    """One finished preview per dialog, held as temporary bodies outside the design."""
    def __init__(self):
        self._overlay = None
        self.clear()

    def hide_overlay(self):
        group, self._overlay = self._overlay, None
        if group is not None:
            try:
                if group.isValid:
                    group.deleteMe()
            except (AttributeError, RuntimeError) as exc:
                core.Application.get().log('Preview graphics cleanup. ' + str(exc))

    def overlay(self, des):
        """A display-only copy survives the rollback of a native preview."""
        if not self._bodies:
            return False
        try:
            if self._overlay is not None and self._overlay.isValid:
                return True
            group = self._overlay = des.rootComponent.customGraphicsGroups.add()
            group.isSelectable = False
            for body, _ in self._bodies:
                if not group.addBRepBody(body):
                    raise RuntimeError('Incomplete preview graphics.')
            return True
        except (AttributeError, RuntimeError, TypeError) as exc:
            self.hide_overlay()
            core.Application.get().log('Preview graphics unavailable. ' + str(exc))
            return False

    def clear(self):
        self.hide_overlay()
        self._last = None
        self._scope = None
        self._bodies = []
        self._notes = []

    @staticmethod
    def key(settings, copies):
        """Everything the builder reads. Names starting with _ hold build results."""
        try:
            return _key((copies, {k: v for k, v in settings.items() if not k.startswith('_')}))
        except TypeError:
            # An unfamiliar value cannot be compared safely. Model the part.
            return None

    def can_restore(self, scope):
        return bool(scope and self._bodies and self._scope == scope)

    def show_previous(self, des):
        """Reuse the last display while waiting, without changing its cache key."""
        return self.show(des, {}, self._last)

    def keep(self, key, bodies, notes, scope=None):
        """Copy a preview that was just modeled. Without a copy the next one is modeled again."""
        self.clear()
        if key is None or not bodies:
            return
        try:
            tool = fusion.TemporaryBRepManager.get()
            copies = [(tool.copy(body), body.name) for body in bodies]
        except (AttributeError, RuntimeError, TypeError) as exc:
            core.Application.get().log('Preview not kept. ' + str(exc))
            return
        if all(body for body, _ in copies):
            self._last, self._bodies, self._notes = key, copies, list(notes)
            self._scope = scope

    def show(self, des, settings, key):
        """Return True once the kept bodies are in the design, False if it must be modeled."""
        if key is None or key != self._last:
            return False
        # Component previews use an identity transform, so root coordinates match.
        root = des.rootComponent
        base = None
        try:
            base = root.features.baseFeatures.add()
            if not base or base.startEdit() is False:
                raise RuntimeError('Could not start the temporary preview.')
            try:
                for body, _ in self._bodies:
                    if not root.bRepBodies.add(body, base):
                        raise RuntimeError('Could not add a body.')
            finally:
                if base.finishEdit() is False:
                    raise RuntimeError('Could not finish the temporary preview.')
            # Fusion resets names given before finishEdit.
            result = list(base.bodies)
            if len(result) != len(self._bodies):
                raise RuntimeError('Incomplete temporary preview.')
            for body, (_, name) in zip(result, self._bodies):
                body.name = name
        except (AttributeError, RuntimeError, TypeError) as exc:
            core.Application.get().log('Preview copy failed. Modeling the part again. ' + str(exc))
            self.clear()
            # A failed cleanup must go through the normal preview rollback.
            # Never build a second set on top of a partial preview.
            if base and base.deleteMe() is False:
                raise RuntimeError('Could not clear the incomplete preview.') from exc
            return False
        settings.setdefault('_notes', []).extend(self._notes)
        return True
