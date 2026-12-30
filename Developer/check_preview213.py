"""Replay Fusion edit, validation and idle events, without generating real features."""
from check_dialog import gen,wf,extras as e,g,geo,adsk,MagicMock,Inputs,NS,TemporaryDirectory,Path,json
from check_feedback29 import controls
from unittest.mock import patch

def main():
    app=adsk.core.Application.get()
    handlers={}
    q=[]
    outputs=[]
    def register(name):
        return NS(add=lambda obj:handlers.setdefault(name,obj))
    app.registerCustomEvent.side_effect=register
    app.fireCustomEvent.side_effect=lambda name,info:q.append((name,info))
    app.unregisterCustomEvent.side_effect=lambda name:handlers.pop(name,None)
    def idle():
        while q:
            name,token=q.pop(0)
            if name in handlers:handlers[name].notify(NS(additionalInfo=token))
    def event(signal,**kw):
        signal.add.call_args[0][0].notify(NS(**kw))
    def open_dialog():
        nonlocal cmd,ins,c
        cmd=MagicMock()
        ins=cmd.commandInputs=Inputs()
        cmd.doExecutePreview.side_effect=lambda:event(cmd.executePreview,command=cmd)
        gen.Create().notify(NS(command=cmd))
        ins=gen._state['root_inputs']
        app.userInterface.messageBox.assert_not_called()
        c={o.id:o for o in controls(ins)}
        event(cmd.activate,command=cmd)
    def edit(key,v):
        obj=c[key]
        if hasattr(obj,'selectedItem'):
            next(obj.listItems.item(i) for i in range(obj.listItems.count) if obj.listItems.item(i).name==v).isSelected=True
        else:obj.value=v
        event(cmd.inputChanged,input=obj,inputs=ins)
    def check(k):
        args=NS(inputs=ins)
        cmd.validateInputs.add.call_args[0][0].notify(args)
        assert args.areInputsValid,(k,c['summary'].text)
        outputs.clear()
        idle()
        assert outputs==[k],(k,outputs,c['wheel_result'].text)
    def build(s):
        outputs.append(s['kind'])
        return []
    gen.design=lambda:NS(rootComponent=NS(bRepBodies=[],occurrences=[]))
    ins=c=cmd=None
    with patch.object(gen,'build',side_effect=build):
        open_dialog()
        edit('kind',e.MOTOR)
        edit('ext_mount',e.SERVO)
        edit('ext_servo','FEETECH FS90-C')
        edit('preview',True)
        check(e.MOTOR)
        for k in geo.KINDS+(g.PART,)+e.TYPES:
            edit('kind',k)
            assert c['preview'].value,k
            check(k)
        edit('kind',e.GT2)
        for key,v in [('gt_make',e.timing.SET),('gt_a','30'),('gt_b','24'),('gt_hub',e.timing.DUAL),
                      ('circles',1),('spacing',e.patterns.CUSTOM),('ring_qty1',3),('ring_pcd1',3.)]:
            edit('ext_'+key,v)
        outputs.clear()
        idle()
        assert not outputs and 'Mounting rows' in c['wheel_result'].text, c['wheel_result'].text
        edit('kind',e.MOTOR)
        check(e.MOTOR)
        edit('kind',geo.BEAM)
        edit('ext_beam_type',e.frames.ui.BEAM_TYPES[1])
        check(e.CRANK)
        edit('kind',e.GT2)
        edit('apply_fix',True)
        check(e.GT2)
        edit('preview',False)
        edit('kind',e.WHEEL)
        outputs.clear()
        idle()
        assert not outputs and not c['preview'].value
        event(cmd.destroy,command=cmd)
        open_dialog()
        assert not c['preview'].value
        edit('preview',True)
        event(cmd.destroy,command=cmd)
        open_dialog()
        assert c['preview'].value
        assert wf.selected(ins,'kind')==gen.defaults.GENERAL
        edit('kind',geo.BEAM)
        check(geo.BEAM)
        event(cmd.destroy,command=cmd)
        idle()
        assert not handlers
    print('All part families, FS90-C, invalid GT2 recovery, preview preference and cancellation passed.')

if __name__=='__main__':
    with TemporaryDirectory() as d:
        wf.HERE=Path(d)
        gen.session_ui.remember_delay("Immediate")
        main()
