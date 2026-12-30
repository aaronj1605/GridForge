"""Read and replace a profile book without discarding unreadable presets."""
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def _read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate entry {key!r}.')
        obj[key] = value
    return obj


def _validate(book):
    if not isinstance(book, dict):
        raise ValueError('Expected a collection of named presets.')
    for label, profile in book.items():
        if not label.strip() or not isinstance(profile, dict):
            raise ValueError(f'Invalid preset {label!r}.')
        kind = profile.get('kind')
        if not isinstance(kind, str) or not kind.strip():
            raise ValueError(f'Preset {label!r} is missing the part type.')
        for key, value in profile.items():
            if not isinstance(value, (str, bool, float, int)) or (
                    isinstance(value, float) and not math.isfinite(value)):
                raise ValueError(f'Invalid setting {key!r} in preset {label!r}.')


def load(path):
    source = _read(path)
    book = {} if source is None else json.loads(source, object_pairs_hook=_unique)
    _validate(book)
    return book, source


def _unchanged(path, source):
    if _read(path) != source:
        raise ValueError(f'{path} changed while this dialog was open. '
                         'Reopen GridForge to reload the presets.')


def save(path, book, source):
    """Write beside the original, then replace only after a second content check."""
    _validate(book)
    content = json.dumps(book, allow_nan=False, indent=2).encode('utf-8')
    _unchanged(path, source)
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix='pending-', delete=False) as temp:
            pending = Path(temp.name)
            temp.write(content)
            temp.flush()
            os.fsync(temp.fileno())
        _unchanged(path, source)
        os.replace(pending, path)
        pending = None
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
    return content


def check_fields(book, defaults):
    """Check known field types and leave older, unrecognized keys alone."""
    for label, record in book.items():
        for key, value in record.items():
            if key not in defaults:
                continue
            # Older timing presets stored this checkbox as a dropdown.
            if key == 'ext_gt_wrap' and value in ('Yes', 'No'):
                continue
            expected = type(defaults[key])
            if expected is float and type(value) is int:
                continue
            if type(value) is not expected:
                raise ValueError(f'Check {key!r} in preset {label!r}.')
