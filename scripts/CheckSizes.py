"""Size gates for CI, run from the repo root.

- Source files: at most 600 code lines; test files: at most 800.
  Code lines leave out blank lines, comment lines, docstrings and the
  continuation lines of a function's parameter list (the `def` line counts).
- Functions: at most 80 lines and 50 statements.
The web app (web/) has the same limits, plus 400 lines per component, in its ESLint config.
"""

from __future__ import annotations

import ast
import io
import sys
import tokenize
from pathlib import Path

SOURCE_MAX_LINES = 600
TEST_MAX_LINES = 800
FUNCTION_MAX_LINES = 80
FUNCTION_MAX_STATEMENTS = 50

ROOT = Path.cwd()
SCANNED = (ROOT / "automaton_manager", ROOT / "tests", ROOT / "scripts")


def _CommentOrBlankLines(source: str) -> set[int]:
    codeLines: set[int] = set()
    skipped = (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER)
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type in skipped:
            continue
        codeLines.update(range(token.start[0], token.end[0] + 1))
    allLines = set(range(1, source.count("\n") + 2))
    return allLines - codeLines


def _DocstringLines(tree: ast.AST) -> set[int]:
    lines: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = node.body
        if (body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            lines.update(range(body[0].lineno, body[0].end_lineno + 1))
    return lines


def _SignatureLines(tree: ast.AST) -> set[int]:
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines.update(range(node.lineno + 1, node.body[0].lineno))
    return lines


def CodeLineCount(source: str) -> int:
    tree = ast.parse(source)
    excluded = _CommentOrBlankLines(source) | _DocstringLines(tree) | _SignatureLines(tree)
    total = source.count("\n") + (0 if source.endswith("\n") else 1)
    return sum(1 for line in range(1, total + 1) if line not in excluded)


def _StatementCount(node: ast.AST) -> int:
    return sum(1 for child in ast.walk(node) if (child is not node) and isinstance(child, ast.stmt))


def FunctionProblems(path: Path, tree: ast.AST) -> list[str]:
    problems = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        length = node.end_lineno - node.lineno + 1
        statements = _StatementCount(node)
        if length > FUNCTION_MAX_LINES:
            problems.append(f"{path}:{node.lineno} {node.name}: {length} lines (max {FUNCTION_MAX_LINES})")
        if statements > FUNCTION_MAX_STATEMENTS:
            problems.append(f"{path}:{node.lineno} {node.name}: {statements} statements "
                            f"(max {FUNCTION_MAX_STATEMENTS})")
    return problems


def IsTestFile(path: Path) -> bool:
    return ("tests" in path.parts) or path.name.startswith("test_")


def Main() -> int:
    problems = []
    for path in sorted(file for folder in SCANNED if folder.is_dir() for file in folder.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        relative = path.relative_to(ROOT)
        limit = TEST_MAX_LINES if IsTestFile(path) else SOURCE_MAX_LINES
        lines = CodeLineCount(source)
        if lines > limit:
            problems.append(f"{relative}: {lines} code lines (max {limit})")
        problems.extend(FunctionProblems(relative, ast.parse(source)))
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(Main())
