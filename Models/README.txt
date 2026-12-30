GridForge 2.22 reference solids

Updates-2.22 contains the inner and outer U-channels for the Beta 6
grid check. The standard fit uses a 5 x 3 x 2 outer setting, inner
length 5 and automatic clearance. At 12.7 mm pitch, the five holes
in the inner bottom match the middle row of the outer bottom. Each
file uses local coordinates with the pivot at Y = 0. Center the widths
on the same line to compare the bottom patterns.

Updates-2.17 contains Mount-678ZZ, Mount-688ZZ and Plate-678ZZ-688ZZ.
The seats use the standard +0.15 mm adjustment. The 9 x 5 plate locates
the bearings at column 3 and column 7 in row 3, 50.8 mm apart.

Updates-2.16 contains nine motor plates in STEP and STL. The examples
include a NEMA 17 with belt adjustment, an offset stepper, frame slots,
a sliding servo, a DC motor and a custom square pattern. See
Guides/GridForge-2.16.png and UPDATES-2.16.txt in the full ZIP.

Updates-2.15 contains 16 pairs including the seven-position slotted
beam, the corner plate, narrow spacer rings and directional teardrops.
The 608 example uses +Y as the print direction. Its seat remains round.
See UPDATES-2.15.txt and Guides/Parts-2.15.png. Files from older
versions remain in the corresponding folders.

The files are in millimeters. Pick either STEP for a CAD solid or STL
for a print mesh. Each file represents one part with edge finishing.
Import at 100% scale and arrange parts individually on the build plate.

Updates-2.12
Plate-7x4-608-slots   88.9 x 50.8 base, 608 at (44.45, 25.60), eight slots
Tire-wall-1.35mm      Smooth tire, 50.90 ID, 53.60 OD, 12.7 width
Collar-8mm-captive    8.15 bore, cut corners, M5 screw and captured nut
GT2-33T               Driver pulley, 5.3 bore
GT2-66T               Driven pulley, four 5.3 holes on a 25.4 circle

The GT2 pair takes a nominal 89T belt at 38.040 centers. Select Complete
drive in the generator to make a belt too. See UPDATES-2.12.txt for the
matching settings. The five examples are independent parts.

Earlier folders contain the original reference models for each version.
Older smooth tires were measured from the wheel before fitting. A smooth
tire made with the same preset in 2.12 can therefore have a different OD.

Bracket-joints
Five versions of a one-column 3 x 3 bracket, with 3.175 mm bracket
and stock thicknesses. The inner starts at position 2. All four outer
examples start at position 1 on both legs to illustrate the calculator.
Check fastener clearance before installing bolts in both first rows.
Positions can be moved to 2 independently in the generator.

Grid
The longer outer 10 x 2 bracket is two columns wide. The base starts at
1 with end holes and a slot. The upright starts at 2 and has one row of
holes. The inner 5 x 3 has a lengthwise slot, and the wide 3 x 3 has
slots across the base. Print angle parts on their sides if practical.
The beam pockets open on the bottom. Place them face up for printing.
The spacer is 10 mm outside diameter and 6.35 mm long.

Gears
Choose both gears in the same family. Each is 4 mm wide. See GEARS.txt
and Guides/Gear-compatibility.png for the axle spacing and tooth counts.
Keep gear faces flat on the bed and inspect the tooth paths.

Accessories
11 is in Timing. Both 04 parts make one adjustable
bracket. The bearing holder is for a nominal 625 with +0.15 mm on the OD.
The smooth tire and wheel are separate. Fit-test the tire before relying
on retention. Calibrate clamp slit and shaft bore together. Smooth bores
do not lock a gear or wheel to a shaft.

The accessories are examples for trial assembly. No hardware is included.
Verify print orientation, supports, dimensions and strength on your printer.

The 2.5 defaults have a 2 mm gusset fillet, a 9 mm flat pulley track
with an upper 45 degree taper, a 50.8 mm end pin crank and a NEMA 17
mount. The four frame holes on that mount are 76.2 x 25.4 mm apart.

Options
The other eight drive mounts supplement 13-Motor-mount in Accessories.
The 8 mm collar and crank have an 8.15 mm bore. The custom pulley has
8.2 mm bore, 12 mm flat width and two 3 mm flares. The other two pulleys
retain 9 mm flat width. The 8 x 16 x 5 holder has a 16.15 mm seat and a
12.8 mm rear opening. All dimensions are CAD targets before printing.

Timing
Drive           24T and 48T, 5.3 bores, 100T belt and wrapping jig
8mm-shaft       Same pulleys with 8.15 round bores
Cord            Two cord channels, same pitch and 6 mm belt width
Thicker-back    Smooth belt with 0.90 mm backing, same tooth side
D-shaft         24T, 5.15 bore with 0.5 flat, upper hub, lower flange
Idler-kit       Smooth 625 idler with sliding plate and inner race spacer
Smooth-idler    25.4 OD with 625 seat
Toothed-idler   36T with 625 seat
Stepped         48T lower and 24T upper tracks on one 5.3 bore

Choose one belt. The three sample loops have the same ID profile. The
jig from Drive fits all three. The kit includes only printable parts.
Mounting screws, bearings and attachment to the shafts are separate.
See GT2.txt in the top-level folder for the fit test and dimensions.

Gear-fit
The 24T driver and 36T driven gear use module 1.27 mm, a 6.35 mm face
width and 5.3 mm bores. Mount their centers three spaces apart on the
12.7 mm grid. See GEARS.txt for the matching dialog settings.
