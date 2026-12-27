"""Build a compact offline sample from the two source files. No network access."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import zipfile

import numpy as np
from PIL import Image, ImageColor
from pyproj import Transformer, network
from scipy.ndimage import gaussian_filter, map_coordinates

network.set_network_enabled(False)
root = Path(__file__).resolve().parent
source = json.loads((root / "sources.json").read_text())
lines, surface = source["lines"], source["surface"]


def checked(item):
    file = Path(sys.argv[1]) / item["file"]
    if hashlib.sha256(file.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError(f"{file} has changed. Inspect the new release before updating the source manifest.")
    return file


def read_archive():
    # This reader targets the documented PolyLineM and dBASE layouts in the pinned archive.
    with zipfile.ZipFile(checked(lines)) as archive:
        dbf, shp, shx = (archive.read(lines["prefix"] + ext) for ext in (".dbf", ".shp", ".shx"))
    count, offset, size = struct.unpack_from("<IHH", dbf, 4)
    fields, start = {}, 1
    for pos in range(32, offset - 1, 32):
        key = dbf[pos:pos + 11].split(b"\x00")[0].decode("ascii")
        width = dbf[pos + 16]
        fields[key] = slice(start, start + width)
        start += width
    for row in range(count):
        record = dbf[offset + row * size:offset + (row + 1) * size]
        key = record[fields[lines["idField"]]].strip().decode("ascii")
        if key in lines["ids"]:
            index = struct.unpack_from(">I", shx, 100 + 8 * row)[0] * 2 + 8
            kind, parts, length = struct.unpack_from("<i32xii", shp, index)
            if kind != 23 or parts != 1:
                raise ValueError("The geometry layout has changed.")
            coords = np.frombuffer(shp, dtype="<f8", count=2 * length, offset=index + 48).reshape(-1, 2)
            yield key, record[fields[lines["nameField"]]].strip().decode("ascii"), coords


def relief(z):
    # Blend direct hillshade with local ridge and valley contrast and anti-aliased contours.
    step = surface["pixelMeters"] * math.cos(math.radians(surface["centerLatitude"]))
    dy, dx = np.gradient(z / step)
    sx, sy, sz = surface["sun"]
    shade = (sz - sx * dx - sy * dy) / np.sqrt((sx*sx + sy*sy + sz*sz) * (1 + dx*dx + dy*dy))
    base, light, ridges, valleys = surface["luminance"]
    tone = base + light * (shade - sz / math.hypot(sx, sy, sz))
    for radius, weight in ((surface['ridgeBlur'], ridges), (surface['valleyBlur'], valleys)):
        tone += weight * np.tanh((z - gaussian_filter(z, radius)) / (step * radius) * math.pi)
    interval = surface["contourMeters"]
    edge = np.abs(z - np.round(z / interval) * interval)
    contour = np.maximum(0, 1 - edge / np.maximum(1, np.hypot(dx,dy) * step))
    tone -= contour * surface["contourStrength"]
    palette = np.array(list(map(ImageColor.getrgb, surface["palette"])))
    channels = []
    for shades, dark, bright in zip(palette.T, surface["shadowColor"], surface["lightColor"]):
        mid = np.interp(z, surface["meters"], shades)
        low = np.clip(1 - tone / base, 0, 1) * surface["shadow"]
        high = np.clip((tone - base) / (1 - base), 0, 1) * surface["highlight"]
        channels.append((mid * (1 - low - high) + dark * low + bright * high).astype("uint8"))
    Image.fromarray(np.stack(channels,axis=-1)).save(root / "relief.webp", quality=surface["webpQuality"])


def build():
    with Image.open(checked(surface)) as raster:
        z = np.array(raster)
        west, south, east, north = surface["extent"]
        step = surface["pixelMeters"]
        if (raster.tag_v2[33550][:2] != (step,step) or raster.tag_v2[33922][3:5] != (west,north)
                or raster.size != ((east-west)//step, (north-south)//step)):
            raise ValueError("The georeferencing differs from the manifest.")
    features = {}
    wgs = Transformer.from_crs(lines["projection"], 4326, always_xy=True)
    projected = Transformer.from_crs(lines["projection"], surface['projection'], always_xy=True)
    for key, name, coords in read_archive():
        lon, lat = wgs.transform(*coords.T)
        x, y = projected.transform(*coords.T)
        # Pixels are referenced by their centres. Store estimated terrain separately
        # so that local GeoJSON Z fields retain their original meaning.
        elevations = map_coordinates(z, [(north-y)/step-0.5,(x-west)/step-0.5], order=1, cval=np.nan)
        if not np.isfinite(elevations).all():
            raise ValueError("The raster does not cover the full line.")
        properties = {"name":name,"source_id":key,"terrain_m":np.rint(elevations).astype(int).tolist()}
        geometry = {"type":"LineString","coordinates":np.round(np.stack([lon,lat],axis=-1),7).tolist()}
        features[key] = {"type":"Feature","geometry":geometry,"properties":properties}
        print(name, len(lon), "vertices", properties["terrain_m"][0], "to", properties["terrain_m"][-1], "m")
    sample = {"type":"FeatureCollection","features":[features[key] for key in lines["ids"]]}
    (root / "sample.geojson").write_text(json.dumps(sample, sort_keys=True, separators=(',',':')) + '\n')
    relief(z)


if __name__ == "__main__":
    build()
