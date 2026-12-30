"""Vendor a model price table into the package.

complydoc never reaches the network during an audit, so the prices have to be on
disk before a run starts. Keeping them in `pricing.yaml` by hand meant the tool
knew about ten models.

The catalogue comes from models.dev, which is curated per provider and carries a
release date for every model — so complydoc can say which are current rather
than dumping an alphabetical list where a two-year-old model sorts above this
month's. Batch prices come from litellm, which is the only one of the two that
publishes them.

Only first-party providers are kept. Both sources also carry the same models
re-exposed through routing layers — Bedrock, Azure, OpenRouter, Vertex — which
would list one model half a dozen times under names that price the same request
differently depending on who fronts it.

    uv run python src/scripts/build_price_table.py                 # fetch both
    uv run python src/scripts/build_price_table.py --offline       # keep batch prices as they are

Nothing here runs during an audit. Every entry it writes is marked imported.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "src" / "complydoc" / "config" / "model_prices.json"

CATALOGUE_URL = "https://models.dev/api.json"
CATALOGUE_HOME = "https://models.dev"
BATCH_URL = (
    "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
)

# models.dev names some providers differently from the rest of the ecosystem.
# complydoc's own vision formulas are keyed on the names used here.
PROVIDERS = {
    "anthropic": "anthropic",
    "openai": "openai",
    "google": "gemini",
    "deepseek": "deepseek",
    "moonshotai": "moonshot",
    "zai": "zai",
    "mistral": "mistral",
    "xai": "xai",
}

_PER_MTOK = 1_000_000

# Providers publish the same model several times over: once under a plain name
# and again stamped with the date it was cut. Reducing them to a family keeps a
# comparison from showing one model four times at the same price.
_SUFFIXES = re.compile(
    r"(-\d{4}-\d{2}-\d{2}|-\d{8}|-\d{4}|-latest|-chat-latest)$",
)


def _family(model_id: str) -> str:
    """The model without the release stamp that distinguishes one cut from another."""
    stem = model_id
    while True:
        trimmed = _SUFFIXES.sub("", stem)
        if trimmed == stem:
            return stem
        stem = trimmed


USER_AGENT = "complydoc-price-table (+https://github.com/complydoc/complydoc)"
"""Says what is asking. models.dev refuses Python's default agent string."""


def _fetch(url: str) -> Any:
    print(f"fetching {url}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


OWN_PREFIXES = frozenset({"gemini", "mistral", "xai"})
"""Prefixes litellm puts on a provider's own models, not on a cloud's or reseller's."""


def _batch_prices(table: dict[str, Any]) -> dict[str, float]:
    """Published batch input prices, keyed by the bare model id.

    litellm prefixes some ids with their provider; the catalogue does not, so the
    prefix is dropped to let the two line up. Clouds and resellers list the same ids
    at other prices, so only the provider's own prefix counts, and a bare id wins.
    """
    prices: dict[str, float] = {}
    own: dict[str, float] = {}
    for name, entry in table.items():
        if not isinstance(entry, dict):
            continue
        rate = entry.get("input_cost_per_token_batches")
        if not isinstance(rate, int | float) or rate <= 0:
            continue
        prefix, _, model_id = name.rpartition("/")
        if not prefix:
            own[model_id] = round(float(rate) * _PER_MTOK, 6)
        elif prefix in OWN_PREFIXES:
            prices[model_id] = round(float(rate) * _PER_MTOK, 6)
    return prices | own


EMBEDDING_PROVIDERS = {
    "openai": "openai",
    "cohere": "cohere",
    "voyage": "voyage",
    "mistral": "mistral",
    "gemini": "gemini",
}
"""First-party providers whose embedding models are kept, as litellm names them."""


def _embedding_prices(table: dict[str, Any]) -> dict[str, Any]:
    """Embedding models and their input price, from litellm, which marks them by mode.

    Kept apart from the models a document is sent to be read: a trace prices what a
    pipeline's embedding step sent with them.
    """
    prices: dict[str, Any] = {}
    for name, entry in table.items():
        if not isinstance(entry, dict) or entry.get("mode") != "embedding":
            continue
        provider = EMBEDDING_PROVIDERS.get(str(entry.get("litellm_provider")))
        rate = entry.get("input_cost_per_token")
        if provider is None or not isinstance(rate, int | float) or rate <= 0:
            continue
        prices[name.split("/")[-1]] = {
            "provider": provider,
            "input_per_mtok_usd": round(float(rate) * _PER_MTOK, 6),
            "dimensions": entry.get("output_vector_size"),
        }
    return dict(sorted(prices.items()))


def build(
    catalogue: dict[str, Any], batch: dict[str, float], embeddings: dict[str, Any] | None = None
) -> dict[str, Any]:
    models: dict[str, Any] = {}
    for source_provider, provider in PROVIDERS.items():
        entry = catalogue.get(source_provider)
        if not entry:
            print(f"  warning: {source_provider} is not in the catalogue")
            continue
        for model_id, model in sorted(entry.get("models", {}).items()):
            cost = model.get("cost") or {}
            price = cost.get("input")
            if not isinstance(price, int | float) or price <= 0:
                continue
            modalities = model.get("modalities") or {}
            inputs = modalities.get("input") or []
            outputs = modalities.get("output") or []
            # A model that draws pictures or turns text into vectors is not one
            # you send a document to be read. Both accept images, so the input
            # side alone does not separate them.
            if "image" in outputs or "embedding" in model_id.lower():
                continue
            models[model_id] = {
                "provider": provider,
                "display_name": model.get("name") or model_id,
                "input_per_mtok_usd": round(float(price), 6),
                "output_per_mtok_usd": (
                    round(float(cost["output"]), 6)
                    if isinstance(cost.get("output"), int | float)
                    else None
                ),
                # Only where the provider publishes one.
                "batch_input_per_mtok_usd": batch.get(model_id),
                # Whether the model accepts images, from its declared inputs.
                "accepts_image": "image" in inputs,
                "family": _family(model_id),
                "accepts_pdf": "pdf" in inputs,
                "release_date": model.get("release_date"),
                "max_input_tokens": (model.get("limit") or {}).get("context"),
            }
    return {
        "source_url": CATALOGUE_HOME,
        "source_licence": "MIT",
        "batch_source_url": "https://github.com/BerriAI/litellm",
        "imported": dt.date.today().isoformat(),
        "models": models,
        "embeddings": embeddings or {},
        "embeddings_source_url": "https://github.com/BerriAI/litellm",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, help="A local copy of models.dev's api.json.")
    parser.add_argument("--batch", type=Path, help="A local copy of litellm's price table.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Do not fetch: reuse the batch prices already in the vendored table.",
    )
    parser.add_argument("--out", type=Path, default=OUT)
    arguments = parser.parse_args()

    catalogue = (
        json.loads(arguments.catalogue.read_text(encoding="utf-8"))
        if arguments.catalogue
        else _fetch(CATALOGUE_URL)
    )

    if arguments.batch:
        litellm = json.loads(arguments.batch.read_text(encoding="utf-8"))
        batch, embeddings = _batch_prices(litellm), _embedding_prices(litellm)
    elif arguments.offline and arguments.out.exists():
        previous = json.loads(arguments.out.read_text(encoding="utf-8"))
        batch = {
            name: entry["batch_input_per_mtok_usd"]
            for name, entry in previous.get("models", {}).items()
            if entry.get("batch_input_per_mtok_usd")
        }
        embeddings = previous.get("embeddings", {})
    else:
        litellm = _fetch(BATCH_URL)
        batch, embeddings = _batch_prices(litellm), _embedding_prices(litellm)

    built = build(catalogue, batch, embeddings)
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.write_text(json.dumps(built, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    entries = built["models"]
    providers: dict[str, int] = {}
    for entry in entries.values():
        providers[entry["provider"]] = providers.get(entry["provider"], 0) + 1
    images = sum(1 for e in entries.values() if e["accepts_image"])
    batched = sum(1 for e in entries.values() if e["batch_input_per_mtok_usd"])
    newest = max((e["release_date"] for e in entries.values() if e["release_date"]), default="?")
    print(
        f"{arguments.out}: {len(entries)} models "
        f"({arguments.out.stat().st_size / 1024:.0f} KB), {images} take images, "
        f"{batched} have a batch price, newest released {newest}; "
        f"{len(built['embeddings'])} embedding models"
    )
    for provider, count in sorted(providers.items()):
        print(f"  {provider:12s} {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
