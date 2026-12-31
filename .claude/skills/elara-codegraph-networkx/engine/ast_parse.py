# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/ast_parse.py
# Purpose:   Extract functions and calls from Python, Rust and TypeScript sources.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.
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
    # Scope-resolved call layer (2026-12-06). None = legacy short-name resolution in graph_build.
    # Each entry is [target, kind]: target is an exact function id, "sym:<module stem>:<name>" (imported),
    # "meth:<name>" (method on a receiver of unknown type: every cone method of that name, over-approximate),
    # or "ext:<name>" (outside the cone). kind "call" is a certain call; "may_call" is a reference or an
    # over-approximate call. Cycle and LRO proofs read "call" only; reachability reads both, so the graph may
    # keep code it cannot prove dead but never calls live code dead.
    targets: list | None = None
    entry_reason: str = ""
    is_method: bool = False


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


_PY_ENTRY_NAMES = {"main", "run", "encode", "decode", "certify", "collect"}


def _own_nodes(root: ast.AST):
    """Walk root's body without entering nested function or class bodies (those are their own nodes)."""
    stack = list(ast.iter_child_nodes(root))
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            stack.extend(n.decorator_list)  # decorators and defaults run in the encloser; the body does not
            stack.extend(d for d in n.args.defaults + n.args.kw_defaults if d is not None)
            continue
        if isinstance(n, ast.ClassDef):
            stack.extend(n.decorator_list)
            stack.extend(n.bases)
            continue
        stack.extend(ast.iter_child_nodes(n))  # lambdas and comprehensions run as part of the encloser


def parse_python(path: Path, text: str | None = None) -> list[FunctionIR]:
    """Scope-aware Python extractor (2026-12-06).

    One FunctionIR per def, plus one '<module>' per file for module-level code (an entry: it runs on import).
    Calls and references resolve through the def's lexical scope, its class (and local bases), the module,
    and imports; anything else is external ('ext:') or an over-approximate method edge ('meth:', may_call).
    """
    text = text if text is not None else path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    P = path.as_posix()
    defs: list[tuple[str, ast.AST, str | None, list[str]]] = []  # qual, node, class qual, enclosing fn quals
    classes: dict[str, dict] = {}
    imports: dict[str, tuple[str, str | None]] = {}  # alias -> (module stem, name; None = the module itself)

    def collect(node: ast.AST, prefix: list[str], cls: str | None, fns: list[str]) -> None:
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = ".".join(prefix + [ch.name])
                defs.append((q, ch, cls, list(fns)))
                collect(ch, prefix + [ch.name], None, fns + [q])
            elif isinstance(ch, ast.ClassDef):
                q = ".".join(prefix + [ch.name])
                classes[q] = {"bases": [_callname(b) for b in ch.bases], "name": ch.name}
                collect(ch, prefix + [ch.name], q, fns)
            elif isinstance(ch, ast.Import):
                for a in ch.names:
                    imports[a.asname or a.name.split(".")[0]] = (a.name.split(".")[-1], None)
            elif isinstance(ch, ast.ImportFrom):
                mod = (ch.module or "").split(".")[-1]
                for a in ch.names:
                    imports[a.asname or a.name] = (mod, a.name)
            else:
                collect(ch, prefix, cls, fns)

    collect(tree, [], None, [])
    quals = {q for q, *_ in defs}
    methods_of = {c: {q.split(".")[-1] for q, _, cq, _ in defs if cq == c} for c in classes}
    class_by_name: dict[str, str] = {}
    for cq, c in classes.items():
        class_by_name.setdefault(c["name"], cq)

    def fid(q: str) -> str:
        return f"{P}::{q}"

    def method_in(cq: str | None, name: str, seen: set | None = None) -> str | None:
        seen = set() if seen is None else seen
        if not cq or cq in seen:
            return None
        seen.add(cq)
        if name in methods_of.get(cq, set()):
            return fid(f"{cq}.{name}")
        for b in classes[cq]["bases"]:
            hit = method_in(class_by_name.get(b.split(".")[-1]), name, seen)
            if hit:
                return hit
        return None

    def resolve_name(name: str, scope: list[str]) -> list[str]:
        for s in reversed(scope):  # defs nested in the enclosing functions, innermost first
            if f"{s}.{name}" in quals:
                return [fid(f"{s}.{name}")]
        if name in quals:
            return [fid(name)]
        if name in class_by_name:
            init = method_in(class_by_name[name], "__init__")
            return [init] if init else []
        if name in imports and imports[name][1] is not None:
            return [f"sym:{imports[name][0]}:{imports[name][1]}"]
        return []

    def resolve_attr(n: ast.Attribute, cls: str | None) -> list[str]:
        v = n.value
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "super":
            return [f"ext:super.{n.attr}"]
        if isinstance(v, ast.Name):
            if v.id in {"self", "cls"} and cls:
                hit = method_in(cls, n.attr)
                return [hit] if hit else [f"meth:{n.attr}"]
            if v.id in class_by_name:
                hit = method_in(class_by_name[v.id], n.attr)
                if hit:
                    return [hit]
            if v.id in imports and imports[v.id][1] is None:
                return [f"sym:{imports[v.id][0]}:{n.attr}"]
        return [f"meth:{n.attr}"]

    def scan(root: ast.AST, cls: str | None, scope: list[str]):
        targets: list = []
        calls: list[str] = []
        reads: list[str] = []
        writes: list[str] = []
        callee_ids: set[int] = set()
        io_ops = 0
        own = list(_own_nodes(root))
        for n in own:
            if isinstance(n, ast.Call):
                cn = _callname(n.func)
                calls.append(cn)
                if cn.split(".")[-1] in IO_NAMES or cn.split(".")[0] in IO_NAMES:
                    io_ops += 1
                callee_ids.add(id(n.func))
                if isinstance(n.func, ast.Name):
                    hit = resolve_name(n.func.id, scope)
                    targets += [[t, "call"] for t in hit] or [[f"ext:{n.func.id}", "call"]]
                elif isinstance(n.func, ast.Attribute):
                    for t in resolve_attr(n.func, cls):
                        targets.append([t, "may_call" if t.startswith("meth:") else "call"])
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                reads.append(n.id)
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                writes.append(n.id)
        for n in own:  # a function used as a value may be called later (callbacks, Thread targets, maps)
            if id(n) in callee_ids:
                continue
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                targets += [[t, "may_call"] for t in resolve_name(n.id, scope)]
            elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
                targets += [[t, "may_call"] for t in resolve_attr(n, cls) if not t.startswith("ext:")]
        return targets, calls, reads, writes, io_ops

    out: list[FunctionIR] = []
    for q, node, cls, fns in defs:
        name = node.name  # type: ignore[attr-defined]
        targets, calls, reads, writes, io_ops = scan(node, cls, fns + [q])
        params = [a.arg for a in node.args.args]  # type: ignore[attr-defined]
        reason = ""
        if name in _PY_ENTRY_NAMES or name.startswith("test_"):
            reason = "named entry"
        elif node.decorator_list:  # type: ignore[attr-defined]
            reason = "decorated (registered by its decorator)"
        elif cls and name.startswith("__") and name.endswith("__") and name != "__init__":
            reason = "dunder (called by the language)"
        elif cls and any(b.split(".")[-1] not in class_by_name for b in classes[cls]["bases"] if b != "object"):
            reason = "method of a class with an external base (framework callback)"
        out.append(FunctionIR(
            id=fid(q), name=name, lang="python", path=P, lineno=getattr(node, "lineno", 1), qual=q,
            params=params, calls=calls, reads=reads, writes=writes,
            stmt_count=max(1, sum(isinstance(n, ast.stmt) for n in _own_nodes(node))),
            locals=max(1, len({w for w in writes if w not in params})), io_ops=io_ops,
            cfg=_python_cfg(node), is_entry=bool(reason), targets=targets, entry_reason=reason,
            is_method=cls is not None,
        ))
    targets, calls, reads, writes, io_ops = scan(tree, None, [])
    out.append(FunctionIR(
        id=fid("<module>"), name="<module>", lang="python", path=P, lineno=1, qual="<module>",
        calls=calls, reads=reads, writes=writes,
        stmt_count=max(1, sum(isinstance(n, ast.stmt) for n in _own_nodes(tree))), locals=1, io_ops=io_ops,
        cfg=[("entry", "exit", "seq")], is_entry=True, targets=targets, entry_reason="module (runs on import)",
    ))
    return out


def parse_python_legacy(path: Path, text: str | None = None) -> list[FunctionIR]:
    """The original short-name extractor, kept for comparison (red arm of fixtures/check_fixtures.py)."""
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


_JS_EXTRACT = Path(__file__).resolve().parent / "js_extract.cjs"


def parse_javascript(path: Path) -> list[FunctionIR]:
    """Scope-aware JavaScript extractor (2026-12-06): esprima AST via node, lexical scopes, references.

    Raises when node or esprima is missing, so a run can never silently fall back to the regex walker."""
    import subprocess

    fix = f"run `npm install` in {_JS_EXTRACT.parent}"
    try:
        r = subprocess.run(["node", str(_JS_EXTRACT), str(path)], capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError as e:
        raise ParserMissing(f"JavaScript needs Node.js on the PATH; then {fix}") from e
    if r.returncode != 0:
        if "esprima not found" in r.stderr:
            raise ParserMissing(f"JavaScript needs the acorn parser: {fix}")
        raise RuntimeError(f"js_extract failed for {path}: {r.stderr.strip()[:400]}")
    out = []
    for fn in json.loads(r.stdout)["functions"]:
        out.append(FunctionIR(
            id=fn["id"], name=fn["name"], lang="javascript", path=fn["path"], lineno=int(fn["lineno"]),
            qual=fn["qual"], calls=list(fn["calls"]), stmt_count=max(1, int(fn["stmt_count"])), locals=1,
            io_ops=sum(1 for c in fn["calls"] if c in IO_NAMES),
            cfg=[("entry", "body", "seq"), ("body", "exit", "seq")],
            is_entry=bool(fn["is_entry"]), targets=[list(t) for t in fn["targets"]],
            entry_reason=fn.get("entry_reason", ""),
        ))
    return out


def parse_file(path: Path) -> list[FunctionIR]:
    suf = path.suffix.lower()
    if suf == ".py":
        return parse_python(path)
    if suf == ".rs":
        return parse_rust(path)
    if suf in {".js", ".mjs", ".cjs"}:
        return parse_javascript(path)
    if suf in {".ts", ".tsx", ".jsx"}:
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


SOURCE_SUFFIXES = {".py", ".rs", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}


class ParserMissing(RuntimeError):
    """The JavaScript parser is not installed. The run stops: a skipped language must not read as a clean one."""


def walk_cone(root: Path, unread: list[str] | None = None) -> list[FunctionIR]:
    """Every function under root, which is a folder or one file. A file that does not parse is added to unread."""
    fns: list[FunctionIR] = []
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    for p in files:
        if p != root and any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.suffix.lower() in SOURCE_SUFFIXES:
            try:
                fns.extend(parse_file(p))
            except ParserMissing:
                raise
            except (SyntaxError, UnicodeDecodeError, RuntimeError) as e:
                if unread is not None:
                    unread.append(f"{p}: {str(e)[:200]}")
    return fns


def maybe_syn(root: Path) -> list[FunctionIR] | None:
    dump = root / "public" / "codegraph-syn.json"
    if dump.is_file():
        return parse_syn_json(json.loads(dump.read_text(encoding="utf-8")))
    return None
