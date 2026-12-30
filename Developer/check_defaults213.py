"""Build solids from simulated dialog defaults, using the same filtered settings as preview."""
from check_edges import geo, g, extras as e, gear_solid, check_extras, build, bevel
from check_dialog import create, gen, wf, TemporaryDirectory, Path, NS
from check_feedback29 import controls

def main():
    ins=create()
    c={obj.id:obj for obj in controls(ins)}
    def switch(key,val):
        obj=c[key]
        gen.session_ui.select(obj,val)
        gen.Changed().notify(NS(inputs=ins,input=obj))
    def verify():
        settings=gen.values(ins)
        kind=settings['kind']
        assert gen._state['valid'] and c['preview'].value
        if 'plan' in settings:
            plan=settings['plan']
            for part in plan.parts:
                obj=gear_solid.make(part) if kind==g.PART else check_extras.build(part)
                g.inspect(part,obj.isInside)
                obj=bevel(obj,part,settings,[])
                g.inspect(part,obj.isInside)
                assert len(obj.Solids())==1 and obj.isValid()
        else:
            plan=geo.plan(settings)
            for raw,part in zip(build(plan),plan.parts):
                obj=bevel(raw,part,settings,[])
                assert len(obj.Solids())==1 and obj.isValid()
        print('Verified',kind,settings.get('mount',''),flush=True)
    for kind in (*geo.KINDS,g.PART,*e.TYPES):
        switch('kind',kind)
        verify()
    switch('kind',e.MOTOR)
    for mount,key,models in [(e.STEPPER,'stepper',e.STEPPERS),(e.SERVO,'servo',e.SERVOS),(e.DC,'dc',e.MOTORS)]:
        switch('ext_mount',mount)
        for model in models:
            switch('ext_'+key,model)
            verify()
    switch('ext_mount',e.GENERIC)
    verify()

if __name__=='__main__':
    with TemporaryDirectory() as d:
        wf.HERE=Path(d)
        main()
