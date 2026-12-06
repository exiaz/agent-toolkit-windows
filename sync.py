"""Refresh catalog/ from this PC's installed setup (maintainer tool). Python 3.11+.

Reads only the items listed in toolkit.json, replaces the home path with tokens,
and stops on any credential pattern or leftover personal path.
"""
import argparse
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / 'catalog'
IGNORED = {'.git', 'node_modules', '__pycache__', '.staging', '.runtime'}
SKIP_SUFFIX = {'.db', '.sqlite', '.sqlite3', '.pyc', '.log', '.bak'}
SECRET = re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|figd_[A-Za-z0-9_-]{30,}|AIza[A-Za-z0-9_-]{30,}|sk-(?:proj-|ant-)?[A-Za-z0-9_-]{30,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)')
# Hooks that belong to tools in the catalog; everything else in the user's settings stays private.
HOOK_MARKERS = ('codebase-memory-mcp',)


def template(text, home):
    """Replace every spelling of the home path with a token that install.py renders back exactly."""
    win = str(home)
    for n, token in ((4, '@@HOME_WIN4@@'), (2, '@@HOME_WIN2@@'), (1, '@@HOME_WIN@@')):
        text = text.replace(win.replace('\\', '\\' * n), token)
    return text.replace(win.replace('\\', '/'), '@@HOME@@')


def check(text, name, home):
    if SECRET.search(text):
        raise SystemExit(f'Credential pattern in {name}; sync stopped')
    if home.name in text:
        raise SystemExit(f'Personal path left in {name}; sync stopped')


def copy_tree(source, destination, home):
    for item in sorted(source.rglob('*')):
        relative = item.relative_to(source)
        if item.is_dir() or any(part in IGNORED for part in relative.parts) or item.suffix.lower() in SKIP_SUFFIX:
            continue
        data = item.read_bytes()
        try:
            text = template(data.decode('utf-8'), home)
            check(text, item, home)
            data = text.encode('utf-8')
        except UnicodeDecodeError:
            pass
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def hooks_from(settings, home):
    kept = {}
    for event, groups in settings.get('hooks', {}).items():
        for group in groups:
            if any(m in json.dumps(group) for m in HOOK_MARKERS):
                kept.setdefault(event, []).append(group)
    text = template(json.dumps({'hooks': kept}, ensure_ascii=False, indent=2), home)
    check(text, 'hooks', home)
    return text + '\n'


def sync(home):
    toolkit = json.loads((ROOT / 'toolkit.json').read_text('utf-8'))
    for name in ('skills', 'claude-agents', 'hooks'):
        shutil.rmtree(CATALOG / name, ignore_errors=True)
    missing = []
    for name in toolkit['skills']:
        source = next((p for p in (home / '.agents/skills' / name, home / '.claude/skills' / name) if (p / 'SKILL.md').is_file()), None)
        if not source:
            missing.append(name)
            continue
        copy_tree(source.resolve(), CATALOG / 'skills' / name, home)
    for name in toolkit['claude_agents']:
        source = home / '.claude/agents' / name
        if source.is_file():
            text = template(source.read_text('utf-8'), home)
            check(text, name, home)
            (CATALOG / 'claude-agents').mkdir(parents=True, exist_ok=True)
            (CATALOG / 'claude-agents' / name).write_text(text, 'utf-8', newline='')
        else:
            missing.append(name)
    (CATALOG / 'hooks').mkdir(parents=True, exist_ok=True)
    for agent, path in (('claude', '.claude/settings.json'), ('codex', '.codex/hooks.json')):
        source = home / path
        if source.is_file():
            hooks = hooks_from(json.loads(source.read_text('utf-8-sig')), home)
            (CATALOG / 'hooks' / f'{agent}.json').write_text(hooks, 'utf-8', newline='\n')
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, default=Path.home())
    args = parser.parse_args()
    missing = sync(args.home.resolve())
    print(json.dumps({'status': 'CATALOG UPDATED; review git diff before commit', 'missing': missing}, indent=2))


if __name__ == '__main__':
    main()
