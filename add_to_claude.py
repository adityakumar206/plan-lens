"""Adds the plan-lens MCP server to Claude Desktop's config file and verifies it."""
import glob
import json
import os

ENTRY = {
    "command": r"D:\plan lens\venv\Scripts\python.exe",
    "args": [r"D:\plan lens\planlens\mcp_server.py"],
}

paths = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Claude-Data\*\claude_desktop_config.json"))
paths += glob.glob(os.path.expandvars(r"%APPDATA%\Claude\claude_desktop_config.json"))

if not paths:
    print("No Claude config file found.")

for path in paths:
    print(f"\nFile: {path}")
    try:
        with open(path, encoding="utf-8") as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        print(f"  BROKEN JSON: {e}  <- this is why Claude ignores the file")
        continue

    config.setdefault("mcpServers", {})["plan-lens"] = ENTRY
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)

    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    print(f"  Saved. mcpServers now contains: {list(saved['mcpServers'])}")
    