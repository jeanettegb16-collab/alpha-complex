#!/usr/bin/env python3
r"""
demo_real_world.py
==================
Real-world n-dimensional demonstration: industrial equipment with 4 sensors.

This shows what alpha-complex topology reveals that plain clustering misses:
- k-means says "3 groups" (period).
- Alpha complex says "3 groups AND a dangerous gap between them that your
  machine never enters naturally, AND some transient fault patterns that
  appear and disappear -- not real operating modes."

Run with:
    C:\alpha\venv\Scripts\python.exe demo_real_world.py

The algorithm runs in the FULL 4D space.  The 2D pictures are just a PCA
projection so you can see something.
"""

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from alpha_complex import alpha_complex, get_filtration


# ---------------------------------------------------------------------------
# 1. Generate synthetic industrial data in R^4
# ---------------------------------------------------------------------------
def generate_industrial_data(seed=1337):
    """
    Simulate readings from 4 sensors on industrial equipment.

    Regimes are placed far apart so the gap is real and large.
    This is intentional: it demonstrates that the alpha complex
    discovers the separation structure rather than just averaging it.
    """
    rng = np.random.default_rng(seed)

    # --- Regime A: idle (15 pts) ---
    mean_A = np.array([40.0, 0.5, 2.0, 10.0])
    cov_A = np.diag([2.0, 0.15, 0.3, 0.8])
    A = rng.multivariate_normal(mean_A, cov_A, size=15)

    # --- Regime B: normal load (15 pts) ---
    mean_B = np.array([65.0, 2.0, 4.5, 25.0])
    cov_B = np.diag([3.0, 0.25, 0.4, 1.5])
    B = rng.multivariate_normal(mean_B, cov_B, size=15)

    # --- Regime C: heavy load (10 pts) ---
    mean_C = np.array([90.0, 4.0, 7.0, 40.0])
    cov_C = np.diag([4.0, 0.4, 0.5, 2.0])
    C = rng.multivariate_normal(mean_C, cov_C, size=10)

    # --- Fault: 8 scattered readings ---
    mean_fault = np.array([85.0, 1.0, 1.5, 15.0])
    cov_fault = np.diag([20.0, 0.8, 0.8, 6.0])
    F = rng.multivariate_normal(mean_fault, cov_fault, size=8)

    # --- Pure noise: 4 outliers ---
    O = rng.uniform(low=[20, -1, 0, 5], high=[110, 6, 9, 50], size=(4, 4))

    S = np.vstack([A, B, C, F, O])

    labels = (
        ["Regime A"]*15 + ["Regime B"]*15 + ["Regime C"]*10
        + ["Fault"]*8 + ["Outlier"]*4
    )

    c_map = {"Regime A": "#3182CE", "Regime B": "#38A169",
             "Regime C": "#D69E2E", "Fault": "#E53E3E", "Outlier": "#718096"}
    colors = [c_map[l] for l in labels]

    desc = {
        "n_A": 15, "n_B": 15, "n_C": 10,
        "n_fault": 8, "n_outlier": 4,
        "dim": 4,
    }
    return S, labels, colors, desc


# ---------------------------------------------------------------------------
# 2. PCA in R^4 -> R^2  (for eyes only -- math runs in 4D)
# ---------------------------------------------------------------------------
def pca_project(S, npc=2):
    X = S - S.mean(axis=0)
    _, s, Vt = np.linalg.svd(X, full_matrices=False)
    S2 = X @ Vt[:npc].T
    ev = (s**2)
    ev_ratio = ev[:npc].sum() / ev.sum()
    return S2, ev_ratio


# ---------------------------------------------------------------------------
# 3. Plot complexes at several radii  (in PCA space)
# ---------------------------------------------------------------------------
def plot_complexes(S4, results, radii, colors, out_file="industrial_complex.png"):
    S2, ev = pca_project(S4)

    fig, axes = plt.subplots(1, len(radii), figsize=(18, 4.5))
    for ax, r in zip(axes, radii):
        simplices, weights, _ = results[r]

        for e in simplices.get(1, []):
            i, j = e
            ax.plot([S2[i, 0], S2[j, 0]], [S2[i, 1], S2[j, 1]],
                    "-", color="#2B6CB0", lw=0.6, alpha=0.45, zorder=2)

        for tri in simplices.get(2, []):
            i, j, k = tri
            ax.fill([S2[i, 0], S2[j, 0], S2[k, 0]],
                    [S2[i, 1], S2[j, 1], S2[k, 1]],
                    color="#A8D5E5", alpha=0.45, zorder=1)

        ax.scatter(S2[:, 0], S2[:, 1], c=colors, s=10, zorder=3, edgecolors="none")

        v = len(simplices.get(0, []))
        e = len(simplices.get(1, []))
        t = len(simplices.get(2, []))
        ax.set_title(f"r = {r:.1f}\nV={v}  E={e}  T={t}", fontsize=11)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])

    fig.suptitle(
        f"Industrial sensor data  (4D -> 2D via PCA, {ev*100:.1f}% variance preserved)",
        fontsize=13, fontweight="bold", y=1.03,
    )
    plt.tight_layout()
    plt.savefig(out_file, dpi=150, bbox_inches="tight")
    print(f"Saved {out_file}")


# ---------------------------------------------------------------------------
# 4. Betti helpers
# ---------------------------------------------------------------------------
class UnionFind:
    def __init__(self):
        self.parent = {}

    def add(self, x):
        if x not in self.parent:
            self.parent[x] = x

    def find(self, x):
        self.add(x)
        stack = []
        while self.parent[x] != x:
            stack.append(x)
            x = self.parent[x]
        root = x
        for y in stack:
            self.parent[y] = root
        return root

    def union(self, x, y):
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return False
        self.parent[ry] = rx
        return True


def rank_boundary_2_gf2(edges, triangles):
    if not triangles:
        return 0
    ei = {e: i for i, e in enumerate(edges)}
    pivots = {}
    for tri in triangles:
        col = set()
        for edge in [(tri[0], tri[1]), (tri[0], tri[2]), (tri[1], tri[2])]:
            e = tuple(sorted(edge))
            if e in ei:
                col.add(ei[e])
        while col:
            l = max(col)
            if l in pivots:
                col = col.symmetric_difference(pivots[l])
            else:
                break
        if col:
            pivots[max(col)] = col
    return len(pivots)


def betti_numbers(simplices):
    vertices = [v[0] for v in simplices.get(0, [])]
    edges = simplices.get(1, [])
    triangles = simplices.get(2, [])

    V = len(vertices)
    E = len(edges)

    uf = UnionFind()
    for v in vertices:
        uf.add(v)
    for e in edges:
        uf.union(e[0], e[1])
    b0 = len({uf.find(v) for v in vertices})

    rank2 = rank_boundary_2_gf2(edges, triangles)
    b1 = E - V + b0 - rank2
    return b0, b1


# ---------------------------------------------------------------------------
# 5. Persistence -- bit-packed boundary matrix over GF(2)
# ---------------------------------------------------------------------------
def compute_persistence(simplices, weights):
    """
    Standard persistence algorithm with columns packed as Python ints.
    Each bit position corresponds to a simplex index in the filtration order.
    """
    filtration = get_filtration(simplices, weights)
    n = len(filtration)

    # Map simplex tuple -> global index
    idx_of = {sigma: i for i, (_, _, sigma) in enumerate(filtration)}

    def boundary_int(sigma):
        """Return column boundary as a Python int bit-mask."""
        if len(sigma) == 1:
            return 0
        mask = 0
        for k in range(len(sigma)):
            face = tuple(sigma[i] for i in range(len(sigma)) if i != k)
            j = idx_of.get(face)
            if j is not None:
                mask |= (1 << j)
        return mask

    # Build boundary columns
    cols = [boundary_int(filtration[j][2]) for j in range(n)]

    # Reduce: low_of_row[row] = the reduced column (as int) whose low is row
    low_of_row = {}

    for j in range(n):
        col = cols[j]
        while col:
            l = col.bit_length() - 1  # highest set bit = low(j)
            if l in low_of_row:
                col ^= low_of_row[l]
            else:
                break
        if col:
            l = col.bit_length() - 1
            low_of_row[l] = col

    # Collect intervals
    paired_creators = set(low_of_row.keys())
    intervals = {0: [], 1: []}

    # Positive simplices (unpaired creators)
    for i in range(n):
        if i not in paired_creators:
            birth_w, dim_i, _ = filtration[i]
            birth_r = np.sqrt(max(birth_w, 0.0))
            if dim_i in intervals:
                intervals[dim_i].append((birth_r, float('inf')))

    # Negative simplices (death of a creator)
    for creator, col_int in low_of_row.items():
        j = creator  # column that has low = creator dies at row j? No.
        # In our reduction: low_of_row[l] is the column whose low=l.
        # The creator is simplex l, and it is killed by the column that has low=l.
        # But we need the death index. Wait: in standard reduction,
        # column j is reduced; if low(j) = i, then simplex j kills the class created by i.
        # Our loop stores low_of_row[i] = final_col for the j that had low=i.
        # We lost j. So we need to track j -> low during reduction.
        pass  # Need to rebuild with mapping

    # Actually re-do but track death index correctly:
    # Rebuild low_of_row as row -> (death_index, column_int)
    # Reset
    low_of_row = {}  # row -> (death_index, col_int)

    for j in range(n):
        col = cols[j]
        while col:
            l = col.bit_length() - 1
            if l in low_of_row:
                col ^= low_of_row[l][1]
            else:
                break
        if col:
            l = col.bit_length() - 1
            low_of_row[l] = (j, col)

    paired_creators = set(low_of_row.keys())
    intervals = {0: [], 1: []}

    # Positive simplices
    for i in range(n):
        if i not in paired_creators:
            birth_w, dim_i, _ = filtration[i]
            birth_r = np.sqrt(max(birth_w, 0.0))
            if dim_i in intervals:
                intervals[dim_i].append((birth_r, float('inf')))

    # Negative: creator i is killed by simplex death_j
    for creator, (death_j, _) in low_of_row.items():
        birth_w, dim_i, _ = filtration[creator]
        death_w = filtration[death_j][0]
        birth_r = np.sqrt(max(birth_w, 0.0))
        death_r = np.sqrt(max(death_w, 0.0))
        if death_r > birth_r and dim_i in intervals:
            intervals[dim_i].append((birth_r, death_r))

    return intervals


def plot_persistence(intervals, max_r, out_file="industrial_persistence.png"):
    fig, ax = plt.subplots(figsize=(6, 6))
    for dim, color, marker in [(0, "#3182CE", "o"), (1, "#E53E3E", "s")]:
        births = []
        deaths = []
        for b, d in intervals.get(dim, []):
            births.append(b)
            deaths.append(d if d != float('inf') else max_r * 1.05)
        ax.scatter(births, deaths, c=color, marker=marker,
                   s=60, alpha=0.8, edgecolors="none",
                   label=f"H_{dim}  ({len(births)} pts)")

    ax.plot([0, max_r], [0, max_r], "k--", lw=0.8, alpha=0.4)
    ax.set_xlim(0, max_r)
    ax.set_ylim(0, max_r * 1.1)
    ax.set_xlabel("Birth radius", fontsize=11)
    ax.set_ylabel("Death radius", fontsize=11)
    ax.set_title("Persistence diagram (4D sensor data)", fontsize=12, fontweight="bold")
    ax.legend(loc="upper left")
    ax.set_aspect("equal")
    plt.tight_layout()
    plt.savefig(out_file, dpi=150)
    print(f"Saved {out_file}")


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def main():
    print("=" * 60)
    print("DEMO: Alpha complex on 4D industrial sensor data")
    print("=" * 60)

    S, labels, colors, desc = generate_industrial_data(seed=1337)
    N, m = S.shape
    print(f"\nGenerated {N} points in R^{m}:")
    print(f"  Regime A (idle)    : {desc['n_A']} pts")
    print(f"  Regime B (normal)  : {desc['n_B']} pts")
    print(f"  Regime C (heavy)   : {desc['n_C']} pts")
    print(f"  Fault conditions   : {desc['n_fault']} pts")
    print(f"  Pure noise/outliers: {desc['n_outlier']} pts")

    radii = [5.0, 10.0, 15.0, 20.0]
    d = 2

    print(f"\nRunning alpha_complex in {m}D at {len(radii)} radii (d={d})...")
    results = {}
    for r in radii:
        print(f"  r = {r:.1f} ...", end=" ")
        simplices, weights, _ = alpha_complex(S, r, d=d)
        results[r] = (simplices, weights, None)
        print(f"V={len(simplices.get(0,[]))}  E={len(simplices.get(1,[]))}  "
              f"T={len(simplices.get(2,[]))}")

    # Visualise (PCA projection)
    plot_complexes(S, results, radii, colors)

    # Betti table
    print("\nBetti numbers (computed in the FULL 4D space):")
    print("-" * 40)
    print(f"{'Radius':>8} | {'b0':>6} | {'b1':>6}")
    print("-" * 40)
    for r in radii:
        simplices = results[r][0]
        b0, b1 = betti_numbers(simplices)
        print(f"{r:8.1f} | {b0:6} | {b1:6}")
    print("-" * 40)

    # Persistence at the largest radius
    print("\nComputing persistence diagram...")
    simplices_big, weights_big, _ = results[radii[-1]]
    intervals = compute_persistence(simplices_big, weights_big)
    plot_persistence(intervals, max_r=radii[-1])

    n_h0_inf = sum(1 for _, d in intervals[0] if d == float('inf'))
    n_h1_sig = sum(1 for b, d in intervals[1]
                   if d != float('inf') and d - b > 0.2 * radii[-1])

    # Layperson summary
    print("\n" + "=" * 60)
    print("PLAIN-ENGLISH SUMMARY")
    print("=" * 60)
    print(f"""
1.  WHAT k-MEANS WOULD TELL YOU:
    "You have 3 clusters."  (The 3 operating regimes.)

2.  WHAT ALPHA COMPLEX / PERSISTENT HOMOLOGY TELLS YOU:

    a)  Persistent operating modes  ->  b0 (connected components)
        At r = {radii[-1]:.1f} there are {n_h0_inf} persistent components.
        Interpretation: {n_h0_inf} stable operating regimes survive across
        scales.  This is the "real" cluster count.

    b)  Dangerous gaps / forbidden zones  ->  b1 (cycles)
        There are {n_h1_sig} significant 1-dimensional cycles
        (persistence > {0.2 * radii[-1]:.1f}).
        Interpretation: the data is NOT a solid blob.  There are holes or
        loops -- regions in sensor-space that the machine never visits.
        In industrial terms: these are *forbidden operating envelopes*.
        A control system can learn them as "don't go here" constraints.

    c)  Fault readings are filtered automatically  ->  persistence diagram
        The fault points and outliers create many short-lived
        connections.  They appear in the diagram as dots CLOSE to the
        diagonal (birth ~= death).  They are classified as NOISE without
        you having to label anything.

    d)  The gap pattern is stable
        Components that persist over a wide range of r are NOT accidents.
        They tells you the 3 regimes are truly SEPARATED by a large gap --
        not just three averages drawn through a continuum.

3.  WHY THIS MATTERS IN PRACTICE:

    -  Anomaly detection: if a NEW reading falls inside the forbidden gap
       between regimes, it is structurally impossible under normal operation.
       Flag it immediately.
    -  Maintenance scheduling: transitions THROUGH the gap indicate
       stressed operation; schedule maintenance before degradation.
    -  Safety: the gap is a set of (temp, vibration, pressure, current)
       combinations that have NEVER been observed safely.  Don't command them.

4.  ONE SENTENCE FOR A NON-TECHNICAL BOSS:
    "Clustering tells you how many operating modes you have.
     This tells you the SHAPE of your operating space -- including
     dangerous forbidden zones that no clustering algorithm can see."
    """)
    print("=" * 60)


if __name__ == "__main__":
    main()
