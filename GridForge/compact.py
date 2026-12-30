"""Native one-row tables. Fields retain their recipe IDs and event handlers."""
from .bearings import MAX_COUNT

# Alternating controls and their short, visible captions. Buttons supply their own text.
ROWS = [
    (('preview','Live preview'),('retry_view',None),('reset_part',None)),
    (('columns','Columns'),('rows','Rows')),
    (('first_col','First column'),('first_row','First row')),
    (('last_col','Last column'),('last_row','Last row')),
    (('ext_length','Length'),('ext_span','Width'),('ext_rise','Height')),
    (('ext_make_wheel','Wheel'),('ext_make_tire','Tire')),
    (('ext_ap_w','Plate columns'),('ext_ap_h','Plate rows')),
    (('ext_mp_cols','Columns'),('ext_mp_rows','Rows')),
    (('ext_mp_x','Motor X'),('ext_mp_y','Motor Y')),
    (('ext_pivot_x','Pivot column'),('ext_pivot_y','Pivot row')),
    (('ext_arc_from','Start (deg)'),('ext_arc_to','End (deg)')),
    (('ext_j_column','Pivot col (0 auto)'),('ext_j_row','Pivot row (0 auto)')),
    (('ext_j_trim_start','Web start trim'),('ext_j_trim_end','Web end trim')),
    (('ext_tip_a_col','Start column'),('ext_tip_a_row','Start row')),
    (('ext_tip_b_col','End column'),('ext_tip_b_row','End row')),
    (('ext_tip_a_lo','From (deg)'),('ext_tip_a_hi','To (deg)')),
    (('ext_tip_b_lo','From (deg)'),('ext_tip_b_hi','To (deg)')),
    (('ext_j_start','Start (deg)'),('ext_j_end','End (deg)')),
    (('ext_extra_back','Behind (pitches)'),('ext_extra_out','Beyond (pitches)')),
    (('ext_mm_back','Behind pivot'),('ext_mm_out','Beyond arc')),
    (('ext_end_a','Shaft A'),('ext_end_b','Shaft B')),
    (('bev_outside','Outside'),('bev_holes','Holes'),('bev_slots','Slots')),
    (('bev_windows','Cutouts'),('bev_pockets','Recesses'),('bev_teeth','Tooth tips')),
    (('bev_bore','Bore'),('bev_seat','Seat'),('bev_hub','Hub rim')),
    (('copies','Copies'),('format','Export')),
]
for i in range(1,MAX_COUNT+1):
    p = f'b{i}_'
    ROWS.extend([((p+'x','X from corner'),(p+'y','Y from corner')),
                 ((p+'col','Column'),(p+'row','Row'))])
for prefix in ['ext_']+[f'b{i}_' for i in range(1,MAX_COUNT+1)]:
    ROWS.append(tuple((prefix+'bearing_'+k,title) for k,title in (('id','ID'),('od','OD'),('width','Width'))))
BY_ID = {key:row for row in ROWS for key,_ in row}
API_ERRORS = (AttributeError, RuntimeError, TypeError, ValueError)


class Rows:
    def __init__(self):
        self.tables = {}
        self.bound = []

    def before(self, target, key):
        row = BY_ID.get(key)
        if row is None or row in self.tables or not hasattr(target,'addTableCommandInput'):
            return
        self.tables[row] = None
        table = None
        try:
            n = sum(1+bool(caption) for _,caption in row)
            table = target.addTableCommandInput('ui_row_'+key,'',n,':'.join(['1']*n))
            table.isFullWidth = True
            table.minimumVisibleRows = 1
            table.maximumVisibleRows = 1
            table.hasGrid = False
            self.tables[row] = target,table
        except API_ERRORS:
            if table is not None:
                table.isVisible = False

    def bind(self, fields, locations):
        for row, entry in self.tables.items():
            if entry is None:
                continue
            target,table = entry
            if any(key not in fields for key,_ in row) or len({locations[key] for key,_ in row})!=1:
                table.isVisible = False
                continue
            cells, captions = [], []
            try:
                for key,title in row:
                    field = fields[key]
                    if title:
                        label = target.addTextBoxCommandInput('ui_caption_'+key,'',title,1,True)
                        captions.append(label)
                        label.tooltip = getattr(field,'tooltip','') or field.name
                        if table.addCommandInput(label,0,len(cells)) is False:
                            raise RuntimeError('Unsupported table caption')
                        minimum = 9 if key in ('ext_length','ext_span','ext_rise') else 5
                        cells.append((field,label,max(minimum,len(title))))
                    width = 4 if key in ('preview','ext_make_wheel','ext_make_tire') else (16 if title is None else 12)
                    if table.addCommandInput(field.native,0,len(cells)) is False:
                        raise RuntimeError('Unsupported table input')
                    cells.append((field,None,width))
                table.columnRatio = ':'.join(str(w) for _,_,w in cells)
                self.bound.append((table,cells))
            except API_ERRORS:
                self.restore(table,cells,captions)

    @staticmethod
    def restore(table,cells,captions):
        # Older Fusion versions can reject certain inputs. Release the row so
        # those inputs stay available in the original native layout.
        for col in reversed(range(len(cells))):
            table.removeInput(0,col)
        for label in captions:
            label.isVisible = False
        table.isVisible = False

    def sync(self):
        for table,cells in self.bound[:]:
            visible = any(field.sent for field,_,_ in cells)
            try:
                if visible:
                    ratio = ':'.join(str(width if field.sent else 0) for field,_,width in cells)
                    if table.columnRatio != ratio:
                        table.columnRatio = ratio
                    for field,caption,_ in cells:
                        if caption is not None and caption.isVisible != field.sent:
                            caption.isVisible = field.sent
                if table.isVisible != visible:
                    table.isVisible = visible
            except API_ERRORS:
                self.restore(table,cells,[label for _,label,_ in cells if label is not None])
                self.bound.remove((table,cells))
