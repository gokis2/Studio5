import sys
from pathlib import Path
import unittest
from collections import defaultdict
import tempfile
import subprocess

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from architecture_gate import Entry, RULES, check_python, path_errors, validate, cycle_errors, commit_entries, protected


def item(path, code='', mode='100644'):
    raw = code.encode()
    return Entry(path, len(raw), mode, lambda: raw)


def python_errors(path, code):
    return check_python(item('backend/studio/' + path, code), RULES, defaultdict(set))


class GateTests(unittest.TestCase):
    def test_allowed_public_import(self):
        self.assertFalse(python_errors('modules/photo/service.py', 'from studio.core.jobs.api import submit'))
    def test_allowed_same_unit(self):
        self.assertFalse(python_errors('modules/photo/service.py', 'from .store import PhotoStore'))
    def test_allowed_relative_public(self):
        self.assertFalse(python_errors('modules/photo/service.py', 'from ...core.jobs import api'))
    def test_core_cannot_import_domain(self):
        self.assertTrue(python_errors('core/jobs/service.py', 'from studio.modules.photo.api import generate'))
    def test_domain_cannot_import_adapter(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'from studio.adapters.comfy.api import run'))
    def test_domain_cannot_import_private_table(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'from studio.modules.video.store import table'))
    def test_relative_private(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'from ..video import store'))
    def test_import_unit_root(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'import studio.modules.video'))
    def test_no_import_through_backend_alias(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'from backend.studio.modules.video.api import x'))
    def test_nested_private_module_under_api(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'import studio.modules.video.api.private'))
    def test_dynamic(self):
        self.assertTrue(python_errors('modules/photo/service.py', '__import__("studio.modules.video.store")'))
    def test_importlib(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'import importlib as i'))
    def test_syntax_error(self):
        self.assertTrue(python_errors('modules/photo/service.py', 'def bad(:'))
    def test_layer_root_no_hidden_logic(self):
        self.assertTrue(python_errors('modules/__init__.py', 'from .video.store import Store'))
    def test_composition_import(self):
        self.assertFalse(python_errors('apps/api/main.py', 'from studio.modules.photo.api import create_router'))
    def test_cycle(self):
        graph = defaultdict(set)
        check_python(item('backend/studio/modules/photo/api.py', 'from studio.modules.video.api import run'), RULES, graph)
        check_python(item('backend/studio/modules/video/api.py', 'from studio.modules.photo.api import run'), RULES, graph)
        self.assertTrue(cycle_errors(graph))
    def test_protected(self):
        self.assertTrue(protected('tools/architecture_gate.py'))
        self.assertTrue(protected('.github/workflows/architecture.yml'))
        self.assertFalse(protected('docs/STATE.md'))
    def test_protected_diff_even_if_deleted(self):
        self.assertTrue(any('protected policy change' in e for e in validate([], ['AGENTS.md'])))
    def test_private_artifacts(self):
        for path in ['.env', 'backend/.env.prod', 'data/account.json', 'abc.sqlite3', 'weights.gguf']:
            self.assertTrue(path_errors(item(path), RULES), path)
        self.assertFalse(path_errors(item('.env.example'), RULES))
    def test_symlink(self):
        self.assertTrue(path_errors(item('README.md', mode='120000'), RULES))
    def test_frontend_block(self):
        self.assertTrue(path_errors(item('frontend/src/app.tsx'), RULES))
    def test_backend_outside_root(self):
        self.assertTrue(path_errors(item('backend/shadow.py'), RULES))
    def test_git_object_read_not_worktree(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def git(*args):
                return subprocess.check_output(['git', '-C', d, *args], stderr=subprocess.DEVNULL)
            git('init', '-q')
            git('config', 'user.name', 'test')
            git('config', 'user.email', 'test@example.invalid')
            (root / 'sample.py').write_text('first\n')
            git('add', 'sample.py')
            git('commit', '-qm', 'candidate')
            (root / 'sample.py').write_text('changed\n')
            entries = commit_entries(root, 'HEAD')
            self.assertEqual(entries[0].read(), b'first\n')


if __name__ == '__main__':
    unittest.main()
