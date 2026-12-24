#!/usr/bin/env bash
# PreToolUse (Bash): a print is sent, and a MakerWorld model downloaded, only after a person confirms it.
# Through the plugin's MCP server, Claude Code itself asks the person before every bambu_send and
# bambu_makerworld_download. From the shell, bambu-studio-mcp asks in a native dialog; `--yes`,
# BAMBU_STUDIO_MCP_ALLOW_UNCONFIRMED and BAMBU_STUDIO_MCP_CONFIRM turn that dialog off, and are for a person
# to set, not an agent. Exit 2 refuses the command and tells Claude why.
set -u
cmd="$(python3 -I -c 'import json, sys; print(json.load(sys.stdin).get("tool_input", {}).get("command", ""))' 2>/dev/null || true)"
if printf '%s' "$cmd" | grep -Eq 'BAMBU_STUDIO_MCP_(ALLOW_UNCONFIRMED|CONFIRM)|bambu-studio-mcp[^|;&]*[[:space:]](send|download)[[:space:]][^|;&]*--yes|bin\.(js|ts)[^|;&]*[[:space:]](send|download)[[:space:]][^|;&]*--yes'; then
  echo "A print is sent, and a MakerWorld model downloaded, only after the person confirms it: use the bambu_send or bambu_makerworld_download tool (Claude Code asks them), or run send or download without --yes so they answer the Mac's confirmation dialog, or ask them to run it." >&2
  exit 2
fi
exit 0
