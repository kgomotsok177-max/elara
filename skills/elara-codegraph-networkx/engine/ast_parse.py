"""AST extractors: Python (stdlib ast), Rust (syn JSON or brace walk), TypeScript (lightweight)."""
from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

IO_NAMES = {
    "open",
    "read",
    "write",
    "read_to_end",
    "write_all",
    "File",
    "stdin",
    "stdout",
    "stderr",
    "fs",
    "pipe",
    "fetch",
    "readFile",
    "writeFile",
}

RUST_METHODISH = {
    "new",
    "default",
    "clone",
    "copy",
    "get",
    "set",
    "put",
    "push",
    "pop",
    "len",
    "is_empty",
    "insert",
    "remove",
    "clear",
    "iter",
    "into_iter",
    "map",
    "filter",
    "collect",
    "cloned",
    "copied",
    "copied",
    "to_vec",
    "to_string",
    "as_str",
    "as_bytes",
    "as_slice",
    "unwrap",
    "expect",
    "ok",
    "err",
    "and_then",
    "or_else",
    "then",
    "take",
    "next",
    "count",
    "sum",
    "min",
    "max",
    "zip",
    "enumerate",
    "all",
    "any",
    "from",
    "from_id",
    "name",
    "keys",
    "values",
    "finish",
    "extend",
    "extend_from_slice",
}

RUST_CALL_SKIP = {
    "if",
    "for",
    "while",
    "match",
    "return",
    "break",
    "continue",
    "unsafe",
    "async",
    "await",
    "Some",
    "Ok",
    "Err",
    "None",
    "true",
    "false",
    "vec",
    "format",
    "println",
    "eprintln",
    "panic",
    "assert",
    "assert_eq",
    "debug_assert",
    "todo",
    "unimplemented",
    "unreachable",
    "box",
    "size_of",
    "align_of",
    "Vec",
    "String",
    "Option",
    "Result",
}

TS_CALL_SKIP = {
    "if",
    "for",
    "while",
    "switch",
    "catch",
    "function",
    "return",
    "typeof",
    "new",
    "await",
    "void",
    "super",
    "this",
    "console",
    "Math",
    "Number",
    "String",
    "Boolean",
    "Array",
    "Object",
    "JSON",
    "Promise",
    "Error",
}


@dataclass
class FunctionIR:
    id: str
    name: str
    lang: str
    path: str
    lineno: int
    qual: str
    params: list[str] = field(default_factory=list)
    calls: list[str] = field(default_factory=list)
    reads: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)
    stmt_count: int = 0
    locals: int = 0
    io_ops: int = 0
    cfg: list[tuple[str, str, str]] = field(default_factory=list)
    is_entry: bool = False


def _strip_rust_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    src = re.sub(r"//.*?$", " ", src, flags=re.M)
    return src


def _match_braces(src: str, open_at: int) -> int:
    depth = 0
    i = open_at
    n = len(src)
    while i < n:
        ch = src[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def parse_python(path: Path, text: str | None = None) -> list[FunctionIR]:
    text = text if text is not None else path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    out: list[FunctionIR] = []

    class V(ast.NodeVisitor):
        def __init__(self) -> None:
            self.stack: list[str] = []

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._fn(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._fn(node)

        def _fn(self, node: ast.AST) -> None:
            name = node.name  # type: ignore[attr-defined]
            qual = ".".join(self.stack + [name])
            fid = f"{path.as_posix()}::{qual}"
            calls: list[str] = []
            reads: list[str] = []
            writes: list[str] = []
            io_ops = 0
            for n in ast.walk(node):
                if isinstance(n, ast.Call):
                    cn = _callname(n.func)
                    calls.append(cn)
                    root = cn.split(".")[-1]
                    if root in IO_NAMES or cn.split(".")[0] in IO_NAMES:
                        io_ops += 1
                elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                    reads.append(n.id)
                elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    writes.append(n.id)
            cfg = _python_cfg(node)
            stmt_count = sum(
                isinstance(n, ast.stmt) for n in ast.walk(node)
            )
            params = [a.arg for a in node.args.args]  # type: ignore[attr-defined]
            locals_n = len({w for w in writes if w not in params})
            is_entry = name in {"main", "run", "encode", "decode", "certify", "collect"} or name.startswith(
                "test_"
            )
            out.append(
                FunctionIR(
                    id=fid,
                    name=name,
                    lang="python",
                    path=path.as_posix(),
                    lineno=getattr(node, "lineno", 1),
                    qual=qual,
                    params=params,
                    calls=calls,
                    reads=reads,
                    writes=writes,
                    stmt_count=max(1, stmt_count),
                    locals=max(1, locals_n),
                    io_ops=io_ops,
                    cfg=cfg,
                    is_entry=is_entry,
                )
            )
            self.stack.append(name)
            self.generic_visit(node)
            self.stack.pop()

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

    V().visit(tree)
    return out


def _callname(n: ast.AST) -> str:
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        return _callname(n.value) + "." + n.attr
    return type(n).__name__


def _python_cfg(fn: ast.AST) -> list[tuple[str, str, str]]:
    body: list[ast.stmt] = list(fn.body)  # type: ignore[attr-defined]
    edges: list[tuple[str, str, str]] = []
    entry = "entry"
    exit_s = "exit"
    if not body:
        edges.append((entry, exit_s, "empty"))
        return edges

    def sid(i: int, tag: str = "s") -> str:
        return f"{tag}{i}"

    edges.append((entry, sid(0), "seq"))
    for i, stmt in enumerate(body):
        cur = sid(i)
        nxt = sid(i + 1) if i + 1 < len(body) else exit_s
        if isinstance(stmt, ast.If):
            edges.append((cur, nxt, "then"))
            edges.append((cur, nxt, "else"))
        elif isinstance(stmt, (ast.For, ast.While, ast.AsyncFor)):
            edges.append((cur, cur, "loop"))
            edges.append((cur, nxt, "break"))
        elif isinstance(stmt, ast.Return):
            edges.append((cur, exit_s, "return"))
        elif isinstance(stmt, ast.Try):
            edges.append((cur, nxt, "try"))
            edges.append((cur, nxt, "except"))
        else:
            edges.append((cur, nxt, "seq"))
    return edges


def _strip_rust_tests(src: str) -> str:
    out = []
    i = 0
    pat = re.compile(r"#\[cfg\s*\(\s*test\s*\)\]\s*mod\s+\w+\s*\{")
    while True:
        m = pat.search(src, i)
        if not m:
            out.append(src[i:])
            break
        out.append(src[i : m.start()])
        brace = src.find("{", m.start())
        end = _match_braces(src, brace)
        i = end + 1
    return "".join(out)


def parse_rust(path: Path, text: str | None = None) -> list[FunctionIR]:
    text = text if text is not None else path.read_text(encoding="utf-8")
    src = _strip_rust_tests(_strip_rust_comments(text))
    out: list[FunctionIR] = []
    fn_re = re.compile(
        r"\b(?:pub(?:\s*\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:<[^>]*>)?\s*\("
    )
    for m in fn_re.finditer(src):
        name = m.group(1)
        prefix = src[max(0, m.start() - 96) : m.start()]
        if "#[test]" in prefix:
            continue
        rest = src.find("{", m.end())
        if rest < 0:
            continue
        end = _match_braces(src, rest)
        body = src[rest : end + 1]
        header = src[m.start() : rest]
        calls = []
        for cm in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*(?:::\s*[A-Za-z_][A-Za-z0-9_]*)*\s*\(", body):
            cn = cm.group(1)
            if cn in RUST_CALL_SKIP or cn in RUST_METHODISH or cn == name:
                continue
            calls.append(cn)
        io_ops = sum(1 for c in calls if c in IO_NAMES or c in {"pipe", "timed"})
        writes = re.findall(r"\blet\s+(?:mut\s+)?([A-Za-z_][A-Za-z0-9_]*)", body)
        params = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*:", header)
        stmt_count = body.count(";") + body.count("if ") + body.count("match ")
        cfg = _rust_cfg(body)
        lineno = src[: m.start()].count("\n") + 1
        is_entry = name in {"main", "encode", "decode", "collect", "classify", "parse_gate"}
        out.append(
            FunctionIR(
                id=f"{path.as_posix()}::{name}@{lineno}",
                name=name,
                lang="rust",
                path=path.as_posix(),
                lineno=src[: m.start()].count("\n") + 1,
                qual=name,
                params=params,
                calls=calls,
                reads=[],
                writes=writes,
                stmt_count=max(1, stmt_count),
                locals=max(1, len(set(writes))),
                io_ops=io_ops,
                cfg=cfg,
                is_entry=is_entry,
            )
        )
    return out


def _rust_cfg(body: str) -> list[tuple[str, str, str]]:
    edges = [("entry", "body", "seq")]
    if re.search(r"\b(if|match)\b", body):
        edges.append(("body", "branch", "then"))
        edges.append(("body", "branch", "else"))
        edges.append(("branch", "exit", "seq"))
    else:
        edges.append(("body", "exit", "seq"))
    if re.search(r"\b(loop|while|for)\b", body):
        edges.append(("body", "body", "loop"))
    return edges


def parse_typescript(path: Path, text: str | None = None) -> list[FunctionIR]:
    text = text if text is not None else path.read_text(encoding="utf-8")
    src = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    src = re.sub(r"//.*?$", " ", src, flags=re.M)
    out: list[FunctionIR] = []
    fn_re = re.compile(
        r"(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("
        r"|(?:export\s+)?(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\("
    )
    for m in fn_re.finditer(src):
        name = m.group(1) or m.group(2)
        rest = src.find("{", m.end())
        if rest < 0:
            continue
        end = _match_braces(src, rest)
        body = src[rest : end + 1]
        calls = []
        for cm in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", body):
            cn = cm.group(1)
            if cn in TS_CALL_SKIP or cn == name:
                continue
            calls.append(cn)
        io_ops = sum(1 for c in calls if c in IO_NAMES)
        out.append(
            FunctionIR(
                id=f"{path.as_posix()}::{name}",
                name=name,
                lang="typescript",
                path=path.as_posix(),
                lineno=src[: m.start()].count("\n") + 1,
                qual=name,
                params=[],
                calls=calls,
                reads=[],
                writes=[],
                stmt_count=max(1, body.count(";")),
                locals=1,
                io_ops=io_ops,
                cfg=[("entry", "body", "seq"), ("body", "exit", "seq")],
                is_entry=name in {"GET", "POST", "Page", "Dashboard", "default"},
            )
        )
    return out


def parse_syn_json(payload: dict) -> list[FunctionIR]:
    """Load IR dumped by crates/codegraph-extract (syn)."""
    out: list[FunctionIR] = []
    for fn in payload.get("functions", []):
        out.append(
            FunctionIR(
                id=fn["id"],
                name=fn["name"],
                lang="rust",
                path=fn["path"],
                lineno=int(fn.get("lineno", 1)),
                qual=fn.get("qual", fn["name"]),
                params=list(fn.get("params", [])),
                calls=list(fn.get("calls", [])),
                reads=list(fn.get("reads", [])),
                writes=list(fn.get("writes", [])),
                stmt_count=max(1, int(fn.get("stmt_count", 1))),
                locals=max(1, int(fn.get("locals", 1))),
                io_ops=int(fn.get("io_ops", 0)),
                cfg=[tuple(x) for x in fn.get("cfg", [])] or [("entry", "exit", "seq")],
                is_entry=bool(fn.get("is_entry", False)),
            )
        )
    return out


def parse_file(path: Path) -> list[FunctionIR]:
    suf = path.suffix.lower()
    if suf == ".py":
        return parse_python(path)
    if suf == ".rs":
        return parse_rust(path)
    if suf in {".ts", ".tsx", ".js", ".jsx"}:
        return parse_typescript(path)
    return []


SKIP_DIRS = {
    "node_modules",
    "target",
    ".next",
    ".git",
    "dist",
    "build",
    "__pycache__",
    "elara_verification_reports",
}


def walk_cone(root: Path) -> list[FunctionIR]:
    fns: list[FunctionIR] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in {".py", ".rs", ".ts", ".tsx"}:
            try:
                fns.extend(parse_file(p))
            except (SyntaxError, UnicodeDecodeError):
                continue
    return fns


def maybe_syn(root: Path) -> list[FunctionIR] | None:
    dump = root / "public" / "codegraph-syn.json"
    if dump.is_file():
        return parse_syn_json(json.loads(dump.read_text(encoding="utf-8")))
    return None
