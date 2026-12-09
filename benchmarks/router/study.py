"""Score page routers on ParseBench 2 from the readers' published outputs.

    python benchmarks/router/study.py --parsebench ../ParseBench --work work

Needs `fetch.py`, `pages.py` and `gateway.py` to have run. Every number is ParseBench 2's overall
score (the mean of its six dimensions, 0 to 100), assembled page by page from the official
scorer's verdict on each reader, with the leaderboard's price per page in US cents. The learned
routers are scored only on pages they were not trained on: five folds, split by file. Writes
`results.json` into `--work`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from common import PIPELINES, load, regressor
from sklearn.model_selection import GroupKFold

from complydoc.extraction.page_model import READERS, TextOrVision, measured_vector

LLAMAPARSE = ["text", "llamaparse-cost-effective", "llamaparse-agentic", "llamaparse-agentic-plus"]
GATEWAY = dict(
    zip(["liteparse", "cost_effective", "agentic", "agentic_plus"], LLAMAPARSE, strict=True)
)
STRONG = "datalab-balanced"
POINTS_PER_CENT = (0, 0.5, 1, 2, 3, 5, 8, 12, 20, 30, 50)
SHARES = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


def out_of_fold(x: np.ndarray, y: np.ndarray, groups: np.ndarray) -> np.ndarray:
    predicted = np.zeros(len(y))
    for train, test in GroupKFold(n_splits=5).split(x, y, groups):
        predicted[test] = regressor().fit(x[train], y[train]).predict(x[test])
    return predicted


def routed(predicted: np.ndarray, utility: np.ndarray, price: np.ndarray, lam: float):
    """Each page to the reader with the highest predicted score less `lam` points per cent."""
    pages = utility.shape[1]
    pick = np.argmax(predicted - lam * price[:, None], axis=0)
    return {
        "points_per_cent": lam,
        "score": round(float(utility[pick, np.arange(pages)].sum()), 2),
        "cents_per_page": round(float(price[pick].mean()), 3),
    }


def by_share(order: np.ndarray, text: np.ndarray, strong: np.ndarray) -> dict[float, float]:
    out = {}
    for share in SHARES:
        sent = np.zeros(len(order), bool)
        sent[order[: int(share * len(order))]] = True
        out[share] = round(float(np.where(sent, strong, text).sum()), 2)
    return out


def text_or_vision(pages, current: np.ndarray) -> dict:
    """The shipped text-or-vision model, its gain part retrained without each page's fold.

    Its quality part never sees ParseBench 2, so it is used as shipped. Pages the rules send to
    vision for want of a usable text layer go there whatever the model says, as in complydoc.
    """
    model = TextOrVision.load()
    size = len(measured_vector(pages.rows[pages.keys[0]]["measured"], "text"))
    x = pages.x[:, :size]
    text, strong = pages.utility["text"], pages.utility[STRONG]
    quality = np.array([model.quality.predict(row) for row in x])
    gain = out_of_fold(x, strong - text, pages.groups)
    score = np.array([model.score(q, g) for q, g in zip(quality, gain, strict=True)])
    layout = ("a table", "mostly picture")
    forced = current & np.array(
        [not pages.rows[k]["reason"].startswith(layout) for k in pages.keys]
    )

    def run(sent: np.ndarray) -> dict:
        return {
            "vision_share": round(float(sent.mean()), 3),
            "score": round(float(np.where(sent, strong, text).sum()), 2),
        }

    ranked = np.zeros(len(score), bool)
    ranked[np.argsort(-score)[: round(current.mean() * len(score))]] = True
    return {
        "same_share_as_rules": run(ranked),
        "by_model_vision_pct": {
            pct: run((score > model.threshold(pct)) | forced) for pct in (20, 30, 40)
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--parsebench", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=Path("work"))
    args = parser.parse_args()
    pages = load(args.parsebench, args.work)
    n, u = len(pages.keys), pages.utility
    results: dict = {"pages": n, "cents_per_page": READERS}
    results["single"] = {r: round(float(u[r].sum()), 2) for r in READERS}

    current = np.array([pages.rows[k]["route"] == "vision" for k in pages.keys])
    text, strong = u["text"], u[STRONG]
    results["current_rules"] = {
        "score": round(float(np.where(current, strong, text).sum()), 2),
        "vision_share": round(float(current.mean()), 3),
    }
    no_image = pages.x[:, :22]  # the measurements and the rules' route, without the picture
    results["text_or_datalab"] = {
        "model": by_share(
            np.argsort(-out_of_fold(pages.x, strong - text, pages.groups)), text, strong
        ),
        "model_without_picture": by_share(
            np.argsort(-out_of_fold(no_image, strong - text, pages.groups)), text, strong
        ),
        "oracle": by_share(np.argsort(-(strong - text)), text, strong),
    }

    results["text_or_vision"] = text_or_vision(pages, current)

    chosen = [GATEWAY[pages.gateway.get(k, "agentic_plus")] for k in pages.keys]
    results["parse_gateway"] = {
        "score": round(float(sum(u[r][i] for i, r in enumerate(chosen))), 2),
        "cents_per_page": round(float(np.mean([READERS[r] for r in chosen])), 3),
    }

    for name, readers in (("llamaparse_tiers", LLAMAPARSE), ("all_readers", list(READERS))):
        utility = np.stack([u[r] for r in readers])
        price = np.array([READERS[r] for r in readers])
        # Targets on the per-page scale the shipped model predicts: the score if every page were
        # like this one, so `lam` reads as points given up per cent saved on a page.
        predicted = np.stack([out_of_fold(pages.x, u[r] * n, pages.groups) / n for r in readers])
        results[name] = {
            "learned": [routed(predicted * n, utility, price, lam) for lam in POINTS_PER_CENT],
            "oracle": [routed(utility * n, utility, price, lam) for lam in POINTS_PER_CENT],
        }
    results["pipelines"] = PIPELINES
    (args.work / "results.json").write_text(json.dumps(results, indent=1))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
