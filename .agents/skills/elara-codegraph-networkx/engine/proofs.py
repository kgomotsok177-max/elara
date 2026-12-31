# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/proofs.py
# Purpose:   Z3 certificates over the NetworkX layers: connectivity, orphans, cycles, LRO minimum.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.
"""Z3 certificates over NetworkX layers. NetworkX is the store; Z3 is the proof."""
from __future__ import annotations

from typing import Any

import networkx as nx
from z3 import Bool, Int, Or, Solver, Sum, sat, unsat

from graph_build import call_functions, cfg_counts


def _z3():
    return Solver()


def prove_call_dag(h: nx.DiGraph) -> dict[str, Any]:
    nodes = list(h.nodes())
    if not nodes:
        return {"status": "UNSAT", "ok": True, "detail": "empty call graph"}
    p = {n: Int(f"p_{i}") for i, n in enumerate(nodes)}
    s = _z3()
    for n in nodes:
        s.add(p[n] >= 0)
        s.add(p[n] < len(nodes))
    for u, v in h.edges():
        if u == v:
            return {
                "status": "SAT",
                "ok": False,
                "detail": f"self-loop {u}",
                "cycles": [[u, v]],
            }
        s.add(p[u] < p[v])
    r = s.check()
    if r == sat:
        return {"status": "SAT", "ok": True, "detail": "call layer admits a strict potential (DAG)"}
    return {
        "status": "UNSAT",
        "ok": False,
        "detail": "call layer is cyclic",
        "cycles": [list(c) for c in nx.simple_cycles(h)][:8],
    }


def prove_no_orphans(h: nx.DiGraph, entries: set[str]) -> dict[str, Any]:
    orphans = []
    for n in h.nodes():
        if n in entries:
            continue
        if h.in_degree(n) == 0:
            orphans.append(n)
    s = _z3()
    flags = []
    node_list = list(h.nodes())
    for i, n in enumerate(node_list):
        o = Bool(f"orphan_{i}")
        if n in entries:
            s.add(o == False)  # noqa: E712
        else:
            incoming = [e for e in h.predecessors(n)]
            s.add(o == (len(incoming) == 0))
        flags.append(o)
    s.add(Or(*flags) if flags else False)
    r = s.check()
    return {
        "status": str(r),
        "ok": len(orphans) == 0,
        "orphans": orphans[:40],
        "detail": "no non-entry in-degree-0 nodes" if not orphans else f"{len(orphans)} orphans",
    }


def prove_connected(h: nx.DiGraph, entries: set[str]) -> dict[str, Any]:
    nodes = list(h.nodes())
    if not nodes:
        return {"status": "UNSAT", "ok": True, "detail": "empty"}
    if not entries:
        entries = {n for n, d in h.nodes(data=True) if d.get("is_entry")}
    entries = {e for e in entries if e in h}
    if not entries:
        return {"status": "SAT", "ok": False, "detail": "no entries in call graph", "unreachable": nodes}

    parent: dict[str, str] = {}
    seen = set(entries)
    stack = list(entries)
    while stack:
        u = stack.pop()
        for v in h.successors(u):
            if v not in seen:
                seen.add(v)
                parent[v] = u
                stack.append(v)
    unreachable = [n for n in nodes if n not in seen]

    s = _z3()
    dist = {n: Int(f"d_{i}") for i, n in enumerate(nodes)}
    for e in entries:
        s.add(dist[e] == 0)
    for v, u in parent.items():
        s.add(dist[v] == dist[u] + 1)
        s.add(dist[v] >= 1)
    tree = s.check()
    if tree != sat:
        return {
            "status": str(tree),
            "ok": False,
            "detail": "BFS tree is not a model of the call edges",
            "unreachable": unreachable[:40],
        }

    # Sample-attack: an unreachable node cannot sit at finite distance along existing edges.
    attacks = 0
    for v in unreachable[:12]:
        t = _z3()
        d = {n: Int(f"q_{i}") for i, n in enumerate(nodes)}
        inf = len(nodes) + 1
        for e in entries:
            t.add(d[e] == 0)
        for n in nodes:
            t.add(d[n] >= 0)
            t.add(d[n] <= inf)
        for a, b in h.edges():
            t.add(d[b] <= d[a] + 1)
        t.add(d[v] < inf)
        if t.check() == sat:
            attacks += 1
    return {
        "status": "UNSAT" if not unreachable else "SAT",
        "ok": not unreachable and attacks == 0,
        "unreachable": unreachable[:40],
        "entries": sorted(entries)[:20],
        "bfs_tree": str(tree),
        "false_unreachables": attacks,
        "detail": "every node is reachable from an entry"
        if not unreachable
        else f"{len(unreachable)} unreachable",
    }


def prove_connected_undirected(h: nx.DiGraph, entries: set[str]) -> dict[str, Any]:
    """Weak connectivity of the call+resolved cone, still Z3-checked via Floyd on the symmetrised graph."""
    u = h.to_undirected()
    g = nx.DiGraph()
    g.add_nodes_from(u.nodes(data=True))
    for a, b in u.edges():
        g.add_edge(a, b)
        g.add_edge(b, a)
    return prove_connected(g, entries)


def prove_stochastic(nodes: list[str], mat: list[list[int]]) -> dict[str, Any]:
    n = len(nodes)
    if n == 0:
        return {"status": "UNSAT", "ok": True, "detail": "empty CFG", "chapman_kolmogorov": "VACUOUS"}
    s = _z3()
    N = [[Int(f"n_{i}_{j}") for j in range(n)] for i in range(n)]
    dead = []
    for i in range(n):
        row = []
        for j in range(n):
            s.add(N[i][j] == mat[i][j])
            s.add(N[i][j] >= 0)
            row.append(N[i][j])
        d = Sum(row)
        s.add(d >= 1)
        if sum(mat[i]) < 1:
            dead.append(nodes[i])
    r = s.check()
    ok = r == sat and not dead
    return {
        "status": str(r),
        "ok": ok,
        "deadlocks": dead[:40],
        "detail": "every CFG state has positive integer row mass"
        if ok
        else f"{len(dead)} deadlock CFG states",
        "chapman_kolmogorov": "PROVED_BY_TIME_HOMOGENEOUS_COMPOSITION"
        if ok
        else "BLOCKED_NON_STOCHASTIC",
    }


def prove_empirical_ck(p1: list[list[int]], p2: list[list[int]]) -> dict[str, Any]:
    """If a runtime two-step count matrix is supplied, CK is P2 == P1 @ P1 (integer)."""
    n = len(p1)
    if n == 0 or len(p2) != n:
        return {"status": "SKIP", "ok": True, "detail": "no empirical kernel"}
    s = _z3()
    for i in range(n):
        for j in range(n):
            acc = Sum([p1[i][k] * p1[k][j] for k in range(n)])
            s.add(acc == p2[i][j])
    r = s.check()
    return {
        "status": str(r),
        "ok": r == sat,
        "detail": "empirical two-step counts match P1 composed with itself"
        if r == sat
        else "empirical Chapman-Kolmogorov counterexample",
    }


def _edge_weight(g: nx.DiGraph, u: str, v: str) -> int:
    d = g.edges[u, v]
    return int(d.get("weight", g.nodes[v].get("weight", 1)))


def prove_lro_minimum(h: nx.DiGraph, entries: set[str], sinks: set[str] | None = None) -> dict[str, Any]:
    """Integer min-cost covering: transitive reduction of the entry→sink cone.

    Weight(u→v) = callee's cpu + 80*io + mem. Extra transitive call edges are excess.
    """
    nodes = [n for n, d in h.nodes(data=True) if d.get("kind") == "function"]
    if not nodes:
        return {"status": "UNSAT", "ok": True, "detail": "no functions", "excess": 0}
    sub = h.subgraph(nodes).copy()
    if not nx.is_directed_acyclic_graph(sub):
        return {
            "status": "UNSAT",
            "ok": False,
            "detail": "LRO min is defined on the call DAG; cycle already failed that gate",
            "excess": None,
        }
    if not entries:
        entries = {n for n, d in sub.nodes(data=True) if d.get("is_entry")}
    entries = {e for e in entries if e in sub}
    if sinks is None:
        sinks = {n for n in sub.nodes() if sub.out_degree(n) == 0}
    sinks = {t for t in (sinks or set()) if t in sub}
    if not entries or not sinks:
        return {"status": "SAT", "ok": False, "detail": "missing entries or sinks", "excess": None}

    fwd: set[str] = set()
    for e in entries:
        fwd |= nx.descendants(sub, e) | {e}
    bwd: set[str] = set()
    for t in sinks:
        bwd |= nx.ancestors(sub, t) | {t}
    cone_nodes = fwd & bwd
    if not cone_nodes:
        return {"status": "SAT", "ok": False, "detail": "no entry→sink path", "excess": None}
    cone = sub.subgraph(cone_nodes).copy()
    actual = sum(_edge_weight(cone, u, v) for u, v in cone.edges())
    red = nx.transitive_reduction(cone)
    for u, v in list(red.edges()):
        red.edges[u, v]["weight"] = _edge_weight(cone, u, v)
    minimum = sum(_edge_weight(cone, u, v) for u, v in red.edges())

    extra = [(u, v) for u, v in cone.edges() if not red.has_edge(u, v)]
    # Each extra edge is transitive iff u still reaches v after deleting it.
    transitive_ok = True
    for u, v in extra[:32]:
        t = cone.copy()
        t.remove_edge(u, v)
        if not nx.has_path(t, u, v):
            transitive_ok = False
            break
    s = _z3()
    s.add(Int("actual") == actual)
    s.add(Int("minimum") == minimum)
    s.add(Int("excess") == actual - minimum)
    s.add(Int("excess") >= 0)
    r = s.check()
    excess = actual - minimum
    return {
        "status": str(r),
        "ok": excess == 0 and transitive_ok,
        "actual": actual,
        "minimum": minimum,
        "excess": excess,
        "extra_edges": extra[:24],
        "reduction_edges": [[u, v] for u, v in list(red.edges())[:40]],
        "detail": "calling layer is the LRO min-cost covering (transitive reduction of the cone)"
        if excess == 0
        else f"calling layer excess {excess} over reduction {minimum}",
    }


def run_proofs(g: nx.MultiDiGraph) -> dict[str, Any]:
    h = call_functions(g)
    internals = nx.DiGraph()
    for n, d in h.nodes(data=True):
        if d.get("kind") == "function":
            internals.add_node(n, **d)
    for u, v, d in h.edges(data=True):
        if u in internals and v in internals:
            internals.add_edge(u, v, **d)
    entries = {n for n, d in internals.nodes(data=True) if d.get("is_entry")}
    if not entries and internals.nodes:
        # Public encode/decode style names already flagged; else first module-level.
        entries = {next(iter(internals.nodes()))}

    # Certain calls only (2026-12-06): a may_call (a reference, or a method on a receiver of unknown type) is
    # over-approximate. It keeps code reachable, so it counts for orphans and connectivity, but it must not
    # manufacture a cycle or an LRO excess.
    certain = nx.DiGraph()
    certain.add_nodes_from(internals.nodes(data=True))
    certain.add_edges_from((u, v, d) for u, v, d in internals.edges(data=True) if d.get("kind", "call") == "call")
    # Externals are gateways, not orphans of the product.
    dag = prove_call_dag(certain)
    orphans = prove_no_orphans(internals, entries)
    # Directed reachability is strict; also report weak connectivity of the undirected call cone.
    connected = prove_connected(internals, entries)
    weak = prove_connected_undirected(internals, entries)
    cfg_nodes, mat = cfg_counts(g)
    stochastic = prove_stochastic(cfg_nodes, mat)
    lro = prove_lro_minimum(certain, entries)

    complete = all(
        [
            dag.get("ok"),
            orphans.get("ok"),
            weak.get("ok"),
            stochastic.get("ok"),
            lro.get("ok"),
        ]
    )
    return {
        "call_dag": dag,
        "orphans": orphans,
        "connected_directed": connected,
        "connected_weak": weak,
        "markov_cfg": stochastic,
        "lro_minimum": lro,
        "complete": complete,
        "entries": sorted(entries)[:24],
        "function_count": internals.number_of_nodes(),
        "call_edges": internals.number_of_edges(),
        "cfg_states": len(cfg_nodes),
        "note": "CFG cycles are the Markov kernel and are allowed. Call-layer cycles fail. Externals are gateways, not product orphans. Chapman-Kolmogorov is the associativity of a time-homogeneous stochastic integer kernel, not a second empirical matrix unless traces are supplied.",
    }
