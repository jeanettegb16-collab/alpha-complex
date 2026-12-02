#!/usr/bin/env python3
"""Quick smoke-test for the GUI engine components."""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from gui.dataset_manager import DatasetManager
from gui.alpha_engine import AlphaEngine

print("Testing datasets...")
for name in DatasetManager.names():
    S = DatasetManager.get(name)
    engine = AlphaEngine(S)
    result = engine.analyze(0.3)
    print(f"  {name}: points={len(S)}, b0={result['b0']}, b1={result['b1']}")

print("\nTesting persistence on circle_noise...")
S = DatasetManager.get("circle_noise")
engine = AlphaEngine(S)
for r in [0.1, 0.2, 0.35, 0.6]:
    res = engine.analyze(r)
    print(f"  r={r}: V={res['num_vertices']}, E={res['num_edges']}, T={res['num_triangles']}, "
          f"b0={res['b0']}, b1={res['b1']}")

print("\nTesting CSV load...")
csv_path = os.path.join("datasets", "circle_noise.csv")
S2 = DatasetManager.load_csv(csv_path)
print(f"  CSV loaded: {len(S2)} points, shape={S2.shape}")

print("\nAll engine tests passed!")
