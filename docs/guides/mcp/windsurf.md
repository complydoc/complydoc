# complydoc in Windsurf

Put this in `~/.codeium/windsurf/mcp_config.json`:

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

Restart Windsurf after saving the config file.

Needs [uv](https://docs.astral.sh/uv/). Without `--folder`, ask the assistant to choose one.
Ask: *Open hidden_clause.pdf and summarise it.*

**If it does not work.** Windsurf may not see your shell's `PATH`: give the full path that
`which uvx` prints as `command`.
