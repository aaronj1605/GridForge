"""Simulate Fusion events, including missing and delayed first previews."""
from check_dialog import gen,wf,extras as e,geo,adsk,MagicMock,Inputs,NS,TemporaryDirectory,Path,json
from unittest.mock import patch

def scenario(wheel,tire):
    app=adsk.core.Application.get()
    path=wf.HERE/'profiles.json'
    # Open the dialog directly on a saved single-output recipe, without an edit.
    path.write_text(json.dumps({'Last used':dict(kind=e.WHEEL,spacer_size='Match plate thickness',
            ext_make_wheel=wheel,ext_make_tire=tire,ext_shaft='Use M5 fit',ext_seat='625')}))
    original=path.read_bytes()
    queue=[]
    outputs=[]
    handlers={}
    def fire(name,info):
        queue.append((name,info))
        return True
    def register(name):
        event=MagicMock()
        def connect(handler):
            handlers[name]=handler
            return True
        event.add.side_effect=connect
        return event
    def unregister(name):
        handlers.pop(name,None)
        return True
    def idle():
        while queue:
            name,info=queue.pop(0)
            if name in handlers:handlers[name].notify(NS(additionalInfo=info))
    app.registerCustomEvent.side_effect=register
    app.fireCustomEvent.side_effect=fire
    app.unregisterCustomEvent.side_effect=unregister
    gen.design=lambda:NS(rootComponent=NS(bRepBodies=[],occurrences=[]))
    cmd=MagicMock()
    cmd.isValid=True
    ins=cmd.commandInputs=Inputs()
    def handler(event):return event.add.call_args[0][0]
    def preview():
        ev=NS(command=cmd,executeFailed=False)
        handler(cmd.executePreview).notify(ev)
        assert not ev.executeFailed
        return True
    cmd.doExecutePreview.side_effect=preview
    def build(s):
        outputs.append([part.name for part in s['plan'].parts])
        return []
    def switch(key,value):
        obj=ins.itemById(key)
        obj.value=value
        handler(cmd.inputChanged).notify(NS(input=obj,inputs=ins))
    def verify_valid(expected):
        ev=NS(inputs=ins)
        handler(cmd.validateInputs).notify(ev)
        assert ev.areInputsValid==expected
    with patch.object(gen,'build',side_effect=build):
        gen.Create().notify(NS(command=cmd))
        ins=gen._state['root_inputs']
        app.userInterface.messageBox.assert_not_called()
        handler(cmd.activate).notify(NS(command=cmd))
        verify_valid(True)
        assert ins.itemById('preview').value
        idle()
        assert not outputs and wf.selected(ins,'kind')==gen.defaults.GENERAL
        recall=wf.child(ins,'settings').itemById('recall')
        gen.session_ui.select(recall,'Last used')
        handler(cmd.inputChanged).notify(NS(input=recall,inputs=ins))
        idle()
        assert outputs==[['Wheel'] if wheel else ['Tire']],outputs
        assert cmd.doExecutePreview.call_count==1
        outputs.clear()
        # No selection to one output, with no native preview notification.
        switch('ext_make_wheel' if wheel else 'ext_make_tire',False)
        verify_valid(False)
        idle()
        assert not outputs
        switch('ext_make_tire' if wheel else 'ext_make_wheel',True)
        verify_valid(True)
        idle()
        assert outputs==[['Tire'] if wheel else ['Wheel']]
        outputs.clear()
        # A normal automatic preview must suppress the queued fallback.
        switch('ext_make_wheel' if wheel else 'ext_make_tire',True)
        preview()
        idle()
        assert outputs==[['Wheel','Tire']] and cmd.doExecutePreview.call_count==2
        outputs.clear()
        # Several changes queued before the next idle event render only the last.
        switch('ext_make_wheel',False)
        switch('ext_make_wheel',True)
        switch('ext_make_tire',False)
        idle()
        assert outputs==[['Wheel']]
        outputs.clear()
        switch('ext_make_tire',True)
        switch('preview',False)
        idle()
        assert not outputs
        switch('preview',True)
        idle()
        assert outputs==[['Wheel','Tire']]
        outputs.clear()
        switch('ext_make_tire',False)
        handler(cmd.destroy).notify(NS(command=cmd))
        idle()
        assert not outputs and not handlers and path.read_bytes()==original
    print('Passed cold start',('wheel' if wheel else 'tire'),'only, invalid state recovery, automatic preview, fast changes, preview off and cleanup.')
if __name__=='__main__':
    with TemporaryDirectory() as folder:
        wf.HERE=Path(folder)
        gen.session_ui.remember_delay("Immediate")
        scenario(True,False)
        scenario(False,True)
