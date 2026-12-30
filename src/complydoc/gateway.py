"""The document gateway: what stands between your documents and any model, agent or tool.

    import complydoc as cd

    gateway = cd.Gateway()
    safe = gateway.read("contracts/acme.pdf")   # a file
    safe = gateway.filter(tool_output)          # any text: a prompt, a retrieved chunk
    send(safe.text)

Every call does the same three things, whatever it is given: identifiers are masked,
hidden passages and text written as instructions to a model are taken out, and the
answer says what was done and how far the text can be trusted (`verdict`). Nothing is
sent anywhere: the network guard is armed for the whole of each call.

It is the gateway the MCP server reads with, so a document opened by an assistant and
one read in your own code come out the same. When an engine such as Veil is installed,
the gateway reads with it, as `complydoc mcp` does; `engine="none"` reads with
complydoc's own configuration.

With `block=True`, text that held an instruction to a model, and a file nothing could be
read from, raise `GatewayBlockedError` instead of being returned cleaned: for pipelines where
such a document should stop, not pass.

With `numbered=True`, each masked value carries a number, `[#12 IBAN ••••4521]`, so a model
can ask for one by it. `reveal` puts that request to a person, through a function of yours
that asks them, and gives the one value only if they allow it (see `complydoc.unmask`):

    gateway = cd.Gateway(numbered=True)
    safe = gateway.read("contracts/acme.pdf")
    value = gateway.reveal(safe, 12, reason="to fill in the payment", approve=ask_the_user)
"""

from __future__ import annotations

import os
import uuid
from collections import Counter, OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import wraps
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, ParamSpec

from complydoc.governance import AuditLog, ManagedPolicy, load_managed_policy
from complydoc.offsets import (
    Layer,
    RemovedSpan,
    original,
    removals,
    replace_instructions,
    strip_characters,
)
from complydoc.unmask import (
    REVEAL_LOG,
    Approve,
    MaskedSpan,
    RevealLog,
    RevealRequest,
    UnmaskError,
    Values,
)

if TYPE_CHECKING:
    from complydoc.config.schema import Config
    from complydoc.extraction.extract import Placed
    from complydoc.mcp.reading import Findings, Reading
    from complydoc.verification.vision import VisionModel

__all__ = [
    "Gateway",
    "GatewayBlockedError",
    "GatewayResult",
    "MaskedSpan",
    "RemovedSpan",
    "RevealRequest",
    "UnmaskError",
    "Verdict",
]

KEPT_VALUES = 256
"""Results whose masked values a gateway keeps for `reveal`, the oldest let go first."""

Verdict = Literal["ready", "careful", "stop", "unread"]
"""How far the original could be trusted.

- `ready`: nothing found.
- `careful`: identifiers that are not sensitive, or a part that could not be read.
- `stop`: hidden text, or a sensitive identifier, in the original. The text returned has
  them masked or taken out: it is the original that should not go out as it was.
- `unread`: nothing could be read, so nothing was checked.
"""

P = ParamSpec("P")


@dataclass(frozen=True, slots=True)
class GatewayResult:
    """Text that passed the gateway, and what the gateway did to it."""

    text: str
    """The text, identifiers masked and hidden passages replaced by `[hidden text removed]`."""
    verdict: Verdict
    masked: int
    """Identifiers masked."""
    removed: int
    """Hidden passages taken out."""
    invisible: int = 0
    """Invisible characters taken out, such as zero-width spaces
    or Unicode tag characters smuggling an instruction."""
    identifiers: dict[str, int] = field(default_factory=dict)
    """Identifiers found, by label, such as {"IBAN": 2}."""
    sensitive: tuple[str, ...] = ()
    """The labels among them that are sensitive (special-category or high-risk)."""
    hidden: int = 0
    """Hidden passages found, taken out or not."""
    instruction: bool = False
    """Whether any hidden passage was written as an instruction to a model."""
    unread: str | None = None
    """Why nothing could be read, when nothing could; or what part was left unread."""
    unscanned: tuple[str, ...] = ()
    """Categories that could not be scanned, such as `person_name` with no name model
    installed: none of their values were masked."""
    pages: tuple[tuple[int, str], ...] = ()
    """For a file, (page number, text) for each page; `text` is them joined."""
    source: str | None = None
    """The file read, when one was."""
    spans: tuple[MaskedSpan, ...] = ()
    """With `numbered=True`, each masked value's number, kind and the text around it."""
    key: str = field(default="", repr=False)
    """Which reading this is, for `Gateway.reveal`."""

    _layers: tuple[Layer, ...] = field(default=(), repr=False)

    @property
    def removed_spans(self) -> tuple[RemovedSpan, ...]:
        """Passages and invisible runs removed, in original page order, without their text."""
        return removals(self._layers)

    def original_span(self, start: int, end: int, *, page: int | None = None) -> tuple[int, int]:
        """Map a nonempty cleaned slice to the covering slice in the original text.

        For files, give the page number and offsets into that entry of `pages`. For
        strings use offsets into `text`. A marker maps to the whole range it replaced.
        """
        if self.source is not None or self.pages:
            text = next((body for number, body in self.pages if number == page), None)
            if text is None:
                raise ValueError("give a page number from result.pages")
        elif page is not None:
            raise ValueError("plain text has no page number")
        else:
            text = self.text
        if not 0 <= start < end <= len(text):
            raise ValueError("expected 0 <= start < end <= length of cleaned text")
        return original([layer for layer in self._layers if layer.page == page], start, end)

    @property
    def clean(self) -> bool:
        """True when nothing at all was found: the text is the original."""
        return self.verdict == "ready"

    def langchain(self) -> list[Any]:
        """One LangChain `Document` per page; the metadata says `source`, `page`, `verdict`."""
        from complydoc.integrations.langchain import to_documents

        return to_documents(self)

    def llamaindex(self) -> list[Any]:
        """One LlamaIndex `Document` per page; the metadata says `source`, `page`, `verdict`."""
        from complydoc.integrations.llamaindex import to_documents

        return to_documents(self)

    def metadata(self, page: int | None = None) -> dict[str, Any]:
        """What a framework's document should carry about this result."""
        found: dict[str, Any] = {"verdict": self.verdict}
        if self.source:
            found["source"] = self.source
        if page is not None:
            found["page"] = page
        return found

    def summary(self) -> str:
        """What the gateway did, in one sentence for a person."""
        said: list[str] = []
        if self.verdict == "unread":
            return f"Nothing was checked: {self.unread}."
        if self.masked:
            said.append(f"{self.masked} identifier{'s' if self.masked != 1 else ''} masked")
        if self.removed:
            said.append(
                f"{self.removed} hidden passage{'s' if self.removed != 1 else ''} taken out"
            )
        if self.invisible:
            plural = "s" if self.invisible != 1 else ""
            said.append(f"{self.invisible} invisible character{plural} taken out")
        if self.hidden and not self.removed and not self.invisible:
            said.append("hidden text found that could not be located in the text")
        if self.instruction:
            said.append("one was written as an instruction to a model")
        if not said:
            said.append("nothing found")
        if self.unread:
            said.append(f"not checked: {self.unread}")
        if self.unscanned:
            said.append("not scanned for " + ", ".join(self.unscanned))
        return "; ".join(said) + "."


class GatewayBlockedError(Exception):
    """Raised by a gateway made with `block=True` instead of returning the text."""

    def __init__(self, result: GatewayResult) -> None:
        self.result = result
        where = f"{result.source}: " if result.source else ""
        super().__init__(f"{where}{result.summary()}")


class Gateway:
    """Masks identifiers and takes out hidden instructions in anything that passes it.

    `config` is a loaded configuration (`cd.load_config(...)`), `config_dir` a folder of
    one, and `engine` names an installed detection engine: "auto" (the default) reads with
    the first installed, as `complydoc mcp` does, and "none" with complydoc's own. The first
    of the three given wins.

    `tier` picks how many of a PDF's pages go to vision (`free`, `economy`, `balanced`,
    `quality`, `vision`), in place of the config's `routing.tier`; `vision` is the model
    that reads them, a function of your own given a `VisionPage`, or the one registered with
    `cd.register_vision_model`. Without a model, every page is read from its text layer or
    OCR, offline.

    `mask=False` leaves identifiers in the text and `detect=False` leaves hidden and
    instruction-like passages in it, each on its own. The result still counts what it found and
    gives its verdict, so the gateway can read and route a document without changing its text.

    `ocr_pictures=True` also reads, with local OCR, the pictures on pages that have a text
    layer (a table or a figure saved as an image) and adds what they say after the page's text.
    Without it only pages with no text layer are read with OCR.

    A file is read once and kept until it changes, so reading the same document again is
    free. Both calls run offline.
    """

    def __init__(
        self,
        *,
        config: Config | None = None,
        config_dir: str | os.PathLike[str] | None = None,
        engine: str | None = "auto",
        block: bool = False,
        numbered: bool = False,
        reveal_log: str | os.PathLike[str] | None = REVEAL_LOG,
        audit_log: str | os.PathLike[str] | None = None,
        managed_policy: ManagedPolicy | str | os.PathLike[str] | None = None,
        tier: str | None = None,
        vision: VisionModel | None = None,
        mask: bool = True,
        detect: bool = True,
        ocr_pictures: bool = False,
    ) -> None:
        from complydoc.verification.vision import registered_vision_model

        self.block = block
        self.mask = mask
        """Whether identifiers are replaced in the text; findings are reported either way."""
        self.detect = detect
        """Whether hidden and instruction passages are taken out; findings are still reported."""
        self.ocr_pictures = ocr_pictures
        """Whether pictures on pages that have text are read with OCR too, as for a table image."""
        self.tier = tier
        self.vision = vision or (registered_vision_model() if tier is not None else None)
        """The model that reads the pages routing sends to vision; None reads none."""
        if tier is not None and tier != "free" and self.vision is None:
            raise ValueError(
                f"tier {tier!r} sends pages to vision: pass vision=, a function that reads a "
                "page, or register one with cd.register_vision_model"
            )
        self.numbered = numbered
        """Whether masked values carry a number, `[#12 IBAN ••••]`, a model can ask for."""
        self.log = RevealLog(reveal_log)
        """Every request to `reveal`, without the values; None as the path keeps no log."""
        audit_target = audit_log if audit_log is not None else os.environ.get("COMPLYDOC_AUDIT_LOG")
        self.audit_log = AuditLog(audit_target)
        """Optional JSONL trail of every `read`/`filter` call (set via `COMPLYDOC_AUDIT_LOG`)."""
        self.managed_policy: ManagedPolicy | None = (
            managed_policy
            if isinstance(managed_policy, ManagedPolicy)
            else load_managed_policy(managed_policy)
        )
        """Optional organisation policy enforced even when `block=False`."""
        self._values: OrderedDict[str, tuple[Values, str | None]] = OrderedDict()
        self.engine: str | None = None
        """The engine the gateway reads with, such as "Veil"; None for complydoc's own."""
        self.config_dir: Path | None = Path(config_dir).expanduser() if config_dir else None
        if config is None and self.config_dir is None and engine not in (None, "none"):
            from complydoc.mcp import engines

            found = engines.find(None if engine == "auto" else engine)
            if found is not None:
                self.engine, self.config_dir = found.name, found.config_dir
        self._config = _with_tier(config, tier) if config is not None and tier else config
        self._kept: dict[Path, tuple[tuple[float, int], Reading]] = {}

    @property
    def config(self) -> Config:
        if self._config is None:
            from complydoc.config.loader import load_config

            self._config = load_config(self.config_dir)
            if self.tier is not None:
                self._config = _with_tier(self._config, self.tier)
        return self._config

    def filter(self, text: str) -> GatewayResult:
        """`text` with identifiers masked and hidden or instruction-like passages taken out."""
        from complydoc import offline
        from complydoc.extraction.extract import mask_matches
        from complydoc.extraction.strings import find_hidden
        from complydoc.hidden.check import instruction_spans
        from complydoc.sensitive.scanner import masking_matches, scan_text_parts
        from complydoc.unmask import number, stretches

        config = self.config
        with offline.guarded():
            hidden = find_hidden(text, config=config)
            # Invisible characters out first, so `ig​nore previous instructions` is found.
            layers: list[Layer] = []
            clean = strip_characters(text, None, layers) if self.detect else text
            invisible = len(text) - len(clean)
            spans = instruction_spans(clean, config, rest_of_line=True) if self.detect else []
            clean = replace_instructions(clean, spans, None, layers)
            matches, silent, unscanned = scan_text_parts(clean, config.sensitive)
            placed: list[Placed] = []
            if self.mask:
                masked_text, masked_count, _ = mask_matches(
                    clean, masking_matches(matches, silent), placed
                )
            else:
                masked_text = clean
                masked_count = 0
        found = stretches(None, clean, sorted(placed, key=lambda p: p.start))
        values = number([(None, masked_text)], found, config.sensitive.masking)
        identifiers = Counter(match.label for match in matches)
        sensitive = {match.label for match in matches if match.severity == "high"}
        instruction = any(finding.instruction != "none" for finding in hidden)
        if hidden or sensitive:
            verdict: Verdict = "stop"
        elif identifiers:
            verdict = "careful"
        else:
            verdict = "ready"
        return self._passed(
            self._kept_values(
                GatewayResult(
                    text=values.marked(None, masked_text, layers) if self.numbered else masked_text,
                    _layers=tuple(layers),
                    verdict=verdict,
                    masked=masked_count,
                    removed=len(spans),
                    invisible=invisible,
                    identifiers=dict(sorted(identifiers.items())),
                    sensitive=tuple(sorted(sensitive)),
                    hidden=len(hidden),
                    instruction=instruction,
                    unscanned=tuple(sorted(unscanned)),
                ),
                values,
            ),
            action="filter",
        )

    def read(self, path: str | os.PathLike[str]) -> GatewayResult:
        """A document's text, read the way an assistant reads it through `complydoc mcp`."""
        target = Path(path).expanduser()
        reading = self.reading(target)
        result = _result(reading, str(target), self.numbered)
        return self._passed(self._kept_values(result, reading.values), action="read")

    def __call__(self, text: str) -> str:
        """The filtered text alone: `gateway(text)` where a function of text is wanted."""
        return self.filter(text).text

    def guard(self, function: Callable[P, str]) -> Callable[P, str]:
        """A function returning text, whose every answer passes the gateway first.

        @gateway.guard
        def fetch_page(url: str) -> str: ...
        """

        @wraps(function)
        def guarded(*args: P.args, **kwargs: P.kwargs) -> str:
            return self.filter(function(*args, **kwargs)).text

        return guarded

    def reading(self, path: Path) -> Reading:
        """The document as the MCP server shows it, read once until the file changes."""
        from complydoc.mcp.reading import read_document

        stat = path.stat()
        stamp = (stat.st_mtime, stat.st_size)
        kept = self._kept.get(path)
        if kept and kept[0] == stamp:
            return kept[1]
        reading = read_document(
            path,
            self.config,
            self.vision,
            mask=self.mask,
            detect=self.detect,
            ocr_pictures=self.ocr_pictures,
        )
        self._kept[path] = (stamp, reading)
        return reading

    def reveal(
        self, result: GatewayResult, id: int, *, approve: Approve, reason: str = ""
    ) -> str | None:
        """One masked value of `result`, if the person allows it; None if they decline.

        `approve` is given a `RevealRequest`, whose `question()` says what is asked in plain
        words, and returns whether the person allowed it. It must ask the person: the model
        that wants the value cannot allow it. A category never revealed raises
        `UnmaskError` without asking. Every request is logged, without the value.
        """
        kept = self._values.get(result.key)
        if kept is None:
            raise UnmaskError(
                "That result was not made by this gateway, or is too old to reveal from."
            )
        values, source = kept
        span = values.span(id)
        request = RevealRequest(span=span, reason=reason, source=source)
        if not span.revealable:
            self.log.record(request, "refused", asker="gateway")
            raise UnmaskError(f"{span.label} values are never revealed.")
        allowed = bool(approve(request))
        self.log.record(request, "allowed" if allowed else "declined", asker="gateway")
        return values.value(id) if allowed else None

    def _kept_values(self, result: GatewayResult, values: Values) -> GatewayResult:
        if not len(values):
            return result
        key = uuid.uuid4().hex
        self._values[key] = (values, result.source)
        while len(self._values) > KEPT_VALUES:
            self._values.popitem(last=False)
        spans = values.spans if self.numbered else ()
        return replace(result, key=key, spans=spans)

    def _passed(self, result: GatewayResult, *, action: str = "filter") -> GatewayResult:
        block_reason: str | None = None
        if self.block and (result.instruction or result.verdict == "unread"):
            block_reason = "gateway:block"
        elif self.managed_policy is not None:
            block_reason = self.managed_policy.block_reason(result)
        self.audit_log.record(
            action=action,
            result=result,
            engine=self.engine,
            blocked=block_reason is not None,
            block_reason=block_reason,
        )
        if block_reason is not None:
            raise GatewayBlockedError(result)
        return result

    def __repr__(self) -> str:
        engine = self.engine or "complydoc"
        return f"Gateway(engine={engine!r}, block={self.block}, numbered={self.numbered})"


def _verdict(findings: Findings) -> Verdict:
    from complydoc.mcp.reading import CAREFUL, READY, STOP

    said = findings.verdict
    return (
        "ready"
        if said == READY
        else "careful"
        if said == CAREFUL
        else ("stop" if said == STOP else "unread")
    )


def _result(reading: Reading, source: str, numbered: bool) -> GatewayResult:
    found = reading.findings
    identifiers: Counter[str] = Counter()
    for (label, _), count in found.identifiers.items():
        identifiers[label] += count
    sensitive = {label for label, severity in found.identifiers if severity == "high"}
    unread = found.unread or ("; ".join(found.unread_parts) if found.unread_parts else None)
    layers = list(reading.layers)
    pages = reading.numbered_pages(numbered, layers)
    return GatewayResult(
        text=reading.join(pages),
        _layers=tuple(layers),
        invisible=reading.invisible,
        verdict=_verdict(found),
        masked=reading.masked,
        removed=reading.removed,
        identifiers=dict(sorted(identifiers.items())),
        sensitive=tuple(sorted(sensitive)),
        hidden=len(found.hidden),
        instruction=found.instructed,
        unread=unread,
        unscanned=tuple(found.unscanned),
        pages=tuple(pages),
        source=source,
    )


def _with_tier(config: Config, tier: str) -> Config:
    """`config` with its routing set by `tier` alone, whatever it said about vision before."""
    from complydoc.config.schema import TIERS, RoutingConfig

    routing = config.readiness.routing
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier!r}: use one of {', '.join(TIERS)}")
    kept = routing.model_dump(exclude={"tier", "vision", "text_or_vision", "model_vision_pct"})
    tiered = RoutingConfig.model_validate({**kept, "tier": tier})
    readiness = config.readiness.model_copy(update={"routing": tiered})
    return config.model_copy(update={"readiness": readiness})
