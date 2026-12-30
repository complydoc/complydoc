# LiteLLM

A LiteLLM proxy can ask a service of yours to check every request before it reaches a
model. With complydoc as that service, prompts, tool answers and tool arguments are
masked for every model and every app behind the proxy.

This uses LiteLLM's Generic Guardrail API, which LiteLLM marks as beta.

## Start the service

```python title="litellm_guardrail.py"
--8<-- "examples/litellm_guardrail.py"
```

```bash
pip install complydoc
export COMPLYDOC_KEY="a long random string"
python litellm_guardrail.py
```

## Add it to the proxy

```yaml title="config.yaml"
guardrails:
  - guardrail_name: complydoc
    litellm_params:
      guardrail: generic_guardrail_api
      mode: pre_call
      api_base: http://127.0.0.1:8791
      api_key: os.environ/COMPLYDOC_KEY
      default_on: true
```

`default_on` applies it to every request.

## What to expect

| Request | Result |
| --- | --- |
| Text with identifiers | The model receives the masked text |
| Text with a picture or an attached file | Refused: complydoc only checks text |
| Any text while the service is down | Refused. Nothing reaches the model |

A message that holds a picture and no text at all is not checked: LiteLLM does not call a
guardrail for it. If the models behind the proxy accept pictures, block those requests
another way.
