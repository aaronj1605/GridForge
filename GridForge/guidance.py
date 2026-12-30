"""Hover help for the Fusion dialog. Short hints appear first, details on dwell."""
from html import escape
import re

# The separator marks the start of the optional second level of help.
BASE={
'copy_bearing':'Copy the current Bearing Mount bolt centers into the wheel.|Replaces the shared mounting rows with round holes and enlarges Wheel OD if needed. Set the mount up in this dialog first. The shaft bore stays unchanged.',
'preview':'Show proposed geometry before you click OK.|This switch applies across all parts and sessions. Clear it to edit faster. Only OK commits parts and exports.',
'preview_delay':'Wait after the last edit before rebuilding the preview.|Each edit restarts the timer. Immediate waits 0.4 seconds for channel length arrows and 0.25 seconds for other number arrows. Refresh preview and OK skip the wait. This preference applies across parts and sessions.',
'kind':'Choose the part to build.|The dialog shows the settings for that part. Use Wheel and Tire to make one or both.',
'fit':'Sets M5 clearance holes and slot width.|Standard is 5.3 mm. This also sets the center bore when Use M5 fit is selected. The shaft can be sized separately.',
'fit_bore':'Sets the full diameter of M5 clearance holes and the width of matching slots.|This is the finished CAD size in mm, including clearance.',
'mount':'Choose where the bracket sits relative to the joint.|Inner brackets start at position 2 or later. Outer brackets compensate for the wall and the selected joint.',
'joint':'Choose which of the two pieces extends through the corner.|This changes how far the first holes sit from the bend. Check the calculated distances below.',
'base_stock':'Thickness of the piece lying on the base.|The generator uses this to position the upright grid when the base runs under it.',
'upright_stock':'Thickness of the upright piece.|The generator uses this to offset the base grid when the upright extends past the base.',
'joint_note':'Shows first-hole centers and leg ends measured from the outside bend.',
'pattern_note':'A single number drills a hole. A range cuts one continuous slot.',
'mode':'Choose how Fusion stores the part dimensions.|Parametric builds use linked dimensions. Regenerate a fixed-size part to change it.',
'holes':'Number of grid positions along the beam.|Five positions at 12.7 mm pitch give a 63.5 mm beam, even when holes are skipped.',
'columns':'Number of grid positions along X.|Seven columns at 12.7 mm pitch give an 88.9 mm plate length.',
'rows':'Number of grid positions along Y.|One row uses the beam end options. Four rows at standard pitch give a 50.8 mm plate width.',
'width':'Number of hole columns across both bracket legs.|A width of 2 makes the bracket two pitches wide.',
'beam_first':'First drilled position counted from the starting end.|Use 2 to leave the first position solid without shortening the beam.',
'last_col':'Last active column. Zero follows the right edge as the plate grows.',
'last_row':'Last active row. Zero follows the top edge as the plate grows.',
'slot_travel':'Distance between rounded end centers. Zero fills the available span. The finished length includes the through diameter.',
'first_col':'First active column from the left, starting at 1.|Earlier columns stay blank. A horizontal slot begins at the first active column.',
'first_row':'First active row from the bottom, starting at 1.|Earlier rows stay blank. A vertical slot begins at the first active row.',
'plate_pattern':'Choose where to drill or slot the plate.|Outside only keeps the perimeter. Slot only removes the end holes. Custom rows accepts individual positions and ranges.',
'slot_axis':'Horizontal makes one slot per active row. Vertical makes one per active column.|The M5 fit sets the width. Bearings can split, shorten or remove intersecting slots.',
'spacer_size':'Choose how the spacer length is calculated.|Use one plate thickness, a multiple of it or an exact length. Extra length is added once.',
'spacer_count':'Number of plate thicknesses to stack into the spacer.|Two standard thicknesses give 6.35 mm before any extra length.',
'spacer_clearance':'Extend the spacer by this amount once.|For example, 0.10 mm added to a 3.175 mm spacer gives 3.275 mm.',
'beam_pattern':'Choose which beam positions to drill or join with a slot.|Custom rows accepts individual positions and ranges. For example, 1,2-4,5 leaves an end hole on each side.',
'ends':'Shape both ends of a single row.|Full round uses half the part width. Custom radius lets you round the corners less.',
'corners':'Set the corner shape of the plate or the free ends of the bracket.|Choose Custom radius to set the fillet in mm.',
'pitch':'Change the center distance between neighboring holes on this part.|Matching parts need the same pitch.',
'bore':'Set the finished diameter for round holes and the width for slots on this part.',
'thickness':'Set the stock thickness of this part.|This also sets the bracket wall thickness.',
'offset':'Material left around each hole or pocket before the weight-saving cut starts.|Larger offsets retain more plastic and make the openings smaller.',
'rib':'Width of the strips connecting the material around the holes.|Increase it to leave thicker connections between openings.',
'margin':'Extra material to leave between the weight-saving openings and fasteners.',
'slot_gap':'Material between an end hole or recess and the adjacent slot.|More material shortens the slot without moving the end holes.',
'radius':'Radius of the corner fillets in the face of the part.|Edge chamfers are set separately.',
'chamfer':'Width of the bevel along the part edges. Enter 0 to leave them square.',
'diameter':'Outside diameter of the spacer.|The hole stays the size selected by M5 fit unless overridden.',
'height':'Base spacer length before extra length is added.',
'pocket':'Choose a plain through hole, round head recess or hex nut pocket.|The pocket removes material from one face. Set the depth to leave a supporting floor.',
'head':'Diameter of the round recess, including printing clearance.',
'flats':'Distance across opposite flat sides of the hex nut recess, including clearance.',
'depth':'Depth of the recess measured down from the entry face.',
'include_mounts':'Build bearing housings directly into the plate.|Choose positions below. The generator checks surrounding fasteners and trims the hole pattern.',
'compatibility':'Shows matching gears or the parts included in a timing drive.',
'summary':'Shows the calculated part dimensions and any settings that prevent a build.|Enable Live preview to see the shape in the canvas before pressing OK.',
'recall':'Load a saved set of dimensions, or select Factory defaults to reset the dialog.|Existing parts stay unchanged until you build a revision.',
'revision':'Load the settings stored with a previous build in this design.',
'supersede':'Preview beside the original. OK builds at its saved location and hides the previous bodies.|Choose one copy for a revision. Cancel leaves the previous build visible.',
'revision_hint':'A revision uses one copy and keeps the previous build in the design.',
'preset_warning':'Existing presets could not be loaded. Saving is disabled until the problem is resolved.',
'save_as':'Enter a name to save this combination of settings after a successful build.|Use a unique name to keep an older preset. Leave blank to skip a named preset.',
'remember':'After OK, keep this setup under Load settings > Last used.|A named preset can still be saved when this is off.',
'printer':'Select the built-in X1C dimensions or enter values from your slicer.|Changing this profile affects print checks and automatic belt backing. It does not change the slicer.',
'pitch_global':'Distance between adjacent grid centers.|12.7 mm is the standard spacing. It also sets the step size of standard mounting rows.',
'stock':'Standard thickness for plates, beams and bracket walls. Matching spacers use it too.|Leave Override local dimensions off. Use Remember settings after OK to keep this value for the next build. Existing parts keep their dimensions.',
'head_actual':'Outside diameter of the bolt head used for clearance checks.|A larger head leaves less room for slot travel or nearby fasteners. Measure the widest part of the head.',
'nut_actual':'Width of the nut between opposite flats.|The shared nut pocket adds 0.2 mm of clearance to this measurement.',
'tool_size':'Nozzle diameter used to check line width and layer height.',
'outer_w':'Width of one outer wall line from the slicer.|The one-line TPU belt backing follows this number. The built-in profile uses 0.42 mm.',
'inner_w':'Width of one inner wall line from the slicer.|This affects minimum walls and how much material is reserved beside slots.',
'first_w':'Width of the first layer extrusion line.|Use the initial layer line width from the slicer. It can differ from the regular outer wall width.',
'layer_h':'Height of a normal printed layer.|The gear checks use it to evaluate feature heights.',
'initial_h':'Height of the first printed layer.|The profile checks this against the nozzle diameter separately from normal layer height.',
'profile_info':'Calculated printer dimensions and the shared head and nut pocket sizes.',
'bearing_count':'Number of bearing housings on the plate.|Each housing gets its own position. Clear the shared specification option to mix sizes.',
'bearing_shared':'Use Bearing 1 dimensions for the other housings.|Each bearing still has an independent center position.',
'bearing_policy':'Choose what happens when a slot meets a bearing housing.|Split or shorten leaves material between rounded ends after chamfering. Short sections can be dropped. You can also keep only the longest section or remove the affected slot.',
'side':'Choose which faces get chamfers.|For a flat print, bottom is the side against the bed.',
'link':'Use the outside chamfer size on all eligible edges.|Clear to set different values for slots, bores and other edge types.',
'auto':'Allow a smaller chamfer or skip a bevel that will not fit.|Clear to stop the build instead of reducing the requested size.',
'copies':'Number of complete sets to create.|Use one copy for a revision. Two copies of a wheel and tire set make two of each.',
'flat':'Rotate the part onto its side for printing.|Inspect the selected orientation and overhangs in your slicer.',
'report':'Show solid volume and mass after building.|Slicer infill and wall settings can change the actual print weight.',
'format':'Save each generated part after a successful build.|STL is a mesh for slicing. STEP saves each solid separately. Shared components use a temporary design that closes after export. Off keeps the Fusion model only.',
'wheel_result':'Shows current wheel dimensions or an input that needs attention.|A rejected setting pauses the preview. Correct that setting to enable OK.',
}
for leg in ('base','upright'):
    BASE[leg+'_positions']=f'Number of grid positions along the {leg}, including skipped positions.|The first position is nearest the bend.'
    BASE[leg+'_first']=f'First active position along the {leg}, measured from the bend.|Use 2 to leave position 1 blank on this leg only.'
    BASE[leg+'_inner']=f'First active position along the inner {leg}.|Position 1 stays clear of the inside corner. Slots can start at position 2.'
    plane='XY' if leg=='base' else 'XZ'
    BASE[leg+'_pattern']=f'Choose holes or slots on the {leg} ({plane} plane).|The plane refers to the original part, before rotation for printing.'
    BASE[leg+'_direction']=f'Orient the slots along the {leg} or across the bracket width.|Across width needs enough columns for a slot.'
for key in ('beam','plate','angle'):
    BASE[key+'_saving']='Choose how to remove material between mounting points.|Solid keeps all material. Hole offset leaves a border around holes and connecting ribs.'
for key,edges in dict(outside='outside perimeter',holes='round fastener holes',slots='straight and curved slot openings',
        windows='spoke windows and lightening cutouts',pockets='head and nut pocket entrances',teeth='eligible gear tooth tips',
        bore='center shaft opening',seat='bearing seat entrances',hub='outer hub rim').items():
    BASE['bev_'+key]=f'Bevel size at the {edges}.|Enter 0 to keep these edges square. This changes the entrance edge only.'

ROW={
'pattern':'Choose round holes, straight radial slots or curved slots.|Radial slots let a bolt move toward or away from the axle. Curved slots let the part rotate around it. On a wheel these cuts never enter the tire.',
'qty':'Number of holes or slots spaced evenly around this circle.|Standard grid accepts 1, 2 or 4. Choose Custom spacing for 3, 6, 8 or another count. More positions leave less travel between bolt heads.',
'steps':'Move the centers out by whole grid pitches.|At 0° one step is a 12.7 mm radius on the standard grid. At 45° each step moves one pitch along both X and Y.',
'pcd':'Diameter of the circle through the hole or slot midpoints.|A 25.4 mm circle puts the midpoints 12.7 mm from the axle. Increase it to move the row outward.',
'rotate':'Rotate all positions in this row around the axle.|Zero places the first center on the positive X axis. Standard grid accepts 45° increments. Custom spacing allows intermediate angles.',
'size':'Choose how to size each curved slot.|Automatic leaves a bridge between slots. Degrees sets the sweep. Arc length uses the distance the bolt center travels along the curve.',
'sweep':'Total angle the bolt can travel from one rounded end center to the other.|The slot extends half this angle to either side of its midpoint.',
'arc':'Bolt travel along the curved centerline in mm.|This measures the arc between the two end centers. It is independent of the straight radial travel.',
'travel':'Distance the bolt center can slide toward or away from the axle.|Enter 0 to fit the available space. Total length equals travel plus slot width. With 5.3 mm holes, 4 mm travel makes a 9.3 mm slot.',
'mount':'Diameter of each round hole or width of each slot.|The bolt circle diameter separately controls distance from the axle.',
'hardware':'Diameter reserved for the bolt head throughout its travel.|Use the widest hardware diameter. Zero removes this check, but material between slots is still required.',
'seat':'Add a head or nut recess to each round hole on the top face.|On a modular stack, only the uppermost gear has the recesses.',
'head':'Full diameter of each round head recess, including clearance.',
'nut':'Distance between opposite flat faces of each hex nut pocket, including clearance.',
'depth':'Depth of each fastener pocket below the top face.|Leave enough material under the pocket for clamping.',
}
CIRCULAR={
'window_fillet':'Round the inside corners of each window between spokes.|Default radius is 2 mm. Use 0 to keep corners sharp. Narrow openings reduce the radius to fit. Set the face bevel separately under Advanced settings.',
'circles':'Number of concentric mounting rows around the axle.|Choose 0 for a plain face, 1 for a single bolt circle or up to 3 to mix patterns. Row count and holes per row are separate.',
'spacing':'Choose plate grid positions or set your own bolt circles.|Standard grid uses the plate pitch and 1, 2 or 4 positions. For six radial slots use Custom spacing, count 6 and a 25.4 mm circle on the default wheel.',
'align_spokes':'Line up the solid bridges of curved rows with the spokes.|The first curved row sets the direction. Clear to rotate other rows independently.',
'bridge':'Minimum material left between neighboring curved slot ends.|More bridge material shortens automatic curved slots. Bolt heads and chamfers can limit the travel further.',
}
SEAT={
'seat':'ID is the shaft diameter, OD is the outer diameter and W is the bearing width, all in mm. 608 is the standard skateboard bearing.|For an 8 mm shaft, choose 678ZZ for 12 mm OD, 688ZZ for 16 mm OD or 608 for 22 mm OD. Seat fit adjusts the pocket diameter. Choose Custom for other dimensions.',
'bearing_id':'Inside diameter of the bearing, where the shaft passes through.|This helps size the opening behind the bearing.',
'bearing_od':'Outside diameter of the bearing before adding fit clearance.|Measure the outer ring. Seat OD adjustment sets the extra room.',
'bearing_width':'Full thickness of the bearing along its axis.|This sets the standard pocket depth.',
'seat_fit':'Clearance added once to the bearing outside diameter.|A 22 mm bearing and a 0.15 mm adjustment produce a 22.15 mm seat. Test the printed fit.',
'shoulder':'Diameter of the opening behind the bearing. Enter 0 to calculate it.|Leave a shoulder under the outer race while clearing the moving inner race.',
'wall':'Radial material surrounding the bearing seat.|A thicker wall makes the housing larger and may displace nearby holes.',
}
EXTRA={
'gt_slope':'The 45° taper starts at the tooth tips, after the full belt width and both clearances.|Choose 45° both to slope both flanges. Check the bridges across the upper ends of the grooves.',
'pulley_center':'Choose a round, D, square or hex opening, or select Bearing seat to show the bearing presets.|Thin circular plates build up the bearing lip locally. Pulleys and wheels need room for the seat and shoulder.',
'dual':'Machine a bearing pocket in each face.|Leave at least 1.2 mm of material between the two pockets.',
'seat_depth':'Depth of each bearing pocket.|Zero uses the width of the selected bearing. A shallow pocket leaves the bearing projecting from the face.',
**CIRCULAR,**SEAT,
'make_wheel':'Build the rigid wheel with its shaft opening and mounting rows.|Leave both boxes checked for two separate parts. Uncheck this one for a replacement tire.',
'make_tire':'Build the matching tire as a separate part.|Use the same wheel diameter, width and tooth settings for a replacement. Tire-only mode hides the wheel cuts.',
'wheel_od':'Diameter of the wheel at the tire seat, before teeth or lips.|Increasing this makes the wheel and matching tire larger. It also leaves more room for outer rows of slots.',
'band':'Width of the wheel seat and tire along the axle.|Each retaining lip adds 1.2 mm to the wheel width. The tire width stays as entered.',
'tread':'Amount of tire material outside the wheel or deepest tooth pockets.|On a smooth wheel, increasing this by 1 mm adds 2 mm to the outside tire diameter. Fit clearance is separate.',
'tyre_fit':'Amount added once to the inside diameter of a smooth tire.|Positive values loosen the fit. Negative values require stretch. A +0.10 mm adjustment adds 0.05 mm per side and increases tire OD by 0.10 mm to keep the same wall.',
'lock':'Add matching teeth on the wheel and pockets inside the tire to resist slipping.|Keep the same profile, count and depth on both parts. Retaining lips help keep the tire from sliding sideways.',
'lock_shape':'Choose the cross section of the matching teeth and pockets.|Rounded gives smooth lobes, Trapezoidal gives flat tops, and Triangular gives pointed teeth.',
'lock_n':'How many teeth repeat around the wheel.|Zero picks a count near a 7 mm pitch. Fewer teeth make each tooth wider. Keep at least 4 mm pitch.',
'lock_depth':'Height of a tooth above the wheel seat.|Deeper teeth also deepen the matching pockets and increase tire outside diameter.',
'lock_fit':'Radial clearance between wheel teeth and tire pockets.|A 0.20 mm clearance adds 0.40 mm across the diameter. Increase it for a looser fit. Test a pair before printing a set.',
'lips':'Add a rim on one or both sides to keep the tire on the wheel.|One lip lets the tire slide on from the open side. Two lips require a stretch fit and the upper lip may need support.',
'disk_rows':CIRCULAR['circles'],
'circle_target':'Choose which GT2 pulley receives these mounting rows.|With Both, the pattern must fit the smaller pulley as well.',
'spoked':'Remove material outside the mounting rows to form spokes.|Radial slots work with this off. Turning it on reserves space for windows and a solid outer rim.',
'spokes':'Number of solid spokes connecting the center to the outer rim.|Each spoke separates two openings. Too many may leave no room for the openings.',
'spoke_mm':'Width of a spoke at the inner ends of the openings.|Wider spokes leave less open space between them.',
'rim_mm':'Material to keep between the outer edge of the spoke openings and the working rim.|Increase for a thicker rim. This reduces room for slots and windows.',
'shaft':'Choose how to size the center hole independently of the mounting rows.|Use M5 fit follows the shared clearance. A shaft size adds Bore adjustment. Exact bore uses the finished diameter directly.',
'shaft_diameter':'Actual shaft size before adding bore adjustment.|For square and hex openings, measure between opposite flats.',
'axle':'Finished size of the center opening in the model.|No bore adjustment is added. For a hex or square shaft this is measured across flats.',
'arm':'Choose one end pin, several grid holes or a pin at a custom radius.|The distance from the axle to the pin sets the crank throw.',
'length':'Number of grid positions along the part.|Each additional position adds one grid pitch.',
'span':'Number of grid positions across the part.|For a channel this controls the internal span. The two side walls add to the outside dimension.',
'rise':'Height in grid pitches.|Sets how many rows fit up a channel side or the rise of a Z-bracket.',
'lip':'How far each channel edge turns inward.|Longer returns narrow the opening and may need support.',
'gusset_radius':'Radius used to round the three gusset corners.|Enter 0 for sharp corners. A large radius can approach the corner holes.',
'outside':'Outside diameter of the circular plate.|The V-groove cuts inward from this diameter. The mounting rows must fit within the groove floor.',
'drum':'Diameter of the smooth surface the belt runs on.|Flanges extend beyond this diameter. A larger surface gives more room for mounting rows.',
'flange_rise':'How far the flange rises above the belt surface.|A 2 mm rise adds 4 mm to the flange diameter. A 45° taper also uses 2 mm along the shaft.',
'mount':'Choose a stepper, servo, DC motor or custom square mounting pattern.|The motor screw holes use their own size. The outer attachment holes use the shared grid.',
'stepper':'Choose the stepper frame that sets the screw spacing and pilot opening.|Confirm the dimensions against the motor drawing.',
'servo':'Select the servo body cutout and mounting ears.|Check ear spacing and screw size against your servo before printing.',
'dc':'Select a DC motor face pattern.|Check the front boss and screw spacing on your motor.',
'bolt_span':'Center distance between neighboring screws on a square motor pattern.',
'boss_hole':'Diameter of the central opening for the motor pilot or boss.|Include clearance for the part of the motor that projects through the plate.',
'housing':'Choose arms, a square flange, a circular flange or a housing without mounting holes.',
'arms':'Number of mounting arms around the bearing.|Standard grid allows 2 or 4. Choose Custom spacing for other counts.',
'per_arm':'How many holes to drill along each arm.|Two arms with two holes each give four mounting holes.',
'circle_count':'Number of equally spaced mounting positions on the circular flange.',
'mount_pattern':'Choose individual holes or a straight slot at each mounting position.',
'rotation':'Rotate all mounting positions around the bearing center.|When using the standard grid, choose a rotation that keeps the centers on the plate grid.',
'mount_radius':'Corner fillet on the mounting arms or square flange.|Enter 0 for square corners.',
'split':'Open slit between the two clamp ears before tightening.|The slit must be narrower than half the smallest shaft bore.',
'shaft_len':'Total collar or coupling length along the shaft.|Zero makes room for the selected number of clamp screws. Coupler bores meet halfway along this length.',
'clamp_shape':'Choose round, square or square with clipped 45° corners.|Only the outside changes. The shaft bore stays round.',
'clamp_width':'Size across the clamp body. Enter 0 to fit the shaft and screw heads.|For a round clamp the ears project beyond this diameter.',
'chop':'Distance removed along each side of a square corner to make a 45° face.',
'clamp_wall':'Minimum material around the shaft.|Increasing this also increases the automatic clamp size.',
'bolt_size':'Choose the cross screw that tightens the slit.|The shaft diameter is a separate setting.',
'bolt_d':'Nominal outside diameter of a custom clamp screw, before any clearance.',
'fasten':'Choose a through hole, a trapped nut, a smaller pilot or independent hole diameters.|The plastic threading option creates a plain pilot. It does not model internal threads.',
'lead':'Hole diameter on the side where the screw enters.|5.3 mm is the standard M5 clearance size.',
'pilot':'Hole diameter in the opposite clamp ear.|A true 5 mm hole gives no nominal M5 thread engagement. Use a smaller pilot to grip plastic.',
'trap':'Inside width across the two parallel faces of the nut pocket.|Include clearance for your nut.',
'trap_depth':'How far the nut sits inside the clamp ear.|A deeper pocket may require a wider clamp.',
'second':'Choose the shaft size at the opposite end of the coupling.|Use Same as first for a straight bore or a different size for a stepped bore.',
'second_od':'Diameter of the second shaft.|Exact bore uses this dimension directly. Custom shaft adds the second bore adjustment.',
'second_fit':'Amount added once to the second shaft diameter.|An 8 mm shaft with a 0.15 mm adjustment gives an 8.15 mm bore.',
'groove':'Cut a continuous V-groove around the circular plate.|The default uses a 45° slope on each side. A thicker plate allows a deeper groove.',
'slope':'Angle of each groove side measured from the flat face.|45° per side gives a 90° included angle. Shallower slopes may need support.',
'land':'Width of the flat strip at the bottom of the V-groove.|Zero gives a pointed V. A wider flat leaves less thickness for the slopes.',
'rim_min':'Minimum thickness left on each side of the V-groove.|More lip material reduces the available groove depth.',
'pulley_flat':'Distance cut inward from the round bore to create the D-shaped flat.',
'dual':'Cut a bearing pocket on each face.|The part must be thick enough to leave a shoulder between the pockets. Inspect the lower shoulder for overhangs.',
'seat_depth':'How far each bearing sits below the face.|Zero uses the bearing width. A shallower pocket leaves the bearing projecting.',
'hub_length':'Height of the added hub above the pulley face.|Use a taller hub to make room for a deeper seat. Zero removes the hub.',
'hub_od':'Diameter of the raised hub.|Zero sizes it from the center opening. A larger hub reduces room for mounting rows.',
}

TIMING={
'a':'Choose the first pulley tooth count.|For a belt calculation, this is the driving pulley. Custom allows an exact count.',
'n':'Number of teeth on the first pulley.|At 2 mm pitch, each tooth adds 2 mm to the pitch circumference.',
'b':'Choose the second pulley tooth count.|A larger driven pulley turns more slowly. For a stepped pulley this selects the other track.',
'm':'Number of teeth on the second pulley.|Use twice the first count for a two-to-one speed reduction in a belt drive.',
'free':'Number of teeth around the toothed idler.|Increasing the count gives a larger idler and more room for the bearing.',
'r2':'Driven pulley tooth ratio relative to the driver.|Driver 1 and driven 2 gives twice as many teeth on the driven pulley.',
'spaces':'Target distance between shaft centers in plate pitches.|Five standard spaces give 63.5 mm. A whole-tooth belt may require a small center adjustment.',
'length':'Total length measured along the 2 mm pitch line of the closed belt.|A 200 mm pitch length corresponds to 100 teeth.',
'count':'Number of teeth inside the complete loop.|Each tooth adds 2 mm to the nominal pitch length.',
'width':'Select the physical belt width along the pulley shaft.|Flange clearance is added separately at each side.',
'custom_w':'Actual belt width before adding side play.',
'od':'Diameter of the smooth idler contact surface, excluding any flanges.',
'edges':'Choose which ends of the track have raised flanges.|Flanges help keep the belt on the track. Lower is the side nearest the bed.',
'slope':'Choose a square lip or a 45° transition on one or both sides.|The taper starts outside the belt width and side play.',
'rise':'Radial height of the flange above the track.|A 45° transition adds the same distance to the width on that side.',
'lip':'Thickness of the flat flange along the shaft, beyond the taper.',
'bore':'Choose an axle opening or a bearing pocket for the pulley.|Square and hex dimensions are measured between opposite faces.',
'dia':'Measured shaft size before fit adjustment.|Use diameter for round and D shafts, or distance across flats for square and hex shafts.',
'adjust':'Extra clearance added once to the shaft size.|Positive values enlarge the finished opening.',
'cut':'Exact center opening diameter after allowing for fit.',
'flat':EXTRA['pulley_flat'],'dual':EXTRA['dual'],'seat_depth':EXTRA['seat_depth'],
'brg':SEAT['seat'],'id':SEAT['bearing_id'],'outer':SEAT['bearing_od'],
'depth':SEAT['bearing_width'],'fit':SEAT['seat_fit'],
'hub':'Choose which pulley faces have a hub to extend the shaft contact area.|A hub on the lower face may need supports.',
'hub_d':'Outside diameter of the hub.|Leave room between the outer hub wall and the mounting rows.',
'hub_h':'Amount the hub projects from each selected end.|Both ends adds twice this amount to the overall height.',
'travel':'Distance the idler center can move in the tensioning slot.|The slot extends beyond this distance by the hole diameter.',
'back':'Select a plain belt, a cloth wrap, cord channels or both reinforcements.|Cord channels add ridges to the outside. Cloth and cord are supplied separately.',
'lines':'TPU thickness under the tooth valleys, based on outer wall line width.|One line is 0.42 mm in the built-in profile. Two lines are 0.84 mm. Select Custom thickness to enter a value.',
'cords':'Number of parallel cord channels across the belt width.',
'groove':'Depth of the cord channels on the back of the belt.|Raised lands keep the specified backing material under the channels.',
'slip':'Radial clearance between the belt and wrapping jig.|A larger value makes the jig smaller so it is easier to remove.',
}
EXTRA.update({'gt_'+k:v for k,v in TIMING.items()})

GEAR={
**CIRCULAR,
'kind':'Select a single gear, meshing pair, stacked gears or a rack and pinion.|A compound stack makes one solid. A bolt-together stack makes separate stages.',
'source':'Choose grid-compatible presets or set custom tooth counts and sizes.|Use the same tooth family on mating preset gears.',
'family':'Choose the tooth size and shape for the preset gear set.|Standard, Medium and Heavy use different modules. Stub shortens the teeth. Choose matching families for a pair.',
'stub':'Shorten the tooth height while retaining the selected module.|Use the same setting for the mating gear.',
'grid':'Center spacing of the mounting grid.|Gear presets and the compatible mate search use this spacing.',
'module':'Pitch diameter divided by tooth count, in mm.|A larger module gives larger teeth and a larger gear at the same count. Both gears in a pair need the same module.',
'fit_spaces':'Limit matches to a particular shaft spacing in grid pitches.|Use 0 to search all available spacings.',
'fit_driver':'Choose a tooth count that fits the available diameter.|Automatic selects from the calculated candidates.',
'fit_mate':'Choose a mating tooth count that gives a whole grid spacing.|The choices depend on the driver size and the available space.',
'sizing':'Enter tooth counts directly or calculate them from the shaft spacing and turn ratio.',
'spaces':'Distance between gear axes in whole grid pitches.|Three standard spaces give 38.1 mm between shaft centers.',
'ratioA':'Number of input turns for the chosen number of output turns.|Driver 2 and driven 1 means the driver turns twice for each output turn.',
'ratioB':'Number of output turns for the selected input turns.|The generator checks that the ratio and spacing give whole tooth counts.',
'stages':'Number of gears sharing the same axis in the stack.',
'teeth':'Number of teeth on the gear.|At the same module, more teeth increase pitch diameter.',
'driver':'Tooth count on the input gear or pinion.|Changing this changes the ratio or the travel of the rack per turn.',
'mate':'Tooth count on the driven gear.|Twice the driver count gives half the driver speed.',
'stack1':'Tooth count on the bottom gear in the stack.',
'stack2':'Tooth count on the second gear in the stack.',
'stack3':'Tooth count on the third gear in the stack.',
'space1':'Distance between the first and second gear faces.|A bolt-together stack can use a separate spacer. Zero puts the faces together.',
'space2':'Distance between the second and third gear faces.|Check that the upper gear can print without unsupported overhangs.',
'face3':'Thickness of the third gear measured along the shaft.',
'rack_teeth':'Length of the rack in teeth.|Each tooth adds one circular pitch to the rack length.',
'rack_back':'Material behind the rack tooth roots.|Increase this to leave space for mounting holes.',
'rpm':'Input speed used to calculate the expected output speed or rack motion.|Changing the speed does not resize the gear.',
'rack_holes':'Drill mounting holes along the rack at the grid pitch.',
'rack_bore':'Through diameter for the rack mounting bolts.',
'center':'Choose the shaft profile or one or two bearing seats.|A larger opening or bearing leaves less room for the hub and mounting pattern.',
'flat':EXTRA['pulley_flat'],
'key_w':'Width of the rectangular keyway cut from the round bore.',
'key_d':'Depth of the keyway measured outward from the shaft radius.',
'bearing':SEAT['seat'],'bearing_id':SEAT['bearing_id'],'bearing_od':SEAT['bearing_od'],'bearing_w':SEAT['bearing_width'],
'rings':CIRCULAR['circles'],
'stackrings':'Number of matching bolt circles through all stages.|Each row must fit the smallest stage and clear its teeth.',
'ring_target':'Select the gear or gears to drill.|Choose Driven if only the larger driven gear has enough room for bolts.',
'web':'Choose a solid face, spokes or weight-saving windows.|Openings stay between the mounting band and the material supporting the teeth.',
'windows':'Number of openings around the gear.|More openings leave less space for each spoke.',
'rim':'Material left under the tooth roots before a window begins.|Zero uses the minimum for this print mode.',
'web_angle':'Rotate the first window around the shaft.|Automatic spoke placement can set the angle from the bridges between curved slots.',
'outer_line':BASE['outer_w'],'initial':BASE['first_w'],'nozzle':BASE['tool_size'],'layer':BASE['layer_h'],
'wall':'Minimum material allowed around openings or between printed features.|Increase for thicker walls. Smaller gears may then need fewer openings.',
'tip':'Minimum acceptable width at the end of each tooth.|If the teeth are too fine, use a larger module.',
'base':'Minimum solid thickness required under a recess or a bearing pocket.',
'min_rim':'Minimum radial material between a window and the tooth roots.',
'strict':'Reject supported overhangs flagged by the flat-print checks.|When cleared, check the warnings and inspect the model in your slicer.',
}
GEAR['rack_preset']=GEAR['rack_teeth']
GROUPS={
'print_options':'Choose which way this part will be printed. Horizontal mounting holes can receive an upward roof.',
'settings':'Load a preset or revise a part already built in this design.',
'profile':'Set the common grid, hardware sizes and extrusion dimensions.',
'addons':'Set the dimensions and features of the selected accessory.',
'bearing_options':'Choose how many housings to place and how to handle holes and slots near them.',
'gears_main':'Choose the gear type, tooth dimensions and sizing method.',
'gears_center':'Choose how the gear locates on the axle or bearing.',
'gears_mount':'Add up to three concentric rows of holes or slots.',
'gears_web':'Control openings in the face and how much material supports the teeth.',
'gears_print':'Set minimum printable dimensions for the selected printer.',
'bevel':'Break sharp edges on the selected faces.|Use 0 for any edge type that should stay square.',
'output':'Make more than one set or export parts after a successful build.',
}
POSITION={'corner':'Select the corner used as the origin for the bearing center.|X and Y measure inward from the original rectangular plate.'}
BASE.update({
    'general_help':'Choose a part from the first menu when you are ready to build.',
    'save_defaults':'Save shared settings on this computer and keep the dialog open.',
    'restore_defaults':'Load factory defaults into the form. Use Save defaults or OK to keep them. Named presets are unchanged.',
    'kind':'Select General Settings to edit defaults or choose a part to generate.',
    'ext_spacer_layout':'Use Connected circle for curved links, Full-width ring for a solid band, or Connected polygon for straight links.',
})
BASE['part_family']='Choose a part or open General Settings to change the defaults.'
EXTRA['length']='Length in grid positions. A pivot channel includes its ends and openings in this length. On a custom bracket this sets the minimum arm length before extensions. An outer locking hole can extend it further.'
EXTRA['spacer_layout']=BASE.pop('ext_spacer_layout')
def hint(key):
    if key in GROUPS:return GROUPS[key]
    if key.startswith('bearing_group_'):return 'Set the center and dimensions for this bearing housing.'
    b=re.fullmatch(r'b[0-9]+_(.*)',key)
    if b:return POSITION.get(b[1]) or SEAT.get(b[1])
    m=re.fullmatch(r'(ext_ring_|gear_)([a-z]+)[123]',key)
    if m and m[2] in ROW:
        if m[1]=='gear_' and m[2]=='travel':
            return 'Bolt travel between rounded end centers, in mm.|For a straight slot, total length equals travel plus slot width. For a curved slot, enter the centerline arc length.'
        return ROW[m[2]]
    if key.startswith('gear_'):
        return GEAR.get(re.sub(r'^select[0-9]+_','',key[5:]))
    if key.startswith('ext_'):return EXTRA.get(key[4:])
    return BASE.get(key)

def install(inputs):
    """Attach once after creation. Preserve earlier hints on specialized fields."""
    for item in inputs:
        k=item.id
        if k in GROUPS or k=='print_options' or k.startswith('bearing_group_'):
            install(item.children)
        helptext=hint(k)
        if not helptext:continue
        short,_,details=helptext.partition('|')
        item.tooltip=short
        if details:
            try:item.tooltipDescription=escape(details)
            except (AttributeError,RuntimeError):pass
