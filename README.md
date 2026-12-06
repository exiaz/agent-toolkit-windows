# Agent Toolkit for Windows

A catalog of agent skills, MCP servers and hooks for AI-assisted app development and design, with one installer that puts them where each coding agent looks for them:

- **Global** (default): every agent installed on this PC gets the same skills and MCP servers.
- **Per project** (`--project`): only the skills and servers a project needs, written into the project so the team gets them from git.

Supported agents: Claude Code, Codex, Google Antigravity, Gemini CLI, Cursor, GitHub Copilot and OpenCode. Agents that are not installed are skipped.

> **Coordination and core rules live in [agent-collab](https://github.com/exiaz/agent-collab).** Install it first: it provides the delegation guard, the shared instruction blocks, and the core skills `karpathy-guidelines`, `asd-ste100`, `awesome-design-md` and `shared-conversation-history`. This toolkit does not copy them, so the two installers never overwrite each other.

## Requirements

- Windows, [Python 3.12+](https://www.python.org/downloads/windows/), [Git](https://gitforwindows.org/).
- [Node.js 22.20+](https://nodejs.org/en/download) for the external installers (`npx`).
- The agent applications you use. Links are in [TOOLS.md](TOOLS.md).

## Quick start (global)

Quit Claude, Codex, Antigravity and Cursor first: they rewrite their config files while running.

```powershell
gh repo clone exiaz/agent-toolkit-windows "$env:USERPROFILE\agent-toolkit-windows"
cd "$env:USERPROFILE\agent-toolkit-windows"
python install.py --dry-run      # read the plan
python install.py --external     # install, and run the caveman / ponytail / impeccable installers
```

Then open each agent, review new hooks with its native permission controls (Codex: `/hooks`), and sign in to the services you need. Credentials are never stored by the toolkit: set secrets such as `FIGMA_ACCESS_TOKEN` as user environment variables.

## Per project

```powershell
python install.py --project D:\code\my-app --skills hallmark,design-taste-frontend,caveman --mcp figma-console,iconmcp --dry-run
python install.py --project D:\code\my-app --skills hallmark,design-taste-frontend,caveman --mcp figma-console,iconmcp --external
```

The project gets real copies (no links), ready to commit:

| What | Files in the project |
|---|---|
| Skills | `.agents/skills/<name>` (Codex, Antigravity, Gemini CLI, Cursor, Copilot, OpenCode) and `.claude/skills/<name>` (Claude Code) |
| MCP servers | `.mcp.json` (Claude Code), `.codex/config.toml` (Codex, trusted projects only), `.agents/mcp_config.json` (Antigravity), `.gemini/settings.json` (Gemini CLI) |

Hooks and user settings are never changed in project mode.

## Where global installs go

| Agent | Skills | MCP config | Hooks |
|---|---|---|---|
| Codex | `~/.agents/skills` (read natively) | `~/.codex/config.toml` | `~/.codex/hooks.json` |
| Gemini CLI | `~/.agents/skills` (read natively) | `~/.gemini/settings.json` | — |
| Claude Code | junction in `~/.claude/skills` | `~/.claude.json` | `~/.claude/settings.json` |
| Antigravity | junction in `~/.gemini/config/skills` | `~/.gemini/config/mcp_config.json` | — |
| Copilot | junction in `~/.copilot/skills` | `~/.copilot/mcp-config.json` | — |
| Cursor / OpenCode | junction in `~/.cursor/skills`, `~/.config/opencode/skills` | — | — |

Each skill has one copy in `~/.agents/skills`; the other agents get a directory junction to it (junctions need no admin rights or Developer Mode). A real folder that already exists is left alone and reported.

## Catalog

| Kind | Items |
|---|---|
| Skills (bundled) | animate, animation-performance, animation-vocabulary, find-animation-opportunities, improve-animations, remove-animations, review-animations, emil-design-eng, mobile-native, design-taste-frontend, hallmark, find-skills, codebase-memory, reverse-engineer-anything, modern-ui-ux, semantic-compressor, humanizer |
| From their official installers | caveman, ponytail (Claude/Codex plugins with hooks; `npx skills` for the other agents), impeccable (`npx impeccable install`, includes its design hook and agents), graphify (`uv tool install graphifyy`), obsidian-second-brain (Claude plugin), agent-reach (guided install, printed as a note) |
| Claude Code plugins | codex (openai/codex-plugin-cc), andrej-karpathy-skills; marketplaces remotion, codebase-memory, lemolab |
| MCP servers | codebase-memory-mcp, figma-console, rea, iconmcp, github-mcp-server, capcut_draft, capcut_local, filmcraft, shared-conversation-history |
| Hooks | Codebase Memory context hooks for Claude Code and Codex |

`python install.py --list` shows the catalog and the agents detected on this PC. The full list with sources and licenses is in [toolkit.json](toolkit.json) and [CREDITS.md](CREDITS.md).

An MCP server whose program is not installed is skipped with a note that links to its install page. Run the installer again after you install it.

Account connectors (Gmail, Drive, Canva, Adobe, ...), app-synced plugins and Antigravity plugins cannot be installed from files. [CONNECTORS.md](CONNECTORS.md) lists them as a checklist, with the secrets to set as environment variables.

## Options

| Option | Effect |
|---|---|
| `--dry-run` | Show files, links and commands; change nothing |
| `--project PATH` | Install into a project instead of user scope |
| `--skills a,b` / `--mcp x,y` | Select items (`all` or `none` also work). Global default: all. Project default: none |
| `--update` | Replace toolkit files that differ from the catalog. Without it, a changed file stops the install |
| `--external` | Run the official install commands (caveman, ponytail, impeccable, graphify, Claude/Codex plugins). Without it, they are printed |
| `--list` | Show catalog items and detected agents |

`Install.ps1` passes the same options to `install.py`.

## Safety

- Dry run first; a backup and a receipt are written to `~/.agent-toolkit/backups/<time>` before any change.
- Existing settings, hooks and MCP servers are kept. A server that is already configured, even under another name, is not added twice.
- Paths are checked to stay inside the target folder.
- No tokens, API keys, sessions or personal paths are in this repository; `sync.py` refuses to export them.

## Updating the catalog (maintainers)

The catalog is exported from a working setup, so updates are one command plus a review:

```powershell
python sync.py              # copy the skills and hooks listed in toolkit.json from this PC into catalog/
python -m unittest -v test_install.py
git diff --stat
```

To add or remove a skill or server, edit `toolkit.json` first. Bundle a third-party skill only when its license allows it, and add the license to `third-party-licenses/` and `CREDITS.md`.

## Credits

Third-party skills keep their authors and licenses. See [CREDITS.md](CREDITS.md) and [third-party-licenses/](third-party-licenses/). Product names belong to their owners.
