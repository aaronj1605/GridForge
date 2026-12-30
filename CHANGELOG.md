# GridForge change history

## 2.22 Beta 12

- Recheck channel lengths before preview and avoid resetting the menu during rapid edits.
- Label bracket patterns by their original planes and separate rounded inner length from bottom web length.

## 2.22 Beta 11

- Defer spinner rebuilds, retry missed pivot previews and clear stale feedback.
- Export separate STEP files for solids that share a component.
- Add Rounded 180° for clearance at both ends of a nested channel.
- Reduce gear chamfer scans and log slow gear builds.

## 2.22 Beta 10

- Added a saved preview delay of up to five seconds after the last edit. Refresh preview and OK still act immediately.

## 2.22 Beta 9

- Ignore repeated number events when both the value and expression are unchanged.
- Keep table and caption events from triggering dialog resizes. Restore status text after a successful preview retry.
- Clear queued work and dialog state on exit.

## 2.22 Beta 8

- Turn preset slots inward at wall edges. Keep custom angles and manual pivot positions.
- Show invalid settings beside the pivot controls. Keep the last matching preview when available and block OK until corrected.
- Reset hidden pivot options and keep the selected height when switching outputs. Convert radius units using the current pitch.

## 2.22 Beta 7

- Use finished lengths for both pivot channels. Include end geometry within the selected length.
- Start with full bottoms, 5 × 5 walls and a centered 180° arc. Allow independent openings at either end.
- Add grid-based end slots to plates and channel walls. Keep the pivot and usable grid holes when resizing the arc.
- Add local bearing lips to thin circular plates.
- Update the STEP and STL channel examples and add dimensional checks.

## 2.22 Beta 6

- Keep inner and outer channel bottoms and box tops on a common grid. Omit rows that lack fastener clearance. Place optional end pivots on whole pitches.
- Match opposite U and C walls with unequal bends, project C return holes from the bottom and retain rows on tall Z webs.
- Keep corner bearing centers and adjustable arm patterns on their mounting grid.
- Match diagonal spacer circles to wheels and gears. Preserve the radius when changing to a custom count.
- Check channel rows against plate positions and rebuilt solids.

## 2.22 Beta 5

- Add Rounded flush and Rounded custom length as inner pivot channel options. Keep Standard for earlier presets.
- Set swing clearance independently of side clearance. Rotate the assembled preview about the local pivot of each member.
- Exclude recessed web joints from end chamfers.

## 2.22 Beta 4

- Set the inner and outer channel bottoms independently. Fill the whole straight section or leave a measured opening at either end.
- Keep the wall dimensions and hole positions when switching ends. Restore automatic clearance for older joint recipes.
- Warn if a connecting plate enters the space reserved for movement.

## 2.22 Beta 3

- Cut pivots and arcs directly into rectangular U, C and box channel walls. Choose one or both sides and adjust the connecting web. Optional half-round ends match the wall height.
- Finish both rims of connected circles and polygons. Curved links use a small blend where the pads meet the arcs.
- Show Single spur gear and Gear pair once each. Load older Spur gear and Spur pair presets under the new names.

## 2.22 Beta 2

- Group U, C, box and Z profiles under Channels. Retain the profile names in saved recipes.
- Add nested U, C and box channel joints with free, adjustable, fixed and indexed motion. Preview the assembly and generate the parts separately.
- Keep length visible for adjustable brackets when a custom plate includes an arm.
- Group related settings and place short controls side by side. Move chamfers to Advanced settings.
- Add dialog and solid checks for the new controls, clearance, pivot seats and pin positions.

## 2.22 Beta 1

- Restore the dialog height after Fusion expands a section.
- Reuse unchanged temporary preview bodies. Rebuild on Refresh preview or OK.
- Check for incomplete preview copies and avoid duplicating bodies after a failed cleanup.
- Keep the public GitHub package limited to the add-in and quick start.

## 2.21

- Reuse a validated layout for beams, flat plates without bearings, angle brackets and connected spacers during repeated dialog checks.
- Calculate hole offset cutouts once per layout. Apply print direction to the plain layout so switching back to a flat print keeps the holes round.
- Show the maximum pocket depth, required slot span or minimum spacer grid steps when those settings conflict.

## 2.20

- Moved sketch and solid construction, settings validation, dialog layout, recipe migration and output into separate modules.
- Kept the previous preset format and stable control IDs.
- Added checks for export options, prior recipes and build dispatch. Repeated export warnings now appear once in the order encountered.

## 2.19

- Reset only the selected part. Keep beam and plate recesses, manual patterns, slot travel and saving dimensions separate.
- Keep independent bearing selections for plates, gussets and box channels.
- Explain inactive teardrops and hide unused custom roof dimensions.
- Retry failed preview event registration and restore the summary on a successful redraw.
- Bundle the reference wheel and tire STEP files with the offline tests.

## 2.18.1

- Fixed the Fusion startup error in menus.py by assigning section names only during creation.
- Switched teardrop face selection to fixed checkboxes. Older saved selections map to the same physical walls.
- Removed button fallbacks that tried to rename existing inputs. Added read-only input names to the simulated Fusion dialog.

## 2.18

- Put Basic dimensions first and grouped optional settings by task. Added section resets and automatic expansion for common errors.
- Added last column and row limits for plates and centered slot travel for plates and beams.
- Moved print orientation and teardrops to each supported part. Named bed faces control roof direction. Automatic and manual wall selection work independently of rotating the generated model.
- Included three box-channel examples in STEP and STL in the full package.

## 2.17

- Added 678ZZ and 688ZZ to every bearing size menu. All presets now show ID, OD and width in millimeters.
- Kept existing bearing defaults, fit adjustments and saved preset numbers.
- Included two bearing mounts and a plate with both sizes in the full release.

## 2.16

- Renamed the add-in to GridForge. Old presets, global settings and saved build recipes remain readable. New saves use a separate folder.
- Moved **Match height to width** next to the box channel dimensions.
- Added motor plate sizing, corner radius, thickness and motor placement options.
- Separated frame hole and slot patterns from motor travel. Adjustment slots extend the pilot or servo opening to match.
- Added tests for the dialog, migration and solid geometry. The full release includes nine new STEP and STL pairs.

See [2.16 examples](UPDATES-2.16.txt).

## 2.15

Added General Settings, local overrides, directional teardrop holes, curved spacer links and revised hex recesses.

## 2.14

Added box channels, mount pattern transfer, pivot arm extensions and selectable shaft sizes.

## 2.13

Updated preview controls, gear sizing, motor templates and bracket options.

## 2.12

Revised part validation, presets and the offline test runner.
