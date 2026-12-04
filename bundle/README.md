# RSI-LOOP-1 — does the loop compound at capacity?

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**

Follow-up to RSI-CAP-1. 3 generations, caps 24/36, 60 seeds, **46,080 sealed evaluations**,
0 model calls, fresh private salt revealed after the run.

## Result

- **H1 compounding at capacity CONFIRMED** (EVOLVED gen2 − FROZEN gen2 ≥ 2 tasks).
- **H2 capacity gain INFORMATIVE_NULL** (cap 36 − cap 24 at gen 2).
- **H3 selection beats random INFORMATIVE_NULL** — selection is not the lever at capacity.
- **H4 oracle bound CONFIRMED**.
- **H5 frozen flat** is a structural check (FROZEN does not change by construction).

Verdict **LOOP_COMPOUNDS_AT_CAPACITY_PARTIAL**. The loop compounds, but not because it
selects better: extra generations help over a frozen library, while dev/held-out selection is
statistically indistinguishable from random admission. This is consistent with CAP-1's
finding that capacity, not selection or depth, is the binding constraint.

## Design correction before sealing (D1)

The first draft let generation 0 fill the whole capacity, so generations 1–2 had no slots and
compounding was null by construction. Fixed to K=6 admissions per generation; fresh salt
generated after the fix. No sealed result existed before the correction.

## Trinity

FALSEWORK, KEYSTONE and PROOFLOOP ran concurrently (`RSI_LOOP1_TRINITY.json`). PASS is code
assurance, not intelligence.

## Verify

```bash
python3 verify_loop1_offline.py .
```

Re-derives every generation from the revealed salt, all 46,080 evaluations, every decision
and the verdict; checks manifest and Merkle. Tamper: 5/5 rejected.

## Limits

Constructed permutation substrate; deterministic; ORACLE uses sealed labels and is an upper
bound only inside the declared pair grammar; one host; same team; **0 external attestations**.
