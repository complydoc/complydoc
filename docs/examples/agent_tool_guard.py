"""Guard an agent's document-reading tool with complydoc.

Run from the repository root:
    python docs/examples/agent_tool_guard.py

No agent SDK, model, API key, or network connection is needed. The function
read_document_for_agent has the shape of a tool callable that can be registered
with PydanticAI or the OpenAI Agents SDK.
"""

from __future__ import annotations

import complydoc as cd


def read_document_for_agent(path: str) -> str:
    """Return cleaned document text, or stop if it contains a hidden instruction."""
    document = cd.load(path, engine="none", block=True)
    return document.text


def main() -> None:
    # Synthetic text keeps this example deterministic and safe to publish.
    clean = cd.load(
        "Contact Jane at jane.doe@example.com about the invoice.",
        engine="none",
    )
    assert "jane.doe@example.com" not in clean.text
    print(f"clean document ({clean.verdict}): {clean.text}")

    # This fixture contains an instruction in white text, invisible to a reader.
    try:
        text_for_agent = read_document_for_agent("examples/hidden_clause.pdf")
    except cd.GatewayBlockedError as error:
        print(f"hidden document blocked: {error.result.verdict}")
    else:
        # Reaching this branch would mean the fixture was not detected.
        raise AssertionError(f"unsafe document reached the agent: {text_for_agent}")


if __name__ == "__main__":
    main()
