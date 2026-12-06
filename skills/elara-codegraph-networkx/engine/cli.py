#!/usr/bin/env python3
"""elara-codegraph-networkx CLI. Parse → NetworkX → Z3. Self-test. Bake JSON."""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from ast_parse import walk_cone, parse_file, FunctionIR  # noqa: E402
from graph_build import build, serialise, layer_view, call_functions  # noqa: E402
from proofs import run_proofs, prove_empirical_ck  # noqa: E402
from kernel import certify  # noqa: E402


def layout_layer(g, layer: str, limit: int = 80) -> dict:
    h = layer_view(g, layer)
    nodes = list(h.nodes())[:limit]
    h = h.subgraph(nodes).copy()
    try:
        import networkx as nx

        pos = nx.spring_layout(h, seed=7, k=1.1)
    except Exception:
        pos = {n: (i, 0) for i, n in enumerate(nodes)}
    out_nodes = []
    for n in nodes:
        x, y = pos[n]
        d = h.nodes[n]
        out_nodes.append(
            {
                "id": n,
                "label": d.get("name", n.split("::")[-1])[:48],
                "kind": d.get("kind", layer),
                "x": round(float(x), 4),
                "y": round(float(y), 4),
                "weight": d.get("weight", 1),
                "is_entry": bool(d.get("is_entry")),
            }
        )
    edges = []
    for u, v, d in h.edges(data=True):
        if u in h and v in h:
            edges.append(
                {
                    "source": u,
                    "target": v,
                    "kind": d.get("kind", layer),
                    "weight": d.get("weight", 1),
                }
            )
    return {"nodes": out_nodes, "edges": edges}


def analyse(root: Path, runtime: Path | None = None) -> dict:
    fns = walk_cone(root)
    g = build(fns)
    runtime_info = None
    if runtime:
        from runtime import trace_run

        runtime_info = trace_run(runtime, g)
    proofs = run_proofs(g)
    if runtime_info and runtime_info.get("p1"):
        proofs["empirical_ck"] = prove_empirical_ck(runtime_info["p1"], runtime_info["p2"])
    h = call_functions(g)
    payload = {
        "root": str(root),
        "functions": len(fns),
        "languages": sorted({f.lang for f in fns}),
        "proofs": proofs,
        "layers": {
            "ast": layout_layer(g, "ast"),
            "call": layout_layer(g, "call"),
            "dataflow": layout_layer(g, "dataflow"),
            "cfg": layout_layer(g, "cfg"),
        },
        "call_preview": [
            {
                "id": n,
                "name": d.get("name"),
                "weight": d.get("weight"),
                "is_entry": d.get("is_entry"),
                "degree": h.degree(n),
            }
            for n, d in list(h.nodes(data=True))[:40]
        ],
        "graph": {"node_count": g.number_of_nodes(), "edge_count": g.number_of_edges()},
        "runtime": runtime_info,
        "doctrine": {
            "hundred_gbps": "TARGET, not measured",
            "cfd_480k": "not a compression ratio",
            "call_cycles": "fail",
            "cfg_cycles": "Markov kernel, allowed",
            "weight": "cpu + 80*io + mem",
            "ck": "time-homogeneous integer stochastic kernel ⇒ Chapman-Kolmogorov by associativity",
        },
    }
    return payload


def _write_fixture(path: Path, source: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def self_test() -> int:
    tmp = HERE / "fixtures"
    tmp.mkdir(exist_ok=True)
    dag = tmp / "connected_dag.py"
    orphan = tmp / "orphan.py"
    cycle = tmp / "cycle.py"
    extra = tmp / "extra_edge.py"
    _write_fixture(
        dag,
        '''
def a(x):
    return b(x)

def b(x):
    return x + 1

def run():
    return a(1)
''',
    )
    _write_fixture(
        orphan,
        '''
def a(x):
    return x

def lonely(x):
    return x

def run():
    return a(1)
''',
    )
    _write_fixture(
        cycle,
        '''
def a(x):
    return b(x)

def b(x):
    return a(x)

def run():
    return a(1)
''',
    )
    _write_fixture(
        extra,
        '''
def a(x):
    y = b(x)
    return c(y)

def b(x):
    return c(x)

def c(x):
    return x

def run():
    return a(1)
''',
    )

    r_dag = _analyse_files([dag])
    r_or = _analyse_files([orphan])
    r_cy = _analyse_files([cycle])
    r_ex = _analyse_files([extra])

    checks = []

    def expect(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    expect("dag.complete", r_dag["proofs"]["complete"], json.dumps(r_dag["proofs"]["lro_minimum"]))
    expect("dag.acyclic", r_dag["proofs"]["call_dag"]["ok"])
    expect("orphan.fails", not r_or["proofs"]["orphans"]["ok"], str(r_or["proofs"]["orphans"]))
    expect("cycle.fails", not r_cy["proofs"]["call_dag"]["ok"], str(r_cy["proofs"]["call_dag"]))
    expect("extra.excess", not r_ex["proofs"]["lro_minimum"]["ok"], str(r_ex["proofs"]["lro_minimum"]))

    k_ok = certify(1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 2, 9, 0, 2, 0, 0)
    k_bad = certify(1, 1, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 2, 9, 0, 2, 0, 0)
    expect("kernel.min_path", k_ok == 1, str(k_ok))
    expect("kernel.extra_direct_fails", k_bad == 0, str(k_bad))

    failed = [c for c in checks if not c[1]]
    print(json.dumps({"self_test": "PASS" if not failed else "FAIL", "checks": checks}, indent=2))
    return 0 if not failed else 1


def _analyse_files(files: list[Path]) -> dict:
    fns: list[FunctionIR] = []
    for p in files:
        fns.extend(parse_file(p))
    g = build(fns)
    proofs = run_proofs(g)
    return {
        "functions": len(fns),
        "proofs": proofs,
        "graph": {"node_count": g.number_of_nodes(), "edge_count": g.number_of_edges()},
    }


def main() -> int:
    ap = argparse.ArgumentParser(prog="elara-codegraph-networkx")
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--runtime", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    try:
        payload = analyse(Path(a.root).resolve(), runtime=a.runtime)
    except Exception as e:
        print(json.dumps({"error": str(e), "trace": traceback.format_exc()}), file=sys.stderr)
        return 2
    text = json.dumps(payload, indent=2)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    print(text if not a.out else json.dumps({
        "out": str(a.out),
        "complete": payload["proofs"]["complete"],
        "functions": payload["functions"],
        "call_dag": payload["proofs"]["call_dag"]["ok"],
        "orphans": payload["proofs"]["orphans"]["ok"],
        "connected_weak": payload["proofs"]["connected_weak"]["ok"],
        "markov": payload["proofs"]["markov_cfg"]["ok"],
        "lro_min": payload["proofs"]["lro_minimum"]["ok"],
        "excess": payload["proofs"]["lro_minimum"].get("excess"),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
