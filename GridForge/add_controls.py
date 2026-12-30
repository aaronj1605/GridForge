"""Definitions and conditional visibility for the 2.14 controls."""
from . import geometry as geo, profiles as pr, patterns, bearings as brg

BOX='Box channel'
POLYGON='Connected polygon'
MM='Radius in mm'
PCD='Bolt circle diameter'
STEP='Grid steps'
UNITS=(STEP,MM)
RADII=('Equal spacing','Individual radii')
BEAR_SIDES=('Bottom','Top','Left','Right','Bottom and top','Left and right')
RIB_SIDES=('Left','Right','Center','Both sides')
ARM_MODES=('Locking holes only',geo.ALL,geo.SLOT_ONLY,geo.SLOTTED,geo.MANUAL)
BEAM_TYPES=('Standard beam','Pivot / crank arm')
SPLITS=('Closed','Split into two halves')
FILLET=('Square','Rounded','45° corners')
HUB=('Open','Center hub and spokes')
NEW={}
TIPS={}
def field(k,title,typ,v,tip):
    NEW[k]=(title,typ,v)
    TIPS[k]=tip

field('beam_type','Beam type',BEAM_TYPES,BEAM_TYPES[0],'Choose Pivot / crank arm for separate pivot and pin sizes, a bearing seat or custom travel.')
field('beam_w','Arm width (0 auto)','mm',0.,'Zero fits both end diameters. Enter the width of the straight section in millimeters.')
field('pin_d','Pin bore (0 M5 fit)','mm',0.,'Sets the final hole diameter for the connecting pin. Zero uses the shared hole size.')
field('arm_brg','Bearing position',('None','Pivot','End pin','Both'),'None','Use the selected bearing on one or both ends. Conflicting grid holes are excluded.')
field('shaft_now','Shaft diameter','mm',5.,'Type a diameter here to switch to Custom shaft. The fit adjustment is added once. Exact bore uses the finished diameter.')
field('shaft_next','Second shaft diameter','mm',5.,'Type a measured diameter for the other shaft. Select Same as first for matching bores.')
WIDE='Full-width ring'
field('sp_rows','Mounting circles',(1,3),1,'Each row has its own radius, rotation and opening type. Radial webs connect the rows.')
field('sp_hub','Center',HUB,HUB[0],'An optional hub is linked to the first ring. Spokes also connect additional rings.')
field('sp_hole','Center bore','mm',5.3,'Finished shaft diameter of the optional center hub.')
field('sp_hod','Center hub OD','mm',12.7,'Outside diameter of the spacer hub. Leave material around the central hole.')
field('sp_ribs','Spokes',(2,16),4,'Number of radial supports linking the center or neighboring rings.')
for i in range(1,4):
    j=str(i)
    def row(key,title,typ,v,tip):
        field('sp_'+key+j,'Ring '+j+' '+title,typ,v,tip)
    row('style','pattern',pr.PATTERNS,pr.HOLES,'Round holes, straight slots or curved slots with rounded ends.')
    if i>1:
        row('count','count',(2,60),4,'Openings are distributed equally around this circle.')
        row('rot','rotation (deg)',(0,359),0,'Angular position of the first opening.')
        row('steps','grid steps',(1,30),i,'Center distance from the shaft in plate pitches.')
    row('unit','size by',(MM,PCD),MM,'Choose a radius or the diameter through the hole centers.')
    row('rad','radius','mm',i*12.7,'Distance from the shaft center to each opening center.')
    if i>1:row('pcd','circle diameter','mm',i*25.4,'Diameter of the circle through the opening centers.')
    row('travel','slot travel','mm',4.,'Distance between rounded end centers, measured along the slot centerline.')
    row('dia','hole size (0 shared)','mm',0.,'Use a custom through diameter for this row or keep 0 to use the shared bore.')
field('box_split','Construction',SPLITS,SPLITS[0],'Split at a grid boundary between rows. Both halves are separate bodies without joint hardware.')
field('box_form','Outer corners',FILLET,FILLET[0],'Round or bevel the four lengthwise outer edges.')
field('box_r','Corner size','mm',1.5,'Outer corner radius or the size of the 45 degree bevel.')
field('box_mirror','Mirror top and bottom','bool',True,'Use the web opening pattern on the top wall too.')
field('box_side','Bearing face',BEAR_SIDES,BEAR_SIDES[-1],'Opposing faces use identical shaft coordinates. Bearings face outward.')
field('rib_side','Support placement',RIB_SIDES,RIB_SIDES[0],'Choose the side of the triangular web. Both sides gives two parallel supports.')
field('rib_save','Lighten triangular support','bool',False,'Cut through unused triangular cells, leaving material around holes, edges and bearing seats.')
field('rib_wall','Material around openings','mm',2.,'Keep this much material between lightening windows and nearby openings.')
for tag,label in [('top','Top wall'),('rib','Triangular support')]:
    field(tag+'_layout',label+' pattern',geo.PLATE_PATTERNS+(geo.SOLID,),geo.ALL,'Select the holes or slots for this face. Solid leaves it undrilled.')
    field(tag+'_first',label+' first',(1,40),1,'First usable position along this face.')
    field(tag+'_cross',label+' across','bool',False,'Rotate the cutting direction by 90 degrees.')
    field(tag+'_rows',label+' positions','text','odd','Use 1,2-4,5 or odd | even. Positions outside the triangle are omitted.')
field('arc_units','Radius units',(MM,STEP),MM,'Measure from the pivot center in mm or whole grid steps.')
field('arc_steps','First arc steps',(1,40),2,'Whole plate pitches between the fulcrum and first locking slot.')
field('arc_mode','Slot spacing',RADII,RADII[0],'Use equal spacing or set each distance from the pivot separately.')
field('arc_delta','Spacing (0 grid)','mm',0.,'Distance between adjacent arcs. Zero follows the shared pitch.')
field('arc_inc','Steps between slots',(1,40),1,'Grid pitches between adjoining arc centerlines.')
for n in range(2,5):
    field('arc_mm'+str(n),f'Arc {n} radius','mm',(n+1)*12.7,'Distance from the pivot to this locking arc.')
    field('arc_step'+str(n),f'Arc {n} steps',(1,40),n+1,'Whole pitches from the pivot to this arc.')
field('arc_expand','Grow plate to fit','bool',True,'Add whole grid rows or columns to clear the arcs. The result shows the final pivot coordinates.')
field('arc_brg','Bearing at pivot','bool',False,'Add a bearing housing to the fixed plate. The moving arm gets a shaft clearance hole.')
field('ext_units','Arm extension units',UNITS,STEP,'Set lengths past the last locking hole and behind the pivot.')
for tag,label in [('out','Past last arc'),('back','Behind pivot')]:
    field('extra_'+tag,label+' (steps)',(0,60),0,'Add this many pitches to the arm. The arc positions stay fixed.')
    field('mm_'+tag,label+' (mm)','mm',0.,'Added centerline length. A rounded cap extends another half width.')
field('arm_cuts','Arm pattern',ARM_MODES,ARM_MODES[0],'The pivot and locking holes stay in every pattern. New positions follow the shared grid.')
field('arm_text','Arm positions','text','all','Count from the first grid position at the rear toward the tip. The grid stays fixed at the pivot. Use 1,2-4,5 for holes and slots.')
field('arm_d','Arm width (0 grid)','mm',0.,'Width of the rounded arm. Zero uses one plate pitch.')

ZERO={'beam_w','pin_d','arc_delta','mm_out','mm_back','arm_d','sp_dia1','sp_dia2','sp_dia3'}

def spacer_fields(c):
    k={'spacer_layout','sp_grid','sp_rows','sp_hub'}
    if c['spacer_layout']!=WIDE or c['sp_rows']>1 or c['sp_hub']==HUB[1]:k.add('sp_web')
    if c['sp_hub']==HUB[1]:k.update(('sp_hole','sp_hod'))
    if c['sp_rows']>1 or c['sp_hub']==HUB[1]:k.add('sp_ribs')
    for j in range(1,c['sp_rows']+1):
        i=str(j)
        k.update(('sp_count' if j==1 else 'sp_count'+i,'sp_rot' if j==1 else 'sp_rot'+i,'sp_style'+i,'sp_dia'+i))
        if c['sp_grid']==patterns.GRID:
            k.update(('sp_radius' if j==1 else 'sp_steps'+i,'sp_diag'))
        else:
            k.add('sp_unit'+i)
            k.add('sp_rad'+i if c['sp_unit'+i]==MM else ('sp_pcd' if j==1 else 'sp_pcd'+i))
        if c['sp_style'+i]!=pr.HOLES:k.add('sp_travel'+i)
    return k

def arm_fields(c):
    k={'arc_units','arc_expand','arc_brg','ext_units','arm_cuts','arm_d'}
    grid=c['arc_units']==STEP
    k.add('arc_steps' if grid else 'arc_r')
    if c['arc_n']>1:
        k.add('arc_mode')
        if c['arc_mode']==RADII[0]:k.add('arc_inc' if grid else 'arc_delta')
        else:k.update(('arc_step' if grid else 'arc_mm')+str(n) for n in range(2,c['arc_n']+1))
    if c['arc_brg']:k.update(seat_fields(c))
    if c['arm_cuts']==geo.MANUAL:k.add('arm_text')
    k.update(('extra_' if c['ext_units']==STEP else 'mm_')+key for key in ('back','out'))
    return k

def seat_fields(c):
    keys={'seat','seat_fit','shoulder','wall'}
    if c['seat']=='Custom':keys.update(brg.SPEC)
    return keys

def layout_fields(c,key):
    pat=c[key+'_layout']
    keys={key+'_layout'}
    if pat!=geo.SOLID:keys.add(key+'_first')
    if pat in (geo.SLOTTED,geo.SLOT_ONLY,geo.MANUAL):keys.add(key+'_cross')
    if pat==geo.MANUAL:keys.add(key+'_rows')
    return keys

field('box_square','Match height to width','bool',True,'Clear for a rectangular hollow section with an independent height.')
