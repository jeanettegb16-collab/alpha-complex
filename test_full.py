#!/usr/bin/env python3
"""Comprehensive end-to-end test: engine, datasets, persistence."""

import sys, os
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from gui.dataset_manager import DatasetManager
from gui.alpha_engine import AlphaEngine

print("=" * 60)
print("ALPHA COMPLEX ENGINE – COMPREHENSIVE TEST")
print("=" * 60)

passed = 0
failed = 0

for name in DatasetManager.names():
    print(f"\n--- Dataset: {name} ---")
    S = DatasetManager.get(name)
    engine = AlphaEngine(S)
    print(f"  Points: {len(S)}")

    for r in [0.05, 0.1, 0.2, 0.4, 0.8]:
        try:
            res = engine.analyze(r)
            s = res["simplices"]
            print(f"  r={r:.2f}: V={res['num_vertices']}, E={res['num_edges']}, "
                  f"T={res['num_triangles']}, b0={res['b0']}, b1={res['b1']}")

            # sanity checks
            assert res["num_vertices"] == len(S), "All points must be vertices"
            assert res["num_edges"] >= 0
            assert res["num_triangles"] >= 0
            assert res["b0"] >= 1
            assert res["b1"] >= 0
            passed += 1
        except Exception as e:
            print(f"  r={r:.2f}: FAILED — {e}")
            failed += 1

    # persistence smoke test
    try:
        s, w, _ = engine.compute(0.6, d=2)
        intervals = engine.persistence(s, w)
        h0 = len(intervals[0])
        h1 = len(intervals[1])
        print(f"  Persistence at r=0.6: H0={h0}, H1={h1}")
        assert h0 > 0, "At least one H0 interval expected"
        passed += 1
    except Exception as e:
        print(f"  Persistence test FAILED — {e}")
        failed += 1

print("\n" + "=" * 60)
print(f"RESULT: {passed} passed, {failed} failed")
print("=" * 60)
