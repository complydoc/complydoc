"""Pydantic models for the configuration files.

Prices, token formulas, signal weights, rating thresholds and detection patterns
live in YAML and are validated here.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Rating = Literal["good", "fair", "poor"]
Severity = Literal["low", "medium", "high"]
Direction = Literal["higher_is_better", "lower_is_better"]
Fidelity = Literal["exact", "approximate"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --------------------------------------------------------------------------
# pricing.yaml
# --------------------------------------------------------------------------


class TiledVisionFormula(_Base):
    """Providers that split an image into fixed tiles and charge per tile."""

    kind: Literal["tiled"]
    base_tokens: int
    tile_tokens: int
    tile_px: int
    max_short_side_px: int
    max_long_side_px: int
    notes: str | None = None


class WidthHeightVisionFormula(_Base):
    """Providers that charge on raw pixel area: tokens = (w * h) / divisor."""

    kind: Literal["width_height"]
    divisor: float
    cap_tokens: int | None = None
    notes: str | None = None


class FlatVisionFormula(_Base):
    """Providers that charge a flat count per image below a size threshold."""

    kind: Literal["flat_per_image"]
    tokens_per_image: int
    tile_above_px: int | None = None
    tile_tokens: int | None = None
    notes: str | None = None


VisionFormula = Annotated[
    TiledVisionFormula | WidthHeightVisionFormula | FlatVisionFormula,
    Field(discriminator="kind"),
]


class ResolutionPreset(_Base):
    long_edge_px: int


class TokenizerSpec(_Base):
    encoding: str
    fidelity: Fidelity
    approximation_note: str | None = None
    approximate_ratio: float = 1.0
    """Multiplier applied to the encoding's count when fidelity is approximate."""

    @model_validator(mode="after")
    def _note_required_when_approximate(self) -> TokenizerSpec:
        if self.fidelity == "approximate" and not self.approximation_note:
            raise ValueError("approximation_note is required when fidelity is 'approximate'")
        return self


class ModelPricing(_Base):
    id: str
    provider: str
    display_name: str
    enabled: bool = True

    @model_validator(mode="after")
    def _named_not_identified(self) -> ModelPricing:
        """A model that carries its own id as its name borrows the catalogue's.

        An entry written in a hurry gets `display_name` equal to `id`, and the
        chart then reads `zai/glm-5.3-flash` beside `Claude Sonnet 5`. The
        catalogue almost always knows what the provider calls it.
        """
        if self.display_name == self.id:
            from complydoc.cost.price_table import display_name_for

            better = display_name_for(self.id)
            if better:
                object.__setattr__(self, "display_name", better)
        return self

    input_per_mtok_usd: float | None = None
    output_per_mtok_usd: float | None = None
    batch_input_per_mtok_usd: float | None = None
    """Input price on the provider's batch endpoint, where it publishes one.

    Left empty when the provider publishes no batch price.
    """
    supports_vision: bool = True
    vision_formula: str | None = None
    tokenizer: TokenizerSpec
    max_input_tokens: int | None = None
    """The context window: the most input tokens one request takes. From the price table."""
    accepts_pdf: bool = False
    """Whether the model takes a PDF file whole, as a document. From the price table."""
    input_tokens_per_second: float | None = None
    """Observed prefill throughput, for estimating how long a document takes.

    Left unset because complydoc cannot measure it offline and will not invent it.
    Set it from your own benchmark and the report will estimate processing time;
    leave it and the report says the time was not estimated.
    """
    last_verified: dt.date | None = None
    source_url: str | None = None
    notes: str | None = None
    price_source: Literal["verified", "imported"] = "verified"
    """Where the number came from.

    "verified" means a person read it off the provider's own page and stamped
    `last_verified`. "imported" means it was taken from a maintained third-party
    table on `imported_on` and has not been checked. The report shows which.
    """
    imported_on: dt.date | None = None

    @property
    def is_priced(self) -> bool:
        return self.input_per_mtok_usd is not None

    @property
    def has_batch_price(self) -> bool:
        return self.batch_input_per_mtok_usd is not None

    def days_since_verified(self, today: dt.date) -> int | None:
        if self.last_verified is None:
            return None
        return (today - self.last_verified).days


class FxRate(_Base):
    rate: float | None = None
    """None means no verified rate is configured; costs stay in USD."""

    last_verified: dt.date | None = None
    source_url: str | None = None


class ParserPricing(_Base):
    """Per-page price of a document parser, for `complydoc.loaders.parsers` presets."""

    display_name: str
    usd_per_1000_pages: float | None = None
    """None when no price is configured."""
    last_verified: dt.date | None = None
    source_url: str | None = None
    notes: str | None = None


class CurrencyConfig(_Base):
    report_in: str = "GBP"
    usd_to_gbp: FxRate


class CompareConfig(_Base):
    """How many models the report compares, and how they are chosen.

    The curated entries are always in. Below `per_provider`, each provider is
    topped up from the vendored catalogue with its most recently released models
    that take images, so refreshing the catalogue refreshes the comparison.
    """

    providers: list[str] = []
    """Which providers the default comparison covers. Empty means all of them."""
    per_provider: int = 4
    """How many models each provider contributes, spread across its price range.

    One model per product line, so the comparison spans the price range: for
    Anthropic, haiku, sonnet, opus and fable.
    """
    top_up_from_catalogue: bool = True
    headline_model: str = "claude-sonnet-5"
    """The model the summary quotes when it has to name one number.

    The report compares a dozen models, but the figure on the front page has to
    be a figure, and that means picking one. The cheapest in the comparison was
    the wrong pick: it is whichever small model happened to be cheapest that
    week, so the headline moved for reasons that had nothing to do with the
    folder. A mid-range model in wide use stays fixed between catalogue refreshes.

    Falls back to the cheapest priced model in the comparison when this one is
    not among them, and the report says which it used either way.
    """


class PricingConfig(_Base):
    schema_version: int
    staleness_warn_days: int = 90
    compare: CompareConfig = CompareConfig()
    currency: CurrencyConfig
    vision_formulas: dict[str, VisionFormula]
    resolution_presets: dict[str, ResolutionPreset]
    models: list[ModelPricing]
    parsers: dict[str, ParserPricing] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _formulas_resolve(self) -> PricingConfig:
        for model in self.models:
            key = model.vision_formula
            if key is not None and key not in self.vision_formulas:
                raise ValueError(f"model {model.id!r} references unknown vision_formula {key!r}")
        return self

    def model_by_id(self, model_id: str) -> ModelPricing | None:
        return next((m for m in self.models if m.id == model_id), None)

    @property
    def usable_models(self) -> list[ModelPricing]:
        """Models that are switched on and carry a price."""
        return [m for m in self.models if m.enabled and m.is_priced]


# --------------------------------------------------------------------------
# readiness.yaml
# --------------------------------------------------------------------------


class Threshold(_Base):
    """A single comparison. Exactly one operator must be set."""

    gte: float | None = None
    gt: float | None = None
    lte: float | None = None
    lt: float | None = None
    eq: float | bool | str | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> Threshold:
        set_ops = [op for op in (self.gte, self.gt, self.lte, self.lt, self.eq) if op is not None]
        if len(set_ops) != 1:
            raise ValueError("a threshold must set exactly one of gte/gt/lte/lt/eq")
        return self

    def matches(self, value: float | bool | str | None) -> bool:
        if value is None:
            return False
        if self.eq is not None:
            return bool(value == self.eq)
        if isinstance(value, str):
            return False
        numeric = float(value)
        if self.gte is not None:
            return numeric >= self.gte
        if self.gt is not None:
            return numeric > self.gt
        if self.lte is not None:
            return numeric <= self.lte
        if self.lt is not None:
            return numeric < self.lt
        return False


class SignalConfig(_Base):
    enabled: bool = True
    weight: float = 0.0
    direction: Direction = "higher_is_better"
    thresholds: dict[Rating, Threshold] = Field(default_factory=dict)
    why: str | None = None
    """Overrides the default explanation carried by the signal module."""

    def rate(self, value: float | bool | str | None) -> Rating | None:
        """First matching rating wins, checked good then fair then poor."""
        order: tuple[Rating, ...] = ("good", "fair", "poor")
        for rating in order:
            threshold = self.thresholds.get(rating)
            if threshold is not None and threshold.matches(value):
                return rating
        return None


def _default_rating_points() -> dict[Rating, float]:
    return {"good": 1.0, "fair": 0.5, "poor": 0.0}


class ScoringConfig(_Base):
    enabled: bool = True
    method: Literal["weighted_sum"] = "weighted_sum"
    show_breakdown_by_default: bool = True
    print_weights_in_report: bool = True
    rating_points: dict[Rating, float] = Field(default_factory=_default_rating_points)

    @model_validator(mode="after")
    def _weights_must_be_visible(self) -> ScoringConfig:
        if self.enabled and not self.print_weights_in_report:
            raise ValueError(
                "scoring.enabled requires print_weights_in_report: true — a score whose "
                "weights are not shown in the report is not allowed"
            )
        return self


class OverallConfig(_Base):
    """How the three factors combine into one global readiness score.

    Content is weighted heaviest because it is the question the others depend
    on: a page nothing can be read from has no cost path and no exposure worth
    measuring. The weights do not have to sum to one; they are renormalised
    over the factors the run measured.
    """

    enabled: bool = True
    content_weight: float = 0.5
    cost_weight: float = 0.25
    exposure_weight: float = 0.25
    recognised_page_score: float = 60.0
    """What a page worth, out of 100, when its text had to be recognised.

    OCR puts the document on the text path at the model, but costs machine
    time and can introduce recognition errors.
    """
    points_per_exposure: float = 4.0
    """Points off per unit of exposure, where one unit is a low-severity
    finding that passed a checksum. A confirmed high-severity finding is three
    units, so twelve points."""

    @model_validator(mode="after")
    def _some_weight_somewhere(self) -> OverallConfig:
        if self.enabled and self.content_weight + self.cost_weight + self.exposure_weight <= 0:
            raise ValueError("overall.enabled needs at least one factor with a weight above zero")
        return self


TIERS: dict[str, dict[str, Any]] = {
    "free": {"vision": False},
    "economy": {"text_or_vision": "rules"},
    "balanced": {"text_or_vision": "model", "model_vision_pct": 30.0},
    "quality": {"text_or_vision": "model", "model_vision_pct": 40.0},
    "vision": {"text_or_vision": "vision"},
}
"""What each `routing.tier` sets."""


class RoutingConfig(_Base):
    """When a page needs OCR or a vision model instead of its own text layer.

    The rules are the ones that kept the most on two public parsing benchmarks, measured
    against the cheapest reader that loses nothing on each page.
    """

    vision: bool = True
    """Whether a vision model is available to send pages to.

    Off, routing uses only what costs nothing: the text layer where there is one, and OCR
    where there is not.
    """
    min_characters: int = 40
    """Below this many characters, a page counts as having no text layer."""
    min_text_coverage_pct: float = 30.0
    """Coverage below which a page that is mostly picture reads as a caption."""
    picture_share_pct: float = 50.0
    """Image coverage at which a page counts as a picture rather than a page with pictures."""
    max_caption_chars: int = 500
    """Typeset text at or above this length is a page of text over a background picture.

    A page that is mostly picture goes to a vision model when its text is an OCR layer, which
    is drawn invisibly, or is shorter than this. A designed page, with a full-page image
    behind several hundred words, is read from its text layer.
    """
    max_control_char_pct: float = 2.0
    """Share of control or unmapped characters above which a text layer is not text."""
    min_wordlike_pct: float = 50.0
    """Share of tokens that must be a word, in any script, or a number for a layer to be text."""
    min_ocr_dpi: float = 200.0
    """Scan resolution below which OCR reads poorly. Only used with `vision` off, to say so."""
    min_ocr_confidence: float = 75.0
    """OCR confidence below which a reading is poor. Only used with `vision` off, to say so."""
    tier: Literal["free", "economy", "balanced", "quality", "vision"] | None = None
    """A preset for how many pages go to vision, from cheapest to most thorough.

    `free`: no vision model, the text layer and OCR only. `economy`: the table and picture rules,
    what routing does without a tier. `balanced`: the model below, sending about 30% of typical
    pages to vision. `quality`: the model, about 40%. `vision`: every page. A tier fills in
    `vision`, `text_or_vision` and `model_vision_pct`; a value set next to it wins. Scores on
    public benchmarks are in the routing guide.
    """
    text_or_vision: Literal["rules", "model", "vision"] = "rules"
    """What decides between the text layer and vision on a page whose text layer is text.

    `rules`: the table and picture rules below. `vision`: every such page goes to vision.
    `model`: two small models over complydoc's page measurements, one trained on about 69,000
    public pages to predict how much of a page's words its text layer carries, one trained on
    ParseBench 2 to predict what a vision reader adds. On olmOCR-bench, which neither trains on,
    sending the pages the model ranks first scored 53.9 with GLM-OCR as the vision reader where
    the rules score 50.5, at the same 25% of pages. A page with no text layer, or a layer that
    is not text, goes to vision either way.
    """
    model_vision_pct: float = Field(default=30.0, gt=0, lt=100)
    """With `text_or_vision: model`, the share of typical pages to send to vision.

    The threshold is set on the public pages the model was trained on. A folder of scans and
    formulas sends more than this, a folder of plain reports fewer.
    """
    vision_for_tables: Literal["all", "complex", "broken", "none"] = "complex"
    """Which pages go to a vision model for their tables.

    `complex`: a page with a ruled table that has merged or stacked header cells. `broken`: a
    page with a ruled table whose rows do not survive in the text layer. `all`: every page with
    a ruled table, for when the table's structure matters, since plain text cannot carry it.
    `none`: tables are read as text.

    On a public benchmark, the more table pages go to a vision model the more of the tables is
    kept. `complex` and `broken` send a similar number of pages and could not be told apart on
    held-out pages; `all` keeps the most and sends about twice as many.

    Whether the default repays its cost depends on the documents. On held-out enterprise
    documents, dropping it lost 2.5 points of what was kept while sending 8 points fewer pages
    to a vision model. On questions about plainly laid out company filings it sent 42% of the
    pages to a vision model and answered no more than the text layer, so `none` suits those.
    """

    @model_validator(mode="before")
    @classmethod
    def _tier(cls, values: Any) -> Any:
        """Fill in the settings a tier stands for, keeping any set beside it."""
        if isinstance(values, dict) and values.get("tier") is not None:
            values = {**TIERS.get(values["tier"], {}), **values}
        return values

    @model_validator(mode="before")
    @classmethod
    def _old_table_setting(cls, values: Any) -> Any:
        """Read `vision_for_complex_tables`, the setting this one replaced."""
        if isinstance(values, dict) and "vision_for_complex_tables" in values:
            values = dict(values)
            wanted = values.pop("vision_for_complex_tables")
            values.setdefault("vision_for_tables", "complex" if wanted else "none")
        return values

    readers: list[str] = Field(default_factory=list)
    """Readers a job can send pages to, from which routing picks one for each page of a PDF.

    Names from `complydoc.extraction.page_model.READERS`: `text` for the page's own text layer,
    and the ParseBench 2 readers the model was trained on, such as `gpt-6-luna`,
    `datalab-balanced` or `llamaparse-agentic`. Empty, routing uses its rules alone.
    """
    reader_prices: dict[str, float] = Field(default_factory=dict)
    """US cents per page for a reader, where yours is not the leaderboard's listed price."""
    points_per_cent: float = Field(default=3.0, ge=0.0)
    """ParseBench 2 points a page may give up for each cent it saves.

    0 sends every page to the reader expected to score highest. At 3, choosing among all the
    readers scored 88.5 for 0.87 cents a page on held-out ParseBench 2 pages, where LlamaParse
    Agentic alone scores 88.5 for 1.25.
    """

    @field_validator("readers")
    @classmethod
    def _known_readers(cls, value: list[str]) -> list[str]:
        from complydoc.extraction.page_model import READERS

        unknown = [name for name in value if name not in READERS]
        if unknown:
            raise ValueError(f"unknown reader {', '.join(unknown)}; known: {', '.join(READERS)}")
        return value

    verify_min_coverage_pct: float = Field(default=90.0, ge=0.0, le=100.0)
    """Share of a vision reading's words the kept reading must hold for a page to agree.

    Only used by `--verify`. Below it, the vision model read something on the
    page the kept reading does not have, and the page is reported as disagreeing.
    """
    verify_missing_words: int = Field(default=4, ge=1)
    """Consecutive words the vision reading has and the kept one lacks that make a page disagree.

    A share alone lets a whole sentence go missing from a long page. Scattered
    single words are a transcription's noise; a run of them is a phrase the kept
    reading does not have.
    """


class ReadinessConfig(_Base):
    schema_version: int
    scoring: ScoringConfig
    overall: OverallConfig = OverallConfig()
    routing: RoutingConfig = RoutingConfig()
    signals: dict[str, SignalConfig]

    def for_signal(self, signal_id: str) -> SignalConfig | None:
        return self.signals.get(signal_id)


# --------------------------------------------------------------------------
# sensitive.yaml
# --------------------------------------------------------------------------


class MaskingConfig(_Base):
    reveal_tail_chars: int = 4
    mask_char: str = "•"
    never_reveal: list[str] = Field(default_factory=list)
    """Categories that stay masked even when --reveal is passed."""


class NerLanguageModel(_Base):
    name: str
    """An installed spaCy package name or a path to a saved pipeline."""
    entity_labels: list[str] | None = None
    """Labels this model uses. The category's `entity_labels` when omitted."""


class NerModelSpec(_Base):
    name: str
    """An installed spaCy package name or a path to a saved pipeline."""
    version: str | None = None
    entity_labels: list[str]
    drop_short_acronyms: bool = True
    """Drop single all-caps tokens of up to five characters, such as `IBAN` or `VAT`."""
    drop_multiline: bool = True
    """Drop entities that span a line break."""
    drop_numbered_headings: bool = True
    """Drop an all-capitals entity that ends in a bare number, such as `CONDITIONS 4`: a
    heading run into the number of the clause after it, which the models take for a name."""
    drop_non_names: bool = False
    """Drop a span that cannot be a person's name by its shape: digits, a word in lower
    case that is not a particle, a street, clause or form word first (`Rua Augusta`), a
    company word (`Ribeira Software`), or a heading in capitals. For person names only."""
    drop_non_organisations: bool = False
    """Drop a span that cannot be an organisation by its shape: lower case first, more
    than six words, a code of three or more digits, or a heading in capitals with no
    company word. For organisation names only."""
    min_words: int = 1
    """Drop a name of fewer words. A lone capitalised word is as often a city, a month
    or a heading as a first name, for a model reading a language it was not trained on."""
    spans_key: str | None = None
    """Read entities and scores from `doc.spans[spans_key]` instead of `doc.ents`.

    Scores are taken from the group's `scores` attribute, as spaCy's span
    categorizer sets it, and filtered by the category's `min_confidence`."""
    by_language: dict[str, NerLanguageModel] = Field(default_factory=dict)
    """Models by ISO 639-1 code, chosen from each page's detected language. Pages
    whose language cannot be detected, or has no entry, use `name`."""

    def model_names(self) -> list[str]:
        return list(dict.fromkeys([self.name, *(m.name for m in self.by_language.values())]))


class FallbackSpec(_Base):
    """A detector to try when the one before it cannot run.

    Names are read by whichever model is installed. The shipped configuration
    prefers a multilingual transformer and falls back to spaCy, so a plain
    install still finds names and an install with the extra finds more of them.
    Each link carries its own model: the labels differ between them, and a
    model named for one detector means nothing to another.
    """

    detector: str
    model: NerModelSpec | None = None
    min_confidence: float | None = None
    """The category's own when omitted."""


class CategoryConfig(_Base):
    enabled: bool = True
    silent: bool = False
    """Looked for so that its values are masked, and never reported: what a category
    switched off in a folder's categories file becomes. A report that stopped looking
    would show those values as they are written."""
    label: str
    region: str = "international"
    """Which jurisdiction the identifier belongs to, shown in the report."""
    detector: str
    severity: Severity = "medium"
    patterns: list[str] = Field(default_factory=list)
    """Patterns distinctive enough to report on their own."""
    context_patterns: list[str] = Field(default_factory=list)
    """Patterns too generic to stand alone — a bare run of digits, say. A hit is
    only reported when one of `context_terms` appears within
    `context_window_chars` of it."""
    validators: list[str] = Field(default_factory=list)
    context_terms: list[str] = Field(default_factory=list)
    context_window_chars: int = 60
    min_confidence: float = 0.0
    gdpr_note: str | None = None
    model: NerModelSpec | None = None
    fallback: list[FallbackSpec] = Field(default_factory=list)
    """Detectors to try, in order, when the one before cannot run."""

    @property
    def model_backed(self) -> bool:
        """Whether a statistical model reads this category rather than a pattern.

        Keyed on carrying a model rather than on the detector's name, so a
        detector of the caller's own is treated as what it is.
        """
        if self.model is not None or self.detector == "ner":
            return True
        return any(link.model is not None or link.detector == "ner" for link in self.fallback)

    def chain(self) -> list[tuple[str, CategoryConfig]]:
        """Each detector to try, with the category as that detector should see it.

        A detector reads its model off the category it is handed, so every link
        past the first is given a copy carrying its own model rather than the
        preferred one.
        """
        links: list[tuple[str, CategoryConfig]] = [(self.detector, self)]
        for spec in self.fallback:
            updates: dict[str, object] = {"detector": spec.detector}
            if spec.model is not None:
                updates["model"] = spec.model
            if spec.min_confidence is not None:
                updates["min_confidence"] = spec.min_confidence
            # The fallbacks of the copy are dropped: the chain is already flat,
            # and a link that carried the rest of the list would run it twice.
            updates["fallback"] = []
            links.append((spec.detector, self.model_copy(update=updates)))
        return links


class CheckConfig(_Base):
    """A check digit declared as data, named in a category's `validators` like the
    validators written in code.

    Most national numbers are checked one of a few ways, with their own weights: a
    weighted sum taken modulo a number, or Luhn. Declared here, a new identifier is a
    few lines of configuration, and complydoc4j reads the same lines.

    Only the digits of a value are checked; spaces and separators are ignored.
    """

    length: int | list[int]
    """How many digits the number has, or the lengths it may have."""
    starts_with: list[str] = Field(default_factory=list)
    """What its digits may start with; anything when empty."""
    method: Literal["weighted", "luhn"]
    weights: list[int] = Field(default_factory=list)
    """`weighted`: one weight per digit, from the first. With `zero`, they cover the whole
    number; otherwise the digit after the last weighted one is the check digit."""
    modulus: int = 10
    zero: bool = False
    """`weighted`: the sum of the whole number, check digit included, is a multiple of
    `modulus`, rather than giving the check digit."""
    subtract_from: int | None = None
    """`weighted`: the check digit is this minus the remainder, rather than the remainder."""
    replace: dict[int, int] = Field(default_factory=dict)
    """`weighted`: results written as another digit, such as 10 as 0."""
    invalid: list[int] = Field(default_factory=list)
    """`weighted`: results no valid number has, such as 10 where no digit can stand for it."""

    @property
    def lengths(self) -> list[int]:
        return [self.length] if isinstance(self.length, int) else self.length

    @model_validator(mode="after")
    def _complete(self) -> CheckConfig:
        if self.method == "weighted":
            if not self.weights:
                raise ValueError("a weighted check needs its weights")
            wanted = len(self.weights) if self.zero else len(self.weights) + 1
            if any(n != wanted for n in self.lengths):
                raise ValueError(
                    f"a weighted check with {len(self.weights)} weights is of numbers "
                    f"{wanted} digits long"
                )
        return self


class SensitiveConfig(_Base):
    schema_version: int
    masking: MaskingConfig
    checks: dict[str, CheckConfig] = Field(default_factory=dict)
    """Check digits declared as data, by name."""
    categories: dict[str, CategoryConfig]
    review: str | None = None
    """A reviewer, as "module:attribute", that sees each page's findings together and
    returns the ones to report (complydoc.sensitive.review). None reports what the
    detectors found."""

    @field_validator("masking")
    @classmethod
    def _single_mask_character(cls, masking: MaskingConfig) -> MaskingConfig:
        # Reports also embed MaskingConfig. Keep older reports readable.
        if len(masking.mask_char) != 1:
            raise ValueError("mask_char must be a single Unicode character")
        return masking

    @model_validator(mode="after")
    def _checks_do_not_shadow_code(self) -> SensitiveConfig:
        from complydoc.sensitive.validators import VALIDATORS

        taken = sorted(set(self.checks) & set(VALIDATORS))
        if taken:
            raise ValueError(f"checks named like a built-in validator: {', '.join(taken)}")
        return self

    @property
    def enabled_categories(self) -> dict[str, CategoryConfig]:
        return {k: v for k, v in self.categories.items() if v.enabled}


# --------------------------------------------------------------------------
# hidden.yaml
# --------------------------------------------------------------------------


class VisibilityConfig(_Base):
    render_dpi: int = Field(default=100, ge=36, le=600)
    """Resolution a PDF page is drawn at to see what a reader would see."""
    min_contrast: int = Field(default=16, ge=0, le=255)
    """Grey levels between the lightest and darkest pixel under a glyph below
    which nothing visible is drawn there."""
    min_font_size_pt: float = 1.0
    min_characters: int = 4
    """Letters or digits a passage needs before it is reported."""
    min_hidden_share: float = Field(default=0.8, ge=0.0, le=1.0)
    near_white: float = Field(default=0.94, ge=0.0, le=1.0)
    zero_width_run: int = 8
    max_pages: int = 500


class InstructionPattern(_Base):
    id: str
    label: str
    languages: list[str] = Field(default_factory=list)
    regexes: list[str]

    @model_validator(mode="after")
    def _compiles(self) -> InstructionPattern:
        import re

        for regex in self.regexes:
            try:
                re.compile(regex)
            except re.error as exc:
                raise ValueError(f"pattern {self.id!r}: {regex!r} does not compile: {exc}") from exc
        return self


class InstructionsConfig(_Base):
    classifier_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    patterns: list[InstructionPattern] = Field(default_factory=list)


class HiddenConfig(_Base):
    schema_version: int
    visibility: VisibilityConfig = VisibilityConfig()
    instructions: InstructionsConfig = InstructionsConfig()


def _shipped_hidden() -> HiddenConfig:
    from pathlib import Path

    import yaml

    raw = yaml.safe_load((Path(__file__).parent / "hidden.yaml").read_text(encoding="utf-8"))
    return HiddenConfig.model_validate(raw)


class Config(_Base):
    """The configuration files, loaded together."""

    pricing: PricingConfig
    readiness: ReadinessConfig
    sensitive: SensitiveConfig
    hidden: HiddenConfig = Field(default_factory=_shipped_hidden)
    source_dir: str
    digest: str

    def override(self, changes: Mapping[str | tuple[str, ...], Any]) -> Config:
        """A validated copy with settings replaced.

        Keys are dotted paths such as `"readiness.signals.table_count.weight"`, or
        tuples for names containing dots: `("pricing", "models", "gpt-4.1", "enabled")`.
        A list of models is indexed by `id`. A missing final key is added, so new
        signals, categories and parser prices can be configured. The copy gets its
        own digest.
        """
        import hashlib
        import json

        from complydoc.config.loader import ConfigError

        data = self.model_dump()
        for path, value in changes.items():
            keys = path.split(".") if isinstance(path, str) else list(path)
            _assign(data, keys, value, ".".join(keys))
        description = json.dumps(
            {".".join(k) if isinstance(k, tuple) else k: v for k, v in changes.items()},
            sort_keys=True,
            default=str,
        )
        data["digest"] = hashlib.sha256((self.digest + description).encode()).hexdigest()[:16]
        try:
            return Config.model_validate(data)
        except ValueError as exc:
            raise ConfigError(f"the override is invalid:\n{exc}") from exc


def _assign(node: Any, keys: list[str], value: Any, path: str) -> None:
    from complydoc.config.loader import ConfigError

    for position, key in enumerate(keys):
        last = position == len(keys) - 1
        if isinstance(node, dict):
            if last:
                node[key] = value
                return
            if key not in node:
                raise ConfigError(f"no setting at {path!r}: {key!r} does not exist")
            node = node[key]
        elif isinstance(node, list):
            index = next(
                (
                    i
                    for i, item in enumerate(node)
                    if isinstance(item, dict) and item.get("id") == key
                ),
                None,
            )
            if index is None and key.isdigit() and int(key) < len(node):
                index = int(key)
            if index is None:
                raise ConfigError(f"no setting at {path!r}: no entry {key!r}")
            if last:
                node[index] = value
                return
            node = node[index]
        else:
            raise ConfigError(f"no setting at {path!r}: {key!r} is inside a value")
    """SHA-256 over the raw configuration files."""
