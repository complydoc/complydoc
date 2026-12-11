"""complydoc — offline analysis of documents before they reach an LLM.

Reads files, or the output of another framework's loader, and reports token
cost, extraction readiness, personal and financial identifiers, and text that is
hidden from a reader or addressed to a model.

    import complydoc as cd

    report = cd.security_audit("~/contracts")
    print(report.aggregate.sensitive_total, "identifiers found")

    report = cd.full_audit("~/contracts", ocr=True)
    print(report.overall.score, report.overall.label)
    for win in report.quick_wins:
        print(win.actor, win.title, len(win.documents))

    cd.write_json(report, "reports/audit.json")
    cd.launch_ui("reports")  # opens the viewer on it

The names below are the public API, and the report objects they return are part
of it. Everything else in this package is internal: it may be renamed or
removed without notice, so treat an import from `complydoc.something` as a
private call and expect it to break.

A report's shape is versioned. `report.run.schema_version` moves when it
changes — the same number the JSON carries — so code that reads one can branch
on it.

Nothing here reaches the network. The guard is armed for the duration of each
audit and the socket module is restored afterwards, so an audit cannot leak a
document and cannot break a host application that needs the network of its own.
The two exceptions are code you bring yourself — a classifier, or a vision model
passed as `verify_with` — and the report names every host either one reached.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

# Before the import below, which reaches code that reads it back off this module.
__version__ = "0.8.5"

if TYPE_CHECKING:
    from complydoc.api import *  # noqa: F403


def __getattr__(name: str) -> Any:
    if name == "__all__":
        api = importlib.import_module("complydoc.api")
        names = ["__version__", *api.__all__]
        globals()["__all__"] = names
        return names
    api = importlib.import_module("complydoc.api")
    if name in api.__all__:
        value = getattr(api, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    api = importlib.import_module("complydoc.api")
    return sorted(set(globals()) | {"__version__", *api.__all__})
