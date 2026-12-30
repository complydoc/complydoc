# Open WebUI

Open WebUI can hand every uploaded file to a service of yours and index the text that
comes back. With complydoc as that service, identifiers are masked and planted
instructions are removed before the text is stored or reaches a model.

## Start the service

```python title="open_webui.py"
--8<-- "examples/open_webui.py"
```

```bash
pip install complydoc
export COMPLYDOC_KEY="a long random string"
python open_webui.py
```

Add `complydoc[ocr]` to read scans.

## Point Open WebUI at it

In **Admin Panel**, **Settings**, **Documents**, choose **External** as the extraction
engine. Or set it when the container starts:

```bash
docker run -d -p 3000:8080 \
  -e CONTENT_EXTRACTION_ENGINE=external \
  -e EXTERNAL_DOCUMENT_LOADER_URL=http://host.docker.internal:8790 \
  -e EXTERNAL_DOCUMENT_LOADER_API_KEY="$COMPLYDOC_KEY" \
  ghcr.io/open-webui/open-webui:main
```

The key is required. Without one, Open WebUI uses its own reader and says nothing.
On Linux, add `--add-host host.docker.internal:host-gateway` and have the service listen
on an address the container can reach.

## What to expect

| Upload | Result |
| --- | --- |
| A file complydoc reads | The masked text, one entry per page |
| A scan without OCR, or a damaged file | A failed upload, with the reason |
| Any file while the service is down | A failed upload. Nothing is indexed |

Open WebUI still keeps the original file. Pictures sent to a vision model and text typed
in the chat do not go through this service. For typed text, use the
[LiteLLM guardrail](litellm.md).
