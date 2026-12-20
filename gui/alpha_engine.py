"""
alpha_engine.py
===============
Thin wrapper around alpha_complex.py providing a clean API for the GUI.
No GUI code here — pure computation.
"""

import numpy as np
from alpha_complex import alpha_complex, get_filtration


class AlphaEngine:
    """
    Encapsulates alpha-complex computation, Betti numbers, and persistence
    in a single object that is easy to call from a GUI thread.
    """

    def __init__(self, S: np.ndarray):
        """
        S : (N, m) array of points.  Usually m == 2 for the demo GUI.
        """
        self.S = np.asarray(S, dtype=float)
        self.num_points = len(S)

    # ------------------------------------------------------------------
    # Core computation
    # ------------------------------------------------------------------
    def compute(self, r: float, d: int = 2):
        """
        Compute the alpha complex for the stored point set at radius r.

        Returns
        -------
        simplices : dict {dim: list of tuples}
        weights   : dict {simplex_tuple: float}
        witness   : dict {simplex_tuple: ndarray}
        """
        simplices, weights, witness = alpha_complex(self.S, r, d=d)
        return simplices, weights, witness

    # ------------------------------------------------------------------
    # Combinatorial helpers
    # ------------------------------------------------------------------
    @staticmethod
    def betti_numbers(simplices: dict):
        """
        Compute b0 (connected components) and b1 (cycles) for a simplicial
        complex represented as {dim: [tuples]}.

        b0 : Union-Find on edges.
        b1 : E - V + b0 - rank(boundary_2) over GF(2).
        """
        vertices = [v[0] for v in simplices.get(0, [])]
        edges = simplices.get(1, [])
        triangles = simplices.get(2, [])

        V = len(vertices)
        E = len(edges)

        # ---- b0 via union-find ----
        parent = {}

        def find(x):
            if x not in parent:
                parent[x] = x
            stack = []
            while parent[x] != x:
                stack.append(x)
                x = parent[x]
            root = x
            for y in stack:
                parent[y] = root
            return root

        def union(x, y):
            rx, ry = find(x), find(y)
            if rx == ry:
                return False
            parent[ry] = rx
            return True

        for v in vertices:
            find(v)
        for e in edges:
            union(e[0], e[1])
        b0 = len({find(v) for v in vertices})

        # ---- rank of boundary_2 over GF(2) ----
        rank2 = _rank_boundary_2_gf2(edges, triangles)

        b1 = E - V + b0 - rank2
        return b0, b1

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    @staticmethod
    def persistence(simplices: dict, weights: dict):
        """
        Standard boundary-matrix reduction over GF(2) on the filtration
        given by the alpha complex.  Returns intervals in *radius* units.

        Returns
        -------
        dict {0: [(birth, death), ...], 1: [(birth, death), ...]}
        """
        filtration = get_filtration(simplices, weights)
        idx_of = {sigma: i for i, (_, _, sigma) in enumerate(filtration)}

        low = {}
        reduced_cols = {}
        positive = set()
        pairs = []

        for j, (w_j, dim_j, sigma_j) in enumerate(filtration):
            if dim_j == 0:
                # Each vertex starts a component, including the one that survives.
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
                pairs.append((l, j, dim_j - 1))
            else:
                positive.add(j)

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

    # ------------------------------------------------------------------
    # Convenience: run full analysis at a single radius
    # ------------------------------------------------------------------
    def analyze(self, r: float, d: int = 2):
        """
        One-shot convenience method.

        Returns
        -------
        dict with keys:
            simplices, weights, witness, b0, b1,
            num_vertices, num_edges, num_triangles
        """
        simplices, weights, witness = self.compute(r, d=d)
        b0, b1 = self.betti_numbers(simplices)
        return {
            "simplices": simplices,
            "weights": weights,
            "witness": witness,
            "b0": b0,
            "b1": b1,
            "num_vertices": len(simplices.get(0, [])),
            "num_edges": len(simplices.get(1, [])),
            "num_triangles": len(simplices.get(2, [])),
        }


# ---------------------------------------------------------------------------
# Helper: rank of ∂₂ over GF(2) via column-wise Gaussian elimination
# ---------------------------------------------------------------------------
def _rank_boundary_2_gf2(edges, triangles):
    """Return the rank of the boundary operator C_2 → C_1 over GF(2)."""
    if not triangles:
        return 0
    edge_index = {e: i for i, e in enumerate(edges)}
    pivot_cols = {}
    for tri in triangles:
        col = set()
        for edge in [(tri[0], tri[1]), (tri[0], tri[2]), (tri[1], tri[2])]:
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
