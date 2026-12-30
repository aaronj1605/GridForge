"""Compare generated cuts with plate stations, independent of preview layout."""
from itertools import product
from math import hypot, isclose
import unittest

from check_dialog import geo, extras as e, g
import check_options213
from GridForge import articulated as j, bearings as b, structures as f, patterns, timing

PITCHES = (12., 12.7, 16.)
BASE = dict(bore=5.3, thickness=3.175)


def parts(kind, pitch, **opts):
    return e.plan(kind, {**BASE, 'kind':kind, 'pitch':pitch, **opts}).parts


def cuts(part, label='Holes', plane='XY'):
    return [loop for op in part.ops if op.label==label and getattr(op,'plane','XY')==plane
            for loop in op.loops]


def coordinates(holes, x0=0, y0=0):
    return {(round(d.x-x0,6),round(d.y-y0,6)) for d in holes}


def plate_grid(p,n,m):
    part=geo.plan(dict(kind=geo.PLATE,columns=n,rows=m,pitch=p)).parts[0]
    holes=[q for q in part.features if q.op=='cut' and q.shape=='round']
    points={(round(q.x.n+i*p-p,6),round(q.y.n+k*p-p,6)) for q in holes
            for i in range(int(q.nx.n)) for k in range(int(q.ny.n))}
    assert points=={(round(i*p,6),round(k*p,6)) for i,k in product(range(n),range(m))}
    return points


def on_pitch(value,p):
    return abs(value-round(value/p)*p)<1e-6


def ends(slot):
    # Centers of the two semicircles in a straight capsule.
    return [tuple((u+v)/2 for u,v in zip(a,c)) for a,mid,c in slot if mid is not None]


class Grid(unittest.TestCase):
    def test_pairs(self):
        # A pivot is the longitudinal reference. Center both webs over the same
        # plate rather than comparing print-layout translations or outside edges.
        for width,(p,t,gap),outer,inner,fit in product(
                range(2,13), ((12.,2.4,.45),(12.7,3.175,.3),(16.,4.,.2)),
                j.PROFILES,j.PROFILES,j.INNER_FITS):
            cfg=dict(span=width,thickness=t,j_gap=gap,j_inner=inner,j_fit=fit,
                     j_length=5,length=5,j_config=j.PAIR,rise=5)
            pair=parts(outer,p,**cfg)
            xs={round(x-(width-1)*p/2,6) for x,y in plate_grid(p,width,2)}
            for member,profile,mid,expected in (
                    (pair[0],outer,width*p/2+t,xs),
                    (pair[1],inner,width*p/2-gap,xs-{min(xs),max(xs)})):
                webs=[op for op in member.ops if op.plane=='XY' and op.label=='Holes']
                case=(outer,inner,width,p,fit,member.name)
                self.assertEqual(len(webs),(1+(profile==j.BOX)) if expected else 0,case)
                for web in webs:
                    pts=coordinates(web.loops,mid)
                    self.assertEqual({x for x,y in pts},expected,case)
                    self.assertTrue(all(on_pitch(y,p) for x,y in pts),case)
                    self.assertEqual(len(pts),len(web.loops))
                    self.assertTrue(all(min(d.x,2*mid-d.x)-t>=5.2-1e-6 for d in web.loops))
                center=cuts(member,'Center','YZ')[0]
                self.assertTrue(all(on_pitch(d.x-center.x,p) and on_pitch(d.y-center.y,p)
                                    for d in cuts(member,'Holes','YZ')),case)
            if fit==j.ORIGINAL and width>2:
                a=coordinates(cuts(pair[0]),width*p/2+t)
                btm=coordinates(cuts(pair[1]),width*p/2-gap)
                self.assertTrue(btm<=a)
                self.assertEqual(len(btm),5*(width-2))

    def test_trims_and_slot_centers(self):
        for mode,across in product((j.FULL,j.AT_PIVOT,j.OPPOSITE), (True,False)):
            cfg=dict(span=4,j_config=j.PAIR,j_inner=j.BOX,j_length=6,
                     j_bottom_inner=mode,j_open_inner=2,face_edit=True,
                     main_layout=geo.SLOT_ONLY,main_cross=across,box_mirror=True)
            pair=parts(j.U,12.7,**cfg)
            for part,mid in zip(pair,(28.575,25.1)):
                slots=cuts(part,'Slots')
                self.assertTrue(slots)
                for slot in slots:
                    pts=ends(slot)
                    self.assertEqual(len(pts),2)
                    for x,y in pts:
                        self.assertTrue(on_pitch(x-mid-6.35,12.7) and on_pitch(y,12.7))
        # A large pitch can leave enough room for all rows on the inner web.
        obj=parts(j.U,20.,span=3,thickness=2.,j_gap=.25,j_config=j.INNER)[0]
        self.assertEqual({x for x,y in coordinates(cuts(obj),29.75)},{-20.,0.,20.})
        for kind in (j.OUTER,j.INNER):
            part=parts(j.U,12.7,length=14,j_length=14,j_column=3,j_config=kind,j_far_outer=j.INNER,j_far_inner=j.OUTER)[0]
            pivots={x for x,y in coordinates(cuts(part,'Center','YZ'))}
            self.assertEqual(len(pivots),2)
            self.assertTrue(all(on_pitch(x,12.7) for x in pivots))

    def test_flat_and_formed_parts(self):
        for p in PITCHES:
            for width in (3,4,5,6):
                target=plate_grid(p,width,5)
                for kind in j.PROFILES:
                    part=parts(kind,p,length=5,span=width,box_square=False,rise=3)[0]
                    self.assertEqual(coordinates(cuts(part),3.175+p/2,p/2),target)
                    self.assertEqual(coordinates(cuts(part,plane='YZ'),p/2,3.175+p/2),
                                     plate_grid(p,5,3))
                beam=geo.plan(dict(kind=geo.BEAM,pitch=p,holes=width)).parts[0]
                row,=[op for op in beam.features if op.shape=='round']
                self.assertEqual({(round(row.x.n+i*p-p,6),round(row.y.n-p,6))
                                  for i in range(int(row.nx.n))},{pt for pt in target if pt[1]==0})
            for kind in (geo.BEAM,geo.PLATE,geo.ANGLE):
                model=geo.plan(dict(kind=kind,pitch=p,columns=6,rows=5,width=3,
                   plate_pattern=geo.SLOTTED,beam_pattern=geo.SLOTTED,first_col=2,
                   first_row=2,base_positions=6,upright_positions=6,
                   base_pattern=geo.SLOTTED,upright_pattern=geo.SLOTTED)).parts[0]
                slots=[q for q in model.features if q.op=='cut' and q.shape in ('slot','vslot')]
                self.assertTrue(slots)
                for q in slots:
                    across=q.y.n if q.shape=='slot' else q.x.n
                    self.assertTrue(on_pitch(across,p))
            for face_edit in (False,True):
                part=parts(f.Z,p,rise=5,face_edit=face_edit)[0]
                self.assertEqual(coordinates(cuts(part,plane='YZ'),p/2,p),plate_grid(p,5,4))
            for kind in (j.U,j.C):
                part=parts(kind,p,span=6,rise=4,face_edit=True,bend=f.OUTER,
                           bend_b=f.OUTER,mate_a=2.,mate_b=3.,lip=p+4.,lip_layout=geo.ALL)[0]
                walls=[coordinates(op.loops) for op in part.ops if op.plane=='YZ' and op.label=='Holes']
                self.assertEqual(walls[0],walls[1])
                if kind==j.C:
                    floor,*lips=[coordinates(op.loops) for op in part.ops if op.plane=='XY' and op.label=='Holes']
                    self.assertEqual(len(lips),2)
                    self.assertTrue(all(lip and lip<floor for lip in lips))

    def test_starts_and_corner_patterns(self):
        for p in PITCHES:
            part=geo.plan(dict(kind=geo.PLATE,columns=7,rows=6,pitch=p,first_col=2,
                               first_row=3,last_col=6,last_row=5,plate_pattern=geo.CORNER_ONLY)).parts[0]
            corners={(round(q.x.n+i*p,6),round(q.y.n+k*p,6))
                     for q in part.features if q.shape=='round'
                     for i in range(int(q.nx.n)) for k in range(int(q.ny.n))}
            self.assertEqual(corners,{(round(x*p,6),round(y*p,6)) for x,y in product((2,6),(3,5))})
            model=parts(e.GUSSET,p,span=5)[0]
            self.assertEqual(coordinates(cuts(model),p/2,p/2),
                             {(x,y) for x,y in plate_grid(p,5,5) if x+y<=4*p+1e-7})
            crank=parts(e.CRANK,p,length=6,arm=e.GRID)[0]
            self.assertEqual(coordinates(cuts(crank)),{(round(i*p,6),0.) for i in range(1,6)})

    def test_bearings_and_supports(self):
        for p in PITCHES:
            entry=dict(seat='625',place=b.GRID,col=2,row=2)
            stock=dict(geo.DEFAULTS,kind=geo.PLATE,columns=7,rows=6,pitch=p)
            part=b.plate(stock,[entry]).parts[0]
            grid=plate_grid(p,7,6)
            self.assertEqual(coordinates(cuts(part,'Seat'),p/2,p/2),{(p,p)})
            self.assertTrue(coordinates(cuts(part),p/2,p/2)<grid)
            for bend,offset in ((f.STD,0),(f.OUTER,3.7)):
                ref=3.175+offset+p/2
                for kind,plane in ((e.GUSSET,'XZ'),(j.BOX,'XY')):
                    part=parts(kind,p,span=6,length=7,rise=7,bend=bend,mate_a=3.7,
                               gusset_shape=f.BRACE,box_side='Bottom',frame_entries=[entry])[0]
                    y0=ref if kind==e.GUSSET else p/2
                    self.assertEqual(coordinates(cuts(part,'Seat',plane),ref,y0),{(p,p)})
                    pts=coordinates(cuts(part,plane=plane),ref,y0)
                    self.assertTrue(pts and pts<=plate_grid(p,7,7))

    def test_arms(self):
        for p,pattern in product(PITCHES,(geo.ALL,geo.SLOTTED,geo.MANUAL)):
            plate,arm=parts(e.ANGLE,p,angle_size=f.LARGE,arc_units=f.ui.STEP,arm_cuts=pattern,
                            ext_units=f.ui.MM,mm_back=p*4.4,mm_out=p*3.3,arm_text='1,2,3,4,5,6')
            self.assertTrue(all(on_pitch(d.x-p/2,p) and on_pitch(d.y-p/2,p) for d in cuts(plate)))
            self.assertTrue(all(on_pitch(d.x,p) and d.y==0 for d in cuts(arm)))
        arm=parts(e.ANGLE,12.7,angle_size=f.LARGE,arc_r=29.,arm_cuts=geo.ALL)[1]
        self.assertIn((29.,0.),coordinates(cuts(arm)))

    def test_rotary(self):
        for p,angle in product(PITCHES, (0,45,90,135)):
            target={(p,0.),(-p,0.),(0.,p),(0.,-p)} if angle%90==0 else set(product((-p,p),repeat=2))
            for kind in (e.PLATE,e.WHEEL,e.PULLEY):
                part=parts(kind,p,circles=1,ring_rotate1=angle,drum=72.,wheel_od=72.)[0]
                self.assertEqual(coordinates(cuts(part,'Mounting circles')),target)
            gear=g.plan(dict(grid=p,rings=1,spacing=patterns.GRID,rotate1=angle,teeth=60)).parts[0]
            self.assertEqual(coordinates(cuts(gear,'Mounting circles')),target)
            for layout in (f.RING,f.POLYGON,f.WIDE):
                stock=dict(geo.DEFAULTS,pitch=p)
                for rot,diag in ((angle,False),((angle-45)%360,True)):
                    cfg=dict(spacer_layout=layout,sp_count=4,sp_rot=rot,sp_diag=diag)
                    part=f.spacers(stock,cfg).parts[0]
                    self.assertEqual(coordinates(cuts(part,'Holes' if layout==f.POLYGON else 'Mounting circles')),target)
        for p in PITCHES:
            grid=f.spacers(dict(geo.DEFAULTS,pitch=p),dict(spacer_layout=f.GRID,sp_x=3,sp_y=2))
            self.assertEqual(coordinates(cuts(grid.parts[0])),plate_grid(p,3,2))
            for style in (b.ARMS,b.CIRCLE,b.SQUARE):
                part=parts(e.FLANGE,p,housing=style)[0]
                self.assertTrue(cuts(part))
                self.assertTrue(all(on_pitch(d.x,p) and on_pitch(d.y,p) for d in cuts(part)))
            pulley=parts(e.GT2,p,circles=1,gt_make=timing.ONE,gt_a='80')[0]
            self.assertEqual(coordinates(cuts(pulley,'Mounting circles')),{(p,0.),(-p,0.),(0.,p),(0.,-p)})
            for count in (15,16,20,24):
                rack=g.plan(dict(kind=g.RACK,grid=p,rack_teeth=count)).parts[-1]
                row=cuts(rack,'Grid mounting holes')
                self.assertGreater(len(row),1)
                self.assertTrue(all(isclose(v.x-u.x,p) and isclose(v.y,u.y) for u,v in zip(row,row[1:])))

    def test_motor_frames(self):
        for kind,key,models in ((e.STEPPER,'stepper',e.STEPPERS),(e.SERVO,'servo',e.SERVOS),(e.DC,'dc',e.MOTORS)):
            for name in models:
                screws=None
                for p in PITCHES:
                    part=parts(e.MOTOR,p,mount=kind,**{key:name})[0]
                    frame=cuts(part)
                    self.assertEqual(len(frame),4)
                    self.assertTrue(all(on_pitch(d.x-frame[0].x,p) and on_pitch(d.y-frame[0].y,p) for d in frame))
                    spec=coordinates(cuts(part,'Motor screws'))
                    self.assertTrue(spec)
                    if screws is not None:self.assertEqual(spec,screws)
                    screws=spec

    def test_spacer_custom_pitch(self):
        # The local beam pitch is hidden on spacers. Keep the displayed radius
        # when the count changes from grid to a free bolt circle.
        dialog=check_options213.Cases()
        dialog.setUp()
        self.addCleanup(dialog.doCleanups)
        for key,value in [('kind',geo.SPACER),('independent',True),('pitch_global',1.5),
                          ('ext_spacer_layout',f.RING),('ext_sp_rot',45),('ext_sp_count',5)]:
            dialog.edit(key,value)
        plan=dialog.valid()['plan']
        holes=cuts(plan.parts[0],'Mounting circles')
        self.assertEqual(len(holes),5)
        self.assertTrue(all(isclose(hypot(d.x,d.y),15*2**.5) for d in holes))

if __name__=='__main__':
    unittest.main()
