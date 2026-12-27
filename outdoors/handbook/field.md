# Turn a location into a useful scene

Start by writing the question a visitor should be able to answer after watching the animation. In a trail map, it might be where a sharp turn occurs relative to an elevation change. In a garden plan, it might be whether a path still fits after rows are staggered.

These two projects use the same production method. Preserve the measurements. Make an alternate drawing. Compare both on the screen where the result will be used. The question determines what counts as an error.

## Map a line without losing the turns

Open the [trail atlas](../trails/index.html). Choose a line and stop the marker at a tight turn. Zoom in, then fit the entire line. Follow the same point on the elevation chart. It should continue to identify the same place on the route.

The bundled examples use a [2015 National Park Service archive](https://catalog.data.gov/dataset/grand-canyon-national-park-trail-gis-dataset). Heights are estimates based on [USGS elevation data](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer). These lines are historical illustrations. They cannot establish current trail access, safety or journey time.

For a private route, load a GPX track or GeoJSON line. Keep disconnected sections separate. Where elevations are missing, omit the profile instead of drawing zero-height valleys. Confirm the units of the source. The viewer expects geographic coordinates and heights in meters. The imported line uses a plain grid and stays on your device.

Keep two copies in memory. The source line supplies distance, marker movement and the elevation profile. Only the drawing copy can lose points. This makes it possible to change drawing quality without moving the underlying subject.

## Test the picture and the distance

The first simplification pass in the atlas came within 0.75 CSS pixels of the source in every test yet missed the length requirement in every case. Many tiny shortcuts added up. A publisher checking only the biggest visible displacement would have accepted all of them.

The revised pass starts with a drawing tolerance. It measures both the displacement and the fraction of horizontal length lost. If either exceeds the selected limit it reduces the tolerance and measures again. The project chose 0.75 CSS pixels and 0.25 percent length loss for this drawing. Your application may need different limits.

| Measured on four archive lines at nine screen sizes | Cases meeting both limits | Largest offset |
| --- | --- | --- |
| First pass | 0 of 36 | 0.749 pixels |
| Refined drawing | 36 of 36 | 0.366 pixels |

[Read the stored attempts](../trails/results.json). Recheck the steepest-looking switchbacks by eye after the numbers pass. A line can obey a tolerance and still be difficult to see against shaded relief. Save a wide shot to explain the whole route and a close shot to show the turn. Mark any compressed time in the caption.

## Reserve access before counting plants

In the [bed planner](../garden/index.html), reset the example. Draw a 112 by 44 inch interior. Set spacing to 8 inches, reach to 24 inches from either long edge and the clear strip to 24 inches at the center. The example spacing sits inside the range in the [Colorado State University Extension guide to block planting](https://extension.colostate.edu/resource/block-style-layout-in-raised-bed-vegetable-gardens/).

Compare the starting grid and the best layout found. The former contains 50 positions. The search compared 80 layouts and found 60 with the same strip. Export the displayed points. Check one near each edge of the path and one near a corner. Each pair of coordinates is measured from the top and left inside edges.

The geometry check considers spacing circles, the reserved strip and the selected reach limits. It assumes the same spacing for every plant. It cannot predict sunlight, disease, final yield or how easily a particular gardener can reach. The growth animation is an illustration. Keep any claim about harvest dates out of the recording.

## Give viewers a useful choice

For a nursery order, put the count and the chosen spacing next to the exported coordinates. For a design meeting, place the two layouts side by side at the same scale. Switch between the woodcut and blue ink treatments to check legibility. If color is the only way to tell one area from another, add labels before publication.

For a route briefing, open a real line with permission and check which details must be hidden. A route starting at a private home may need its first and last section removed in a working copy. A local viewer avoids uploading the input. Publishing a screen recording can still expose a location.

## Make a handoff someone can check

Send the source date, unit conventions, drawing version and one example of a known failure with the deliverable. Provide a way to open the underlying numbers. Include the intended use and a sentence that limits the claim.

For the atlas, an appropriate claim is that the refined rendering met both drawing tolerances on the archive cases. For the planter, the claim is that one arrangement fit ten additional positions under the stated assumptions. Those are useful, checkable statements a reader can take into the next meeting.

[Watch the trail film](../sound/trail.mp4) · [Watch the planting film](../sound/garden.mp4) · [Write a project brief](brief.html)
