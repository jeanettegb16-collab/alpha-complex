#!/usr/bin/env python3
r"""
demo_alpha.py
=============
Demonstration of the alpha complex on a noisy circle with background points.

Requirements: numpy, matplotlib, and alpha_complex.py in the same directory.
Run with:
    C:\alpha\venv\Scripts\python.exe demo_alpha.py
"""

import numpy as np

# Use non-interactive backend so the script runs headless
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from alpha_complex import alpha_complex, get_filtration


# ---------------------------------------------------------------------------
# 1. Point generation
# ---------------------------------------------------------------------------
def generate_points(seed=42, n_circle=120, n_bg=15):
    """
    Generate ~n_circle points on the unit circle with Gaussian noise (sigma=0.05)
    and n_bg uniform background points in [-1.5, 1.5]^2.
    """
    rng = np.random.default_rng(seed)
    theta = rng.uniform(0, 2 * np.pi, n_circle)
    circle = np.column_stack((np.cos(theta), np.sin(theta)))
    noise = rng.normal(scale=0.05, size=(n_circle, 2))
    S_circle = circle + noise
    bg = rng.uniform(-1.5, 1.5, (n_bg, 2))
    S = np.vstack((S_circle, bg))
    return S


# ---------------------------------------------------------------------------
# 2. Plot the complexes at four radii
# ---------------------------------------------------------------------------
def plot_complexes(S, results, radii, out_file="alpha_demo.png"):
    """
    Plot a 1x4 figure: one panel per radius showing vertices, edges, and triangles.
    """
    fig, axes = plt.subplots(1, len(radii), figsize=(16, 4))

    for ax, r in zip(axes, radii):
        simplices, weights, _ = results[r]

        # draw triangles first (on the bottom layer)
        for tri in simplices.get(2, []):
            i, j, k = tri
            ax.fill(
                [S[i, 0], S[j, 0], S[k, 0]],
                [S[i, 1], S[j, 1], S[k, 1]],
                color="lightblue",
                alpha=0.6,
                zorder=1,
            )

        # draw edges
        for edge in simplices.get(1, []):
            i, j = edge
            ax.plot(
                [S[i, 0], S[j, 0]],
                [S[i, 1], S[j, 1]],
                "b-",
                lw=0.7,
                alpha=0.7,
                zorder=2,
            )

        # draw points
        ax.scatter(S[:, 0], S[:, 1], c="black", s=8, zorder=3)

        v = len(simplices.get(0, []))
        e = len(simplices.get(1, []))
        t = len(simplices.get(2, []))
        ax.set_title(f"r = {r}\nV={v}, E={e}, T={t}")
        ax.set_aspect("equal")
        ax.set_xlim(-1.6, 1.6)
        ax.set_ylim(-1.6, 1.6)
        ax.set_xticks([])
        ax.set_yticks([])

    plt.tight_layout()
    plt.savefig(out_file, dpi=150)
    print(f"Saved {out_file}")


# ---------------------------------------------------------------------------
# 3. Betti numbers (b0 via union-find, b1 via rank of boundary_2 over GF(2))
# ---------------------------------------------------------------------------
class UnionFind:
    def __init__(self):
        self.parent = {}

    def add(self, x):
        if x not in self.parent:
            self.parent[x] = x

    def find(self, x):
        self.add(x)
        # path compression
        stack = []
        while self.parent[x] != x:
            stack.append(x)
            x = self.parent[x]
        root = x
        for y in stack:
            self.parent[y] = root
        return root

    def union(self, x, y):
        rx = self.find(x)
        ry = self.find(y)
        if rx == ry:
            return False
        self.parent[ry] = rx
        return True


def rank_boundary_2_gf2(edges, triangles):
    """
    Rank of the boundary operator C_2 -> C_1 over GF(2), computed via
    column-wise Gaussian elimination (identical to the persistence reduction).
    """
    if not triangles:
        return 0

    edge_index = {e: i for i, e in enumerate(edges)}

    pivot_cols = {}  # row index -> column set
    for tri in triangles:
        a, b, c = tri
        col = set()
        for edge in [(a, b), (a, c), (b, c)]:
            e = tuple(sorted(edge))
            if e in edge_index:
                col.add(edge_index[e])

        while col:
            l = max(col)
            if l in pivot_cols:
                col = col.symmetric_difference(pivot_cols[l])
            else:
                break

        if col:
            l = max(col)
            pivot_cols[l] = col

    return len(pivot_cols)


def betti_numbers(simplices):
    """
    Return (b0, b1) for a simplicial complex.
    b0 = connected components via union-find.
    b1 = E - V + b0 - rank(boundary_2).
    """
    vertices = [v[0] for v in simplices.get(0, [])]
    edges = simplices.get(1, [])
    triangles = simplices.get(2, [])

    V = len(vertices)
    E = len(edges)
    T = len(triangles)

    # b0 via union-find
    uf = UnionFind()
    for v in vertices:
        uf.add(v)
    for e in edges:
        uf.union(e[0], e[1])
    b0 = len({uf.find(v) for v in vertices})

    # rank of boundary_2 over GF(2)
    rank2 = rank_boundary_2_gf2(edges, triangles)

    b1 = E - V + b0 - rank2
    return b0, b1


# ---------------------------------------------------------------------------
# 4. Persistence diagram via boundary-matrix reduction over GF(2)
# ---------------------------------------------------------------------------
def compute_persistence(simplices, weights):
    """
    Standard persistence algorithm (Edelsbrunner-Harer) on the filtration
    obtained from the alpha complex.  Returns intervals for H_0 and H_1.

    Intervals are in *radius* units (square-root of filtration weight).
    """
    filtration = get_filtration(simplices, weights)
    n = len(filtration)

    # Map simplex tuple -> global index in filtration order
    idx_of = {sigma: i for i, (_, _, sigma) in enumerate(filtration)}

    low = {}           # row index -> column index
    reduced_cols = {}  # column index -> set of row indices
    positive = set()
    negative = set()
    pairs = []         # (creator_index, destroyer_index, feature_dim)

    # Process columns for dimension >= 1
    for j, (w_j, dim_j, sigma_j) in enumerate(filtration):
        if dim_j == 0:
            positive.add(j)
            continue

        col = set()
        for k in range(len(sigma_j)):
            face = sigma_j[:k] + sigma_j[k + 1:]
            if face in idx_of:
                col.add(idx_of[face])

        while col:
            l = max(col)
            if l in low:
                col = col.symmetric_difference(reduced_cols[low[l]])
            else:
                break

        if col:
            l = max(col)
            low[l] = j
            reduced_cols[j] = col
            negative.add(j)
            pairs.append((l, j, dim_j - 1))
        else:
            positive.add(j)

    # Gather results
    intervals = {0: [], 1: []}
    paired_creators = {i for i, _, _ in pairs}

    for i, j, dim in pairs:
        if dim not in intervals:
            continue
        birth = np.sqrt(max(filtration[i][0], 0.0))
        death = np.sqrt(max(filtration[j][0], 0.0))
        intervals[dim].append((birth, death))

    for j in positive:
        if j not in paired_creators:
            w_j, dim_j, _ = filtration[j]
            if dim_j not in intervals:
                continue
            birth = np.sqrt(max(w_j, 0.0))
            intervals[dim_j].append((birth, float("inf")))

    return intervals


# ---------------------------------------------------------------------------
# 5. Plot persistence diagram
# ---------------------------------------------------------------------------
def plot_persistence(intervals, max_radius, out_file="alpha_persistence.png"):
    fig, ax = plt.subplots(figsize=(6, 6))

    # Diagonal line
    ax.plot([0, max_radius], [0, max_radius], "k--", lw=1, alpha=0.5)

    colors = {0: "tab:blue", 1: "tab:red"}
    labels = {0: "H_0", 1: "H_1"}
    markers = {0: "o", 1: "s"}

    for dim in [0, 1]:
        births = []
        deaths = []
        for b, d in intervals[dim]:
            births.append(b)
            deaths.append(d if d != float("inf") else max_radius * 1.05)
        ax.scatter(
            births,
            deaths,
            c=colors[dim],
            marker=markers[dim],
            s=50,
            alpha=0.7,
            edgecolors="black",
            linewidths=0.5,
            label=labels[dim],
            zorder=3,
        )

    ax.set_xlim(-0.02, max_radius * 1.1)
    ax.set_ylim(-0.02, max_radius * 1.1)
    ax.set_xlabel("Birth radius")
    ax.set_ylabel("Death radius")
    ax.set_title("Persistence Diagram")
    ax.legend(loc="lower right")
    ax.set_aspect("equal")
    plt.tight_layout()
    plt.savefig(out_file, dpi=150)
    print(f"Saved {out_file}")


# ---------------------------------------------------------------------------
# 6. Summary
# ---------------------------------------------------------------------------
def print_summary(intervals, max_radius):
    threshold = 0.2 * max_radius
    significant_loops = sum(1 for b, d in intervals[1] if d - b > threshold)
    print(f"found {significant_loops} significant loop(s) (persistence > {threshold:.3f})")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    # Generate points
    S = generate_points(seed=42, n_circle=120, n_bg=15)
    print(f"Generated {len(S)} points ({len(S) - 15} circle + 15 background)")

    # Radii to explore
    radii = [0.1, 0.2, 0.35, 0.6]
    max_radius = max(radii)

    # Compute alpha complex at each radius
    results = {}
    for r in radii:
        simplices, weights, witness = alpha_complex(S, r, d=2)
        results[r] = (simplices, weights, witness)
        v = len(simplices.get(0, []))
        e = len(simplices.get(1, []))
        t = len(simplices.get(2, []))
        print(f"  r={r}: V={v}, E={e}, T={t}")

    # Plot the four complexes
    plot_complexes(S, results, radii, out_file="alpha_demo.png")

    # Betti numbers table
    print("\nBetti numbers:")
    print("-" * 25)
    print(f"{'Radius':<8} {'b0':>6} {'b1':>6}")
    print("-" * 25)
    for r in radii:
        simplices = results[r][0]
        b0, b1 = betti_numbers(simplices)
        print(f"{r:<8.2f} {b0:>6} {b1:>6}")
    print("-" * 25)

    # Persistence diagram from the largest-radius complex
    print("\nComputing persistence diagram...")
    simplices_max, weights_max, _ = results[max_radius]
    intervals = compute_persistence(simplices_max, weights_max)
    plot_persistence(intervals, max_radius, out_file="alpha_persistence.png")

    # Print some interval stats
    n_pairs_0 = len(intervals[0])
    n_pairs_1 = len(intervals[1])
    print(f"  H_0 intervals: {n_pairs_0}")
    print(f"  H_1 intervals: {n_pairs_1}")

    # Summary
    print()
    print_summary(intervals, max_radius)


if __name__ == "__main__":
    main()
