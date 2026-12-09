"""Train the models complydoc ships: the reader model and the text-or-vision model.

    python benchmarks/router/train.py --parsebench ../ParseBench --work work

Needs `pages.py` on ParseBench 2 and `public_pages.py` to have run. Writes
`src/complydoc/extraction/reader_router.json`: each tree ensemble as flat arrays that
`complydoc.extraction.page_model` evaluates with numpy. The script then checks that the exported
trees predict what LightGBM predicts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from common import load, regressor

from complydoc.extraction.page_model import READERS, ReaderModel, TextOrVision, measured_vector

TARGET = Path(__file__).parents[2] / "src" / "complydoc" / "extraction" / "reader_router.json"


def flatten(booster) -> dict[str, list]:
    """LightGBM's trees as arrays: a child below 0 is leaf `~child` of its tree."""
    feature, threshold, left, right, leaf, roots, offsets = [], [], [], [], [], [], []
    for tree in booster.dump_model()["tree_info"]:
        offsets.append(len(leaf))
        base_leaf = len(leaf)

        def walk(node, base_leaf=base_leaf):
            if "leaf_index" in node:
                leaf.append(round(node["leaf_value"], 6))
                return ~(len(leaf) - 1 - base_leaf)
            if node["decision_type"] != "<=":
                raise ValueError(f"unexpected split {node['decision_type']}")
            index = len(feature)
            feature.append(node["split_feature"])
            threshold.append(float(node["threshold"]))
            left.append(0)
            right.append(0)
            left[index] = walk(node["left_child"])
            right[index] = walk(node["right_child"])
            return index

        structure = tree["tree_structure"]
        if "leaf_value" in structure and "split_feature" not in structure:
            leaf.append(round(structure["leaf_value"], 6))
            roots.append(~0)
        else:
            roots.append(walk(structure))
    return {"feature": feature, "threshold": threshold, "left": left, "right": right,
            "leaf": leaf, "roots": roots, "leaf_offsets": offsets}  # fmt: skip


def quality_regressor():
    import lightgbm as lgb

    return lgb.LGBMRegressor(
        n_estimators=400, learning_rate=0.05, num_leaves=31, min_child_samples=50,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=0, verbose=-1,
    )  # fmt: skip


def text_or_vision(pages, public: Path) -> tuple[dict, list]:
    """The quality model from public pages, the gain model from ParseBench 2, and their ranks."""
    rows = [json.loads(line) for line in public.read_text().splitlines()]
    x = np.stack([measured_vector(row["measured"], row["route"]) for row in rows])
    quality = quality_regressor().fit(x, np.array([row["text_f1"] for row in rows]))
    size = x.shape[1]
    gain = regressor().fit(
        pages.x[:, :size], pages.utility["datalab-balanced"] - pages.utility["text"]
    )
    percent = np.linspace(0, 1, 101)
    on_public = quality.predict(x), gain.predict(x)
    quality_q, gain_q = np.quantile(on_public[0], percent), np.quantile(on_public[1], percent)
    score = (
        np.interp(on_public[1], gain_q, percent) + 1 - np.interp(on_public[0], quality_q, percent)
    )
    exported = {
        "trained_on": f"quality: {len(rows)} public pages (DocLayNet, olmOCR-mix); "
        "gain: ParseBench 2",
        "quality": flatten(quality.booster_),
        "gain": flatten(gain.booster_),
        "quality_quantiles": np.round(quality_q, 6).tolist(),
        "gain_quantiles": np.round(gain_q, 6).tolist(),
        "score_quantiles": np.round(np.quantile(score, percent), 6).tolist(),
    }
    return exported, [(quality, x[::300]), (gain, x[::300])]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--parsebench", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=Path("work"))
    parser.add_argument("--public", type=Path, default=Path("work/public.jsonl"))
    args = parser.parse_args()
    pages = load(args.parsebench, args.work)
    text_vision, fitted_tv = text_or_vision(pages, args.public)
    n = len(pages.keys)
    exported, fitted = {}, {}
    for reader in READERS:
        model = regressor().fit(pages.x, pages.utility[reader] * n)
        fitted[reader] = model
        exported[reader] = flatten(model.booster_)
    TARGET.write_text(
        json.dumps(
            {
                "trained_on": f"ParseBench 2, {n} pages, llamaindex/ParseBench-2-results",
                "features": int(pages.x.shape[1]),
                "readers": exported,
                "text_or_vision": text_vision,
            },
            separators=(",", ":"),
        )
    )
    ReaderModel.load.cache_clear()
    TextOrVision.load.cache_clear()
    shipped = ReaderModel.load()
    tv = TextOrVision.load()
    for name, trees, (model, sample_x) in zip(
        ("quality", "gain"), (tv.quality, tv.gain), fitted_tv, strict=True
    ):
        drift = float(
            np.abs(
                np.array([trees.predict(row) for row in sample_x]) - model.predict(sample_x)
            ).max()
        )
        print(f"text or vision, {name}: largest difference from LightGBM {drift:.2e}")
        if drift > 1e-3:
            raise SystemExit(f"{name}: exported trees disagree with LightGBM")
    sample = pages.x[:: max(1, n // 200)]
    for reader, model in fitted.items():
        ours = np.array([shipped.predict(row)[reader] for row in sample])
        drift = float(np.abs(ours - model.predict(sample)).max())
        print(f"{reader}: largest difference from LightGBM {drift:.2e}")
        if drift > 1e-3:
            raise SystemExit(f"{reader}: exported trees disagree with LightGBM")


if __name__ == "__main__":
    main()
