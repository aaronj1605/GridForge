"""Dialog tests outside Fusion. Distances in simulated Fusion controls use cm."""
from check_dialog import NS,gen,extras as e,wf,g,geo,adsk,Inputs,MagicMock,TemporaryDirectory,Path
from unittest.mock import patch
from GridForge import patterns as p

def controls(ins):
    for o in ins.items.values():
        yield o
        if hasattr(o,'children'):yield from controls(o.children)

def check():
    args=MagicMock()
    cmd=args.command
    ins=cmd.commandInputs=Inputs()
    gen.design=lambda:NS(rootComponent=NS(bRepBodies=[],occurrences=[]))
    ui=adsk.core.Application.get()
    ui.activeViewport.height=580
    gen.Create().notify(args)
    ins=gen._state['root_inputs']
    ui.userInterface.messageBox.assert_not_called()
    c={o.id:o for o in controls(ins)}
    info=c['wheel_result']
    preview=c['preview']
    cmd.setDialogSize.assert_called_once_with(535,495)
    assert cmd.isOKButtonVisible
    assert list(c)[:6]==['kind','part_family','channel_type','preview','preview_delay','wheel_result']
    assert not c['kind'].isVisible and not c['channel_type'].isVisible and c['part_family'].isVisible
    assert preview.value and not info.isVisible
    missing=[o.id for o in controls(ins) if len(getattr(o,'tooltip',''))<10]
    assert not missing,missing
    for j in range(1,4):
        assert '9.3 mm' in c['ext_ring_travel'+str(j)].tooltipDescription
    assert not any(name in wf.snapshot(ins) for name in ('preview','preview_delay','wheel_result'))
    initial=wf.snapshot(ins)
    def edit(k,v,valid=True):
        o=c[k]
        if hasattr(o,'selectedItem'):
            next(o.listItems.item(i) for i in range(o.listItems.count) if o.listItems.item(i).name==v).isSelected=True
        else:o.value=v
        local=c['addons'].children if k.startswith('ext_') else ins
        gen.Changed().notify(NS(input=o,inputs=local))
        ev=NS(inputs=local)
        gen.Validate().notify(ev)
        assert ev.areInputsValid==valid,(k,v,info.text)
        if not valid:
            assert info.isVisible and info.text.startswith('OK and preview paused.')
        else:assert not info.isVisible or 'paused' not in info.text
    def render(expected):
        event=NS(command=cmd,executeFailed=False)
        with patch.object(gen,'build',return_value=[]) as build:
            job=gen._state['preview_job']
            if job.waiting:
                cmd.doExecutePreview.side_effect=lambda:gen.Preview().notify(event)
                job.notify(NS(additionalInfo=job.pending))
            else:
                gen.Preview().notify(event)
            assert not event.executeFailed
            if expected is None:assert not build.called
            else:
                assert event.isValidResult is False
                made=build.call_args[0][0]['plan'].parts
                assert [part.name for part in made]==expected
                assert not (wf.HERE/'profiles.json').exists()
                if 'Wheel' in expected:
                    op=next(op for op in made[0].ops if op.label=='Mounting circles')
                    assert len(op.loops)==c['ext_ring_qty1'].value and all(len(loop)==4 for loop in op.loops)
    edit('kind',e.WHEEL)
    assert preview.value and info.isVisible and '4 holes' in info.text
    edit('ext_ring_pattern1',g.SLOTS)
    assert c['ext_ring_travel1'].isVisible and not c['ext_ring_arc1'].isVisible
    assert not c['ext_bridge'].isVisible and not c['ext_align_spokes'].isVisible
    assert '4 radial slots' in info.text and '15.4 × 5.3 mm' in info.text
    render(['Wheel','Tire'])
    edit('ext_ring_qty1',6,False)
    assert 'Custom spacing' in info.text
    edit('ext_spacing',p.CUSTOM)
    assert 'auto travel 5.4' in info.text
    edit('ext_ring_travel1',.4)
    assert '9.3 × 5.3' in info.text
    render(['Wheel','Tire'])
    edit('ext_ring_travel1',1,False)
    assert 'Maximum radial travel is 5.4' in info.text
    edit('ext_ring_travel1',0.)
    edit('ext_ring_qty1',4)
    edit('ext_shaft','8 mm')
    assert '7.25 mm' in info.text
    edit('ext_ring_pattern1',g.ARC)
    edit('ext_ring_size1',p.MM)
    assert not c['ext_ring_travel1'].isVisible and c['ext_ring_arc1'].isVisible
    edit('ext_ring_arc1',.88)
    edit('ext_ring_pattern1',g.SLOTS)
    assert c['ext_ring_travel1'].value==0. and '7.25 mm' in info.text
    edit('ext_make_tire',False)
    render(['Wheel'])
    edit('ext_make_wheel',False,False)
    edit('ext_make_tire',True)
    assert not c['ext_disk_rows'].isVisible and not c['ext_lips'].isVisible and 'Tire only' in info.text
    render(['Tire'])
    edit('ext_make_wheel',True)
    render(['Wheel','Tire'])
    edit('preview',False)
    render(None)
    edit('kind',geo.BEAM)
    assert not preview.value and not info.isVisible
    edit('kind',e.WHEEL)
    assert not preview.value
    edit('preview',True)
    # 2.8 recipes used the same control for both types of travel.
    old={k:v for k,v in initial.items() if not k.startswith('ext_ring_arc')}
    wf.restore(ins,dict(old,kind=e.WHEEL,ext_ring_pattern1=g.SLOTS,ext_ring_travel1=.4))
    edit('kind',e.WHEEL)
    assert '9.3 × 5.3' in info.text
    wf.restore(ins,dict(old,kind=e.WHEEL,ext_ring_pattern1=g.ARC,ext_ring_size1=p.MM,ext_ring_travel1=.82))
    edit('kind',e.WHEEL)
    assert '8.20 mm' in info.text
    edit('ext_ring_pattern1',g.SLOTS)
    assert 'auto travel' in info.text
    c['ext_ring_travel1'].isValidExpression=False
    edit('ext_ring_travel1',0,False)
    c['ext_ring_travel1'].isValidExpression=True
    edit('ext_ring_travel1',0)
    render(['Wheel','Tire'])
    edit('kind',g.PART)
    assert preview.value and not info.isVisible
    print(len(c),'controls with hover help. Wheel, tire, grouped input, preview, validation recovery and saved recipe checks passed.')

if __name__=='__main__':
    with TemporaryDirectory() as d:
        wf.HERE=Path(d)
        check()
