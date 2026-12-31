"""Port FunctionIR into a NetworkX MultiDiGraph with four layers."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

import networkx as nx

from ast_parse import FunctionIR

LAYERS = ("ast", "call", "dataflow", "cfg")


def lro_weight(fn: FunctionIR) -> int:
    """Send-shaped integer cost: cpu + 80*io + mem. 100 GB/s is TARGET, unused here."""
    cpu = max(1, fn.stmt_count)
    mem = max(1, fn.locals)
    io = fn.io_ops
    return cpu + 80 * io + mem


def rapidity_pair(fn: FunctionIR) -> tuple[int, int]:
    """n = cpu, d = mem + io (resources). Compare with nL*dR - nR*dL."""
    n = max(1, fn.stmt_count)
    d = max(1, fn.locals + fn.io_ops)
    return n, d


def build(functions: list[FunctionIR]) -> nx.MultiDiGraph:
    g: nx.MultiDiGraph = nx.MultiDiGraph()
    by_name: dict[str, list[str]] = defaultdict(list)
    for fn in functions:
        by_name[fn.name].append(fn.id)
        g.add_node(
            fn.id,
            kind="function",
            name=fn.name,
            lang=fn.lang,
            path=fn.path,
            lineno=fn.lineno,
            stmt_count=fn.stmt_count,
            locals=fn.locals,
            io_ops=fn.io_ops,
            weight=lro_weight(fn),
            rapidity_n=rapidity_pair(fn)[0],
            rapidity_d=rapidity_pair(fn)[1],
            is_entry=fn.is_entry,
            layers=["ast", "call"],
        )
        file_id = f"file::{fn.path}"
        if file_id not in g:
            g.add_node(file_id, kind="file", name=fn.path, layers=["ast"])
        g.add_edge(file_id, fn.id, layer="ast", kind="contains")

        for i, (u, v, k) in enumerate(fn.cfg):
            a = f"{fn.id}::cfg::{u}"
            b = f"{fn.id}::cfg::{v}"
            g.add_node(
                a,
                kind="cfg",
                name=u,
                parent=fn.id,
                layers=["cfg"],
            )
            g.add_node(
                b,
                kind="cfg",
                name=v,
                parent=fn.id,
                layers=["cfg"],
            )
            g.add_edge(a, b, layer="cfg", kind=k, count=1, index=i)

        for nm in fn.reads:
            nid = f"{fn.id}::name::{nm}"
            g.add_node(nid, kind="name", name=nm, parent=fn.id, layers=["dataflow"])
            g.add_edge(nid, fn.id, layer="dataflow", kind="read")
        for nm in fn.writes:
            nid = f"{fn.id}::name::{nm}"
            g.add_node(nid, kind="name", name=nm, parent=fn.id, layers=["dataflow"])
            g.add_edge(fn.id, nid, layer="dataflow", kind="write")

    for fn in functions:
        for cn in fn.calls:
            short = cn.split(".")[-1]
            targets = by_name.get(short, [])
            same_file = [
                tid
                for tid in targets
                if tid.startswith(fn.path + "::") or fn.path in tid
            ]
            if short in {"new", "default", "clone", "get", "put", "collect", "push", "len"}:
                targets = []
            elif same_file:
                targets = same_file if len(same_file) == 1 else []
            elif len(targets) != 1:
                targets = []
            if not targets:
                ext = f"external::{short}"
                if ext not in g:
                    g.add_node(
                        ext,
                        kind="external",
                        name=short,
                        layers=["call"],
                        is_entry=False,
                        weight=1,
                        stmt_count=1,
                        locals=1,
                        io_ops=0,
                    )
                g.add_edge(
                    fn.id,
                    ext,
                    layer="call",
                    kind="call",
                    callee=short,
                    resolved=False,
                    weight=1,
                )
                continue
            for tid in targets:
                cal = g.nodes[tid]
                g.add_edge(
                    fn.id,
                    tid,
                    layer="call",
                    kind="call",
                    callee=short,
                    resolved=True,
                    weight=int(cal.get("weight", 1)),
                )
    return g


def layer_view(g: nx.MultiDiGraph, layer: str) -> nx.DiGraph:
    h = nx.DiGraph()
    for u, v, data in g.edges(data=True):
        if data.get("layer") == layer:
            h.add_edge(u, v, **data)
            h.nodes[u].update(g.nodes[u])
            h.nodes[v].update(g.nodes[v])
    for n, data in g.nodes(data=True):
        if layer in (data.get("layers") or []) and n not in h:
            h.add_node(n, **data)
    return h


def call_functions(g: nx.MultiDiGraph) -> nx.DiGraph:
    h = nx.DiGraph()
    for n, data in g.nodes(data=True):
        if data.get("kind") in {"function", "external"}:
            h.add_node(n, **data)
    for u, v, data in g.edges(data=True):
        if data.get("layer") == "call" and u in h and v in h:
            if h.has_edge(u, v):
                h[u][v]["weight"] = min(h[u][v].get("weight", 1), data.get("weight", 1))
            else:
                h.add_edge(u, v, **data)
    return h


def cfg_counts(g: nx.MultiDiGraph) -> tuple[list[str], list[list[int]]]:
    nodes = [n for n, d in g.nodes(data=True) if d.get("kind") == "cfg"]
    nodes.sort()
    idx = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    mat = [[0] * n for _ in range(n)]
    for u, v, data in g.edges(data=True):
        if data.get("layer") == "cfg" and u in idx and v in idx:
            mat[idx[u]][idx[v]] += int(data.get("count", 1))
    for i, name in enumerate(nodes):
        if sum(mat[i]) == 0:
            # Terminal CFG state: absorbing, P(i,i)=1.
            mat[i][i] = 1
    return nodes, mat


def serialise(g: nx.MultiDiGraph) -> dict[str, Any]:
    nodes = []
    for n, d in g.nodes(data=True):
        row = {"id": n, **{k: v for k, v in d.items() if k != "layers"}}
        row["layers"] = list(d.get("layers") or [])
        nodes.append(row)
    edges = []
    for u, v, d in g.edges(data=True):
        edges.append({"source": u, "target": v, **d})
    return {"nodes": nodes, "edges": edges}
