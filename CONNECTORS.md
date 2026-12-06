# Connectors and app-managed plugins

`install.py` installs skills, MCP servers, hooks and CLI-installable plugins. The items below belong to an account or are managed by the app itself, so no file can install them. Use this list as a checklist on a new PC.

## Claude (claude.ai account)

Sign in to the Claude desktop app with the same account. Connectors and organization plugins sync from the account; you may need to authorize each connector again (Settings > Connectors).

| Kind | Items |
|---|---|
| Connectors | Gmail, Google Drive, Google Docs, Google Sheets, Google Slides, Google Calendar, Spotify, Unsplash, Adobe (Express, Acrobat, Firefly), Canva, ElevenLabs, Parallel (web search and fetch) |
| Synced plugins | adobe-for-creativity, canva, codex, design-skills, figma-console, logo-maker, pdf-viewer, postiz, remotion, social-media-skills, superdesign, youtube-transcriber, zizi-skills |

Claude Code plugins that `install.py --external` installs with the `claude` CLI: caveman, ponytail, impeccable, obsidian-second-brain, codex (openai/codex-plugin-cc), andrej-karpathy-skills, plus the marketplaces remotion, codebase-memory and lemolab. If the CLI is not on PATH, the installer prints the matching `/plugin` commands to run in the app.

## Codex

| Kind | Items |
|---|---|
| Bundled with the app (no action) | codex-app-tools, visualize, browser, chrome, computer-use, unified-computer-use, documents, pdf, spreadsheets, presentations, template-creator |
| Installed by `install.py --external` | ponytail (marketplace DietrichGebert/ponytail) |
| Optional, local marketplace | CapCut plugin (disabled on the source PC) |

Codex apps/connectors (ChatGPT account) are all disabled on the source PC.

## Antigravity

Install from the app's plugin manager (marketplaces `antigravity-plugins-official` and `antigravity-plugins-partners`).

| State on the source PC | Plugins |
|---|---|
| Enabled | gdocs, gdrive, gsheets |
| Installed, disabled | canva, data-agent-kit-plugin, firebase, gemini-api, google-antigravity-sdk, google-cloud-developer, google-developer-knowledge, gslides, modern-web-guidance-plugin, parallel, scientific-literature |
| From agent-collab | agy-fast, swarm |

## Secrets to set as user environment variables

The toolkit never writes secrets into config files.

| Variable | Used by |
|---|---|
| `FIGMA_ACCESS_TOKEN` | figma-console MCP |
| `GITHUB_PERSONAL_ACCESS_TOKEN` | github-mcp-server MCP |

```powershell
[Environment]::SetEnvironmentVariable('GITHUB_PERSONAL_ACCESS_TOKEN', '<token>', 'User')
```

## Not included

| Item | Reason |
|---|---|
| local-ocr skill | Private project with machine-specific paths |
| raea skill | No public source found; install it with the raea CLI if you have it |
| Codex `node_repl`, `computer_use` and placeholder `canva` / `elevenlabs` / `github` MCP entries | Managed by the Codex app or not installed |
