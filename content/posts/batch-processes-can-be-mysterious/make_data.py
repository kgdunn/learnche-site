"""The data behind this article's two figures: nylon.png and batches.json, written beside this file.

Both data sets are public (openmv.net), and the models are the ones in the book's case studies:
https://learnche.org/pid/product-development-product-improvement/batch-case-study-dupont
https://learnche.org/pid/product-development-product-improvement/batch-case-study-sbr

    uv run --with "process-improve[all]" make_data.py
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image
from process_improve.batch import BatchMonitor, BatchPCA, BatchPLS, load_dupont, load_sbr

HERE = Path(__file__).parent


def nylon() -> dict:
    """55 batches x 10 sensors x 100 moments, and where a PCA puts each batch.

    nylon.png holds the unfolded and scaled data: a row for each batch, and beside each other the 100
    moments of each sensor. Grey 128 is the average batch, and black and white are 3 standard deviations.
    """
    batches = load_dupont()
    sensors = list(next(iter(batches.values())).columns)
    model = BatchPCA(n_components=2).fit(batches)
    scaled = model.unfold_and_scale(batches)[sensors].to_numpy()
    grey = np.clip(128 + np.nan_to_num(scaled) * 127 / 3, 0, 255).round().astype(np.uint8)
    Image.fromarray(grey).save(HERE / "nylon.png", optimize=True)
    x, y = model.ellipse_coordinates(score_horiz=1, score_vert=2, conf_level=0.95, judged_rows="fitted")
    residual, distance = model.spe_.iloc[:, -1], model.hotellings_t2_.iloc[:, -1]
    far = distance > model.hotellings_t2_limit(conf_level=0.95, judged_rows="fitted")
    return {
        "batches": [int(b) for b in batches],
        "sensors": sensors,
        "scores": model.scores_.round(1).to_numpy().tolist(),
        "ellipse": np.column_stack([x, y])[::4].round(1).tolist(),
        "far": [int(b) for b in distance.index[far]],  # outside the ellipse
        "odd": [int(b) for b in residual.index[residual > model.spe_limit(conf_level=0.95)]],
        "poor": [40, 41, 42, 50, 51, 53, 54, 55],  # from the laboratory: well outside the quality limit
        "near": [38, 45, 46, 49, 52],  # and above or close to it
        "explained": model.r2_per_component_.round(3).tolist(),
    }


def reactor(shown: tuple[int, ...] = (34, 4, 37, 21)) -> dict:
    """Four of the 53 rubber batches, sample by sample, as the monitoring model and the forecast see them."""
    data = load_sbr()
    batches = {b: x[data.trajectory_tags] for b, x in data.X.items()}
    normal = {b: x for b, x in batches.items() if b not in (34, 37)}
    reference = BatchPLS(n_components=2).fit(normal, data.Y.loc[list(normal)])
    monitor = BatchMonitor(reference, conf_level=0.99, spe_statistic="instantaneous").fit(normal)

    def first_alarm(alarm, run: int = 3) -> int | None:
        """The first of three samples in a row above the limit, counted from one."""
        runs = np.convolve(np.asarray(alarm, int), np.ones(run, int), mode="valid") == run
        return int(runs.argmax()) + 1 if runs.any() else None

    alarms = {}
    for b, x in batches.items():
        result = monitor.monitor(x)
        alarms[b] = [a for a in (first_alarm(result.spe_alarm), first_alarm(result.t2_alarm)) if a]
    # Two of the six measurements, each as its difference from the average normal batch at that sample.
    average = {tag: np.mean([x[tag] for x in normal.values()], axis=0) for tag in ("Conversion", "CoolingTemp")}
    unit = {"Conversion": 100, "CoolingTemp": 1}  # conversion in percentage points

    def difference(b: int, tag: str) -> np.ndarray:
        return ((batches[b][tag].to_numpy() - average[tag]) * unit[tag]).round(2)

    # Branching is the quality that this model forecasts best; in standard deviations of the normal batches.
    usual = data.Y.loc[list(normal), "Branching"]
    out = {"false_alarms": sum(bool(alarms[b]) for b in normal)}
    for tag in average:
        every = np.stack([difference(b, tag) for b in normal])
        out[tag] = {"low": every.min(axis=0).tolist(), "high": every.max(axis=0).tolist()}
    out["batches"] = [
        {
            "id": b,
            "alarm": min(alarms[b], default=None),
            "laboratory": round(float((data.Y.loc[b, "Branching"] - usual.mean()) / usual.std()), 1),
            "forecast": ((reference.predict_online_trace(batches[b]).y_hat["Branching"] - usual.mean()) / usual.std())
            .round(2)
            .tolist(),
            **{tag: difference(b, tag).tolist() for tag in average},
        }
        for b in shown
    ]
    return out


if __name__ == "__main__":
    data = {"nylon": nylon(), "reactor": reactor()}
    (HERE / "batches.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print("false alarms:", data["reactor"]["false_alarms"], "of 51")
    for batch in data["reactor"]["batches"]:
        f = batch["forecast"]
        print(batch["id"], "alarm", batch["alarm"], "forecast", f[49], f[149], f[-1], "laboratory", batch["laboratory"])
