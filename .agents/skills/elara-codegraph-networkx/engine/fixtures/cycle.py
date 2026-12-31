# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/fixtures/cycle.py
# Purpose:   Self-test fixture: a calling layer with a two-function cycle.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.

def a(x):
    return b(x)

def b(x):
    return a(x)

def run():
    return a(1)
