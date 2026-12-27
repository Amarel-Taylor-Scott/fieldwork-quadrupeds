# Fieldwork trail atlas

[Watch Bright Angel](replay.mp4) · [Open the offline viewer](index.html) · [Read the measurements](results.json)

[![Bright Angel trail drawn over original shaded relief of the Grand Canyon, with its estimated elevation profile](poster.jpg)](replay.mp4)

Save **index.html** and open it in a browser. The map, four trail lines and controls work from that single file. Click a point on the line or elevation profile to jump to it. Drag the map to pan, zoom into a switchback, or press **Fit** to return to the whole line. The moving dot follows distance along the line. Playback speed has no relation to hiking time.

The four examples use a **2015 archive**. They show historical geometry for study. The viewer cannot establish current access, trail conditions, safe routes or accurate travel times. Use current official information for any real trip.

## Open a local file

Select **Open file** or drop a file on the page. The viewer reads GeoJSON LineString and MultiLineString features, GPX tracks and GPX routes. The selector keeps disconnected parts separate and can return to the Grand Canyon samples. Files stay in the browser. There is no network lookup for an imported route.

Use WGS84 longitude and latitude. The Web Mercator projection excludes latitudes beyond approximately 85.05 degrees. Imported lines have a plain grid. Optional GeoJSON third coordinates and GPX elevation values are read as meters. If any height is missing, the viewer omits the profile. It reports the difference between endpoint heights, which can miss climbs and descents between them. Consecutive positions with identical horizontal coordinates are collapsed.

## What improved

The map redraws a smaller set of vertices. Distance, the profile and the moving marker still use the source line. A Douglas–Peucker pass first proposes a line within the configured screen tolerance. The harness measures both the maximum offset of each input vertex from its corresponding simplified segment and the loss of horizontal length. It halves the tolerance and tries again until both limits hold. The comparison takes evenly spaced source indices at the same vertex count. Each measurement and rejected attempt remains in [results.json](results.json).

The following are internal measurements on 2026-12-27. Each of four archive lines ran at all nine combinations of three widths and three heights in [settings.json](settings.json). The two design targets were at most 0.75 CSS pixels of deviation and at most 0.25% length loss. These limits assess drawing fidelity only.

| Method | Cases meeting both targets | Largest observed offset |
| --- | ---: | ---: |
| First pass | 0 of 36 | 0.749 px |
| Evenly spaced source indices | 0 of 36 | 1.929 px |
| Refined drawing | 36 of 36 | 0.366 px |

The refined drawings used 23,906 vertices across all cases, down from 43,785 with full geometry. The largest length loss was 0.2104% when rounded. These totals count each line at each map size. They measure path size and fidelity. Browser frame rate and real-world positional accuracy remain unmeasured.

### Run the comparison again

Run from this folder with Node.js. The measurements and unit tests need no installed packages. The release used Node 22.22.1.

```sh
node --test check.test.cjs
node measure.mjs > /tmp/atlas-run.json
cmp results.json /tmp/atlas-run.json
node build.mjs
```

For another set of lines, run `node measure.mjs path/to/lines.geojson > /tmp/atlas-other.json`. Keep results for private tracks local. The report contains line names, distances and a file digest. Adjust the view sizes or fidelity targets in `settings.json`, save a separate report for each trial, and rerun `node build.mjs` to apply the settings to the offline viewer. An identical repeat on the release machine produced the same result file. Floating point outputs may vary across runtimes.

The browser checks use Python with Playwright and its Chromium browser. They exercise offline startup, all four lines, playback, zoom, switching units, GPX gaps, GeoJSON, malformed imports and a phone layout. Input fragments in the tests are synthetic fixtures. There were no HTTP requests or page errors in the offline test.

```sh
python3 check.py
python3 render.py --output /tmp/atlas-preview
python3 render.py --index 1 --output /tmp/atlas-second
```

The renderer uses CPU Chromium, FFmpeg with libx264 and ffprobe. It seeks the page to each frame and pipes images directly to the encoder. The released Bright Angel video has a single H.264 stream with 336 frames at 24 fps, 1280 × 720 pixels, 14 seconds and 830,771 bytes. The run took 51.57 seconds with 295,312 KiB peak resident memory reported by GNU time. These are local measurements. The film uses the same line and profile as the viewer. Fonts and encoded bytes may vary by system.

## Sources and preparation

- **Lines** come from National Park Service, Grand Canyon National Park GIS, [Grand Canyon National Park Trail GIS Dataset, February 2015](https://catalog.data.gov/dataset/grand-canyon-national-park-trail-gis-dataset). The [direct archive](https://irma.nps.gov/DataStore/DownloadFile/519272?Reference=2220516) credits Grand Canyon National Park GIS and lists no access constraints. NPS describes its [maps as public domain and explains their limitations](https://www.nps.gov/subjects/gisandmapping/data-sources-and-accuracy.htm). See the [NPS data disclaimer](https://www.nps.gov/subjects/gisandmapping/data-disclaimers.htm). This independent visualization has no agency endorsement.
- **Elevation** comes from the [USGS National Map 3DEP bare-earth elevation service](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer). [USGS describes 3DEP products as unrestricted](https://www.usgs.gov/3d-elevation-program/). The shaded relief and contours are generated here from elevation values. Each raster cell spans 14 projected meters in Web Mercator, about 11.3 ground meters near the map center. Cell spacing is distinct from source accuracy.
- **Processing** uses the four archive records with FMSS IDs 41300, 41325, 41318 and 41322. The original lines use NAD83 UTM Zone 12N. The preparation script converts the vertices to WGS84 and rounds coordinates to seven decimal places. It samples elevation separately with bilinear interpolation and stores estimated terrain heights to whole meters in `terrain_m`. The viewer uses the haversine formula and a spherical mean Earth radius for horizontal line distance. It does not add elevation changes to distance. The 12.67 km Bright Angel line and 1,337 m endpoint drop are computed estimates from two datasets. Terrain may differ substantially from trail height near cliffs, bridges or tunnels.

The viewer, measurements and renderer use the prepared files already included here. To rebuild the source data, use the two exact URLs and SHA-256 digests in [sources.json](sources.json), retrieved on 2026-12-27. The USGS service is dynamic. If a source changes, the script stops so that the difference can be reviewed before preparing another edition.

```sh
cache=$(mktemp -d)
python3 - "$cache" <<'PY'
import json, pathlib, sys, urllib.request
sources = json.load(open("sources.json"))
for key in ("lines", "surface"):
    source = sources[key]
    urllib.request.urlretrieve(source["url"], pathlib.Path(sys.argv[1]) / source["file"])
PY
python3 prepare.py "$cache"
node build.mjs
```

The preparation run used NumPy 2.4.6, SciPy 1.18.0, pyproj 3.7.2 and Pillow 12.1.1. It took 3.90 seconds and 204,404 KiB peak resident memory reported by GNU time. The video run used Playwright 1.62.0 and FFmpeg 7.0.2. No external fonts, map tiles, access keys or app server are required.
