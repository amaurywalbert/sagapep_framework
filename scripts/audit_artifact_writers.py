"""Print a static inventory of persistence calls, including historical utilities.

This inventory is a review aid, not a proof that dynamic output paths conform.
Pair it with ``sagapep artifacts --audit`` on representative generated trees.
"""
import ast
import json
from pathlib import Path


WRITERS = {'write_text', 'write_bytes', 'write_json', 'atomic_json', 'write_markdown',
           'to_csv', 'to_json', 'savefig', 'dump', 'savez', 'savez_compressed',
           'copyfile', 'copy2', 'copytree', 'rename', 'replace', 'connect', 'backup',
           'write', 'NamedTemporaryFile', 'mkstemp', 'extractall'}


def inventory(root):
    rows = []
    for directory in ('src/sagapep', 'scripts'):
        for path in sorted((root / directory).rglob('*.py')):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = ast.unparse(node.func)
                tail = name.rsplit('.', 1)[-1]
                writes = tail in WRITERS
                if tail == 'replace':
                    writes = name == 'os.replace'
                    writes = writes or name in ('temporary.replace', 'path.replace')
                if tail == 'rename':
                    writes = name == 'path.rename'
                if tail == 'dump':
                    writes = name in ('json.dump', 'joblib.dump', 'pickle.dump')
                if tail == 'open':
                    position = 1 if isinstance(node.func, ast.Name) else 0
                    mode = node.args[position] if len(node.args) > position else next((k.value for k in node.keywords if k.arg == 'mode'), None)
                    writes = isinstance(mode, ast.Constant) and any(flag in str(mode.value) for flag in 'wax+')
                if not writes:
                    continue
                owner = node
                while owner in parents and not isinstance(owner, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    owner = parents[owner]
                relative = path.relative_to(root).as_posix()
                rows.append({'file': relative, 'line': node.lineno, 'call': name,
                             'function': getattr(owner, 'name', '<module>'),
                             'historical': relative.startswith('scripts/analysis/'),
                             'expression': ast.unparse(node)})
    return rows


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    rows = inventory(root)
    print(json.dumps({'calls': len(rows), 'runtime_and_tools': sum(not r['historical'] for r in rows),
                      'historical': sum(r['historical'] for r in rows), 'entries': rows},
                     ensure_ascii=False, indent=2))
