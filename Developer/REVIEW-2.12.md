# GridForge 2.12 follow-up review

The seven issues reproduced during the 2.11 review have regression tests.
The full offline run passed 22 of 22 suites. The 2.11 archive remains unchanged.

| Area | Evidence from the checks |
| --- | --- |
| Bearing plate splits | Both slot orientations retained eight openings. The minimum distance between the nearest two openings measured 2.15 mm before beveling and 1.35 mm afterward. The other policies gave four or zero openings as requested. |
| Smooth tire | At ID adjustments of -0.40, +0.10, +1.00 and +2.00 mm, the inner and outer cylindrical surfaces remained 1.35 mm apart. |
| Plate stock and wheels | A tire-only preview passed with 0.8 mm stock and separately with 8 mm pitch. The wheel kept its 0.8 mm outside chamfer setting with stock as thin as 0.8 mm. |
| Automatic GT2 sizing | With a 1 to 2 ratio and three spaces, one driven row changed the choice from 26T / 52T to 33T / 66T. Both finished pulleys passed. The driven part had four mounting holes. Manual undersized counts were rejected. |
| Clamps | Both screw ends, captured nut entrances where present and shaft bores were checked across 24 body, shape and fastening combinations. Slit faces stayed out of the screw edge selection. |
| Revisions | Two copies failed validation. A simulated preview and a failed build left the original visible. A successful revision built at the saved origin and then hid the original. |
| Presets | Invalid structure, unreadable JSON, duplicate keys, a changed file and a simulated replacement failure left the original bytes intact. Settings tests used temporary directories. |

## Additional checks

- Loaded factory snapshots from versions 2.3 through 2.11 together in one test book. Each remained intact after re-saving. The default smooth tire from 2.7, 2.8 and 2.11 kept its 60.8 mm outside diameter when loaded as a prior build.
- Measured the accessory planner in a simulated wheel edit, validation, idle check and preview. The same sequence went from four calls to one. Changing the diameter required another call. An invalid expression still blocked validation. This measures call count only.
- The five example solids were checked for connected material. The export checks verify closed STL meshes, compare mesh volumes, and reopen the STEP files to check validity and volume.

## Code organization

Shared dimensions and printer defaults live in standards.py. The common profile
types in profiles.py allow mounting patterns to operate independently of the
gear and timing generators. Accessory planning dispatches by part family.
The dialog updates controls separately from computing results and displaying
summaries. The per-command cache stores plain plans, with fresh notes and
placement data for each build. Preset loading and replacement are separate
from Fusion control handling.

## Still to verify

Desktop Fusion and physical prints were unavailable. Use the desktop checklist
in Skyedive.txt to check event timing, the native chamfer operation, cancellation
and export. Check actual bearing fit and belt tension on a trial assembly.
