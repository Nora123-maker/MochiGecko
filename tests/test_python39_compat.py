"""Catch evaluated PEP 604 annotations in the Python 3.9 launch path."""
import ast
import pathlib
import unittest


class Python39AnnotationTests(unittest.TestCase):
    def test_runtime_annotation_unions_are_postponed(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        for path in (root / 'mochi').rglob('*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path), feature_version=(3, 9))
            postponed = any(isinstance(node, ast.ImportFrom) and node.module == '__future__'
                            and any(alias.name == 'annotations' for alias in node.names)
                            for node in tree.body)
            if postponed:
                continue
            for node in ast.walk(tree):
                annotation = (node.returns if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                              else node.annotation if isinstance(node, (ast.AnnAssign, ast.arg)) else None)
                if annotation is None:
                    continue
                union = any(isinstance(part, ast.BinOp) and isinstance(part.op, ast.BitOr)
                            for part in ast.walk(annotation))
                self.assertFalse(union, f'{path.name}:{node.lineno} evaluates a Python 3.10-only type union')


if __name__ == '__main__':
    unittest.main()
