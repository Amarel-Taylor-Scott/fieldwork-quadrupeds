"""Measure a local candidate against explicit pairs exported by the review page."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import unicodedata

import numpy as np

PROFILE = Path(__file__).with_name("profile.json").read_bytes()
CFG = json.loads(PROFILE)
SIDES = ("left", "right")


def basename(value):
    if not isinstance(value, str):
        raise ValueError("A clip name must be text.")
    normalized = unicodedata.normalize("NFKC", value)
    if (not normalized.strip() or normalized in {".", ".."} or
            re.search(r'[/\\:\x00-\x1f\x7f]', normalized) or
            any(unicodedata.category(c) in {"Cf", "Cs"} for c in normalized)):
        raise ValueError("Give a plain filename within the clip directory.")
    return value


def local(root, name):
    path = root / basename(name)
    if path.suffix.lower() not in CFG["reader"]:
        raise ValueError(f"Unsupported local container for {name}")
    if path.is_symlink() or not path.is_file() or path.resolve().parent != root:
        raise ValueError(f"Expected a regular file directly under the clip directory for {name}")
    return path


def parse(data):
    if (not isinstance(data, dict) or type(data.get("version")) is not int or
            data["version"] != CFG["schema"] or not isinstance(data.get("reviews"), list)):
        raise ValueError("Expected an exported version 1 review document.")
    pairs, neutral, seen = [], [], set()
    for row in data["reviews"]:
        fields = {"id", *SIDES, "pull", "push", "reasons", "notes", "time"}
        if not isinstance(row, dict) or not fields.issubset(row):
            raise ValueError("Incomplete review. Specify both pull and push.")
        key = row["id"]
        if not isinstance(key, str) or key in seen:
            raise ValueError("Invalid or repeated review ID.")
        seen.add(key)
        names = tuple(basename(row[s]) for s in SIDES)
        if key in CFG["pairs"]:
            if names != (CFG["baseline"], key+".mp4"):
                raise ValueError(f"Built-in clip names changed for {key}. Use a custom pair.")
        elif not re.fullmatch(r"custom-[a-zA-Z0-9_-]+", key):
            raise ValueError("Unknown pair ID.")
        why, t = row["reasons"], row["time"]
        if (not isinstance(why, list) or any(w not in CFG["reasons"] for w in why) or
                len(set(why)) != len(why) or not isinstance(row["notes"], str) or
                type(t) not in (float, int) or not math.isfinite(t) or t < 0):
            raise ValueError(f"Invalid review metadata for {key}.")
        choice = row["pull"], row["push"]
        if choice == (None, None):
            neutral.append(key)
        elif choice in (SIDES, SIDES[::-1]) and names[0] != names[1]:
            pairs.append(dict(id=key, toward=row[choice[0]], away=row[choice[1]]))
        else:
            raise ValueError(f"Choose opposite sides of two distinct files for {key}.")
    if not pairs:
        raise ValueError("No directional reviews. Neutral and skipped pairs give no signal.")
    return sorted(pairs, key=lambda p: p["id"]), sorted(neutral)


def extract(path):
    width, height, channels = (CFG[k] for k in ("width", "height", "channels"))
    size = width * height * channels
    kind = CFG["reader"][path.suffix.lower()]
    thread = str(CFG["threads"])
    sampler = f"fps={CFG['fps']},scale={width}:{height}:flags=area,setsar=1"
    args = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file",
            "-threads", thread, "-filter_threads", thread, "-f", kind]
    if kind == "mov":
        args.extend(["-enable_drefs", "0", "-use_absolute_path", "0"])
    args.extend(["-i", str(path), "-map", "0:v:0", "-an", "-sn", "-dn",
                 "-vf", sampler, "-threads", thread, "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    n, last, prev_delta = 0, None, None
    values = {k: 0. for group in CFG["groups"].values() for k in group}
    margin = (1 - CFG["centralFraction"]) / 2
    h, w = round(margin * height), round(margin * width)
    digest = hashlib.sha256()
    with subprocess.Popen(args, stdout=subprocess.PIPE) as process:
        try:
            while chunk := process.stdout.read(size):
                if len(chunk) != size:
                    raise ValueError(f"Partial decoded frame in {path.name}")
                digest.update(chunk)
                rgb = np.frombuffer(chunk, np.uint8).reshape(height, width, channels)
                rgb = rgb.astype(np.float64) / np.iinfo(rgb.dtype).max
                lum = rgb @ CFG["luma"]
                values["brightness"] += lum.mean()
                values["colorSpread"] += np.ptp(rgb, axis=-1).mean()
                values["contrast"] += lum.std()
                gy, gx = np.gradient(lum)
                edges = np.hypot(gx, gy)
                values["edge"] += edges.mean()
                mass = edges.sum()
                if mass:
                    values["centerShare"] += edges[h:height-h, w:width-w].sum() / mass
                    values["horizontalShare"] += edges[:, width//2:].sum() / mass
                    values["verticalShare"] += edges[height//2:].sum() / mass
                if last is not None:
                    delta = lum - last
                    values["step"] += np.abs(delta).mean()
                    if prev_delta is not None:
                        values["stepChange"] += np.abs(delta - prev_delta).mean()
                    prev_delta = delta
                last = lum
                n += 1
        finally:
            process.stdout.close()
        if process.wait() != 0:
            raise ValueError(f"Could not decode {path.name}")
    # A second difference needs three samples. Avoid fabricating zeros.
    if n < 3:
        raise ValueError(f"At least three sampled frames required for {path.name}")
    counts = {"step": n-1, "stepChange": n-2}
    return dict(samples=n, rgb_sha256=digest.hexdigest(),
                features={k: float(v/counts.get(k, n)) for k, v in values.items()})


def mean(items):
    return math.fsum(items) / len(items)


def distance(a, b):
    def gap(name):
        total = a[name] + b[name]
        return abs(a[name] - b[name])/total if total else 0.
    return mean([mean([gap(name) for name in group]) for group in CFG["groups"].values()])


def rank(data, root, candidates):
    pairs, neutral = parse(data)
    root = Path(root).resolve(strict=True)
    if not candidates or len(set(candidates)) != len(candidates):
        raise ValueError("Give one or more distinct candidate names.")
    needed = set(candidates) | {p[key] for p in pairs for key in ("toward","away")}
    paths = {name:local(root, name) for name in sorted(needed)}
    clips = {name:extract(p) for name,p in paths.items()}
    def dist(a,b):
        return distance(clips[a]["features"], clips[b]["features"])
    results = []
    for name in candidates:
        margins = {p["id"]:dist(name,p["away"])-dist(name,p["toward"]) for p in pairs}
        results.append(dict(clip=name, margin=mean(list(margins.values())), by_pair=margins,
                            also_reference=any(name in (p["toward"],p["away"]) for p in pairs)))
    return dict(profile_sha256=hashlib.sha256(PROFILE).hexdigest(),
                example="example" in data, neutral=neutral, pairs=pairs, clips=clips,
                ranking=sorted(results, key=lambda x:(-x["margin"],x["clip"])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviews", type=Path)
    parser.add_argument("--clips", type=Path, required=True)
    parser.add_argument("--candidates", required=True, nargs="+")
    args = parser.parse_args()
    try:
        result = rank(json.loads(args.reviews.read_text(encoding="utf8")), args.clips, args.candidates)
    except (ValueError, OverflowError, OSError) as err:
        parser.error(str(err))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
