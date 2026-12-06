import json
from pathlib import Path
import tempfile
import tomllib
import unittest

import install
import sync


def fake_home(root, agents=('claude', 'codex', 'antigravity')):
    home = Path(root) / 'Some User'
    for agent in agents:
        marker = home / install.AGENTS[agent]
        if marker.suffix:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text('{}', 'utf-8')
        else:
            marker.mkdir(parents=True, exist_ok=True)
    return home


class TemplateTest(unittest.TestCase):
    def test_every_home_spelling_round_trips(self):
        home = Path('C:/Users/Some User')
        win = 'C:\\Users\\Some User'
        text = f'a {win}\\x b {win.replace(chr(92), chr(92) * 2)}\\\\y c C:/Users/Some User/z'
        templated = sync.template(text, Path(win))
        self.assertNotIn('Some User', templated)
        self.assertEqual(install.render(templated, home), text)

    def test_sync_refuses_credentials(self):
        with self.assertRaises(SystemExit):
            sync.check('token ghp_' + 'a' * 36, 'x', Path('C:/Users/Some User'))


class GlobalInstallTest(unittest.TestCase):
    def test_skills_links_and_idempotence(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root)
            plan = install.build_plan(home, skills=['hallmark'], mcp=[])
            self.assertTrue(any('.agents' in str(p) and 'hallmark' in str(p) for p in plan.files))
            self.assertFalse(any('.claude' in str(p) for p in plan.files))
            links = {str(k.relative_to(home)).replace('\\', '/') for k in plan.links}
            self.assertEqual(links, {'.claude/skills/hallmark', '.gemini/config/skills/hallmark'})  # Codex reads ~/.agents
            install.apply_plan(plan, home)
            self.assertTrue((home / '.claude/skills/hallmark/SKILL.md').is_file())
            again = install.build_plan(home, skills=['hallmark'], mcp=[])
            self.assertEqual((again.files, again.links), ({}, {}))

    def test_changed_file_is_a_conflict_unless_update(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root)
            install.apply_plan(install.build_plan(home, skills=['hallmark'], mcp=[]), home)
            skill = home / '.agents/skills/hallmark/SKILL.md'
            skill.write_text('local edit', 'utf-8')
            self.assertIn(str(skill), install.build_plan(home, skills=['hallmark'], mcp=[]).conflicts)
            self.assertIn(skill, install.build_plan(home, skills=['hallmark'], mcp=[], update=True).files)

    def test_real_folder_is_not_replaced_by_link(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root)
            (home / '.claude/skills/hallmark').mkdir(parents=True)
            plan = install.build_plan(home, skills=['hallmark'], mcp=[])
            self.assertNotIn(home / '.claude/skills/hallmark', plan.links)
            self.assertTrue(any('real folder' in n for n in plan.notes))

    def test_mcp_formats_and_duplicates(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root)
            exe = home / 'AppData/Local/Programs/codebase-memory-mcp/codebase-memory-mcp.exe'
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b'')
            # Same server under another name and path spelling: must not be added twice.
            (home / '.gemini/config/mcp_config.json').write_text(json.dumps({'mcpServers': {'codebase-memory': {'command': str(exe).replace('/', '\\')}}}), 'utf-8')
            (home / '.codex/config.toml').write_text('model = "x"\n\n[features]\nmemories = true\n', 'utf-8')
            plan = install.build_plan(home, skills=[], mcp=['iconmcp', 'codebase-memory-mcp'])
            claude = json.loads(plan.files[home / '.claude.json'])['mcpServers']
            self.assertEqual(claude['iconmcp'], {'type': 'http', 'url': 'https://iconmcp.com/mcp'})
            gemini = json.loads(plan.files[home / '.gemini/config/mcp_config.json'])['mcpServers']
            self.assertEqual(set(gemini), {'codebase-memory', 'iconmcp'})
            self.assertEqual(gemini['iconmcp'], {'serverUrl': 'https://iconmcp.com/mcp'})
            codex_text = plan.files[home / '.codex/config.toml'].decode()
            codex = tomllib.loads(codex_text)
            self.assertTrue(codex_text.startswith('model = "x"'))
            self.assertEqual(codex['mcp_servers']['iconmcp'], {'url': 'https://iconmcp.com/mcp'})
            self.assertEqual(codex['features'], {'memories': True, 'hooks': True})  # hooks feature joins the MCP change

    def test_gemini_cli_and_copilot_formats(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root, agents=('gemini-cli', 'github-copilot'))
            (home / '.gemini/settings.json').write_text('{"theme": "x"}', 'utf-8')
            plan = install.build_plan(home, skills=[], mcp=['iconmcp'])
            gemini = json.loads(plan.files[home / '.gemini/settings.json'])
            self.assertEqual(gemini, {'theme': 'x', 'mcpServers': {'iconmcp': {'httpUrl': 'https://iconmcp.com/mcp'}}})
            copilot = json.loads(plan.files[home / '.copilot/mcp-config.json'])['mcpServers']['iconmcp']
            self.assertEqual(copilot, {'type': 'http', 'url': 'https://iconmcp.com/mcp', 'tools': ['*']})

    def test_plugins_use_cli_or_fall_back_to_a_note(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root, agents=('claude',))
            original = install.shutil.which
            try:
                install.shutil.which = lambda name: None
                plan = install.build_plan(home, skills=['obsidian-second-brain', 'graphify', 'agent-reach'], mcp=[])
                self.assertIn('uv tool install graphifyy', plan.commands)
                self.assertFalse(any('obsidian' in c for c in plan.commands))
                self.assertTrue(any('/plugin install obsidian-second-brain@obsidian-second-brain' in n for n in plan.notes))
                self.assertTrue(any(n.startswith('agent-reach: install by hand') for n in plan.notes))
                install.shutil.which = lambda name: 'C:/x/' + name
                plan = install.build_plan(home, skills=['obsidian-second-brain'], mcp=[])
                self.assertEqual(plan.commands, ['claude plugin marketplace add eugeniughelbur/obsidian-second-brain', 'claude plugin install obsidian-second-brain@obsidian-second-brain'])
            finally:
                install.shutil.which = original

    def test_missing_server_is_a_note(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root)
            plan = install.build_plan(home, skills=[], mcp=['rea'])
            self.assertEqual(plan.files, {})
            self.assertTrue(any('MCP rea' in n for n in plan.notes))

    def test_hooks_merge_without_duplicates(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root)
            exe = home / 'AppData/Local/Programs/codebase-memory-mcp/codebase-memory-mcp.exe'
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b'')
            mine = {'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'echo mine'}]}]}, 'model': 'x'}
            (home / '.claude/settings.json').write_text(json.dumps(mine), 'utf-8')
            plan = install.build_plan(home, skills=[], mcp=[])
            settings = json.loads(plan.files[home / '.claude/settings.json'])
            self.assertEqual(settings['model'], 'x')
            self.assertEqual(settings['hooks']['Stop'], mine['hooks']['Stop'])
            self.assertIn('PreToolUse', settings['hooks'])
            install.apply_plan(plan, home)
            self.assertNotIn(home / '.claude/settings.json', install.build_plan(home, skills=[], mcp=[]).files)

    def test_unknown_names_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                install.build_plan(fake_home(root), skills=['nope'], mcp=[])


class ProjectInstallTest(unittest.TestCase):
    def test_project_gets_real_copies_mcp_and_no_user_changes(self):
        with tempfile.TemporaryDirectory() as root:
            home = fake_home(root)
            project = Path(root) / 'proj'
            project.mkdir()
            plan = install.build_plan(home, project, skills=['hallmark', 'caveman'], mcp=['iconmcp'])
            self.assertEqual(plan.links, {})
            self.assertTrue(all(p.is_relative_to(project) for p in plan.files))
            for root_dir in ('.agents/skills', '.claude/skills'):
                self.assertIn(project / root_dir / 'hallmark/SKILL.md', plan.files)
            for name in ('.mcp.json', '.codex/config.toml', '.agents/mcp_config.json'):
                self.assertIn(project / name, plan.files)
            self.assertEqual(plan.commands, ['npx -y skills add JuliusBrussee/caveman -y --copy -a claude-code -a codex'])

    def test_path_escape_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                install.safe_target(Path(root), '../outside')


class CatalogTest(unittest.TestCase):
    def test_catalog_matches_toolkit_and_has_no_personal_paths(self):
        toolkit = json.loads((install.ROOT / 'toolkit.json').read_text('utf-8'))
        self.assertEqual(sorted(p.name for p in (install.CATALOG / 'skills').iterdir()), sorted(toolkit['skills']))
        for name, meta in toolkit['skills'].items():
            self.assertTrue((install.CATALOG / 'skills' / name / 'SKILL.md').is_file(), name)
            if 'license' in meta:
                self.assertTrue((install.ROOT / 'third-party-licenses' / meta['license']).is_file(), meta['license'])
        for item in install.CATALOG.rglob('*'):
            if item.is_file():
                data = item.read_bytes()
                self.assertNotIn(Path.home().name.encode(), data, item)
                self.assertIsNone(sync.SECRET.search(data.decode('utf-8', 'ignore')), item)


if __name__ == '__main__':
    unittest.main()
