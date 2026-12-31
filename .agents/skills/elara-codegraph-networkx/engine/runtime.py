# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/runtime.py
# Purpose:   Optional runtime layer: trace a fixture's run() into the NetworkX graph.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.
"""Optional runtime layer: sys.settrace of a fixture's run() into NetworkX."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path
from typing import Any

import networkx as nx


def trace_run(path: Path, g: nx.MultiDiGraph) -> dict[str, Any]:
    events: list[tuple[str, str]] = []
    stack: list[str] = []

    def _tracer(frame, event, _arg):
        name = frame.f_code.co_name
        if event == "call":
            caller = stack[-1] if stack else "runtime::root"
            events.append((caller, name))
            stack.append(name)
        elif event == "return" and stack:
            stack.pop()
        return _tracer

    ns: dict[str, Any] = {}
    sys.settrace(_tracer)
    try:
        ns = runpy.run_path(str(path), run_name="__trace__")
        fn = ns.get("run")
        if callable(fn):
            fn()
    finally:
        sys.settrace(None)

    counts: dict[tuple[str, str], int] = {}
    for a, b in events:
        counts[(a, b)] = counts.get((a, b), 0) + 1
        src = f"runtime::{a}"
        dst = f"runtime::{b}"
        if src not in g:
            g.add_node(src, kind="runtime", name=a, layers=["cfg"])
        if dst not in g:
            g.add_node(dst, kind="runtime", name=b, layers=["cfg"])
        g.add_edge(src, dst, layer="cfg", kind="trace", count=counts[(a, b)])

    names = sorted({n for pair in counts for n in pair})
    idx = {n: i for i, n in enumerate(names)}
    n = len(names)
    p1 = [[0] * n for _ in range(n)]
    for (a, b), c in counts.items():
        p1[idx[a]][idx[b]] += c
    p2 = [[0] * n for _ in range(n)]
    for i in range(n):
        for k in range(n):
            for j in range(n):
                p2[i][j] += p1[i][k] * p1[k][j]
    return {"events": len(events), "p1": p1, "p2": p2, "names": names}
