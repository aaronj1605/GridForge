"""One calculated plan per dialog. No Fusion handles, bodies or callbacks."""


def _key(value):
    if isinstance(value, dict):
        return tuple((key, _key(v)) for key, v in sorted(value.items()))
    if isinstance(value, (list, tuple)):
        return tuple(_key(v) for v in value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return (type(value), value)
    raise TypeError('Only plain dimensions and options belong in a plan key.')


class PlanCache:
    def __init__(self):
        self._last = None
        self._plan = None

    def get(self, family, options, calculate):
        """Call after reading current inputs. Only a successful plan replaces the last."""
        key = family, _key(options)
        if key != self._last:
            self._plan = calculate()
            self._last = key
        return self._plan
