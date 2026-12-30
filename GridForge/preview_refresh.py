"""Work that must wait until Fusion has finished handling the current event."""
from threading import Timer
from uuid import uuid4
import adsk.core as core

WIDTH=535
HEIGHT=620

class Later(core.CustomEventHandler):
    """One custom event, registered on first use and removed with the dialog."""
    def __init__(self,command,prefix):
        super().__init__()
        self.command=command
        self.app=core.Application.get()
        self.name=prefix+uuid4().hex
        self.event=None

    def _unregister(self):
        if self.event is not None:
            try:
                self.app.unregisterCustomEvent(self.name)
            except (AttributeError,RuntimeError):
                pass
            self.event=None

    def dispose(self):
        self._unregister()
        self.command=None

    def _register(self):
        if self.event is None:
            self.event=self.app.registerCustomEvent(self.name)
            if not self.event:raise RuntimeError('Could not register event.')
            if self.event.add(self) is False:raise RuntimeError('Could not attach event.')

    def fire(self,info=''):
        self._register()
        # Do not test the result. Fusion 2707 returns False for events it delivers.
        self.app.fireCustomEvent(self.name,info)


def _signal_preview(app, name, token):
    """The timer may only post a message. Fusion owns all other API calls."""
    try:
        app.fireCustomEvent(name, token)
    except RuntimeError:
        # A dialog can close and unregister as the timer wakes up.
        pass


class IdlePreview(Later):
    """Coalesce edits and handle missing native preview notifications."""
    def __init__(self,command,ready,report):
        super().__init__(command,'GridForgePreview_')
        self.ready=ready
        self.report=report
        self.pending=None
        self._timer=None
        self.serial=0
        self.first=True
        self._recover=False
        self._watch=False

    @property
    def waiting(self):
        return self._timer is not None and not self._watch

    def cancel(self):
        self.pending=None
        self._recover=self._watch=False
        if self._timer is not None:
            self._timer.cancel()
            self._timer=None

    def dispose(self):
        self.cancel()
        super().dispose()
        self.ready=None
        self.report=None

    def request(self, delay=0, *, recover=False, watch=False):
        # A token also invalidates an expired timer already in Fusion's queue.
        self.cancel()
        if self.command is None:return
        try:
            self._recover,self._watch=recover,watch
            self.serial+=1
            self.pending=str(self.serial)
            if delay > 0:
                self._register()
                self._timer = Timer(delay, _signal_preview, (self.app, self.name, self.pending))
                self._timer.daemon = True
                self._timer.start()
            else:
                self.fire(self.pending)
        except (AttributeError,RuntimeError,TypeError) as exc:
            self.cancel()
            # A failed attachment must not leave a handlerless event cached.
            self._unregister()
            self.app.log('Preview fallback unavailable. '+str(exc))

    def notify(self,args):
        if self.pending is None or args.additionalInfo!=self.pending:return
        recover = self._recover
        token = self.pending
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        try:
            if self.command is None or not self.command.isValid or not self.ready():
                # Checking the live control can schedule a newer timer.
                if self.pending == token:
                    self.cancel()
                return
            if self.pending != token:
                return
            result = self.command.doExecutePreview()
        except (RuntimeError,ValueError,TypeError) as exc:
            result = False
            failure = 'Preview paused. '+str(exc)
        else:
            failure = 'Fusion declined the preview. Click Refresh preview to retry.'
        # A native callback cancels this token. An edit can replace it while
        # Fusion dispatches. Never overwrite a newer request or repeat a build.
        if self.pending != token:
            return
        if recover:
            self.request(.35, watch=True)
        else:
            self.cancel()
            if result is False:
                self.report(failure)


class DialogFit(Later):
    """Keep OK and Cancel on screen.

    Fusion stretches a floating dialog around all of its visible inputs after
    each layout change. It does so once inputChanged has returned, so a size
    set inside that event is lost. Set it again from a later event.

    Fusion cannot set the height alone or report the current width. A dialog
    the user has widened therefore returns to WIDTH at the next change.
    """
    def __init__(self,command):
        super().__init__(command,'GridForgeFit_')
        self.pending = False

    def apply(self):
        # A zero height can size a long dialog past the visible workspace.
        if not hasattr(self.command,'setDialogSize'):return
        height=HEIGHT
        try:
            available=self.app.activeViewport.height
            if isinstance(available,(int,float)) and available>0:
                height=max(290,min(height,int(available)-85))
        except (AttributeError,RuntimeError):pass
        self.command.setDialogSize(WIDTH,height)

    def request(self):
        if self.command is None:
            return
        # Repeated layout events can arrive in one burst. Resize only once
        # after the native controls have settled. A later request can retry
        # even if Fusion discarded an earlier event.
        self.pending = True
        try:
            self.fire()
        except (AttributeError, RuntimeError, TypeError) as exc:
            self.pending = False
            self._unregister()
            self.app.log('Dialog height check unavailable. ' + str(exc))

    def notify(self, args):
        if not self.pending:
            return
        self.pending = False
        try:
            if self.command is not None and self.command.isValid:
                self.apply()
        except RuntimeError as exc:
            self.app.log('Could not set the dialog height. '+str(exc))
