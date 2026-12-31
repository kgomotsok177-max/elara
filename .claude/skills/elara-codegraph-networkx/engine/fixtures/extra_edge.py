# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/fixtures/extra_edge.py
# Purpose:   Self-test fixture: a calling layer with one edge above its transitive reduction.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.

def a(x):
    y = b(x)
    return c(y)

def b(x):
    return c(x)

def c(x):
    return x

def run():
    return a(1)
