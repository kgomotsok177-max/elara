# Project:   Elara codegraph
# Module:    engine/security.py
# Purpose:   Security layer over the NetworkX codegraph: taint (source -> sink) on the call graph with a Z3
#            certificate, secrets, error handling, and the web surface (headers, CSP, SRI, third-party origins,
#            vendor libraries against OSV). Every finding carries an OWASP Top 10:2025 category and a CWE.
"""Security layer for elara-codegraph-networkx (2026-12-06).

Grounding (read through Context7 on 2026-12-06): OWASP Top 10:2025 A01-A10 (/owasp/top10); OWASP WSTG
configuration tests for HSTS, Content-Security-Policy and additional browser security controls (/owasp/wstg);
NetworkX has_path / minimum_node_cut / immediate_dominators (/websites/networkx_stable).

What the graph can and cannot see is stated, never implied: access control (A01), insecure design (A06) and
authentication (A07) need a running system and a threat model, so the coverage table marks them
`needs_runtime` instead of counting them clean. A finding from a static pattern is a CANDIDATE until a witness
path or a live response confirms it; the `confidence` field says which.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import re
import subprocess
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

import networkx as nx
import z3

HERE = Path(__file__).resolve().parent
JS_EXTRACT = HERE / "js_extract.cjs"

OWASP_2025 = {
    "A01": "Broken Access Control", "A02": "Security Misconfiguration", "A03": "Software Supply Chain Failures",
    "A04": "Cryptographic Failures", "A05": "Injection", "A06": "Insecure Design", "A07": "Authentication Failures",
    "A08": "Software or Data Integrity Failures", "A09": "Security Logging and Alerting Failures",
    "A10": "Mishandling of Exceptional Conditions",
}


def finding(fid, owasp, cwe, severity, confidence, where, detail, witness=None):
    return {"id": fid, "owasp": owasp, "owasp_name": OWASP_2025[owasp], "cwe": cwe, "severity": severity,
            "confidence": confidence, "where": where, "detail": detail, "witness": witness}


# ---------------------------------------------------------------- Python facts (same quals as ast_parse)
_PY_SINKS = {
    ("subprocess", "run"): ("command", "CWE-78"), ("subprocess", "call"): ("command", "CWE-78"),
    ("subprocess", "Popen"): ("command", "CWE-78"), ("subprocess", "check_output"): ("command", "CWE-78"),
    ("subprocess", "check_call"): ("command", "CWE-78"), ("os", "system"): ("command", "CWE-78"),
    ("os", "popen"): ("command", "CWE-78"), (None, "eval"): ("code", "CWE-94"), (None, "exec"): ("code", "CWE-94"),
    ("pickle", "loads"): ("deserialise", "CWE-502"), ("pickle", "load"): ("deserialise", "CWE-502"),
    ("marshal", "loads"): ("deserialise", "CWE-502"), ("yaml", "load"): ("deserialise", "CWE-502"),
    ("requests", "get"): ("ssrf", "CWE-918"), ("requests", "post"): ("ssrf", "CWE-918"),
    ("httpx", "get"): ("ssrf", "CWE-918"), ("request", "urlopen"): ("ssrf", "CWE-918"),
    ("urllib", "urlopen"): ("ssrf", "CWE-918"), (None, "urlopen"): ("ssrf", "CWE-918"),
    (None, "send_file"): ("path", "CWE-22"),  # send_from_directory is traversal-safe by design (safe_join)
}
_PY_SANITIZERS = {"quote", "escape", "basename", "secure_filename", "fullmatch", "realpath", "resolve",
                  "is_relative_to", "relative_to", "safe_load"}
_PY_SOURCE_ATTRS = re.compile(r"^(request\.(args|form|values|json|data|files|headers|cookies|get_json|query_params|body|path_params)"
                              r"|self\.(path|headers|rfile)|environ\b|sys\.argv)")
_HANDLER_NAMES = re.compile(r"^(do_(GET|POST|PUT|DELETE|PATCH|HEAD)|handle|application|app|__call__)$")


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    if isinstance(node, ast.Call):
        inner = _dotted(node.func)
        return (inner + "()." + ".".join(reversed(parts))) if inner and parts else inner
    return None


def _const(node):
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, (ast.List, ast.Tuple)):
        return all(_const(e) for e in node.elts)
    if isinstance(node, ast.JoinedStr):
        return all(isinstance(v, ast.Constant) for v in node.values)
    if isinstance(node, ast.BinOp):
        return _const(node.left) and _const(node.right)
    return False


def _own(fn):
    """Nodes of fn's own body, not descending into nested defs/classes (those are their own functions)."""
    stack = list(fn.body) if hasattr(fn, "body") else []
    while stack:
        n = stack.pop()
        yield n
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                stack.append(c)


def python_facts(path: Path) -> dict[str, list[dict]]:
    """{function id: [facts]} for one file; ids match ast_parse.parse_python (path::qual, '<module>')."""
    text = path.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(text)
    P = str(path).replace("\\", "/")
    out: dict[str, list[dict]] = defaultdict(list)

    def scan(owner_id, node, is_handler):
        facts = out[owner_id]
        if is_handler:
            facts.append({"kind": "source", "what": "http-handler-input", "trust": "remote", "line": getattr(node, "lineno", 1), "literal": False})
        for n in _own(node) if not isinstance(node, ast.Module) else _module_own(node):
            if isinstance(n, ast.Call):
                name = _dotted(n.func) or ""
                head, _, last = name.rpartition(".")
                head = head.split(".")[-1] if head else None
                key = (head, last) if (head, last) in _PY_SINKS else (None, last) if (None, last) in _PY_SINKS else None
                kw = {k.arg: k.value for k in n.keywords if k.arg}
                if key:
                    kind, cwe = _PY_SINKS[key]
                    args = list(n.args) + list(kw.values())
                    literal = bool(n.args) and all(_const(a) for a in n.args)
                    if kind == "command" and isinstance(kw.get("shell"), ast.Constant) and kw["shell"].value is True:
                        kind = "command-shell"
                        literal = bool(n.args) and _const(n.args[0])
                    elif kind == "command" and key[1] not in ("system", "popen"):
                        # subprocess without shell=True never starts a shell (POSIX exec, Windows CreateProcess), whether
                        # the argv is a literal list or built in a variable: argument injection at most.
                        kind, cwe = "command-argv", "CWE-88"
                    if key == ("yaml", "load") and "Loader" in kw and "Safe" in (_dotted(kw["Loader"]) or ""):
                        continue
                    facts.append({"kind": "sink", "what": f"{kind}:{name}", "cwe": cwe, "line": n.lineno, "literal": literal})
                    del args
                if last in _PY_SANITIZERS:
                    facts.append({"kind": "sanitizer", "what": name, "line": n.lineno, "literal": True})
                if last in ("md5", "sha1") and head == "hashlib" and not (isinstance(kw.get("usedforsecurity"), ast.Constant) and kw["usedforsecurity"].value is False):
                    facts.append({"kind": "weak-crypto", "what": name, "cwe": "CWE-327", "line": n.lineno, "literal": True})
                if isinstance(kw.get("verify"), ast.Constant) and kw["verify"].value is False:
                    facts.append({"kind": "tls-off", "what": name, "cwe": "CWE-295", "line": n.lineno, "literal": True})
                if last == "mktemp" and head == "tempfile":
                    facts.append({"kind": "temp-race", "what": name, "cwe": "CWE-377", "line": n.lineno, "literal": True})
                if last == "run" and isinstance(kw.get("debug"), ast.Constant) and kw["debug"].value is True:
                    facts.append({"kind": "debug-on", "what": name, "cwe": "CWE-489", "line": n.lineno, "literal": True})
                if name in ("input",):
                    facts.append({"kind": "source", "what": "stdin:input", "trust": "operator", "line": n.lineno, "literal": False})
            elif isinstance(n, (ast.Attribute, ast.Subscript)):
                d = _dotted(n.value if isinstance(n, ast.Subscript) else n) or ""
                if _PY_SOURCE_ATTRS.match(d):
                    facts.append({"kind": "source", "what": "input:" + d, "trust": "operator" if d.startswith("sys.argv") else "remote", "line": n.lineno, "literal": False})
            elif isinstance(n, ast.ExceptHandler):
                body = n.body
                swallow = all(isinstance(b, (ast.Pass, ast.Continue)) or (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant)) for b in body)
                broad = n.type is None or (isinstance(n.type, ast.Name) and n.type.id in ("Exception", "BaseException"))
                if broad and swallow:
                    facts.append({"kind": "swallow", "what": "except " + ("" if n.type is None else n.type.id) + ": pass", "cwe": "CWE-390", "line": n.lineno, "literal": True})
            elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                for t in n.targets:
                    if isinstance(t, ast.Name) and re.search(r"(secret|password|passwd|token|api_?key|private_?key)", t.id, re.I) and len(n.value.value) >= 12:
                        facts.append({"kind": "secret", "what": "assigned-literal:" + t.id, "cwe": "CWE-798", "line": n.lineno, "literal": True,
                                      "fingerprint": hashlib.sha256(n.value.value.encode()).hexdigest()[:10]})

    def visit(node, prefix, cls_external):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = f"{prefix}.{child.name}" if prefix else child.name
                decorated = any("route" in (_dotted(d.func if isinstance(d, ast.Call) else d) or "") or
                                re.search(r"\.(get|post|put|delete|patch)$", _dotted(d.func if isinstance(d, ast.Call) else d) or "")
                                for d in child.decorator_list)
                scan(f"{P}::{qual}", child, decorated or bool(_HANDLER_NAMES.match(child.name)) and cls_external)
                visit(child, qual, False)
            elif isinstance(child, ast.ClassDef):
                ext = any(isinstance(b, (ast.Attribute, ast.Name)) for b in child.bases)
                visit(child, f"{prefix}.{child.name}" if prefix else child.name, ext)
            else:
                visit(child, prefix, cls_external) if not isinstance(child, ast.Lambda) else None

    scan(f"{P}::<module>", tree, False)
    visit(tree, "", False)
    return {k: v for k, v in out.items() if v}


def _module_own(mod):
    stack = [n for n in mod.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    while stack:
        n = stack.pop()
        yield n
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                stack.append(c)


def js_facts(path: Path) -> dict[str, list[dict]]:
    r = subprocess.run(["node", str(JS_EXTRACT), str(path)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"js_extract failed on {path}: {r.stderr[:300]}")
    data = json.loads(r.stdout)
    return {f["id"]: f["sec"] for f in data["functions"] if f.get("sec")}


UNPARSED: list[dict] = []  # files the layer could not read: not_testable_here, never counted clean


def facts_for(files: list[Path]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for f in files:
        try:
            if f.suffix == ".py":
                out.update(python_facts(f))
            elif f.suffix in (".js", ".mjs", ".cjs"):
                out.update(js_facts(f))
        except (RuntimeError, SyntaxError) as e:
            UNPARSED.append({"file": str(f), "state": "not_testable_here", "why": str(e).splitlines()[0][:160]})
    return out


# ---------------------------------------------------------------- secrets in any text file
SECRET_PATTERNS = {
    "aws-access-key-id": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "private-key-block": re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "google-api-key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "stripe-live-secret": re.compile(r"\b(sk|rk)_live_[0-9A-Za-z]{20,}\b"),
    "github-token": re.compile(r"\bgh[pousr]_[0-9A-Za-z]{36,}\b"),
    "slack-token": re.compile(r"\bxox[abposr]-[0-9A-Za-z-]{10,}\b"),
    "jwt": re.compile(r"\beyJ[0-9A-Za-z_-]{10,}\.eyJ[0-9A-Za-z_-]{10,}\.[0-9A-Za-z_-]{10,}\b"),
}


def scan_secrets(files: list[Path]) -> list[dict]:
    """Never returns the value: kind, file, line and a 10-hex fingerprint so a rotation can be confirmed."""
    found = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for kind, pat in SECRET_PATTERNS.items():
                m = pat.search(line)
                if m:
                    found.append(finding("secret-in-source", "A04", "CWE-798", "high", "pattern", f"{f}:{i}",
                                         f"{kind} (fingerprint {hashlib.sha256(m.group(0).encode()).hexdigest()[:10]})"))
    return found


# ---------------------------------------------------------------- taint over the call graph, Z3 certificate
def taint(call_graph: nx.DiGraph, facts: dict[str, list[dict]]) -> dict:
    """Sources flow DOWN the call graph (caller passes input to callee). A sink is reached unsanitised when a
    path source -> sink exists after removing every function that applies a sanitizer (a node cut, the
    minimum_node_cut idea). Z3 certifies the clean case: reachability as Booleans, sanitizers block,
    sink asserted reached; UNSAT is a proof that no unsanitised path exists in this graph."""
    sources = {f for f, fs in facts.items() if any(x["kind"] == "source" for x in fs)}
    # Trust boundary: a remote source is input from a visitor (request, URL, message); an operator source is the
    # command line of whoever runs the tool. JS sources are always remote. Operator-only flows are reported low.
    remote = {f for f, fs in facts.items() if any(x["kind"] == "source" and x.get("trust", "remote") == "remote" for x in fs)}
    sinks = {f: [x for x in fs if x["kind"] == "sink" and not x["literal"]] for f, fs in facts.items()}
    sinks = {f: v for f, v in sinks.items() if v}
    sanit = {f for f, fs in facts.items() if any(x["kind"] == "sanitizer" for x in fs)}
    G = call_graph.copy()
    G.add_nodes_from(set(facts))
    flows, proofs = [], []
    for k, ks in sinks.items():
        blocked = sanit - {k}
        H = G.subgraph([n for n in G if n not in blocked or n in sources])
        reach = [s for s in sources if s in H and k in H and (s == k or nx.has_path(H, s, k))]
        # Z3: reach(s)=True for sources not themselves sanitising; reach(v) <- reach(u) on edges whose u is not a sanitizer.
        nodes = list(nx.ancestors(G, k) | {k})
        idx = {n: i for i, n in enumerate(nodes)}
        R = [z3.Bool(f"r{i}") for i in range(len(nodes))]
        sol = z3.Solver()
        for n in nodes:
            preds = [R[idx[u]] for u in G.predecessors(n) if u in idx and u not in blocked]
            base = z3.BoolVal(n in sources and (n not in blocked or n == k))
            sol.add(R[idx[n]] == z3.Or(base, *preds) if preds else R[idx[n]] == base)
        sol.add(R[idx[k]])
        verdict = str(sol.check())
        if verdict == "sat" and reach:
            s0 = min(reach, key=lambda s: 0 if s == k else nx.shortest_path_length(H, s, k))
            path = [k] if s0 == k else nx.shortest_path(H, s0, k)
            from_remote = [s for s in reach if s in remote]
            if from_remote:
                s0 = min(from_remote, key=lambda s: 0 if s == k else nx.shortest_path_length(H, s, k))
                path = [k] if s0 == k else nx.shortest_path(H, s0, k)
            for x in ks:
                kind, _, api = x["what"].partition(":")
                cwe = x.get("cwe") or {"dom-html": "CWE-79", "code": "CWE-94", "navigation": "CWE-601"}.get(kind, "CWE-20")
                if not from_remote:
                    sev, fid, who = "low", "operator-input-flow", "the operator's own command line"
                elif kind == "command-argv":
                    sev, fid, who = "low", "unsanitised-flow", "visitor input"
                else:
                    sev, fid, who = ("high" if kind in ("command-shell", "code", "dom-html") else "medium"), "unsanitised-flow", "visitor input"
                flows.append(finding(fid, "A05", cwe, sev, "witness-path", f"{k}:{x['line']}",
                                     f"{x['what']} reachable from {who} with no sanitizer on the path", witness=path))
        proofs.append({"sink_fn": k, "z3": verdict, "sources_reaching": len(reach)})
    return {"sources": len(sources), "sink_functions": len(sinks), "sanitizer_functions": len(sanit),
            "flows": flows, "certificates": proofs,
            "proved_clean": sum(1 for p in proofs if p["z3"] == "unsat"), "with_witness": sum(1 for p in proofs if p["z3"] == "sat")}


def local_findings(facts: dict[str, list[dict]]) -> list[dict]:
    m = {"weak-crypto": ("A04", "medium"), "tls-off": ("A04", "high"), "temp-race": ("A02", "low"),
         "debug-on": ("A02", "high"), "swallow": ("A10", "low"), "secret": ("A04", "high")}
    out = []
    for fn, fs in facts.items():
        for x in fs:
            if x["kind"] in m:
                o, sev = m[x["kind"]]
                out.append(finding(x["kind"], o, x["cwe"], sev, "pattern", f"{fn}:{x['line']}",
                                   x["what"] + (f" (fingerprint {x['fingerprint']})" if x.get("fingerprint") else "")))
    return out


# ---------------------------------------------------------------- web surface
UA = "Mozilla/5.0 (elara-codegraph security layer; own-site header check)"


def fetch_headers(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return {"status": r.status, "headers": {k.lower(): v for k, v in r.headers.items()},
                    "set_cookie": r.headers.get_all("Set-Cookie") or []}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "headers": {k.lower(): v for k, v in e.headers.items()}, "set_cookie": e.headers.get_all("Set-Cookie") or []}


def csp_parse(v: str) -> dict:
    out = {}
    for part in v.split(";"):
        bits = part.strip().split()
        if bits:
            out[bits[0].lower()] = bits[1:]
    return out


def audit_headers(url: str, h: dict, cookies: list[str]) -> list[dict]:
    """WSTG configuration tests: HSTS, CSP, additional browser security controls; cookies."""
    f = []
    add = lambda fid, o, cwe, sev, d: f.append(finding(fid, o, cwe, sev, "live-response", url, d))  # noqa: E731
    hsts = h.get("strict-transport-security", "")
    m = re.search(r"max-age=(\d+)", hsts)
    if not hsts:
        add("hsts-missing", "A02", "CWE-319", "high", "no Strict-Transport-Security")
    elif not m or int(m.group(1)) < 31536000:
        add("hsts-short", "A02", "CWE-319", "medium", f"max-age below one year: {hsts}")
    elif "includesubdomains" not in hsts.lower():
        add("hsts-no-subdomains", "A02", "CWE-319", "low", "HSTS without includeSubDomains")
    csp_v = h.get("content-security-policy")
    if not csp_v:
        ro = h.get("content-security-policy-report-only")
        add("csp-missing" if not ro else "csp-report-only", "A02", "CWE-1021", "high" if not ro else "medium",
            "no enforced Content-Security-Policy header" + (" (report-only present)" if ro else ""))
        frame_ok = False
    else:
        c = csp_parse(csp_v)
        src = c.get("script-src") or c.get("default-src") or []
        if "'unsafe-inline'" in src and not any(s.startswith(("'nonce-", "'sha256-", "'sha384-", "'sha512-")) for s in src):
            add("csp-unsafe-inline", "A05", "CWE-79", "medium", "script-src allows 'unsafe-inline' with no nonce or hash")
        if "'unsafe-eval'" in src:
            add("csp-unsafe-eval", "A05", "CWE-95", "medium", "script-src allows 'unsafe-eval'")
        if any(s in ("*", "https:", "http:", "data:") for s in src):
            add("csp-wide-source", "A05", "CWE-79", "medium", "script-src allows a scheme or wildcard source")
        if c.get("object-src") != ["'none'"] and "default-src" not in c:
            add("csp-object-src", "A02", "CWE-1021", "low", "object-src is not 'none'")
        if "base-uri" not in c:
            add("csp-base-uri", "A02", "CWE-1021", "low", "no base-uri directive")
        frame_ok = "frame-ancestors" in c
    if not frame_ok and "x-frame-options" not in h:
        add("framing-allowed", "A02", "CWE-1021", "medium", "no frame-ancestors and no X-Frame-Options (clickjacking)")
    if h.get("x-content-type-options", "").lower() != "nosniff":
        add("nosniff-missing", "A02", "CWE-693", "low", "X-Content-Type-Options is not nosniff")
    if "referrer-policy" not in h:
        add("referrer-policy-missing", "A02", "CWE-200", "low", "no Referrer-Policy")
    if "permissions-policy" not in h:
        add("permissions-policy-missing", "A02", "CWE-693", "low", "no Permissions-Policy")
    if "cross-origin-opener-policy" not in h:
        add("coop-missing", "A02", "CWE-693", "low", "no Cross-Origin-Opener-Policy")
    if "x-xss-protection" in h and h["x-xss-protection"].strip() not in ("0",):
        add("x-xss-protection-deprecated", "A02", "CWE-693", "low", f"deprecated X-XSS-Protection: {h['x-xss-protection']}")
    for k in ("server", "x-powered-by", "x-aspnet-version"):
        if k in h and re.search(r"\d", h[k]):
            add("version-disclosure", "A02", "CWE-200", "low", f"{k}: {h[k]}")
    for ck in cookies:
        low = ck.lower()
        name = ck.split("=", 1)[0]
        miss = [a for a in ("secure", "httponly", "samesite") if a not in low]
        if miss:
            add("cookie-flags", "A07", "CWE-614" if "secure" in miss else "CWE-1004", "medium", f"cookie {name} missing {', '.join(miss)}")
    return f


_TAG = re.compile(r"<(script|link)\b([^>]*)>", re.I)
_ATTR = re.compile(r"""(\w[\w-]*)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""")


def audit_html(page: str, html: str, site_origin: str) -> tuple[list[dict], set[str]]:
    """Third-party scripts/styles without SRI (A08 / CWE-353, CWE-829), mixed content, inline handlers, CSP meta."""
    f, origins = [], set()
    for m in _TAG.finditer(html):
        tag = m.group(1).lower()
        attrs = {a.group(1).lower(): (a.group(3) or a.group(4) or a.group(5) or "") for a in _ATTR.finditer(m.group(2))}
        url = attrs.get("src") if tag == "script" else attrs.get("href") if "stylesheet" in attrs.get("rel", "").lower() else None
        if not url:
            continue
        if url.startswith("http://"):
            f.append(finding("mixed-content", "A04", "CWE-319", "high", "static-html", page, f"{tag} over http: {url}"))
        if url.startswith(("https://", "//")):
            origin = re.match(r"(?:https?:)?//([^/]+)", url).group(1).lower()
            if origin != site_origin:
                origins.add(origin)
                if "integrity" not in attrs:
                    f.append(finding("sri-missing", "A08", "CWE-353", "medium", "static-html", page, f"third-party {tag} without integrity: {url}"))
    handlers = len(re.findall(r"\son(click|load|error|submit|change|input|mouseover)\s*=", html, re.I))
    if handlers:
        f.append(finding("inline-handlers", "A05", "CWE-79", "low", "static-html", page, f"{handlers} inline event handler attribute(s): they force 'unsafe-inline' or hashes in CSP"))
    if re.search(r"<meta[^>]+http-equiv=[\"']?content-security-policy", html, re.I):
        f.append(finding("csp-in-meta", "A02", "CWE-1021", "low", "static-html", page, "CSP delivered in <meta>: frame-ancestors, sandbox and report-to are ignored there"))
    return f, origins


def osv_query(ecosystem: str, name: str, version: str) -> dict:
    """OSV.dev advisory lookup (package name + version only; no project data leaves the machine)."""
    body = json.dumps({"package": {"ecosystem": ecosystem, "name": name}, "version": version}).encode()
    req = urllib.request.Request("https://api.osv.dev/v1/query", data=body, headers={"Content-Type": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def vendor_inventory(vendor_dir: Path) -> list[dict]:
    """Name and version from each vendored file's banner comment; a file with no version is itself a finding
    (A03: an unversioned dependency cannot be checked against advisories)."""
    out = []
    if not vendor_dir.is_dir():
        return out
    for f in sorted(vendor_dir.rglob("*")):
        if not f.is_file() or f.suffix not in (".js", ".css"):
            continue
        head = f.read_text(encoding="utf-8", errors="replace")[:600]
        m = re.search(r"([A-Za-z][\w.\-]*?)\s*(?:v|version\s*)?(\d+\.\d+\.\d+)", head)
        name_m = re.match(r"([a-z][a-z0-9\-]*?)(?:[.\-]v?\d|\.min|\.js|\.css)", f.name.lower())
        rel = f.relative_to(vendor_dir).parts
        path_ver = next((x for x in rel if re.fullmatch(r"v?\d+\.\d+\.\d+", x)), None)
        pkg = rel[0].lower() if len(rel) > 1 else (name_m.group(1) if name_m else f.stem.lower())
        out.append({"file": str(f), "name_guess": pkg, "version": (m.group(2) if m else None) or (path_ver.lstrip("v") if path_ver else None),
                    "sha256_10": hashlib.sha256(f.read_bytes()).hexdigest()[:10]})
    return out


def coverage(findings: list[dict], checked: dict[str, list[str]]) -> dict:
    """Per OWASP 2025 category: which checks ran, how many findings, or why it needs a running system."""
    needs_runtime = {"A01": "access rules live in the running service and its configuration; a call graph shows routes, not who may call them",
                     "A06": "design flaws need a threat model of the product, not a pattern",
                     "A07": "login and session flows need the running service; only cookie flags are checked here",
                     "A09": "alerting is a property of the running system and its monitoring, not of the code graph"}
    by = defaultdict(int)
    for x in findings:
        by[x["owasp"]] += 1
    return {k: {"name": v, "checks": checked.get(k, []), "findings": by.get(k, 0),
                "status": ("needs_runtime" if not checked.get(k) else "partial_static") if k in needs_runtime else ("checked" if checked.get(k) else "not_checked"),
                "why": needs_runtime.get(k)} for k, v in OWASP_2025.items()}


CHECKS = {
    "A02": ["HSTS", "CSP present/enforced/quality", "framing", "nosniff", "Referrer-Policy", "Permissions-Policy", "COOP",
            "X-XSS-Protection deprecated", "version disclosure", "debug=True", "CSP in meta", "security.txt (RFC 9116)"],
    "A03": ["vendored library inventory + OSV advisories", "third-party origin graph"],
    "A04": ["secrets in source (7 patterns + assigned literals)", "md5/sha1 for security", "verify=False", "mixed content"],
    "A05": ["source->sink taint on the call graph with Z3 certificate (command, code, deserialise, SSRF, path, DOM HTML, navigation)",
            "CSP unsafe-inline/unsafe-eval/wildcard", "inline event handlers"],
    "A07": ["cookie Secure/HttpOnly/SameSite"],
    "A08": ["SRI on third-party scripts and styles", "pickle/marshal/yaml.load deserialisation"],
    "A09": [],
    "A10": ["broad except with pass/continue (CWE-390)"],
}
