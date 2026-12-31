# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/fixtures/connected_dag.py
# Purpose:   Self-test fixture: a connected, acyclic calling layer.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.

def a(x):
    return b(x)

def b(x):
    return x + 1

def run():
    return a(1)
