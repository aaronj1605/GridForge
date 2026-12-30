"""Rebuild the actual sections and check nested members at several angles."""
from math import isclose, radians, sin, cos
from check_edges import check_extras, extras as e, bevel, g, geo
from GridForge import articulated as j

BASE = dict(pitch=12.7, bore=5.3, thickness=3.175, length=5, j_length=5, j_config=j.PAIR)
CASES = [
    (j.U, {}, (0,45,90)),
    (j.C, dict(j_inner=j.BOX,j_lock=j.INDEX,j_tracks=2,j_pivot=j.BEARING,seat='608',
               j_far_inner=j.OUTER,j_far_outer=j.INNER,j_sleeves=True), (0,30,60,90)),
    (j.BOX, dict(j_inner=j.C,j_lock=j.FREE,j_gap=.45), (0,90,135)),
    (j.U, dict(j_lock=j.FIXED,j_angle=110,j_pivot=j.CUSTOM,j_bore=8.4,j_gap=.25,
               face_edit=True,main_layout=geo.SLOT_ONLY,a_layout=geo.OUTSIDE), (110,)),
]


def check(kind,opts,angles):
    cfg = dict(BASE,kind=kind, length=12,j_length=12,rise=3,j_column=3,j_row=1,
               j_shape=j.tips.QUARTER,j_bottom_inner=j.CLEAR,j_bottom_outer=j.CLEAR)
    if opts.get('j_tracks')==2:cfg.update(length=19,j_length=19,rise=5,j_column=4,j_row=2)
    cfg.update(opts)
    plan = cfg['plan'] = e.plan(kind,cfg)
    settings,_ = e._options(kind,cfg)
    fit = j.fit(settings)
    h = fit.axis
    solids = []
    for part in plan.parts:
        raw = check_extras.build(part)
        g.inspect(part,raw.isInside)
        solids.append(bevel(raw,part,cfg,[]))
    assert len(solids)==2+(len(fit.radii)+1 if settings.j_sleeves else 0)
    for tube in solids[2:]:
        assert isclose(tube.BoundingBox().zlen,fit.inner-2*settings.thickness,abs_tol=1e-5)
    for a in angles:
        inner = solids[1].rotate((0,0,h),(1,0,h),180-a).translate((settings.thickness+settings.j_gap,0,0))
        clearance = solids[0].distance(inner)
        assert isclose(clearance,settings.j_gap,abs_tol=1e-5),(kind,a,clearance)
        for radius in (0,)+fit.radii:
            y,z = -radius*cos(radians(a)),h+radius*sin(radians(a))
            for solid,margin in ((solids[0],0),(inner,settings.thickness+settings.j_gap)):
                for x in (margin+settings.thickness/2,fit.outer-margin-settings.thickness/2):
                    assert not solid.isInside((x,y,z)),(kind,a,x,y,z)
    print(plan.text, 'Clearance and pin alignment checked at', angles)


def check_walls():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from check_edges import save
    for tips in (j.TIPS[0],j.TIPS[3]):
        rounded=tips==j.TIPS[3]
        cfg=dict(BASE,kind=j.U,j_config=j.STD,j_wall=True,length=11 if rounded else 5,rise=3,j_tips=tips,j_shape=j.tips.QUARTER,
                 j_column=6 if rounded else 3,j_bottom_wall=j.TRIMS,
                 j_trim_start=int(rounded),j_trim_end=int(rounded),face_edit=rounded,
                 main_layout=geo.SLOT_ONLY)
        plan=cfg['plan']=e.plan(j.U,cfg)
        part,=plan.parts
        raw=check_extras.build(part)
        g.inspect(part,raw.isInside)
        solid=bevel(raw,part,cfg,[])
        box=solid.BoundingBox()
        for value,target in [(box.zlen,41.275),(box.ylen,139.7 if rounded else 63.5),(box.xlen,44.45)]:
            assert isclose(value,target,abs_tol=1e-5),(value,target)
        for x in (3.175/2,44.45-3.175/2):
            for a in (0,15,45,75,90):
                assert not solid.isInside((x,-25.4*cos(radians(a)),9.525+25.4*sin(radians(a))))
            assert not solid.isInside((x,0,9.525))
            assert solid.isInside((x,-12.7,34.925))
        with TemporaryDirectory() as path:
            save(solid,Path(path),'U-wall')
        print(plan.text, 'Both walls and exports checked.')

def check_matching_webs():
    """Check material on and between the rows on the Beta 5 example."""
    cfg=dict(BASE,kind=j.U,span=3,rise=5,length=5,j_length=5)
    plan=cfg['plan']=e.plan(j.U,cfg)
    positions=[]
    for part,mid,rows in zip(plan.parts,(22.225,18.75),((-12.7,0.,12.7),(0.,)),strict=True):
        solid=bevel(check_extras.build(part),part,cfg,[])
        g.inspect(part,solid.isInside)
        assert isclose(solid.BoundingBox().ylen,63.5,abs_tol=1e-5)
        assert isclose(solid.BoundingBox().ymin,-31.75,abs_tol=1e-5)
        cuts={(round(d.x-mid,6),round(d.y,6)) for op in part.ops
              if op.plane=='XY' and op.label=='Holes' for d in op.loops}
        ys={y for x,y in cuts}
        assert len(ys)==5 and cuts=={(x,y) for x in rows for y in ys}
        for y in ys:
            assert all(not solid.isInside((mid+x,y,1.5)) for x in rows)
            assert all(solid.isInside((mid+x,y,1.5)) for x in (-6.35,6.35))
        positions.append(cuts)
    assert positions[1] <= positions[0]
    print('3 outer rows and 1 inner row checked on finished U-channel solids.')


def check_bottoms():
    """Beta 3 screenshot dimensions. Test solid material at both ends and on the grid."""
    from check_edges import save
    from pathlib import Path
    from tempfile import TemporaryDirectory
    for mode in (j.FULL,j.AT_PIVOT,j.OPPOSITE,j.BOTH_GAPS):
        cfg=dict(BASE,kind=j.U,span=2,rise=5,length=5,j_length=7,
                 j_bottom_outer=mode,j_bottom_inner=mode,j_open_outer=1,j_open_inner=2)
        plan=cfg['plan']=e.plan(j.U,cfg)
        solids=[]
        for part,start,n,missing in zip(plan.parts,(-31.75,-44.45),(5,7),(1,2),strict=True):
            obj=check_extras.build(part)
            g.inspect(part,obj.isInside)
            solid=bevel(obj,part,cfg,[])
            solids.append(solid)
            box=solid.BoundingBox()
            assert isclose(box.ymin,start,abs_tol=1e-5)
            assert isclose(box.ylen,12.7*n,abs_tol=1e-5)
            cells=range(missing if mode in (j.AT_PIVOT,j.BOTH_GAPS) else 0,n-(missing if mode==j.OPPOSITE else int(mode==j.BOTH_GAPS)))
            for i in range(n):
                y=start+(i+.5)*12.7
                assert solid.isInside((4.5,y,1.5))==(i in cells),(mode,part.name,i)
            holes=[d for op in part.ops if op.plane=='XY' and op.label=='Holes' for d in op.loops]
            # Width two has no center row. Both inner candidates hit a wall.
            if part is plan.parts[1]:
                assert not holes
                assert all(solid.isInside((12.4,start+(i+.5)*12.7,1.5)) for i in cells)
            else:
                assert {round((d.y-start)/12.7-.5) for d in holes}==set(cells)
            assert all(not solid.isInside((d.x,d.y,1.5)) for d in holes)
            with TemporaryDirectory() as path:
                save(solid,Path(path),'pivot-bottom')
        if mode==j.FULL:
            settings,_=e._options(j.U,cfg)
            h=j.fit(settings).axis
            inner=solids[1].rotate((0,0,h),(1,0,h),135).translate((3.475,0,0))
            assert solids[0].distance(inner)<1e-6
            assert 'restrict rotation' in plan.text
        print('Checked',mode,'on both members.')

def check_sweep():
    """Use both actual bore heights, exactly as pose_channel does in Fusion."""
    from GridForge.fusion_output import pivot_height
    cfg=dict(BASE,kind=j.U,span=3,rise=5,j_fit=j.SWEEP,j_gap=.3,j_swing=.3)
    cfg['plan']=plan=e.plan(j.U,cfg)
    solids=[]
    for part in plan.parts:
        raw=check_extras.build(part)
        g.inspect(part,raw.isInside)
        solids.append(bevel(raw,part,cfg,[]))
    outer,inner=solids
    assert isclose(outer.BoundingBox().ylen,63.5,abs_tol=1e-5)
    assert isclose(inner.BoundingBox().ylen,62.9,abs_tol=1e-5)
    outer_z,inner_z=(pivot_height(cfg,i) for i in (0,1))
    offset=cfg['thickness']+cfg['j_gap']
    def centers(part,dx):
        return {(round(d.x+dx,5),round(d.y,5)) for op in part.ops
                if op.plane=='XY' and op.label=='Holes' for d in op.loops}
    outer_grid=centers(plan.parts[0],0)
    inner_grid=centers(plan.parts[1],offset)
    assert len(outer_grid)==15 and inner_grid=={(22.225,y) for y in (-12.7,0,12.7)}
    assert inner_grid<=outer_grid
    for angle in range(-90,91,5):
        posed=inner.translate((offset,0,-inner_z)).rotate((0,0,0),(1,0,0),180-angle).translate((0,0,outer_z))
        assert posed.BoundingBox().zmin>=3.475-1e-5,angle
        if angle%45==0:
            assert isclose(outer.distance(posed),.3,abs_tol=1e-5),angle
            assert posed.intersect(outer).Volume()<1e-6,angle
            y,z=-25.4*cos(radians(angle)),outer_z+25.4*sin(radians(angle))
            for x in (offset+1.55,44.45-offset-1.55):
                assert not posed.isInside((x,y,z)) and posed.isInside((x,y+3.5,z))
    print('Verified the centered pivot web grid and both ends of the 180 degree swing.')


def check_rounded_fit():
    # Measure exact solids and verify alignment, independent of Fusion preview.
    cfg=dict(BASE,kind=j.U,span=2,rise=3,length=5,j_length=7,j_shape=j.tips.QUARTER,j_bottom_outer=j.FULL,
             j_bottom_inner=j.FULL,j_fit=j.FLUSH,j_gap=.45,j_swing=.3)
    plan=cfg['plan']=e.plan(j.U,cfg)
    outer,inner=[bevel(check_extras.build(part),part,cfg,[]) for part in plan.parts]
    assert isclose(inner.BoundingBox().ylen,37.8,abs_tol=1e-5)
    assert isclose(inner.BoundingBox().xlen,24.5,abs_tol=1e-5)
    for a in range(0,91,5):
        posed=inner.translate((3.625,0,-34.925)).rotate((0,0,0),(1,0,0),180-a).translate((0,0,9.525))
        box=posed.BoundingBox()
        assert isclose(box.zmin,3.475,abs_tol=1e-5),(a,box.zmin)
        if a==0:
            assert isclose(box.zmax,outer.BoundingBox().zmax,abs_tol=1e-5)
            assert isclose(box.ymin,outer.BoundingBox().ymin,abs_tol=1e-5)
        if a in (0,45,90):
            assert isclose(outer.distance(posed),.3,abs_tol=1e-5)
            for r in (0,25.4):
                y,z=-r*cos(radians(a)),9.525+r*sin(radians(a))
                for x in (5.2125,26.5375):
                    assert not posed.isInside((x,y,z))
                    assert posed.isInside((x,y+3.6,z))
    print('Rounded flush end, separate running clearances and matching pins checked.')

if __name__=='__main__':
    check_matching_webs()
    check_sweep()
    check_rounded_fit()
    check_bottoms()
    check_walls()
    for case in CASES:
        check(*case)
    for n in (5,9):
        cfg = dict(BASE,kind=e.ANGLE,angle_size=e.frames.LARGE,length=n)
        arm = e.plan(e.ANGLE,cfg).parts[-1]
        solid = check_extras.build(arm)
        assert isclose(solid.BoundingBox().xlen,n*BASE['pitch'],abs_tol=1e-5)
