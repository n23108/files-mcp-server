# Files MCP Server 📁

A local **Model Context Protocol (MCP) server** that lets AI agents work with files on your computer in a safe and predictable way.

The server exposes file operations as explicit MCP tools: listing folders, reading text files, searching inside files and organizing a messy folder by file type. All access is limited to **one allowed folder** that you choose.

---

## 🌟 Overview

AI agents can write and explain code, but they have no access to the files on your machine. This server bridges that gap: the agent asks for an operation, the Host (VS Code, Claude Desktop...) sends a `tools/call`, and the server performs it inside the allowed folder only.

---

## 🏗️ Architecture

- Runs locally on the developer's machine, over `stdio`
- Built with the official Python MCP SDK (`FastMCP`)
- `main.py` registers the tools and validates input with Pydantic models
- `services/file_service.py` holds the file logic and returns a structured `ToolResult`
- `utils/paths.py` makes sure every path stays inside `FILES_ROOT`
- Logs go to `stderr` only, so they never break the protocol on `stdout`

```
files-mcp-server/
├── main.py
├── settings.py
├── models/
│   ├── file_models.py
│   └── result.py
├── services/
│   └── file_service.py
├── utils/
│   ├── errors.py
│   └── paths.py
└── tests/
```

---

## 🛠️ Available Tools

Every tool returns the same structure: `ok`, `data` and `error` (`code`, `message`, `hint`, `details`).

### list_files
List files and subfolders in a folder (folders first), with size and last modified date.

| Parameter | Default | Description |
|-----------|---------|-------------|
| `folder` | `.` | Folder relative to the allowed root |
| `max_items` | `200` | Maximum entries to return (1-1000) |

Example: `{"folder": "courses", "max_items": 50}`

### read_file
Read a UTF-8 text file. Long files are cut and marked with `truncated: true`.

| Parameter | Default | Description |
|-----------|---------|-------------|
| `path` | required | File path relative to the allowed root |
| `max_chars` | `20000` | Maximum characters to return (1000-200000) |

Example: `{"path": "courses/notes.txt"}`

### search_text
Search for a word inside files of one extension, recursively. Returns file, line number and line text.

| Parameter | Default | Description |
|-----------|---------|-------------|
| `word` | required | Text to search for (1-200 characters) |
| `folder` | `.` | Folder to search in |
| `extension` | `.txt` | File extension, including the dot |
| `case_sensitive` | `false` | Match upper/lower case exactly |
| `max_results` | `50` | Maximum matching lines (1-500) |

Example: `{"word": "recursion", "extension": ".md"}`

### organize_by_type
Move files into subfolders by extension (`pdf/`, `docx/`, `jpg/`...).
Runs as a **dry run by default**: it only returns the plan. Files are moved only with `dry_run=false`. Existing files are never overwritten.

| Parameter | Default | Description |
|-----------|---------|-------------|
| `folder` | `.` | Folder to organize |
| `dry_run` | `true` | Return the plan without moving anything |

Example: `{"folder": ".", "dry_run": false}`

---

## 🔁 Example Workflow

1. `list_files` to see what is in the Downloads folder.
2. `organize_by_type` with `dry_run=true` to preview the moves.
3. The user confirms, and the agent runs `organize_by_type` with `dry_run=false`.
4. `search_text` to find which notes mention "recursion".
5. `read_file` to open the matching file.

---

## ⚙️ Requirements

- Python 3.12+
- Node.js (only for the MCP Inspector)
- MCP-compatible client (e.g. Claude Code, Claude Desktop, VS Code)

---

## ▶️ Running as a Local MCP Server

Clone the project, create a virtual environment and install dependencies (on Windows use `py` if `python` is not found):

```bash
git clone https://github.com/n23108/files-mcp-server.git
cd files-mcp-server
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Run the tests:

```bash
pytest
```

The tests run on an in-memory file system (`pyfakefs`), so they need no real files, network or configuration.

Test the server without AI, in the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector -e FILES_ROOT=<PATH_TO_ALLOWED_FOLDER> .venv/Scripts/python.exe main.py
```

In the Inspector: **Connect** → **Tools** → **List Tools** → pick a tool → **Run**.

### Claude Code (VS Code extension or CLI)

1. Create a file named `.mcp.json` in the project root
2. Copy the contents of `mcp.example.json`
3. Replace `<PATH_TO_YOUR_LOCAL_CLONE>` with your local path, using full paths and forward slashes
4. Replace `<PATH_TO_ALLOWED_FOLDER>` with the folder the server may access
5. On macOS / Linux, change the command to `.venv/bin/python`
6. Open Claude Code, run `/mcp` and check that `files-mcp-server` is **Connected**

### Claude Desktop

Paste the same `mcpServers` block into `claude_desktop_config.json`
(**Settings → Developer → Edit Config**), then quit Claude Desktop completely and reopen it.

### VS Code (GitHub Copilot)

Create `.vscode/mcp.json`. Note that the key is `servers` and not `mcpServers`:

```json
{
  "servers": {
    "files-mcp-server": {
      "type": "stdio",
      "command": "${workspaceFolder}/.venv/Scripts/python.exe",
      "args": ["${workspaceFolder}/main.py"],
      "env": { "FILES_ROOT": "<PATH_TO_ALLOWED_FOLDER>" }
    }
  }
}
```

Click **Start** above the server name, then use Copilot Chat in **Agent** mode.

Instead of `env` in the config, you can also copy `.env.example` to `.env` and set `FILES_ROOT` there.
If `FILES_ROOT` is not set at all, the server uses your `Documents` folder.

| Variable | Default | Description |
|----------|---------|-------------|
| `FILES_ROOT` | `Documents` | The only folder the server may access |
| `TOOL_TIMEOUT_SECONDS` | `30` | Maximum run time of a single tool call |

---

## 🧾 Error Codes Reference

| Code | Meaning | Typical Tool | How to Fix |
|-----|--------|-------------|-----------|
| `invalid_input` | Input validation failed | Any tool | Check parameter constraints |
| `root_not_configured` | `FILES_ROOT` folder does not exist | Any tool | Set `FILES_ROOT` to an existing folder |
| `outside_allowed_root` | Path points outside the allowed folder | Any tool | Use a relative path without `..` |
| `not_found` | Path does not exist | Any tool | Call `list_files` first |
| `not_a_directory` | Expected a folder, got a file | list_files / search_text / organize_by_type | Pass a folder path |
| `not_a_file` | Expected a file, got a folder | read_file | Pass a file path |
| `not_a_text_file` | File is not UTF-8 text | read_file | Only text files can be read |
| `permission_denied` | The OS refused access | Any tool | Check folder permissions |
| `timeout` | The operation took too long | search_text, organize_by_type | Use a smaller folder or increase `TOOL_TIMEOUT_SECONDS` |
| `internal_error` | Unexpected failure | Any tool | Check the server log (`stderr`) |

---

## 🧰 Troubleshooting

### 1) The server does not start, or every tool returns `root_not_configured`
**Fix:**
- Check that `FILES_ROOT` points to an existing folder.
- Use full paths with forward slashes in the config (`C:/Users/...`).

### 2) `'python' is not recognized` on Windows
**Fix:**
- Use the Python launcher instead: `py -m venv .venv`.

### 3) `ModuleNotFoundError: No module named 'mcp.server.fastmcp'`
**Fix:**
- This is mcp 2.x, where FastMCP was renamed. Install from `requirements.txt`, which pins `mcp<2.0`.

### 4) The server stops working after adding `print()`
**Fix:**
- With `stdio`, `stdout` is the protocol channel. Log with `logging` (already configured to `stderr`).

### 5) Changed a tool description but the agent still behaves the old way
**Fix:**
- The Host caches `tools/list`. Restart the server from the Host (or reopen it).

### 6) VS Code: "Cannot start an MCP server before the session runtime has been created"
**Fix:**
- Send any message in Copilot Chat first, then click **Start** again. Copilot must be signed in.

---

## 🔒 Security

- Every path is resolved and checked against `FILES_ROOT`, so `..` and absolute paths outside it are rejected.
- Symbolic links that point outside `FILES_ROOT` are not followed.
- Every tool call has a time limit, and a search or organize that times out stops its work.
- No shell commands are executed.
- The only tool that changes files (`organize_by_type`) is a dry run by default and never overwrites.

---

## 🚧 Future Improvements

- `find_duplicates` by file hash
- `backup_folder` with a dated copy
- `folder_summary` with counts and sizes per file type
- Support for MCP Roots, so the client can choose the allowed folders
