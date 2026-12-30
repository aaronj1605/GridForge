# GridForge 2.22 Beta 12

## Install in Autodesk Fusion

1. Extract the ZIP to a permanent folder. Only **GridForge** is required.
2. In **Utilities > Scripts and Add-Ins > Add-Ins**, select **+** and choose the **GridForge** folder. Select **GridForge.manifest** if prompted.
3. Select **GridForge** and click **Run**. Open a design with history enabled and choose **Design > Solid > Create > GridForge**.

To update, stop GridForge, back up its installed folder and replace the entire folder with the new **GridForge** folder. Restart Fusion.

## Use

Choose a part, enter its dimensions and check the preview. Click **OK** to create it. **Presets and export** contains the saved settings and STEP and STL options.

The preview waits one second after an edit unless you saved a different delay. **Immediate** waits 0.4 seconds after the last channel length arrow click and 0.25 seconds for other arrows. **Refresh preview** and **OK** skip the wait.

For a pivot, choose **Channels > U-channel > Complete pivot assembly**. Both default lengths are five pitches, or 63.5 mm. Use **Pivot and locking** to adjust the centered 180° slot or open either bottom for travel. To keep the outer bottom full and allow movement in both directions, select **Inner fit > Rounded 180°**.

For a flat plate, use **Pivot and locking > End pivot slots**. For a single U, C or box channel, enable **Angle slots in walls**.

See [the setup guide](START-HERE.txt) for the new controls.

For a small test print, open [GridForge-Mini-Fit.stl](Print-check/Beta12/GridForge-Mini-Fit.stl) in millimeters. The same folder contains each part separately and a small rounded pivot pair.
