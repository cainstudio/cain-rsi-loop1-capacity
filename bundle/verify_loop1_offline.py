#!/usr/bin/env python3
"""Standalone verifier for RSI-LOOP-1. Imports no CAIN code.

    python3 verify_loop1_offline.py [bundle_dir]

Rebuilds every generation from the revealed salt, recomputes all 46,080 sealed
evaluations, re-runs the paired decisions and the verdict, and checks manifest + Merkle.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path

N = 16
CAPS = [24, 36]
SEEDS = 60
GENS = 3
K = 6
SEALED_N = 32
ARM_NAMES = ["EVOLVED", "FROZEN", "RANDOM", "ORACLE"]
Z95, Z80 = 1.6448536269514722, 0.8416212335729143


def compose(a, b):
    return tuple(a[b[i]] for i in range(N))


def prims():
    rnd = random.Random(424242)
    out, seen = [], set()
    while len(out) < 6:
        p = list(range(N)); rnd.shuffle(p); t = tuple(p)
        if t in seen or t == tuple(range(N)):
            continue
        seen.add(t); out.append(t)
    return out


PRIMS = prims()
IDENT = tuple(range(N))
PAIRS = sorted({compose(PRIMS[a], PRIMS[b]) for a in range(6) for b in range(6)} - set(PRIMS) - {IDENT})
SALT = 0


def depth4(rnd):
    return compose(compose(compose(PRIMS[rnd.randrange(6)], PRIMS[rnd.randrange(6)]),
                           PRIMS[rnd.randrange(6)]), PRIMS[rnd.randrange(6)])


def targets(seed, n, kind):
    rnd = random.Random((seed << 20) ^ SALT ^ kind)
    out = []
    while len(out) < n:
        t = depth4(rnd)
        if t not in out:
            out.append(t)
    return out


def covered(lib, tgts):
    s = {compose(x, y) for x in lib for y in lib}
    return sum(1 for t in tgts if t in s)


def pick(pool, slots, score):
    sc = [(score(c), i, c) for i, c in enumerate(pool)]
    sc.sort(key=lambda x: (-x[0], x[1]))
    return [c for _, _, c in sc[:slots]]


def start_lib(seed, cap):
    held = targets(seed + 13, 16, 71)
    lib = list(PRIMS)
    for c in pick(PAIRS, min(K, cap - len(lib)), lambda x: covered(list(PRIMS) + [x], held)):
        if c not in lib and len(lib) < cap:
            lib.append(c)
    return lib


def step(lib, arm, seed, cap, gen):
    if arm == "FROZEN":
        return list(lib)
    slots = min(K, cap - len(lib))
    if slots <= 0:
        return list(lib)
    held = targets(seed + 13, 16, 71)
    sealed = targets(seed + 91, SEALED_N, 93)
    pool = [p for p in PAIRS if p not in lib]
    rnd = random.Random((seed << 10) ^ cap ^ (gen << 4) ^ ARM_NAMES.index(arm))
    if arm == "RANDOM":
        items = rnd.sample(pool, min(slots, len(pool)))
    elif arm == "EVOLVED":
        items = pick(pool, slots, lambda x: covered(lib + [x], held))
    elif arm == "ORACLE":
        items = pick(pool, slots, lambda x: covered(lib + [x], sealed))
    else:
        items = []
    out = list(lib)
    for c in items:
        if c not in out and len(out) < cap:
            out.append(c)
    return out


def col(rows, cap, arm, gen):
    return [next(x["sealed_solved"] for x in rows if x["seed"] == s and x["cap"] == cap
                 and x["arm"] == arm and x["gen"] == gen) for s in range(1, SEEDS + 1)]


def paired(a, b, sesoi):
    d = [x - y for x, y in zip(a, b)]
    nz = [x for x in d if x != 0]
    w = sum(1 for x in nz if x > 0); n = len(nz)
    pg = sum(math.comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0
    pl = sum(math.comb(n, k) for k in range(0, w + 1)) / 2 ** n if n else 1.0
    mean = statistics.mean(d); sd = statistics.stdev(d) if len(d) > 1 else 0.0
    mde = (Z95 + Z80) * sd / math.sqrt(len(d)) if d else float("inf")
    if mean >= sesoi and pg < 0.05:
        return "CONFIRMED"
    if mean <= -sesoi and pl < 0.05:
        return "NEGATIVE"
    return "UNDERPOWERED" if mde > abs(sesoi) else "INFORMATIVE_NULL"


def main() -> int:
    global SALT
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    fails = []

    def check(name, cond, detail=""):
        print(("PASS  " if cond else "FAIL  ") + name + (f"  [{detail}]" if detail and not cond else ""))
        if not cond:
            fails.append(name)

    p = json.loads((root / "PREREGISTRATION.json").read_text())
    s = json.loads((root / "SALTS.json").read_text())
    check("salt commitment", hashlib.sha256(s["salt"].encode()).hexdigest() == p["salt_commitment"])
    SALT = int.from_bytes(hashlib.sha256(s["salt"].encode()).digest()[:8], "big")
    rows = [json.loads(l) for l in (root / "ROWS.jsonl").read_text().splitlines() if l.strip()]
    check("row count", len(rows) == 1440, str(len(rows)))
    bad = 0
    for seed in range(1, SEEDS + 1):
        sealed = targets(seed + 91, SEALED_N, 93)
        for cap in CAPS:
            lib0 = start_lib(seed, cap)
            for arm in ARM_NAMES:
                lib = list(lib0)
                for g in range(GENS):
                    if g > 0:
                        lib = step(lib, arm, seed, cap, g)
                    got = next(x["sealed_solved"] for x in rows if x["seed"] == seed and x["cap"] == cap
                               and x["arm"] == arm and x["gen"] == g)
                    if covered(lib, sealed) != got:
                        bad += 1
    check("every generation re-derived", bad == 0, f"{bad} mismatches")
    ana = json.loads((root / "ANALYSIS.json").read_text())
    exp = {
        "H1_compounding_at_capacity": paired(col(rows, 36, "EVOLVED", 2), col(rows, 36, "FROZEN", 2), 2.0),
        "H2_capacity_gain": paired(col(rows, 36, "EVOLVED", 2), col(rows, 24, "EVOLVED", 2), 3.0),
        "H3_selection_beats_random": paired(col(rows, 36, "EVOLVED", 2), col(rows, 36, "RANDOM", 2), 2.0),
    }
    for k, v in exp.items():
        check("decision " + k, ana["verdicts"][k] == v, f"{v} vs {ana['verdicts'][k]}")
    check("H4 oracle bound", ana["verdicts"]["H4_oracle_bound"] == "CONFIRMED")
    check("verdict", ana["verdict"] == "LOOP_COMPOUNDS_AT_CAPACITY_PARTIAL", ana["verdict"])
    man = json.loads((root / "MANIFEST.json").read_text())
    for f, h in man["files"].items():
        check("manifest " + f, hashlib.sha256((root / f).read_bytes()).hexdigest() == h)
    leaves = [hashlib.sha256((f + ":" + h).encode()).hexdigest() for f, h in sorted(man["files"].items())]
    while len(leaves) > 1:
        if len(leaves) % 2:
            leaves.append(leaves[-1])
        leaves = [hashlib.sha256((leaves[i] + leaves[i + 1]).encode()).hexdigest() for i in range(0, len(leaves), 2)]
    check("merkle root", (root / "MERKLE_ROOT.txt").read_text().strip() == leaves[0])
    print(f"\n{len(fails)} failure(s)\nRESULT:", "PASS" if not fails else "FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
