"""Fluo-N2DH-GOWT1 hücre sayımı. Çalışma sırası için README.md'ye bakın."""
import argparse
import csv
import io
import json
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "ozel_ciktilar"
BASE = dict(intensity="original", filter="none", segmentation="otsu",
            morphology="none", size=3, min_area=0)
SETTINGS = dict(median_kernel=3, adaptive_radius=20, adaptive_offset=6, connectivity=8,
                footprint="square", foreground_rule="pixel > threshold")


def records(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (ROOT / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_image(archive, row, reference=False):
    seq = row["sequence"]
    relative = (f"{seq}_GT/TRA/man_track{int(row['frame']):03d}.tif"
                if reference else f"{seq}/{row['filename']}")
    with Image.open(io.BytesIO(archive.read("Fluo-N2DH-GOWT1/" + relative))) as image:
        return image.copy()


def otsu(pixels):
    hist = np.bincount(pixels.ravel(), minlength=256)
    left = hist.cumsum()
    moment = (hist * np.arange(256)).cumsum()
    denominator = left * (float(left[-1]) - left)
    score = np.full(256, -1.0)
    np.divide((left * float(moment[-1]) - moment * float(left[-1])) ** 2,
              denominator, out=score, where=denominator > 0)
    return int(score.argmax())


def components(mask, min_area):
    """8-komşuluk: her satırdaki dolu aralıkları önceki satırla birleştir."""
    edge_y, edge_x = np.nonzero(np.diff(np.pad(mask, ((0, 0), (1, 1))), axis=1))
    runs = np.column_stack((edge_y[::2], edge_x[::2], edge_x[1::2]))
    parents = list(range(len(runs)))

    def root(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    current = []
    previous = []
    last_y = -2
    cursor = 0
    for i, (y, left, end) in enumerate(runs.tolist()):
        if y != last_y:
            previous = current if y == last_y + 1 else []
            current, cursor, last_y = [], 0, y
        while cursor < len(previous) and previous[cursor][1] < left:
            cursor += 1
        j = cursor
        while j < len(previous) and previous[j][0] <= end:
            parents[root(previous[j][2])] = root(i)
            j += 1
        current.append((left, end, i))
    if not len(runs):
        return 0, runs, np.array([], dtype=int)
    ids = np.array([root(i) for i in range(len(runs))])
    area = np.bincount(ids, weights=runs[:, 2] - runs[:, 1], minlength=len(runs))
    valid = area >= max(1, min_area)
    return int(valid.sum()), runs, np.where(valid[ids], ids, -1)


def process(image, config, details=False):
    x = image
    if config["intensity"] == "stretch":
        lo, hi = np.percentile(np.asarray(x), [1, 99.5])
        x = x.point([int(np.clip((v-lo)*255/max(1, hi-lo), 0, 255)) for v in range(256)])
    elif config["intensity"] == "equalize":
        x = ImageOps.equalize(x)
    adjusted = x
    filt = config["filter"]
    if filt in ("g3", "g5"):
        weights = [1, 2, 1] if filt == "g3" else [1, 4, 6, 4, 1]
        kernel = np.outer(weights, weights)
        x = x.filter(ImageFilter.Kernel(kernel.shape, kernel.ravel().tolist(), int(kernel.sum())))
    elif filt == "median":
        x = x.filter(ImageFilter.MedianFilter(SETTINGS["median_kernel"]))
    elif filt == "sharp":
        x = x.filter(ImageFilter.Kernel((3, 3), [0,-1,0,-1,5,-1,0,-1,0], 1))
    pixels = np.asarray(x)
    seg = config["segmentation"]
    if seg == "adaptive":
        threshold = np.asarray(x.filter(ImageFilter.BoxBlur(SETTINGS["adaptive_radius"])),
                               dtype=int) + SETTINGS["adaptive_offset"]
    elif seg.startswith("fixed"):
        threshold = int(seg[5:])
    else:
        threshold = otsu(pixels)
    binary = Image.fromarray((pixels > threshold).astype("uint8") * 255)
    mask = binary
    ops = {"none":"", "erode":"e", "dilate":"d", "open":"ed", "close":"de",
           "open_close":"edde", "close_open":"deed", "open_erode":"ede"}
    for op in ops[config["morphology"]]:
        filt = ImageFilter.MinFilter if op == "e" else ImageFilter.MaxFilter
        mask = mask.filter(filt(config["size"]))
    count, runs, labels = components(np.asarray(mask) > 0, config["min_area"])
    if not details:
        return count
    overlay = ImageOps.autocontrast(image).convert("RGB")
    draw = ImageDraw.Draw(overlay)
    for (y, left, end), label in zip(runs.tolist(), labels.tolist()):
        if label >= 0:
            color = tuple(64 + (label * k) % 192 for k in (37, 71, 101))
            draw.line((left,y,end-1,y), fill=color)
    return count, [image, adjusted, x, binary, mask, overlay]


def configs():
    variants = [("baseline", BASE)]
    def add(family, **kw):
        variants.append((family, {**BASE, "min_area": 30, **kw}))
    add("global")
    for name in ("stretch", "equalize"):
        add("global", intensity=name)
    for name in ("g3", "g5", "median", "sharp"):
        add("global", filter=name)
    for seg in ("fixed12", "fixed24", "adaptive"):
        add("local" if seg == "adaptive" else "global", segmentation=seg)
    for size in (3, 5):
        for morph in ("erode", "dilate", "open", "close", "open_close", "close_open"):
            add("morph", morphology=morph, size=size)
    for area in (30, 100):
        add("local", filter="median", segmentation="adaptive", morphology="open", min_area=area)
        add("global", filter="g3", segmentation="fixed12", min_area=area)
        add("morph", filter="g3", segmentation="fixed12", morphology="open_erode", min_area=area)
    return [(f"E{i:02d}", family, cfg) for i,(family,cfg) in enumerate(variants, 1)]


def metrics(rows):
    error = np.array([r["prediction"] - r["reference"] for r in rows])
    return dict(mae=float(abs(error).mean()), rmse=float(np.sqrt(np.mean(error**2))),
                bias=float(error.mean()), exact_accuracy=float(np.mean(error==0)),
                mean_ms=float(np.mean([r["ms"] for r in rows])))


def timed(image, cfg):
    start = time.perf_counter()
    count = process(image, cfg)
    return count, (time.perf_counter() - start) * 1000


def score(images, eid, cfg):
    result = []
    for row, image, ref in images:
        pred, ms = timed(image, cfg)
        result.append(dict(experiment=eid, filename=row["filename"], prediction=pred,
                           reference=ref, ms=ms))
    return result


def complexity(cfg):
    return sum(cfg[k] != BASE[k] for k in BASE)


def rank(row):
    return row["mae"], row["rmse"], row["mean_ms"], row["complexity"]


def develop(archive, frames):
    groups = {"development": [], "validation": []}
    stats = []
    for row in frames:
        if row["group"] not in groups:
            continue
        im = read_image(archive, row)
        ids = np.unique(np.asarray(read_image(archive, row, True)))
        ref = int((ids > 0).sum())
        groups[row["group"]].append((row, im, ref))
        p = np.asarray(im)
        stats.append(dict(group=row["group"], filename=row["filename"], width=im.width,
                          height=im.height, dtype=str(p.dtype), minimum=int(p.min()),
                          median=float(np.median(p)), p99=float(np.percentile(p,99)),
                          maximum=int(p.max()), reference=ref))
    save("development_validation_frames.csv", stats)
    trials, detail = [], []
    candidates = configs()
    for eid, family, cfg in candidates:
        rows = score(groups["development"], eid, cfg)
        detail.extend(rows)
        trials.append(dict(experiment=eid, family=family, **cfg, complexity=complexity(cfg), **metrics(rows)))
    save("experiments.csv", trials)
    save("development_counts.csv", detail)
    config_map = {eid: cfg for eid, _, cfg in candidates}
    val, val_counts = [], []
    for family in ("global", "local", "morph"):
        best = min((r for r in trials if r["family"] == family), key=rank)
        eid = best["experiment"]
        rows = score(groups["validation"], eid, config_map[eid])
        val_counts.extend(rows)
        val.append(dict(experiment=eid, family=family, complexity=best["complexity"], **metrics(rows)))
    selected = min(val, key=rank)["experiment"]
    for row in val:
        row["selected"] = row["experiment"] == selected
    save("validation_results.csv", val)
    save("validation_counts.csv", val_counts)
    (ROOT / "final_pipeline.json").write_text(json.dumps(
        dict(seed=31060, experiment=selected, settings=SETTINGS, baseline=BASE, final=config_map[selected]),
        indent=2), encoding="utf-8")


def lock(archive, frames):
    cfg = json.loads((ROOT / "final_pipeline.json").read_text())
    rows = []
    for row in frames:
        if row["group"] == "test":
            im = read_image(archive, row)
            base, base_ms = timed(im, cfg["baseline"])
            final, final_ms = timed(im, cfg["final"])
            rows.append(dict(sequence=row["sequence"], block=row["block"], frame=row["frame"],
                             filename=row["filename"], baseline=base, final=final,
                             baseline_ms=base_ms, final_ms=final_ms))
    save("test_predictions_locked.csv", rows)


def evaluate(archive, frames):
    predictions = records("test_predictions_locked.csv")
    test = [r for r in frames if r["group"] == "test"]
    if [(r["sequence"],r["filename"]) for r in predictions] != [(r["sequence"],r["filename"]) for r in test]:
        raise ValueError("Tahminler ve seçilmiş test kareleri eşleşmiyor.")
    for row, source in zip(predictions, test):
        row["reference"] = int((np.unique(np.asarray(read_image(archive, source, True))) > 0).sum())
        for method in ("baseline","final"):
            row[method + "_abs_error"] = abs(int(row[method]) - row["reference"])
    save("test_results.csv", predictions)
    summary = []
    for method in ("baseline","final"):
        measurements = [dict(prediction=int(r[method]), reference=r["reference"],
                             ms=float(r[method+"_ms"])) for r in predictions]
        summary.append(dict(method=method, **metrics(measurements)))
    save("test_metrics.csv", summary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["develop","lock","evaluate"])
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    frames = records("selected_frames.csv")
    with zipfile.ZipFile(args.archive) as archive:
        {"develop": develop, "lock": lock, "evaluate": evaluate}[args.stage](archive, frames)


if __name__ == "__main__":
    main()
