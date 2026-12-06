"""Install the toolkit's skills, MCP servers, hooks and external tools for every detected agent.

Global (default): user scope for Claude Code, Codex, Antigravity, Gemini CLI, Cursor, Copilot, OpenCode.
--project PATH: only the selected skills and MCP servers, written into that project.
Dry run first; a backup is written before any file changes. Windows, Python 3.12+.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / 'catalog'

# Agent -> marker that it is installed (user scope).
AGENTS = {
    'claude': '.claude',
    'codex': '.codex',
    'antigravity': '.gemini/config',
    'gemini-cli': '.gemini/settings.json',
    'cursor': '.cursor',
    'github-copilot': '.copilot',
    'opencode': '.config/opencode',
}
# Codex and Gemini CLI read ~/.agents/skills natively; the others get a junction per skill.
SKILL_LINKS = {
    'claude': '.claude/skills',
    'antigravity': '.gemini/config/skills',
    'cursor': '.cursor/skills',
    'github-copilot': '.copilot/skills',
    'opencode': '.config/opencode/skills',
}
# Agent id used by the `skills` CLI (vercel-labs/skills).
SKILLS_CLI_ID = {'claude': 'claude-code'}
MCP_FILES = {
    'global': {'claude': '.claude.json', 'codex': '.codex/config.toml', 'antigravity': '.gemini/config/mcp_config.json',
               'gemini-cli': '.gemini/settings.json', 'github-copilot': '.copilot/mcp-config.json'},
    'project': {'claude': '.mcp.json', 'codex': '.codex/config.toml', 'antigravity': '.agents/mcp_config.json',
                'gemini-cli': '.gemini/settings.json'},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def read_json(path):
    return json.loads(path.read_text('utf-8-sig')) if path.is_file() else {}


def merge(existing, incoming):
    """Add missing values without replacing user customizations or duplicating hooks."""
    if isinstance(existing, dict) and isinstance(incoming, dict):
        result = dict(existing)
        for key, value in incoming.items():
            result[key] = merge(result[key], value) if key in result else value
        return result
    if isinstance(existing, list) and isinstance(incoming, list):
        result = list(existing)
        for value in incoming:
            if value not in result:
                if isinstance(value, dict):
                    for prior in result:
                        if not isinstance(prior, dict):
                            continue
                        commands = lambda group: {json.dumps([h.get('command'), h.get('args', [])]) for h in group.get('hooks', [])}
                        if value.get('matcher') == prior.get('matcher') and commands(value) & commands(prior):
                            raise ValueError('overlapping hook command with different settings; merge manually')
                result.append(value)
        return result
    if existing != incoming:
        raise ValueError('differing value; merge manually')
    return existing


def toml_value(value):
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return '[' + ', '.join(toml_value(x) for x in value) + ']'
    if isinstance(value, dict):
        return '{' + ', '.join(f'{toml_value(k)} = {toml_value(v)}' for k, v in value.items()) + '}'
    raise ValueError('Unsupported TOML value')


def merge_toml(text, incoming):
    """Append new tables or keys only; never rewrite existing TOML."""
    current = tomllib.loads(text)
    additions = []
    for table, data in incoming.items():
        if table == 'mcp_servers':
            for name, config in data.items():
                if name not in current.get(table, {}):
                    additions.append(f'[mcp_servers.{json.dumps(name)}]\n' + '\n'.join(f'{json.dumps(k)} = {toml_value(v)}' for k, v in config.items()))
        elif table not in current:
            additions.append(f'[{json.dumps(table)}]\n' + '\n'.join(f'{json.dumps(k)} = {toml_value(v)}' for k, v in data.items()))
        else:
            for key, value in data.items():
                if key in current[table]:
                    merge(current[table][key], value)
                else:
                    pattern = rf'(?m)^\[{re.escape(table)}\][ \t]*(?:#.*)?$'
                    text, count = re.subn(pattern, lambda m: m.group() + f'\n{json.dumps(key)} = {toml_value(value)}', text, count=1)
                    if count != 1:
                        raise ValueError(f'cannot safely extend TOML table {table}')
    result = text.rstrip() + ('\n\n' + '\n\n'.join(additions) if additions else '') + '\n'
    tomllib.loads(result)
    return result.lstrip('\n')


def render(text, home):
    win = str(home).replace('/', '\\')
    for token, n in (('@@HOME_WIN4@@', 4), ('@@HOME_WIN2@@', 2), ('@@HOME_WIN@@', 1)):
        text = text.replace(token, win.replace('\\', '\\' * n))
    return text.replace('@@HOME@@', home.as_posix())


def render_value(value, home):
    if isinstance(value, str):
        return render(value, home)
    if isinstance(value, dict):
        return {k: render_value(v, home) for k, v in value.items()}
    if isinstance(value, list):
        return [render_value(v, home) for v in value]
    return value


def safe_target(base, relative):
    target = base / relative
    if not target.resolve().is_relative_to(base.resolve()):
        raise ValueError(f'Unsafe target path: {relative}')
    return target


def detect(home):
    return [agent for agent, marker in AGENTS.items() if (home / marker).exists()]


def available(server):
    if 'url' in server:
        return True
    command = server['command']
    if any(c in command for c in '/\\:'):
        return Path(command).is_file() and all(Path(a).exists() for a in server.get('args', []) if re.match(r'^[A-Za-z]:[/\\]', a))
    return shutil.which(command) is not None


def mcp_entry(agent, server):
    """Translate one catalog server into the agent's own config shape."""
    if 'url' in server:
        return {'claude': {'type': 'http', 'url': server['url']}, 'codex': {'url': server['url']},
                'antigravity': {'serverUrl': server['url']}, 'gemini-cli': {'httpUrl': server['url']},
                'github-copilot': {'type': 'http', 'url': server['url'], 'tools': ['*']}}[agent]
    command = server['command']
    if agent != 'claude' and os.name == 'nt' and command == 'npx':
        command = 'npx.cmd'  # These agents start the process without a shell.
    entry = {'claude': {'type': 'stdio'}, 'github-copilot': {'type': 'local'}}.get(agent, {})
    entry.update(command=command, args=server.get('args', []))
    if agent == 'github-copilot':
        entry['tools'] = ['*']
    if server.get('env'):
        entry['env'] = server['env']
    if agent == 'codex' and server.get('secrets'):
        entry['env_vars'] = server['secrets']  # Codex does not inherit the environment by default.
    return entry


def same_server(a, b):
    key = lambda s: [os.path.normcase(os.path.normpath(x)) for x in [s.get('url') or s.get('serverUrl') or s.get('command', '')] + s.get('args', [])]
    return key(a) == key(b)


class Plan:
    def __init__(self):
        self.files, self.links, self.commands, self.notes, self.conflicts = {}, {}, [], [], []

    def write(self, target, data, update):
        if target.is_file() and target.read_bytes() == data:
            return
        if target.is_file() and not update:
            self.conflicts.append(str(target))
            return
        self.files[target] = data


def plan_skills(plan, home, base, names, agents, update, project):
    for name in names:
        source = CATALOG / 'skills' / name
        for item in sorted(p for p in source.rglob('*') if p.is_file()):
            relative = item.relative_to(source)
            data = item.read_bytes()
            try:
                data = render(data.decode('utf-8'), home).encode('utf-8')
            except UnicodeDecodeError:
                pass
            # A project keeps real files (it goes into git); user scope links agents to one copy.
            roots = ['.agents/skills', '.claude/skills'] if project else ['.agents/skills']
            for root in roots:
                plan.write(safe_target(base, Path(root) / name / relative), data, update)
        if project:
            continue
        canonical = base / '.agents/skills' / name
        for agent, root in SKILL_LINKS.items():
            if agent not in agents:
                continue
            link = base / root / name
            if link.is_junction() or link.is_symlink():
                if Path(os.path.realpath(link)) == Path(os.path.realpath(canonical)) and link.exists():
                    continue
            elif link.exists():
                plan.notes.append(f'{agent}: {link} is a real folder; left as is (delete it to use the shared copy).')
                continue
            plan.links[link] = canonical


def plan_agents(plan, home, base, names, update):
    for item in sorted((CATALOG / 'claude-agents').glob('*.md')):
        if any(item.name.startswith(n) for n in names):
            plan.write(safe_target(base, Path('.claude/agents') / item.name), render(item.read_text('utf-8'), home).encode('utf-8'), update)


def plan_mcp(plan, home, base, names, agents, scope):
    servers = json.loads((ROOT / 'toolkit.json').read_text('utf-8'))['mcp']
    for agent, relative in MCP_FILES[scope].items():
        if agent not in agents:
            continue
        target = safe_target(base, relative)
        text = target.read_text('utf-8-sig') if target.is_file() else ''
        current = (tomllib.loads(text).get('mcp_servers', {}) if agent == 'codex' else read_json(target).get('mcpServers', {}))
        incoming = {}
        for name in names:
            server = render_value(servers[name], home)
            if not available(server):
                plan.notes.append(f'MCP {name}: install it first ({server["install"]}), then rerun.')
                continue
            entry = mcp_entry(agent, server)
            if name in current or any(same_server(entry, v) for v in current.values()):
                continue
            incoming[name] = entry
            for secret in server.get('secrets', []):
                if not os.environ.get(secret):
                    plan.notes.append(f'MCP {name}: set the user environment variable {secret} (never stored in config).')
        if not incoming:
            continue
        if agent == 'codex':
            data = merge_toml(text, {'mcp_servers': incoming}).encode('utf-8')
        else:
            config = read_json(target)
            config.setdefault('mcpServers', {}).update(incoming)
            data = json_bytes(config)
        plan.files[target] = data


def plan_hooks(plan, home, agents):
    exe = home / 'AppData/Local/Programs/codebase-memory-mcp/codebase-memory-mcp.exe'
    if not exe.is_file():
        plan.notes.append('Codebase Memory hooks: install codebase-memory-mcp first, then rerun.')
        return
    for agent, relative in (('claude', '.claude/settings.json'), ('codex', '.codex/hooks.json')):
        source = CATALOG / 'hooks' / f'{agent}.json'
        if agent not in agents or not source.is_file():
            continue
        target = home / relative
        try:
            merged = merge(read_json(target), json.loads(render(source.read_text('utf-8'), home)))
        except ValueError as error:
            plan.notes.append(f'{target}: {error}')
            continue
        if merged != read_json(target):
            plan.files[target] = json_bytes(merged)
        if agent == 'codex' and target in plan.files:
            config = home / '.codex/config.toml'
            # Build on the MCP change to the same file, if any.
            text = plan.files[config].decode('utf-8') if config in plan.files else (config.read_text('utf-8-sig') if config.is_file() else '')
            try:
                new = merge_toml(text, {'features': {'hooks': True}})
            except ValueError as error:
                plan.notes.append(f'{config}: {error}')
                continue
            if new != text:
                plan.files[config] = new.encode('utf-8')
            plan.notes.append('Codex: open /hooks and trust the new or changed hooks.')


def plan_external(plan, toolkit, agents, scope):
    clis = {'claude': shutil.which('claude'), 'codex': shutil.which('codex')}
    for name, tool in toolkit['external'].items():
        left = [a for a in agents if a in SKILL_LINKS or a in ('codex', 'gemini-cli')]
        if scope == 'project':
            left = ['claude', 'codex']  # .agents/skills in a project is shared by every other agent.
        installer = tool.get('installer')
        if installer:
            providers = [installer['providers'][a] for a in left if a in installer['providers']]
            if providers:
                plan.commands.append(installer['command'].format(scope=scope, providers=','.join(providers)))
                left = [a for a in left if a not in installer['providers']]
        if scope == 'global':
            plan.commands += tool.get('commands', [])
            if tool.get('manual'):
                plan.notes.append(f'{name}: install by hand from {tool["manual"]}')
            for agent, commands in tool.get('plugins', {}).items():
                if agent not in agents:
                    continue
                if clis.get(agent):
                    plan.commands += commands
                else:
                    plan.notes.append(f'{name}: {agent} CLI not on PATH; in the app run: ' + ' ; '.join('/' + c.split(' ', 1)[1] for c in commands))
                if agent in left:
                    left.remove(agent)
        if left and tool.get('skills_repo'):
            targets = ' '.join(f'-a {SKILLS_CLI_ID.get(a, a)}' for a in left)
            plan.commands.append(f'npx -y skills add {tool["skills_repo"]} {"-g " if scope == "global" else ""}-y --copy {targets}')


def build_plan(home, project=None, skills=None, mcp=None, update=False, agents=None):
    toolkit = json.loads((ROOT / 'toolkit.json').read_text('utf-8'))
    plan = Plan()
    scope = 'project' if project else 'global'
    base = project or home
    agents = detect(home) if agents is None else agents
    skills = list(toolkit['skills']) if skills is None else skills
    mcp = list(toolkit['mcp']) if mcp is None else mcp
    for name in skills:
        if name not in toolkit['skills'] and name not in toolkit['external']:
            raise ValueError(f'Unknown skill: {name}')
    for name in mcp:
        if name not in toolkit['mcp']:
            raise ValueError(f'Unknown MCP server: {name}')
    vendored = [s for s in skills if s in toolkit['skills']]
    plan_skills(plan, home, base, vendored, agents, update, bool(project))
    if 'claude' in agents:
        plan_agents(plan, home, base, vendored, update)
    plan_mcp(plan, home, base, mcp, agents, scope)
    if not project:
        plan_hooks(plan, home, agents)
    external = {k: v for k, v in toolkit['external'].items() if k in skills or (skills == list(toolkit['skills']) and not project)}
    plan_external(plan, {'external': external}, agents, scope)
    return plan


def make_junction(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_junction() or link.is_symlink():
        os.unlink(link)
    if os.name == 'nt':
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def apply_plan(plan, home):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = home / '.agent-toolkit/backups' / stamp
    backup.mkdir(parents=True, exist_ok=False)
    receipt = []
    for index, (target, data) in enumerate(plan.files.items()):
        before = target.read_bytes() if target.is_file() else None
        if before is not None:
            (backup / str(index)).write_bytes(before)
        receipt.append({'target': str(target), 'before_sha256': sha(before) if before is not None else None, 'after_sha256': sha(data), 'backup': str(index) if before is not None else None})
    for link, target in plan.links.items():
        receipt.append({'link': str(link), 'before': os.readlink(link) if link.is_junction() or link.is_symlink() else None, 'after': str(target)})
    (backup / 'receipt.json').write_bytes(json_bytes(receipt))
    try:
        for item, (target, data) in zip(receipt, plan.files.items()):
            current = target.read_bytes() if target.is_file() else None
            if (sha(current) if current is not None else None) != item['before_sha256']:
                raise ValueError(f'File changed during installation: {target}')
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
                temp.write(data)
                name = temp.name
            try:
                os.replace(name, target)
            finally:
                if os.path.exists(name):
                    os.unlink(name)
        for link, target in plan.links.items():
            make_junction(link, target)
    except Exception:
        print(f'Installation interrupted; inspect recovery receipt: {backup / "receipt.json"}', file=sys.stderr)
        raise
    return backup


def split(value):
    if value is None or value == 'all':
        return None
    return [] if value == 'none' else [x.strip() for x in value.split(',') if x.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dry-run', action='store_true', help='show the plan; change nothing')
    parser.add_argument('--project', type=Path, help='install into this project instead of user scope')
    parser.add_argument('--skills', help='comma list, "all" or "none" (global default: all; project default: none)')
    parser.add_argument('--mcp', help='comma list, "all" or "none" (global default: all; project default: none)')
    parser.add_argument('--update', action='store_true', help='replace toolkit files that differ (backed up first)')
    parser.add_argument('--external', action='store_true', help='also run the official installers and plugin commands (see CONNECTORS.md)')
    parser.add_argument('--list', action='store_true', help='list catalog items and detected agents')
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('Windows only; other platforms are not verified')
    home = Path.home().resolve()
    toolkit = json.loads((ROOT / 'toolkit.json').read_text('utf-8'))
    if args.list:
        print(json.dumps({'agents': detect(home), 'skills': list(toolkit['skills']), 'external': list(toolkit['external']), 'mcp': list(toolkit['mcp'])}, indent=2))
        return
    project = args.project.resolve() if args.project else None
    if project and not project.is_dir():
        parser.error(f'Project folder not found: {project}')
    skills, mcp = split(args.skills), split(args.mcp)
    if project:
        skills, mcp = skills or [], mcp or []
        if not skills and not mcp:
            parser.error('With --project, name what to install: --skills a,b and/or --mcp x,y')
    elif not args.dry_run:
        running = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', "Get-Process -Name 'codex','claude','antigravity','Cursor' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty ProcessName; exit 0"], text=True)
        if running.strip():
            parser.error('Quit Claude, Codex, Antigravity and Cursor before a global install (they rewrite their config while running)')
    plan = build_plan(home, project, skills, mcp, args.update)
    report = {
        'scope': str(project) if project else 'global',
        'agents': detect(home),
        'files': [str(p) for p in plan.files],
        'links': [f'{k} -> {v}' for k, v in plan.links.items()],
        'conflicts (rerun with --update to replace)': plan.conflicts,
        'commands': plan.commands,
        'notes': list(dict.fromkeys(plan.notes)),
    }
    if args.dry_run:
        print(json.dumps({'status': 'DRY RUN', **report}, ensure_ascii=False, indent=2))
        return
    if plan.conflicts:
        print(json.dumps({'status': 'STOPPED: files differ', **report}, ensure_ascii=False, indent=2))
        sys.exit(1)
    backup = apply_plan(plan, home) if plan.files or plan.links else None
    failed = []
    if args.external:
        env = dict(os.environ, DISABLE_TELEMETRY='1')
        for command in plan.commands:
            print(f'> {command}', flush=True)
            if subprocess.run(command, shell=True, cwd=project or home, env=env).returncode != 0:
                failed.append(command)
    print(json.dumps({'status': 'INSTALLED', 'backup': str(backup) if backup else None, 'failed commands': failed,
                      **({} if args.external else {'run these commands (or rerun with --external)': plan.commands}),
                      'notes': list(dict.fromkeys(plan.notes))}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
