"""Fusion add-in entry point. Loaded by Scripts and Add-Ins, not system Python."""
import os
import traceback
import adsk.core as core
import adsk.fusion as fusion
from . import bearings as brg, guidance, preview_refresh, standards as std, session_ui
from . import defaults_ui as defaults, menus
from . import extras, workflow as wf
from . import fusion_build, part_settings, part_dialog

_state = {}

ID = 'GridForge_Create_' + std.VERSION.replace('.', '_')
TITLE = std.TITLE
_global = []
_live = []


def design():
    des = fusion.Design.cast(core.Application.get().activeProduct)
    if not des:
        raise ValueError('Open a design in the Design workspace.')
    types = getattr(fusion, 'DesignIntentTypes', None)
    if types and getattr(des, 'designIntent', None) == types.AssemblyDesignIntentType:
        raise ValueError('Open a Part or Hybrid design to create solids.')
    if des.designType != fusion.DesignTypes.ParametricDesignType:
        raise ValueError('Use a new parametric design or turn on Capture Design History.')
    if des.activeComponent != des.rootComponent:
        raise ValueError('Activate the top level of your design first.')
    return des


def build(settings):
    return fusion_build.build(design(), settings)


def values(ins, update=False, active=None):
    return part_settings.read(ins, _state, update, active)


_CHANNEL_LENGTHS = ('ext_length', 'ext_j_length')
_CHANNEL_SPIN_PAUSE = .40


def _changed_length(ins):
    """Compare the displayed integer to the last processed edit, never count clicks."""
    if _state.get('shown_kind') in extras.frames.hinge.PROFILES:
        for key in _CHANNEL_LENGTHS:
            if ins.fields[key].sent and key in ins.last_numbers and not ins.unchanged_number(key):
                return key
    return None


def refresh(ins, *, length_key=None):
    """One pass through layout and validation for each accepted edit."""
    # Channel length does not determine which controls are visible. Do not
    # rebuild the table or read hundreds of unrelated inputs on each arrow.
    short = (length_key in _CHANNEL_LENGTHS and _state.get('valid')
             and _state.get('shown_kind') in extras.frames.hinge.PROFILES
             and _state.get('channel_fields') and not _state.get('preview_failed')
             and ins.fields[length_key].sent)
    if short:
        length = ins.fields[length_key].value
    for key in ('clear_preview', 'preview_failed', 'before_failure', 'input_error'):
        _state.pop(key, None)
    _state.update(valid=False, fix={}, size_fix={}, hold_preview=None, pivot_note='', pivot_error='')
    wf.visible(ins.itemById('apply_fix'), False)
    error = ''
    try:
        if short:
            kind, mounted, active = _state['channel_fields']
        else:
            kind, mounted, active = part_dialog.arrange(ins, _state)
            _state['channel_fields'] = ((kind, mounted, active)
                                        if kind in extras.frames.hinge.PROFILES else None)
        settings = values(ins, not short, active)
        note = part_dialog.show_settings(ins, _state, kind, mounted, settings)
        _state['valid'] = True
    except (ValueError, RuntimeError, TypeError) as exc:
        error = str(exc)
        note = part_dialog.show_error(ins, _state, exc)
    cache = _state.get('preview_solids')
    if cache is not None:
        if _state.get('hold_preview'):
            # Invalid inputs can suppress executePreview altogether. Create
            # graphics here and only describe a previous part if it is visible.
            try:
                shown = cache.overlay(design())
            except (RuntimeError, ValueError, AttributeError):
                shown = False
            if not shown:
                part_dialog.pivot_error(ins, _state, _state['pivot_error'])
        elif not _state['valid'] or not _preview_enabled(ins):
            cache.hide_overlay()
    if short and _state['valid']:
        ins.last_numbers[length_key] = length
        ins.pivot_feedback(_state.get('pivot_note', ''))
    else:
        ins.sync(wf.selected(ins, 'kind'), _state, error)
    ins.itemById('summary').text = note


def _preview_enabled(ins):
    return ins.itemById('preview').value and wf.selected(ins, 'kind') != defaults.GENERAL


def preview_ready():
    ins = _state.get('root_inputs')
    if ins is None or _state.get('busy') or not _preview_enabled(ins):
        return False
    if _state.get('clear_preview') or _state.get('hold_preview'):
        return True
    # Some table edits reach the control without a separate child event.
    # Give a late value its own delay and validate it like a normal edit.
    key = _changed_length(ins)
    if key and not _state.get('input_error'):
        _change_channel_length(ins, key)
        return False
    if not _state.get('valid'):
        return False
    values(ins)
    return True


def _wheel_outputs(ins):
    return tuple(ins.itemById('ext_' + key).value for key in wf.OUTPUT_SWITCHES)


_IMMEDIATE = {None, 'preview', 'retry_view', 'kind', 'part_family', 'channel_type', 'recall', 'revision'}
_WAITING = 'Preview pending. '


def _clear_wait(ins):
    summary = ins.itemById('summary')
    if summary.text.startswith(_WAITING):
        summary.text = summary.text[len(_WAITING):]


def _report_preview(ins, message):
    _clear_wait(ins)
    wf.status(ins, message)


def request_preview(ins, edited=None, *, recovery=False):
    job = _state.get('preview_job')
    if job is None:
        return
    job.cancel()
    if not _preview_enabled(ins) or not _state.get('valid'):
        return
    if wf.selected(ins, 'kind') == extras.WHEEL and not any(_wheel_outputs(ins)):
        return
    # Initial views, explicit requests and switching parts bypass the timer.
    delay = 0
    if edited not in _IMMEDIATE:
        delay = session_ui.PREVIEW_DELAYS[wf.selected(ins, 'preview_delay')]
        # Let Fusion process button-up before a costly build. Keep every
        # genuine input change and coalesce only the geometry work.
        if not delay and ins.numeric.get(edited) is False:
            delay = (_CHANNEL_SPIN_PAUSE if edited in _CHANNEL_LENGTHS and
                     _state.get('shown_kind') in extras.frames.hinge.PROFILES else .25)
    job.request(delay, recover=recovery)
    if job.waiting:
        summary = ins.itemById('summary')
        summary.text = _WAITING + summary.text


class Activate(core.CommandEventHandler):
    def notify(self, args):
        job = _state.get('preview_job')
        if job is not None and job.first:
            job.first = False
            if not job.waiting:
                request_preview(_state['root_inputs'])


def close_preview():
    if _state.get('preview_solids'):
        _state['preview_solids'].clear()
    for name in ('preview_job', 'dialog_fit'):
        job = _state.pop(name, None)
        if job is not None:
            job.dispose()


def fit_dialog():
    job = _state.get('dialog_fit')
    if job is not None:
        job.request()


_BUTTONS = frozenset(session_ui.ACTIONS) | frozenset(defaults.ACTIONS) | {'copy_bearing'}
_NEW_OUTPUT = frozenset({
    'kind', 'ext_j_config', 'ext_j_inner', 'ext_j_wall', 'revision', 'recall',
    'reset_part', 'reset_ui_basic'
})


def _button_action(ins, key):
    """Run a momentary action once. Return any message for the next valid layout."""
    if key == 'copy_circle':
        return session_ui.copy_pattern(ins, _state)
    if key == 'copy_bearing':
        holder = _state.get('rows_by_kind', {}).get(extras.FLANGE)
        return wf.copy_bearing(ins, holder)
    if key == 'reset_part':
        session_ui.reset(ins, _state)
    elif key == 'apply_fix':
        session_ui.correct(ins, _state)
    elif key == 'retry_view' and not _state.get('hold_preview'):
        _state['preview_solids'].clear()


def _edit(ins, key, control):
    if key in ('part_family', 'channel_type'):
        part_dialog.select_family(ins)
        key = 'kind'
    if key in _NEW_OUTPUT:
        _state['preview_solids'].clear()
    if key.startswith('reset_ui_'):
        ins.reset(key[len('reset_ui_'):], _state)
        ins.last_edit = None
        return

    ins.last_edit = key
    if key == 'kind' and wf.selected(ins, 'kind') == defaults.GENERAL:
        wf.child(ins, 'settings').itemById('supersede').value = False
    if key == 'preview':
        _state.pop('view_fitted', None)
        try:
            session_ui.remember_preview(control.value)
        except OSError as exc:
            core.Application.get().log('Preview preference. ' + str(exc))

    message = None
    if key in session_ui.ACTIONS or key == 'copy_bearing':
        message = _button_action(ins, key)
        _state.pop('view_fitted', None)
    session_ui.edit_special(ins, key, _state)
    session_ui.switch(ins, _state, key)
    if key in ('revision', 'recall'):
        defaults.orientation.remember(ins, _state, _state.get('shown_kind'))
    wf.control(ins, _state, key)
    return defaults.change(ins, _state, key) or message


def _change_channel_length(ins, key):
    # The live input remains authoritative, including edits delivered while
    # the earlier callback is still handling a change.
    if _state.get('busy'):
        return
    _state['busy'] = True
    try:
        _apply_change(ins, key, ins.fields[key].native)
    except Exception as exc:
        _input_failed(ins, exc)
    finally:
        _state['busy'] = False
        if not _state.get('valid'):
            fit_dialog()


def _apply_change(ins, key, control):
    if key == 'preview_delay':
        label = wf.selected(ins, key)
        try:
            session_ui.remember_delay(label)
        except OSError as exc:
            core.Application.get().log('Preview delay preference. ' + str(exc))
        # Only reschedule a genuine pending edit. A preference alone needs no build.
        job = _state.get('preview_job')
        if job and job.waiting:
            job.request(session_ui.PREVIEW_DELAYS[label])
            if not job.waiting:
                _clear_wait(ins)
        return
    if key == 'save_defaults':
        refresh(ins)
        if _state['valid']:
            defaults.save(ins, _state)
            wf.status(ins, 'Defaults saved. Choose a part to continue.')
        return
    recovery = bool(_state.get('pivot_error'))
    try:
        message = _edit(ins, key, control)
    except ValueError as exc:
        if key not in ('copy_circle', 'copy_bearing'):
            raise
        prefix = 'Could not copy mounting holes. ' if key == 'copy_bearing' else ''
        wf.status(ins, prefix + str(exc))
        return
    if key in _CHANNEL_LENGTHS and _state.get('shown_kind') in extras.frames.hinge.PROFILES:
        refresh(ins, length_key=key)
    else:
        refresh(ins)
    if message and _state['valid']:
        wf.status(ins, message)
    request_preview(ins, key, recovery=recovery)


def _input_failed(ins, exc):
    _state['preview_solids'].hide_overlay()
    _state.update(valid=False, fix={}, hold_preview=None, input_error=True, pivot_error='')
    job = _state.get('preview_job')
    if job is not None:
        job.cancel()
    message = 'Check inputs. ' + str(exc)
    wf.visible(ins.itemById('apply_fix'), False)
    ins.pivot_feedback(message if ins.panels['joint'].isVisible else '')
    wf.status(ins, message)
    ins.itemById('summary').text = message
    core.Application.get().log(traceback.format_exc())


class Changed(core.InputChangedEventHandler):
    def notify(self, args):
        # A grouped control may supply only its siblings in args.inputs.
        ins = _state.get('root_inputs')
        if ins is None or _state.get('busy'):
            return
        control = args.input
        key = control.id
        if key == 'ui_pivot_apply':
            key = 'apply_fix'
        elif key == 'ui_row_ext_length':
            changed = _changed_length(ins)
            if changed:
                _change_channel_length(ins, changed)
            return
        elif key.startswith('ui_'):
            # Section toggles affect layout. Table and caption events do not.
            if key[3:] in ins.panels:
                fit_dialog()
            return
        if key in ins.read_only:
            return
        if not _state.get('input_error') and ins.unchanged_number(key):
            return
        button = key in _BUTTONS or key.startswith('reset_ui_')
        if button and not control.value:
            return
        # A size change can disturb a pressed arrow. Resize only if a
        # numeric edit changes the actual set of visible controls.
        spinner = ins.numeric.get(key) is False
        layout = tuple(field.sent for field in ins.fields.values()) if spinner else None
        _state['busy'] = True
        try:
            if button:
                control.value = False
            _apply_change(ins, key, control)
        except Exception as exc:
            _input_failed(ins, exc)
        finally:
            _state['busy'] = False
            if not spinner or not _state.get('valid') or layout != tuple(field.sent for field in ins.fields.values()):
                fit_dialog()


def _checked_settings(ins):
    """Validation and OK must use current inputs, never a held preview."""
    if _state.get('input_error') or _state.get('hold_preview'):
        raise ValueError(_state.get('pivot_error') or 'Correct the inputs before generating a part.')
    return values(ins)


class Validate(core.ValidateInputsEventHandler):
    def notify(self, args):
        ins = _state.get('root_inputs') or args.inputs
        try:
            _checked_settings(ins)
            args.areInputsValid = True
        except Exception as exc:
            args.areInputsValid = False
            # Only show a new message for errors discovered outside inputChanged.
            if not _state.get('busy') and _state.get('valid'):
                try:
                    shown = ins.itemById('wheel_result').isVisible
                    wf.status(ins, 'OK and preview paused. ' + str(exc))
                    if not shown:
                        fit_dialog()
                except (AttributeError, RuntimeError):
                    core.Application.get().log(traceback.format_exc())


def _fit_view(preview=False):
    try:
        view = core.Application.get().activeViewport
        camera = view.camera
        camera.isFitView = True
        if preview:
            camera.isSmoothTransition = False
        view.camera = camera
        if preview:
            _state['view_fitted'] = True
    except (RuntimeError, AttributeError, TypeError) as exc:
        core.Application.get().log('Could not fit the camera. ' + str(exc))


def _restore_preview(ins):
    scope = _state.get('hold_preview')
    if not scope:
        return
    if wf.pivot_scope(ins) == scope and _state['preview_solids'].overlay(design()):
        return
    part_dialog.pivot_error(ins, _state, _state['pivot_error'])
    ins.pivot_feedback(_state['pivot_note'], _state.get('fix'))


def _build_preview(ins):
    _state['preview_solids'].hide_overlay()
    settings = values(ins)
    before = len(settings.get('_notes', []))
    wf.generate(ins, design(), _state, settings, build, True)
    part_dialog.preview_success(ins, _state, settings, before)
    if settings['kind'] == extras.WHEEL:
        outputs = _wheel_outputs(ins)
        if outputs != _state.get('last_outputs'):
            _state.pop('view_fitted', None)
        _state['last_outputs'] = outputs
    if not _state.get('view_fitted'):
        _fit_view(preview=True)


class Preview(core.CommandEventHandler):
    def notify(self, args):
        ins = _state.get('root_inputs') or args.command.commandInputs
        job = _state.get('preview_job')
        args.isValidResult = False
        if job is not None:
            job.first = False
            if not job.waiting:
                job.cancel()
        if not _preview_enabled(ins):
            return
        # An empty transaction clears an incomplete preview without touching
        # the user's existing bodies or repeating a failed operation.
        if _state.pop('clear_preview', False):
            return
        try:
            # Fusion can send executePreview immediately on every spinner click.
            # Leave the timer armed and display only a cached temporary copy.
            if job is not None and job.waiting:
                cache = _state['preview_solids']
                if not cache.overlay(design()):
                    cache.show_previous(design())
                return
            _clear_wait(ins)
            if _state.get('valid'):
                _build_preview(ins)
            else:
                _restore_preview(ins)
        except Exception as exc:
            _clear_wait(ins)
            part_dialog.preview_failure(ins, _state, exc)
            _state['clear_preview'] = True
            if job is not None:
                job.request()
            fit_dialog()
            core.Application.get().log(traceback.format_exc())


class Execute(core.CommandEventHandler):
    def notify(self, args):
        try:
            ins = _state.get('root_inputs') or args.command.commandInputs
            job = _state.get('preview_job')
            if job is not None:
                job.cancel()
            settings = _checked_settings(ins)
            _state['preview_solids'].hide_overlay()
            if settings['kind'] == defaults.GENERAL:
                defaults.save(ins, _state)
                return
            wf.generate(ins, design(), _state, settings, build)
            _fit_view()
        except Exception as exc:
            core.Application.get().log(traceback.format_exc())
            _state.pop('step_job', None)
            args.executeFailed = True
            args.executeFailedMessage = TITLE + ': ' + str(exc)


def _close_dialog():
    close_preview()
    _state.clear()
    _live.clear()


class Finish(core.CommandEventHandler):
    def notify(self, args):
        pending = _state.pop('step_job', None)
        _close_dialog()
        if pending:
            wf.fusion_output.schedule_steps(*pending)


def choices(ins, key, label, items):
    dd = ins.addDropDownCommandInput(key, label, core.DropDownStyles.TextListDropDownStyle)
    for i, item in enumerate(items):
        dd.listItems.add(brg.choice_label(key, item), i == 0)


def _attach_events(command, ins):
    if hasattr(command, 'isOKButtonVisible'):
        command.isOKButtonVisible = True
    fit = _state['dialog_fit'] = preview_refresh.DialogFit(command)
    fit.apply()
    _state['preview_job'] = preview_refresh.IdlePreview(
        command, preview_ready, lambda message: _report_preview(ins, message)
    )
    for event, handler in (
        (command.activate, Activate()),
        (command.execute, Execute()),
        (command.executePreview, Preview()),
        (command.inputChanged, Changed()),
        (command.validateInputs, Validate()),
        (command.destroy, Finish()),
    ):
        if event.add(handler) is False:
            raise RuntimeError(f'Could not attach the {type(handler).__name__} handler.')
        _live.append(handler)


class Create(core.CommandCreatedEventHandler):
    def notify(self, args):
        _close_dialog()
        try:
            command = args.command
            ins = menus.Form(command.commandInputs)
            part_dialog.create_controls(ins, choices, _state, design())
            guidance.install(ins)
            ins.finish()
            defaults.init(ins, _state)
            wf.control(ins, _state)
            refresh(ins)
            _attach_events(command, ins)
            # A restored single-output command may open without inputChanged.
            request_preview(ins)
        except Exception:
            _close_dialog()
            core.Application.get().userInterface.messageBox(traceback.format_exc(), TITLE)


def panel(ui):
    return ui.workspaces.itemById('FusionSolidEnvironment').toolbarPanels.itemById('SolidCreatePanel')


def run(context):
    ui = core.Application.get().userInterface
    try:
        target = panel(ui)
        if not target:
            raise RuntimeError('Open Design > Solid before starting the add-in.')
        if _global:
            return
        definition = ui.commandDefinitions.itemById(ID)
        if definition:
            raise RuntimeError(f"Version {std.VERSION} is already loaded. Stop the duplicate in Scripts and Add-Ins.")
        folder = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'resources')
        definition = ui.commandDefinitions.addButtonDefinition(
            ID, TITLE, 'Create grid hardware, brackets, gears and drivetrain accessories.', folder)
        created = Create()
        definition.commandCreated.add(created)
        _global.append(created)
        if not target.controls.itemById(ID):
            target.controls.addCommand(definition)
    except Exception:
        ui.messageBox(traceback.format_exc(), TITLE)


def stop(context):
    _close_dialog()
    wf.fusion_output.stop_exports()
    if not _global:
        return
    ui = core.Application.get().userInterface
    try:
        target = panel(ui)
        control = target.controls.itemById(ID) if target else None
        if control:
            control.deleteMe()
        definition = ui.commandDefinitions.itemById(ID)
        if definition:
            definition.deleteMe()
    finally:
        _global.clear()
