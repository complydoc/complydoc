# complydoc in Pi Roam

Put this in `~/.config/pi/mcp.json`:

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

Pi Roam reads `~/.config/pi/mcp.json` by default. You can also add it in **Settings, + New,
MCP server** as a **Program on This device**, put it in `~/.config/pi/server/<name>/mcp.json`
for every session of that Pi, or put it in a project's `.pi/mcp.json` (turn on **The
project's file** under **Settings, mcp.json**).

Needs [uv](https://docs.astral.sh/uv/). Without `--folder`, ask the assistant to choose one.
Ask: *Open hidden_clause.pdf and summarise it.*

**Do not attach sensitive files in the chat.** Pi Roam puts the text of attached text files,
and attached images, straight into the message, so they reach the model unmasked. For a PDF or
Word file the agent gets the path, and can still read the original with its own tools. Keep
sensitive documents in the folder you share through complydoc, and ask the agent to open them
from there.

**If it does not work.** Open **Settings, mcp.json** in a session to see the server's status
and any entry Pi Roam skipped. If `uvx` is not on Pi Roam's `PATH`, use the full path that
`which uvx` prints as `command`. For a server in `~/.config/pi/server/<name>/mcp.json`, run
`pi-roam config check`.
