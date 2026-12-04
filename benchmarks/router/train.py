"""Train the reader model complydoc ships, on every page of ParseBench 2.

    python benchmarks/router/train.py --parsebench ../ParseBench --work work

Writes `src/complydoc/extraction/reader_router.json`: per reader, its tree ensemble as flat arrays
that `complydoc.extraction.page_model` evaluates with numpy. The script then checks that the
exported trees predict what LightGBM predicts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from common import load, regressor

from complydoc.extraction.page_model import READERS, ReaderModel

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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--parsebench", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=Path("work"))
    args = parser.parse_args()
    pages = load(args.parsebench, args.work)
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
            },
            separators=(",", ":"),
        )
    )
    ReaderModel.load.cache_clear()
    shipped = ReaderModel.load()
    sample = pages.x[:: max(1, n // 200)]
    for reader, model in fitted.items():
        ours = np.array([shipped.predict(row)[reader] for row in sample])
        drift = float(np.abs(ours - model.predict(sample)).max())
        print(f"{reader}: largest difference from LightGBM {drift:.2e}")
        if drift > 1e-3:
            raise SystemExit(f"{reader}: exported trees disagree with LightGBM")


if __name__ == "__main__":
    main()
