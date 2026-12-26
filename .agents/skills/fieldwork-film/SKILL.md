---
name: fieldwork-film
description: Write and render a Fieldwork animal film with shared world time, a cast, prop handoffs and moving cameras. Use when a story needs blocking, framing or a repeatable export.
---

# Fieldwork Film

Start from `docs/film.md` in a Fieldwork checkout. Preserve the delivered short and all original footage.

## Steps

1. Copy a story and its coverage sheet to new filenames or use New story in Story studio. Write one visible action for each cut. Define actors, scale, entry point, gait, eye line and object ownership on one world clock.

   The story loads, and every referenced actor or prop has a unique ID and a valid interval.

2. Block entrance, reaction and exit in the wide shot. Add camera targets, onset and release cues, then trim. Use `from` and `to` for world time, `duration` for screen time and `trim` to preserve an existing lens curve after a split.

   Seeking to a frame before and after a cut gives the same prop owner, body placement and direction of travel.

3. Update the coverage sheet to name what must remain visible, the inset and any match cuts. Run `node tools/audit-framing.mjs STORY`, `node tools/audit-story.mjs STORY` and `node tools/audit-object.mjs STORY` using the saved JSON path.

   Check the important frames visually as well as numerically. No held foot slides, the full prop clears the edges and the muzzle is clear during the approach.

4. Render a diagnostic still with `python3 -m tools.render test.png --story STORY --shot SHOT --at 0.25 --rays face`. Pick a real shot ID and unused filenames. After reviewing it, render the full film to MP4 with the same story, required dimensions, samples and occlusion.

   The actual stream decodes with the expected dimensions and frame count, the closing shot is present and file size and hash have been recorded.

## Check

Show the film, a few full-resolution frames and the editable story path. Include the time of any unresolved jump, overlap, edge crop or focus error.

## What it does not do

This does not authorize publication, create a soundtrack, or turn one successful animation test into a biological finding.
