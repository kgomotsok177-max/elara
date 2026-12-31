# Project:   Elara Send
# Owner:     ELARA-CORTEX, Mathematical Infrastructure for Complex Systems,
#            Institute for Decision Systems & Number Theory
# Module:    plugins/elara-lro/skills/elara-codegraph-networkx/engine/kernel.py
# Purpose:   Three-node calling-layer kernel locked by kernel_spec.json for LRO verification.
# Copyright: © 2026 ELARA-CORTEX. All rights reserved.
"""3-node calling-layer kernel.

Specified by kernel_spec.json. Straight-line integer predicates only (no lists,
no loops) so /elara-LRO-Math-verification can encode the body. NetworkX is not
imported here: that is a gateway of the full engine, not of this lock.
"""


def certify(
    c01: int,
    c02: int,
    c10: int,
    c12: int,
    c20: int,
    c21: int,
    e0: int,
    e1: int,
    e2: int,
    n00: int,
    n01: int,
    n02: int,
    n10: int,
    n11: int,
    n12: int,
    n20: int,
    n21: int,
    n22: int,
    w01: int,
    w02: int,
    w10: int,
    w12: int,
    w20: int,
    w21: int,
) -> int:
    # No orphans: every node is an entry or has a call-layer in-edge.
    covered0 = 1 if (e0 == 1 or c10 == 1 or c20 == 1) else 0
    covered1 = 1 if (e1 == 1 or c01 == 1 or c21 == 1) else 0
    covered2 = 1 if (e2 == 1 or c02 == 1 or c12 == 1) else 0
    no_orphan = 1 if (covered0 == 1 and covered1 == 1 and covered2 == 1) else 0

    # Call-layer cycles of length 2 or 3. CFG loops are not represented here.
    two_cycle = 1 if (
        (c01 == 1 and c10 == 1)
        or (c12 == 1 and c21 == 1)
        or (c20 == 1 and c02 == 1)
    ) else 0
    three_cycle = 1 if (
        (c01 == 1 and c12 == 1 and c20 == 1)
        or (c02 == 1 and c21 == 1 and c10 == 1)
    ) else 0
    acyclic = 1 if (two_cycle == 0 and three_cycle == 0) else 0

    # Integer CFG kernel: nonnegative (pre) and positive row mass.
    d0 = n00 + n01 + n02
    d1 = n10 + n11 + n12
    d2 = n20 + n21 + n22
    stochastic = 1 if (d0 >= 1 and d1 >= 1 and d2 >= 1) else 0

    # Source 0 must be an entry; sink 2 must be reachable on a forward path.
    has_direct = c02
    has_via1 = 1 if (c01 == 1 and c12 == 1) else 0
    reaches_sink = 1 if (has_direct == 1 or has_via1 == 1) else 0
    source_ok = e0

    # No reverse call edges on a minimum forward covering.
    forward_only = 1 if (c10 == 0 and c20 == 0 and c21 == 0) else 0

    actual = (
        c01 * w01
        + c02 * w02
        + c10 * w10
        + c12 * w12
        + c20 * w20
        + c21 * w21
    )
    if has_direct == 1 and has_via1 == 1:
        minc = w02 if w02 <= (w01 + w12) else (w01 + w12)
    elif has_direct == 1:
        minc = w02
    elif has_via1 == 1:
        minc = w01 + w12
    else:
        minc = 0
    is_min = 1 if (reaches_sink == 1 and actual == minc) else 0

    if (
        no_orphan == 1
        and acyclic == 1
        and stochastic == 1
        and source_ok == 1
        and reaches_sink == 1
        and forward_only == 1
        and is_min == 1
    ):
        return 1
    return 0
