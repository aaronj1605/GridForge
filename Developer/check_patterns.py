"""Independent checks for the selectable hole layouts in version 2.3."""
from math import isclose
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from GridForge import geometry as g


def check_grids():
    for width in range(2,10):
        for height in range(1,9):
            for x0 in range(width):
                for y0 in range(height):
                    for style in g.ROUND_PATTERNS:
                        result = []
                        for x,y,w,h in g.blocks(g.Dim(width),g.Dim(height),x0,y0,style):
                            result.extend((int(x.n)+i,int(y.n)+j) for i in range(int(w.n)) for j in range(int(h.n)))
                        ref = set()
                        for col in range(x0,width):
                            for row in range(y0,height):
                                left_right = col in (x0, width-1)
                                top_bottom = row in (y0, height-1)
                                if (style == g.ALL or (style == g.OUTSIDE and (left_right or top_bottom))
                                   or (style == g.CORNER_ONLY and left_right and top_bottom)):
                                    ref.add((col,row))
                        assert len(result)==len(ref) and set(result)==ref
    for wrong in (dict(kind=g.PLATE, first_col=6),dict(kind=g.PLATE,first_row=5),
                  dict(kind=g.BEAM,beam_first=6),dict(kind=g.ANGLE,base_first=0),
                  dict(kind=g.ANGLE,upright_first=4),dict(kind=g.ANGLE,base_first=1)):
        try:
            g.plan(wrong)
        except ValueError:
            continue
        raise AssertionError(wrong)


def run(out=None):
    from check_models import build, mesh_check, verify, cq
    check_grids()
    p,t = 12.7,3.175
    def make(cfg):
        shape,=build(g.plan(cfg))
        box=shape.BoundingBox()
        return shape.translate((-box.xmin,-box.ymin,-box.zmin))
    def export(shape,name,dims):
        verify(shape,dims,shape.Volume())
        if not out: return
        path=out/(name+'.step')
        cq.exporters.export(shape,str(path))
        verify(cq.importers.importStep(str(path)).val(),dims,shape.Volume())
        path=path.with_suffix('.stl')
        shape.exportStl(str(path),tolerance=0.005,angularTolerance=.06,relative=False)
        mesh_check(path,shape.Volume())
    for joint,dx,dz in [(g.BASE_RUN,0,3.9),(g.UP_RUN,4.2,0),(g.SETBACK,4.2,3.9),(g.MITER,0,0)]:
        for nb,nu,a,b in [(10,2,1,1),(10,2,2,1),(2,10,1,2),(3,7,3,4)]:
            opts=dict(kind=g.ANGLE,mount=g.OUTER,joint=joint,base_stock=3.9,upright_stock=4.2,
                      base_positions=nb,upright_positions=nu,base_first=a,upright_first=b)
            shape=make(opts)
            dims=(p,nb*p+t+dx,nu*p+t+dz)
            verify(shape,dims,shape.Volume())
            for index in range(1,nb+1):
                assert shape.isInside((p/2,(index-.5)*p+t+dx,t/2)) == (index<a)
            for index in range(1,nu+1):
                assert shape.isInside((p/2,t/2,(index-.5)*p+t+dz)) == (index<b)
            assert shape.isInside((p/2,t/2,t/2))
    for a,b in [(2,2),(3,2),(2,3)]:
        shape=make(dict(kind=g.ANGLE,base_first=a,upright_first=b))
        verify(shape,(p,3*p,3*p),shape.Volume())
        for i in range(1,4):
            u=(i-.5)*p
            assert shape.isInside((p/2,u,t/2)) == (i<a)
            assert shape.isInside((p/2,t/2,u)) == (i<b)
    for row in ('odd | even','1,2-4,5','skip 2,3','all | -'):
        m=make(dict(kind=g.PLATE,plate_pattern=g.MANUAL,layout_text=row))
        assert m.isValid()
    for row in ('0,1','1-3,3','2-6','1,,2','-', '2-2'):
        try:g.plan(dict(kind=g.PLATE,plate_pattern=g.MANUAL,layout_text=row))
        except ValueError:continue
        raise AssertionError(row)
    for nb,nu,a,b in [(10,2,1,3),(2,10,3,1),(1,2,1,1),(2,18,1,1)]:
        try:
            g.plan(dict(kind=g.ANGLE,base_positions=nb,upright_positions=nu,base_first=a,upright_first=b))
        except ValueError:
            continue
        raise AssertionError("Invalid leg size or starting hole")
    print("Independent bracket lengths, starts, tip radii and exports passed.")
    for style, name in [(g.OUTSIDE,'Perimeter'),(g.CORNER_ONLY,'Corners')]:
        shape=make(dict(kind=g.PLATE,columns=5,rows=4,plate_pattern=style))
        for i in range(5):
            for j in range(4):
                ex,ey=i in (0,4),j in (0,3)
                drilled=(ex or ey) if style==g.OUTSIDE else (ex and ey)
                assert shape.isInside(((i+.5)*p,(j+.5)*p,t/2)) != drilled
        export(shape,'Plate-5x4-'+name,(p*5,p*4,t))
    for pocket in (g.HEAD,g.NUT):
        shape=make(dict(kind=g.PLATE,plate_pattern=g.OUTSIDE,first_col=2,
                        first_row=2,columns=5,rows=5,pocket=pocket))
        for i in range(5):
            for j in range(5):
                x,y=(i+.5)*p,(j+.5)*p
                cut=i>0 and j>0 and (i in (1,4) or j in (1,4))
                assert shape.isInside((x,y,2)) != cut
                assert shape.isInside((x+3.5,y,.5)) != cut
                assert shape.isInside((x+3.5,y,2.5))
    for first,pattern,holes in [(1,g.END_ONLY,[1,5]),(2,g.ALL,[2,3,4,5]),(5,g.END_ONLY,[5])]:
        shape=make(dict(kind=g.BEAM,beam_first=first,beam_pattern=pattern))
        for i in range(1,6):
            assert shape.isInside(((i-.5)*p,p/2,t/2)) == (i not in holes)
        if first==1: export(shape,'Beam-5-Ends-only',(p*5,p,t))
    print("Layout checks passed for 4752 grids, bracket starts, beams and matched pockets.")


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
