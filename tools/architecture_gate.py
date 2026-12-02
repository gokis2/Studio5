"""Trusted, deliberately narrow static architecture gate (standard library only)."""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
RULES = json.loads((ROOT / 'architecture/rules.json').read_text(encoding='utf-8'))


@dataclass(frozen=True)
class Entry:
    path: str
    size: int
    mode: str
    read: Callable[[], bytes]


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(['git', '-C', str(root), *args])


def commit_entries(root: Path, ref: str) -> list[Entry]:
    sha = git(root, 'rev-parse', '--verify', ref + '^{commit}').decode().strip()
    result = []
    for record in git(root, 'ls-tree', '-r', '-l', '-z', sha).split(b'\0'):
        if not record:
            continue
        meta, name = record.split(b'\t', 1)
        mode, kind, oid, size = meta.decode().split()
        path = name.decode('utf-8', errors='strict')
        result.append(Entry(path, int(size) if size != '-' else 0, mode,
                            lambda oid=oid: git(root, 'cat-file', 'blob', oid)))
    return result


def working_entries(root: Path) -> list[Entry]:
    result = []
    for p in root.rglob('*'):
        rel = p.relative_to(root)
        if any(part in {'.git', '__pycache__', '.venv', 'node_modules'} for part in rel.parts):
            continue
        if p.is_symlink():
            result.append(Entry(rel.as_posix(), 0, '120000', lambda: b''))
        elif p.is_file():
            result.append(Entry(rel.as_posix(), p.stat().st_size, '100644', p.read_bytes))
    return result


def protected(path: str, rules: dict = RULES) -> bool:
    return any(path.startswith(p) if p.endswith('/') else path == p
               for p in rules['protected_paths'])


def path_errors(entry: Entry, rules: dict) -> list[str]:
    path = PurePosixPath(entry.path)
    parts = [p.casefold() for p in path.parts]
    name = path.name.casefold()
    problems = []
    if entry.mode not in {'100644', '100755'}:
        problems.append('symlink, submodule or unsupported file mode')
    if any(p in rules['blocked_directory_names'] for p in parts[:-1]):
        problems.append('blocked private/generated directory')
    if ((name == '.env' or name.startswith('.env.')) and name != '.env.example') or any(
            name.endswith(suffix) for suffix in rules['blocked_suffixes']):
        problems.append('potentially private artifact filename')
    if entry.size > rules['max_file_bytes']:
        problems.append('file exceeds repository size policy')
    if parts[0] == 'frontend' and path.suffix.casefold() in {'.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.mts', '.cts'} and not rules['frontend_source_enabled']:
        problems.append('frontend source blocked until trusted AST checks exist')
    if parts[0] == 'backend' and path.suffix.casefold() == '.py' and not entry.path.startswith(rules['source_root'] + '/'):
        problems.append('backend source outside architectural package')
    return [f'{entry.path}: {problem}' for problem in problems]


def import_targets(node: ast.AST, package: list[str]) -> list[list[str]]:
    if isinstance(node, ast.Import):
        return [alias.name.split('.') for alias in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    module = node.module.split('.') if node.module else []
    if node.level:
        if node.level > len(package):
            return [['<invalid-relative>']]
        base = package[:len(package) - node.level + 1] + module
    else:
        base = module
    # `from studio.modules.foo import api` must validate api as the public surface.
    if base and base[0] == 'studio' and len(base) <= 3:
        return [base + alias.name.split('.') for alias in node.names]
    return [base]


def unit(parts: list[str]) -> tuple[str, str] | None:
    if len(parts) < 2 or parts[0] != 'studio':
        return None
    if parts[1] == 'contracts':
        return ('contracts', '')
    if len(parts) >= 3:
        return (parts[1], parts[2])
    return (parts[1], '')


def check_python(entry: Entry, rules: dict, graph: dict) -> list[str]:
    path = PurePosixPath(entry.path)
    parts = list(path.relative_to(rules['source_root']).parts)
    module = ['studio'] + parts[:-1] + ([] if parts[-1] == '__init__.py' else [path.stem])
    package = ['studio'] + parts[:-1]
    source = unit(module)
    errors = []
    try:
        tree = ast.parse(entry.read(), filename=entry.path)
    except (SyntaxError, ValueError, UnicodeError) as exc:
        return [f'{entry.path}: cannot parse Python: {exc}']
    if (source is None or (source[0] != 'contracts' and len(parts) <= 2)):
        if path.name != '__init__.py' or any(not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)) for n in tree.body):
            errors.append(f'{entry.path}: root/layer package must only contain a docstring or be empty')
        return errors
    if source[0] not in rules['layers']:
        return [f'{entry.path}: unknown architecture layer {source[0]}']
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and ((isinstance(node.func, ast.Name) and node.func.id in {'__import__', 'eval', 'exec'}) or (isinstance(node.func, ast.Attribute) and node.func.attr == 'import_module')):
            errors.append(f'{entry.path}:{node.lineno}: dynamic import/eval/exec requires architecture decision')
        for target in import_targets(node, package):
            if target[:2] == ['backend', 'studio'] or target[:1] == ['<invalid-relative>']:
                errors.append(f'{entry.path}:{node.lineno}: invalid/noncanonical Studio import')
                continue
            if target and target[0] == 'importlib':
                errors.append(f'{entry.path}:{node.lineno}: importlib requires architecture decision')
            if not target or target[0] != 'studio':
                continue
            dest = unit(target)
            if not dest or dest[0] not in rules['layers'] or dest[0] not in rules['layers'][source[0]]:
                errors.append(f'{entry.path}:{node.lineno}: forbidden layer dependency {source[0]} -> {".".join(target)}')
                continue
            if dest == source or dest[0] == 'contracts':
                continue
            if len(target) < 4 or target[3] not in rules['public_surfaces'] or len(target) > 4:
                errors.append(f'{entry.path}:{node.lineno}: cross-unit import must use api.py or contracts.py: {".".join(target)}')
                continue
            graph[source].add(dest)
    return errors


def cycle_errors(graph: dict) -> list[str]:
    visited, active, stack, errors = set(), set(), [], []
    def visit(node):
        if node in active:
            cycle = stack[stack.index(node):] + [node]
            errors.append('dependency cycle: ' + ' -> '.join('/'.join(n) for n in cycle))
            return
        if node in visited:
            return
        active.add(node)
        stack.append(node)
        for neighbor in sorted(graph.get(node, ())):
            visit(neighbor)
        stack.pop()
        active.remove(node)
        visited.add(node)
    for node in sorted(graph):
        visit(node)
    return errors


def validate(entries: list[Entry], changed: list[str] | None = None, rules: dict = RULES) -> list[str]:
    errors = [f'{p}: protected policy change requires owner-controlled review' for p in (changed or []) if protected(p, rules)]
    graph = defaultdict(set)
    paths = {e.path for e in entries}
    for p in ('AGENTS.md', 'ARCHITECTURE.md', 'architecture/rules.json', 'tools/architecture_gate.py', '.github/workflows/architecture.yml'):
        if p not in paths:
            errors.append(f'{p}: required foundation file missing')
    for entry in entries:
        problems = path_errors(entry, rules)
        errors.extend(problems)
        if not problems and entry.path.startswith(rules['source_root'] + '/') and entry.path.endswith('.py'):
            errors.extend(check_python(entry, rules, graph))
    return sorted(set(errors + cycle_errors(graph)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base')
    parser.add_argument('--head')
    args = parser.parse_args()
    if bool(args.base) != bool(args.head):
        parser.error('--base and --head must be supplied together')
    try:
        if args.head:
            base = git(ROOT, 'rev-parse', '--verify', args.base + '^{commit}').decode().strip()
            head = git(ROOT, 'rev-parse', '--verify', args.head + '^{commit}').decode().strip()
            changed = [p.decode('utf-8') for p in git(ROOT, 'diff', '--name-only', '--no-renames', '-z', base, head, '--').split(b'\0') if p]
            entries = commit_entries(ROOT, head)
        else:
            entries = working_entries(ROOT)
            changed = None
        errors = validate(entries, changed)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'Architecture gate could not verify: {exc}', file=sys.stderr)
        return 2
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        print(f'FAIL: {len(errors)} architecture/policy violation(s).', file=sys.stderr)
        return 1
    print(f'PASS: {len(entries)} entries; static Python boundaries and repository policy.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
