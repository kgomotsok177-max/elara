# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/fixtures/orphan.py
# Purpose:   Self-test fixture: a calling layer with one unreachable function.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.

def a(x):
    return x

def lonely(x):
    return x

def run():
    return a(1)
