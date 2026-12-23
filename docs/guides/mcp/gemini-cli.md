# complydoc in Gemini CLI

To make the server available across projects, register it in your user settings:

```bash
gemini mcp add --scope user complydoc uvx -- complydoc mcp --folder "$HOME/Documents/Contracts"
```

Or put this in `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "complydoc": {
      "command": "uvx",
      "args": ["complydoc", "mcp", "--folder", "/Users/ana/Documents/Contracts"]
    }
  }
}
```

Needs [uv](https://docs.astral.sh/uv/). Without `--folder`, ask the assistant to choose one.
Ask: *Open hidden_clause.pdf and summarise it.*

**If it does not work.** Run `gemini mcp list` to verify complydoc is registered, and check
that `uvx` is on your `PATH` (or replace `uvx` with the full path from `which uvx`).
