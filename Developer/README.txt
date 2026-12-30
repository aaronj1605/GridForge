Optional local checks outside Fusion

Version 2.22 Beta 12

check_beta12.py covers fast length changes, row notifications, silent
edits and invalid length recovery on channels.

check_beta11.py simulates a missed preview, spinner edits and export
of several STEP files after the command closes. check_pivots222.py
samples the rounded 180° inner channel at 5° intervals.

check_events222.py covers duplicate numeric events, valid and invalid
expressions, reset, preview recovery, preview delays and cancellation.
It simulates Fusion events. Mouse behavior requires a live Fusion check.

check_end_slots222.py measures plate slots, channel ends and bearing lips.
check_grid222.py compares mounting coordinates across part families.
It checks 1,188 nested assemblies with widths 2 through 12, three
pitch and clearance combinations, nine profile pairs and four inner
fits. check_pivots222.py checks the finished three-row solids plus
the solid inner bottom on a two-pitch assembly.

check_pivots222.py samples the rounded arm every 5 degrees from 0 to
90 with separate bottom and side clearances.

check_channels222.py covers the independent bottom controls and preset
restoration. check_pivots222.py measures the opening at either end and
checks the full-length base on both members.

check_parts215.py checks both faces of curved and straight spacer links.
check_pivots222.py also rebuilds the rectangular and rounded slotted wall
examples, checks both arcs and tests STEP and STL output.

check_channels222.py simulates the compact rows, saved profiles, custom
arm length, error recovery and assembly preview. check_pivots222.py builds
the two arms, verifies the pin positions and measures clearance between
solid bodies at selected angles. Use Skyedive.txt for live Fusion checks.


From the full package root, run python Developer/run_checks.py --quick
for the simulated Fusion tests. Add CadQuery 2.7 and omit --quick for
all checks, including the sampled gear profile clearance test.

check_preview222.py covers deferred sizing, preview copies, command
cleanup, refresh and final builds. check_meshing222.py checks 20T/20T,
20T/40T and 24T/41T at nine positions per pitch plus a half-tooth error.
It measures nominal profile clearance only. To verify example gear files,
run python Developer/check_gears.py --only grid spoked --out ../gear-check

Run python Developer/package_beta.py ../build from a clean source tree.
This produces one ZIP with the add-in, examples and checks.

Version 2.21

part_settings caches a plain stock layout in the command's existing
single-entry PlanCache. Keep all stock geometry inputs in geo.DEFAULTS.
print_profile.stock applies the current orientation without editing the
cached features. The dialog-only _stock_layout stays out of build settings.
Fusion still creates stock with the current parameter prefix and origin.

check_controls218 exercises repeated reads, changes to the print face,
invalid spacer settings and the suggested pocket and slot dimensions.

Version 2.20

GridForge.py owns the Fusion command and event handlers. The form and
command state are passed to part_dialog.arrange and part_settings.read.
The same settings reader serves validation, preview and execution.
part_dialog.summary formats the result. fusion_build.build accepts the
current design and either builds stock or calls gear_build for a plan.

workflow.restore uses recipe_migration.upgrade before applying controls.
The saved format remains 218. Keep that number stable until the stored
fields change. workflow.generate coordinates revision visibility, copies
and persistence. fusion_output handles orientation and STL/STEP output.

check_controls218.py also verifies prior recipe conversion, dispatch
to the current design and export settings with simulated Fusion calls.
check_controls215.py still tests the actual hex sketch fallback.

Version 2.19

check_controls218.py also covers cross-part resets, bearing and slot
selection, inactive relief and preview retry. The settings schema stays
at 218. check_pairs28.py uses Developer/fixtures/wheel-pairs.zip so
the developer tests can run without the Models folder.

Version 2.18

check_controls218.py tests the native panel order, section resets,
field visibility, placement limits, orientation transforms, switching
parts and restoring older presets using a mock Fusion command.
check_parts218.py builds six box orientations and a single-wall case.
It probes openings in the solid after chamfering. It also checks
U, C and Z walls, upright slot ends and bounded plate layouts.
To rebuild the three samples run python check_parts218.py new-examples-218
from Developer with the CAD dependencies installed.

Version 2.17

check_bearings217.py verifies the eleven menus, stored bearing numbers,
shared and mixed plate seats, custom dimensions and part changes.
check_bearings.py measures the seat walls and shoulders on both new
mounts. It also builds a plate with both bearing sizes.

Version 2.16

check_controls216.py tests control order, motor templates, travel
limits, pattern selection and migration. check_parts216.py inspects
nine finished motor plates. To export and reload the models, run

python check_parts216.py new-examples-216

See Skyedive.txt for the manual Fusion checks. The quick command runs
19 suites without CAD packages. The full command runs all 42 suites.

Version 2.15

check_controls215.py tests the new landing page, local overrides,
defaults storage, preview recovery, hex solver fallback and rotation.
check_parts215.py builds the 16 new models, measures the curved links,
checks for actual hex cuts and rejects a missing recess. For the full
STL and STEP round trip run

python check_parts215.py new-examples-215

These tests use simulated Fusion events and separate OpenCascade solids.
For the live Fusion checklist, see Skyedive.txt.

Version 2.14

check_controls214.py covers pattern transfer, bearing faces, changing
shaft sizes, arm extensions and migration. check_parts214.py builds
21 cases. To regenerate the 24 STEP and STL pairs in an empty folder run

python check_parts214.py new-examples-214

Version 2.13

check_preview213.py exercises the native event fallback with a mock
command. check_options213.py covers the new controls and fixes.
check_defaults213.py builds all simulated dialog defaults, including
all motor templates, as offline solids. check_parts213.py checks the
new geometry. To export the 20 example pairs to an empty folder run

python check_parts213.py new-examples-213


Run these commands in Developer. The quick check uses only standard
Python libraries. The full run requires CadQuery 2.7. One worker is
the default. Choose fewer workers if memory is limited.

python run_checks.py --quick
python run_checks.py --jobs 4

The runner starts each suite in a new Python process, reports every
failure and returns a nonzero exit code on failure. The full run has
40 suites. The models suite calls four additional modules internally.
No tests write to your real Fusion preset folder. To regenerate the five
2.12 example pairs, give the runner a new directory with --examples or run

python check_solids212.py --export new-examples

check_release212.py covers the simulated dialog, old tire dimensions,
preset recovery, revisions, changing controls and repeated planning.
check_solids212.py checks 24 clamp combinations, six bearing plates,
four smooth tires and two GT2 pulleys. It counts the distinct openings,
measures the minimum bridge on the lower face and verifies the tire wall.
REVIEW-2.12.md summarizes the follow-up review.

Individual checks

Use Python 3 with CadQuery 2.7 and the DejaVu Sans font for the coupon.
Run from this folder. Supply a new output path to keep reference files.

python check_dialog.py
python check_gear_rules.py
python check_gear_fit.py gear_fit_test
python check_timing_rules.py
python check_timing.py timing_test
python check_models.py --out grid
python check_gears.py --out gear_tests
python check_extras.py accessories
python check_edges.py finished
python check_options24.py options_test
python check_bearings.py bearing_test
python check_joints.py joints

make_coupon.py rebuilds the fit card in the adjacent Print-check folder.
check_dialog.py uses simulated Fusion inputs and temporary settings.
check_edges.py feeds actual OpenCascade planar loops to the edge
selector, then chamfers them using OpenCascade. check_models.py,
check_extras.py and check_gears.py check the basic geometry separately.
Only scripts inside the GridForge folder run under Fusion.
No add-in dependencies need to be installed manually.

check_options24.py tests bearing seats, bores, pulley sections, mount
patterns, crank radii, fillets and invalid configurations. With an output
folder it also checks STL edge closure, mesh volumes and STEP reimports.
The offline CAD kernel builds each taper from the two endpoint radii.
Fusion uses the signed draft angle and checks material on both sides of
each slope. Runtime verification steps are in the top-level Skyedive.txt.

check_timing_rules.py compares sampled arc profiles at matching pitch
coordinates, verifies length and center solutions, and exercises invalid
selections. check_timing.py verifies actual closed solids, material probes
and finished edges. With an output directory it checks the sample files
including thin-wall STL volumes and STEP import. All tests run offline.

check_bearings.py builds 21 solid models, including the offset 4 x 7 case.
With a folder argument it exports twelve example pairs, checks the meshes
and reimports the STEP files. check_dialog.py also delivers events with
only the changed input group to test nested dropdown handling.

Version 2.8 checks

python check_28.py
python check_pairs28.py

The first script checks 35 solids and invalid inputs. Supply an optional
new output folder for the 22 reference parts with STEP and STL checks.
The second script reads the supplied STEP pairs to compare aligned
overlap with interference at half a tooth of rotation. No files are
modified. check_dialog.py also tests controls and migration.

Version 2.9 checks

python check_feedback29.py
python check_radial29.py

The feedback test drives simulated grouped inputs, checks hover help,
preview dispatch and recovery after a rejected input. The radial test
builds 18 solids with CadQuery, checks slot profiles and probes the ends
of the cuts before and after chamfering. Pass a new directory to export
the default slotted wheel and smooth tire as STL and STEP.

Version 2.10 checks

python check_preview210.py
python check_holder210.py

The first script simulates automatic and missed Fusion preview events
on wheel-only and tire-only starts. The second compares actual hole
centers across 22 layouts and uses CadQuery to verify mating faces,
shaft and bolt clearances. Supply a directory argument to export and
reimport the 608 mount and matching wheel.

Version 2.11 checks

python check_settings211.py
python check_window211.py

The settings check uses a simulated dialog and a temporary settings
folder to check defaults, overrides, saved profiles, previous revisions
and bearing help. The geometry check uses CadQuery to check adjacent
tangents, material retention and eight chamfered solids. An optional
directory argument exports the wheel, circular plate and spur gear as
STEP and STL files.
