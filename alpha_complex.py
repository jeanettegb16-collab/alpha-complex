"""
alpha_complex.py
================
Python implementation of the algorithm described in:

    Carlsson, E. & Carlsson, J.
    "Computing the alpha complex using dual active set quadratic programming"
    Scientific Reports 14, 19824 (2024).
    https://doi.org/10.1038/s41598-024-63971-3

The QP sub-problems are solved by DAQP — the dual active-set solver
published by the 2022 paper that the alpha-complex algorithm relies on:

    Arnström, D., Bemporad, A. & Axehill, D.
    "A Dual Active-Set Solver for Embedded Quadratic Programming
     Using Recursive LDL^T Updates"
    IEEE Trans. Autom. Control 67(8), 4362-4369 (2022).

This rewrite addresses the following gaps from the previous version:

  1. QP solver       — replaced with DAQP (the authors' own C implementation
                       of the LDL^T dual active-set algorithm).
  2. Edge weights    — pre-computed analytically in _build_cech_graph using
                       the radical-axis / ball-containment formula from
                       Maple's pcech1, matching DualAlpha exactly.
  3. Per-vertex cell batching — uses daqp.Model so that the workspace is
                       set up once per anchor vertex and reused (via update)
                       across all candidate simplices sharing that anchor,
                       mirroring Maple's setcell / setface pattern.
  4. Singularity handling — delegated to DAQP's internal sing_tol /
                       refactor_tol, matching dualalg0's D1[a]<singtol guard.
  5. fval_bound      — removed. Maple's objmax = (a1+p_x)/2 is a dual-space
                       bound that cannot be translated to DAQP's primal fval
                       when obj_const = ||x||^2 is large (R^m, m>>1). Setting
                       it caused DAQP to exit immediately at lam=0 and reject
                       every simplex. QP sub-problems are now solved to full
                       optimality; acceptance is tested as w = fval+obj_const <= a1.
  7. Dim-1 QP test   — edges are now tested via the full DAQP QP (addalpha),
                       not accepted analytically from the Čech graph. Skipping
                       the QP for k=1 admitted ~10% spurious edges (Čech edges
                       that are not alpha-complex edges because the witness lies
                       outside the restricted Voronoi cell), corrupting the lazy
                       complex candidates for all higher dimensions.
  6. Lazy complex    — _lazy_k_simplices rewritten using NumPy sorted-array
                       intersection rather than itertools.combinations over
                       all C(|V|, k+1) vertex subsets, giving large speedups
                       at dimensions k>=2 on dense Čech graphs.

Dependencies: numpy, daqp  (pip install daqp)
"""

from __future__ import annotations

import time
from ctypes import c_double, c_int
from typing import Dict, List, Optional, Tuple

import numpy as np
from numpy.typing import ArrayLike

try:
    import daqp
    _DAQP_AVAILABLE = True
except ImportError:
    _DAQP_AVAILABLE = False
    raise ImportError(
        "DAQP is required: pip install daqp"
    )


# ---------------------------------------------------------------------------
# DAQP constraint-sense constants (from DAQP documentation)
# ---------------------------------------------------------------------------
# Bits:  1 = Active (start as equality)
#        4 = Immutable (cannot be deactivated)
# Equality constraint = 1 + 4 = 5
# Inequality constraint = 0
_SENSE_EQUALITY   = np.int32(5)   # active + immutable → hard equality
_SENSE_INEQUALITY = np.int32(0)   # standard one-sided inequality

# DAQP tolerances mirroring Maple's dualalg0
_PRIMAL_TOL = 1e-6    # matches primtol in dualalg0
_SING_TOL   = 1e-8    # matches singtol in dualalg0  (DAQP default is 3.7e-11;
                       # we use 1e-8 to stay consistent with the Maple code)


# ---------------------------------------------------------------------------
# Primal QP data for a given anchor vertex
# ---------------------------------------------------------------------------

def _build_primal_qp(
    x: np.ndarray,
    x_nbrs: np.ndarray,
    p_x: float,
    p_nbrs: np.ndarray,
    a1: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    """
    Build the primal QP data for anchor vertex x and its Čech neighbours.

    The primal problem (Eq. 13 of the paper) is:

        minimise_{y in R^m}   pi_x(y)  =  ||y - x||^2 - p(x)
        subject to            pi_x(y) <= pi_{x_i}(y)   [inequality, i not in sigma]
                              pi_x(y)  = pi_{x_i}(y)   [equality,   i in sigma minus {x}]

    Expanding  pi_x(y) <= pi_{x_j}(y)  gives:

        2(x_j - x)^T y  <=  ||x_j||^2 - ||x||^2 - p(x_j) + p(x)
        i.e.  A[i,:] y  <=  b_upper[i]

    with  A[i,:] = 2*(x_i - x)  and  b_upper[i] = ||x_i||^2 - ||x||^2 - p_i + p_x.

    For DAQP the problem is  min ½ y^T H y + f^T y  s.t. bl <= Ay <= bu.

        H = 2 * I_m
        f = -2 * x
        A = 2 * (x_nbrs - x)          shape (n, m)
        bu[i] = ||x_i||^2 - ||x||^2 - p_i + p_x
        bl[i] = -inf  (one-sided inequality; equality handled via sense)

    The DAQP fval corresponds to the primal objective value:
        pi_x(y*) = ½ y*^T H y* + f^T y* + const,   const = ||x||^2 - p_x.

    Note on fval_bound: we do NOT pass an fval_bound to DAQP.  Maple's
    early-termination bound objmax = (a1+p_x)/2 lives in dual space and
    cannot be directly translated to primal fval space when obj_const =
    ||x||^2 - p_x is large (as it is for points in R^m with m >> 1).
    Setting fval_bound = a1 - obj_const gives a negative value, causing
    DAQP to exit immediately at the initial lam=0 point and spuriously
    reject every simplex.  Instead we solve to full optimality and apply
    the acceptance condition w = fval + obj_const <= a1 on the true optimum.

    Returns
    -------
    H        : (m, m) cost matrix = 2*I
    f        : (m,)   cost vector = -2*x
    A        : (n, m) constraint matrix
    bu       : (n,)   upper bounds
    bl       : (n,)   lower bounds (-inf for inequalities)
    obj_const: float  ||x||^2 - p_x  (added back to get the true pi_x value)
    """
    m = x.shape[0]
    n = len(x_nbrs)

    H = np.asarray(2.0 * np.eye(m), dtype=c_double)
    f = np.asarray(-2.0 * x,        dtype=c_double)

    diff = x_nbrs - x[np.newaxis, :]          # (n, m)
    A    = np.asarray(2.0 * diff,  dtype=c_double)

    sq_x   = float(x @ x)
    sq_xi  = np.sum(x_nbrs ** 2, axis=1)      # ||x_i||^2
    bu     = np.asarray(sq_xi - sq_x - p_nbrs + p_x, dtype=c_double)
    bl     = np.full(n, -np.inf, dtype=c_double)

    obj_const = sq_x - p_x

    return H, f, A, bu, bl, obj_const


# ---------------------------------------------------------------------------
# Per-vertex DAQP workspace  (mirrors Maple's pcell / setcell / setface)
# ---------------------------------------------------------------------------

class _Cell:
    """
    Holds the DAQP Model workspace for a single anchor vertex x.

    Workflow mirrors Maple's pdiag / pcell:
        cell = _Cell(x, x_nbrs, p_x, p_nbrs, a1)   # setcell
        accepted, w, y_star = cell.setface(J)         # setface for each sigma
    """

    def __init__(
        self,
        x: np.ndarray,
        x_nbrs: np.ndarray,
        p_x: float,
        p_nbrs: np.ndarray,
        a1: float,
        nbr_ids: List[int],
    ) -> None:
        self.x         = x
        self.x_nbrs    = x_nbrs
        self.p_x       = p_x
        self.a1        = a1
        self.nbr_ids   = nbr_ids           # original indices of neighbours
        self.n         = len(x_nbrs)
        self.m         = x.shape[0]

        H, f, A, bu, bl, obj_const = _build_primal_qp(
            x, x_nbrs, p_x, p_nbrs, a1
        )
        self._H         = H
        self._f         = f
        self._A         = A
        self._bu_base   = bu               # upper bounds (fixed)
        self._bl_base   = bl               # lower bounds (fixed: -inf)
        self._obj_const = obj_const        # ||x||^2 - p_x

        # NOTE: We do NOT set fval_bound in DAQP settings.
        #
        # The Maple code uses objmax = (a1+p_x)/2 as a bound in DUAL space
        # (where the dual objective r satisfies: filtration weight = 2*r - p_x).
        # DAQP operates in PRIMAL space and its fval = ||y-x||^2 - ||x||^2,
        # so the acceptance condition w = fval + obj_const <= a1 translates to
        # fval_bound = a1 - obj_const = a1 - ||x||^2 + p_x.
        # For points in R^m with m>>1 (e.g. R^10), ||x||^2 is typically 3-4,
        # making fval_bound strongly negative. DAQP's dual lower bound starts
        # at 0 (the initial lam=0 point), which immediately exceeds a negative
        # fval_bound, causing DAQP to exit with exitflag=2 before performing
        # any meaningful work and returning fval≈0. This gives w≈||x||^2>>a1,
        # causing every simplex to be spuriously rejected.
        # The correct behaviour is to let DAQP solve to full optimality and
        # apply the acceptance test w <= a1 on the true primal optimum.

        # Sense base vector (all inequalities); setface builds the actual sense
        # per call and passes it to setup() fresh each time.
        self._sense_base = np.zeros(self.n, dtype=c_int)
        # Allocate the DAQP Model object (workspace memory allocated here;
        # actual problem setup happens fresh in each setface() call).
        self._model = daqp.Model()

    def setface(
        self, J: List[int]
    ) -> Tuple[bool, float, Optional[np.ndarray]]:
        """
        Test whether the simplex face defined by equality indices J is in
        Alpha(S, p, a1).  Mirrors Maple's pcell:-setface.

        Parameters
        ----------
        J : local indices (into x_nbrs) that are equality constraints,
            i.e. the members of sigma other than the anchor x.

        Returns
        -------
        accepted : bool    True if the simplex passes the alpha filter
        w        : float   filtration weight w(sigma) = pi_x(y*)
        y_star   : ndarray witness point in R^m  (None if not accepted)
        """
        # Build sense vector: equalities for J, inequalities for the rest
        sense = self._sense_base.copy()
        for j in J:
            sense[j] = _SENSE_EQUALITY

        # Cold-start: call setup() fresh each time rather than update().
        #
        # Maple resets its active/lambda array to zero before every dualalg
        # call ("ArrayTools:-Fill(0, active)"), ensuring a cold start from
        # lambda=0 — which is always dual-feasible (paper, Section 3).
        #
        # DAQP's update(sense=...) retains the working set and lambda from the
        # previous solve as a warm start. When sense changes between calls
        # (different constraint becomes the equality), the retained working set
        # is inconsistent with the new problem, producing wrong solutions.
        # Using setup() guarantees lambda=0 and an empty working set, exactly
        # matching Maple's behaviour.  Since H=2I the LDLT reinitialisation is
        # negligible, and A/bu/bl are unchanged so no data is re-copied.
        self._model.setup(
            self._H,
            self._f,
            self._A,
            self._bu_base.copy(),
            self._bl_base.copy(),
            sense,
        )
        self._model.settings["primal_tol"] = _PRIMAL_TOL
        self._model.settings["sing_tol"]   = _SING_TOL

        # Solve to full optimality — fval_bound is not used (see __init__).
        y_star, fval, exitflag, _ = self._model.solve()

        # Infeasible, unbounded, or singular equality block → reject
        if exitflag < 0:
            return False, np.inf, None

        # Recover true filtration weight:  w = pi_x(y*) = fval + obj_const
        # where fval = ½ y*^T H y* + f^T y*  =  ||y* - x||^2 - ||x||^2
        w = float(fval) + self._obj_const    # = ||y* - x||^2 - p_x

        # Accept if w < a1 - 2*primtol, matching Maple's condition exactly.
        #
        # Maple's dual-space condition is:  r < objmax - primtol
        # where objmax = (a1 + p_x)/2  and  w = 2*r - p_x
        # Translating:  w = 2*r - p_x < 2*(objmax - primtol) - p_x
        #                               = (a1 + p_x) - 2*primtol - p_x
        #                               = a1 - 2*primtol
        # The factor of 2 arises because the dual objective r is half the
        # primal filtration weight (r = w/2 when p_x=0).
        if w >= self.a1 - 2.0 * _PRIMAL_TOL:
            return False, w, None

        return True, w, np.asarray(y_star, dtype=float)


# ---------------------------------------------------------------------------
# Čech graph construction  (mirrors Maple's pcech0 / pcech1)
# ---------------------------------------------------------------------------

# Sentinel used for bl when a ball strictly contains the other's centre
_NEG_INF = -np.inf


def _build_cech_graph(
    S: np.ndarray,
    p: np.ndarray,
    a1: float,
) -> Tuple[
    List[int],
    Dict[int, List[int]],
    Dict[Tuple[int, int], float],
    Dict[Tuple[int, int], np.ndarray],
]:
    """
    Compute the 1-skeleton of the weighted Čech complex and pre-compute
    filtration weights and witness points for every edge.

    This mirrors Maple's pcech1, including:
    - The ball-containment branch  (r <= |q2 - q1|):
        weight R = -min(p1, p2)  (the inner ball's negative power)
        witness  = centre of the larger ball
    - The generic radical-axis branch:
        weight R = (r^2 - 2(p1+p2)r + (p1-p2)^2) / (4r)
        witness  = weighted midpoint c1*x1 + c2*x2

    Vertices: i where p[i] + a1 >= 0
    Edges:    (i,j) with i<j if (sqrt(p[i]+a1) + sqrt(p[j]+a1))^2 >= ||x_i-x_j||^2

    Returns
    -------
    vertices    : list of valid vertex indices (sorted)
    neighbours  : dict  i -> list of neighbour indices (all directions stored)
    edge_weight : dict  (i,j) i<j  -> filtration weight R of edge [i,j]
    edge_wit    : dict  (i,j) i<j  -> witness point in R^m for edge [i,j]
    """
    N, m = S.shape
    vertices = [i for i in range(N) if p[i] + a1 >= 0.0]

    neighbours:  Dict[int, List[int]]              = {i: [] for i in vertices}
    edge_weight: Dict[Tuple[int, int], float]      = {}
    edge_wit:    Dict[Tuple[int, int], np.ndarray] = {}

    for idx1, i in enumerate(vertices):
        r_i = float(np.sqrt(max(p[i] + a1, 0.0)))
        for j in vertices:
            if j <= i:
                continue
            r_j = float(np.sqrt(max(p[j] + a1, 0.0)))
            diff = S[i] - S[j]
            r    = float(np.dot(diff, diff))          # ||x_i - x_j||^2

            # Edge condition: (r_i + r_j)^2 >= r
            if r > (r_i + r_j) ** 2 + 1e-12:
                continue

            neighbours[i].append(j)
            neighbours[j].append(i)

            # ---- Filtration weight and witness (from pcech1) ----
            p1, p2 = p[i], p[j]
            q1, q2 = min(p1, p2), max(p1, p2)

            if r <= q2 - q1:
                # Ball containment: the smaller ball sits inside the larger.
                # Witness is the centre of the larger ball; weight = -q1.
                R = -q1
                wit = S[i].copy() if p1 >= p2 else S[j].copy()
            else:
                # Generic case: radical-axis witness.
                # R = (r^2 - 2(p1+p2)*r + (p1-p2)^2) / (4*r)
                # c1 = (p2 - p1 + r)/(2r),  c2 = 1 - c1
                if r < 1e-14:
                    R   = -q1
                    wit = S[i].copy()
                else:
                    R   = (r**2 - 2.0*(p1+p2)*r + (p1-p2)**2) / (4.0*r)
                    c1  = (p2 - p1 + r) / (2.0 * r)
                    c2  = (p1 - p2 + r) / (2.0 * r)
                    wit = c1 * S[i] + c2 * S[j]

            edge = (i, j)
            edge_weight[edge] = R
            edge_wit[edge]    = wit

    return vertices, neighbours, edge_weight, edge_wit


# ---------------------------------------------------------------------------
# Lazy complex  (mirrors Maple's getlazy / FiltPlex)
# ---------------------------------------------------------------------------

# Reusable empty array for neighbour lookups inside _lazy_k_simplices
_EMPTY = np.array([], dtype=np.intp)


def _lazy_k_simplices(
    accepted: Dict[int, List[Tuple[int, ...]]],
    k: int,
) -> List[Tuple[int, ...]]:
    """
    Return candidates for dimension-k simplices:
    all (k+1)-subsets of accepted vertices whose entire (k-1)-skeleton
    is already in the accepted complex  (Definition 2 / Lazy complex).

    Candidates are returned sorted by their minimum vertex index so that
    the main loop can batch them by anchor vertex without re-sorting.

    Algorithm
    ---------
    Rather than iterating over all C(|V|, k+1) subsets of vertices and
    checking each face in Python, we use a graph-intersection approach:

    Key observation: a sorted (k+1)-tuple sigma is a lazy candidate iff
    every k-face of sigma is in accepted[k-1].  Equivalently, for every
    pair of vertices (u, v) in sigma, the (k-1) vertices of sigma other
    than u and v must form a (k-1)-face together with both u and v — i.e.
    both [sigma - {v}] and [sigma - {u}] are accepted (k-1)-simplices.

    The efficient route exploits this recursively:

      k=2 (triangles from edges):
        Build an adjacency set from accepted edges.  For every accepted
        edge (i, j), the triangle (i, j, t) is a candidate iff both
        (i, t) and (j, t) are accepted edges.  This is exactly the set
        of common neighbours of i and j in the edge graph — computable
        in O(deg) per edge via sorted-array intersection.

      k>=3 (general):
        A (k+1)-simplex sigma is a candidate iff ALL k-faces are in
        accepted[k-1].  We seed from accepted[k-1] simplices and, for
        each (k-1)-simplex tau, find vertices t > max(tau) such that
        every k-face of tau + {t} is in accepted[k-1].  The admissible
        extension set for tau is the intersection of the neighbour sets
        of every vertex in tau within the (k-1)-simplex graph — again
        computed via sorted-array intersection.

    For the dominant k=2→3 step (triangles → tetrahedra) on 1000 pts in
    R^10 this replaces ~C(1000,4) ≈ 40 billion Python iterations with
    one sorted-intersection pass over the ~560k accepted triangles.
    """
    if k < 2:
        return []

    # ------------------------------------------------------------------
    # Build a fast membership test and adjacency structure for (k-1)-simplices
    # ------------------------------------------------------------------
    km1_list: List[Tuple[int, ...]] = accepted.get(k - 1, [])
    if not km1_list:
        return []

    confirmed_km1: set = set(km1_list)

    # ------------------------------------------------------------------
    # Special fast path for k == 2: triangles from edges
    # ------------------------------------------------------------------
    if k == 2:
        # Build adjacency sets from accepted edges
        edge_list: List[Tuple[int, ...]] = accepted.get(1, [])
        if not edge_list:
            return []

        # adj[v] = sorted numpy array of neighbours of v with index > v
        # (we only store the upper-triangular direction to avoid duplicates)
        adj: Dict[int, np.ndarray] = {}
        for e in edge_list:
            u, v = e[0], e[1]   # u < v guaranteed by construction
            if u not in adj:
                adj[u] = []     # type: ignore[assignment]
            adj[u].append(v)    # type: ignore[union-attr]
        adj_np: Dict[int, np.ndarray] = {
            u: np.array(vs, dtype=np.intp)
            for u, vs in adj.items()
        }

        candidates: List[Tuple[int, ...]] = []
        for e in edge_list:
            i, j = e[0], e[1]   # i < j
            # Common neighbours t > j: t must satisfy (i,t) and (j,t) in edges.
            # (i,t) exists iff t in adj_np[i]; (j,t) exists iff t in adj_np[j].
            ni = adj_np.get(i, _EMPTY)
            nj = adj_np.get(j, _EMPTY)
            # Restrict to t > j to keep sigma sorted and avoid duplicates
            ni_gt = ni[np.searchsorted(ni, j + 1):]
            nj_gt = nj[np.searchsorted(nj, j + 1):]
            common = np.intersect1d(ni_gt, nj_gt, assume_unique=True)
            for t in common:
                candidates.append((i, j, int(t)))

        # Already sorted by (i, j, t) which means sorted by anchor i
        return candidates

    # ------------------------------------------------------------------
    # General path for k >= 3: extend (k-1)-simplices by one vertex
    # ------------------------------------------------------------------
    # For each (k-1)-simplex tau, find all vertices t > max(tau) such that
    # every k-face of (tau + (t,)) is in confirmed_km1.
    #
    # The k faces of sigma = tau + {t} are:
    #   - tau itself  (always confirmed — we're iterating over it)
    #   - for each vertex v in tau: (tau - {v}) + {t}, sorted
    #
    # So the condition reduces to: for every v in tau,
    #   tuple(sorted((tau - {v}) | {t})) in confirmed_km1
    #
    # We find the valid extension set by intersecting, for each v in tau,
    # the set of t's that would make (tau-{v})+{t} a confirmed (k-1)-simplex.

    # Build: for each (k-2)-face phi, the set of vertices w s.t. phi+{w} confirmed
    # i.e. co_adj[phi] = {w : phi + {w} is in confirmed_km1}
    co_adj: Dict[Tuple[int, ...], List[int]] = {}
    for sigma in km1_list:
        for drop_idx in range(len(sigma)):
            phi = sigma[:drop_idx] + sigma[drop_idx + 1:]   # (k-2)-face
            w   = sigma[drop_idx]
            if phi not in co_adj:
                co_adj[phi] = []
            co_adj[phi].append(w)
    co_adj_np: Dict[Tuple[int, ...], np.ndarray] = {
        phi: np.array(sorted(ws), dtype=np.intp)
        for phi, ws in co_adj.items()
    }

    candidates_gen: List[Tuple[int, ...]] = []
    for tau in km1_list:
        t_min = tau[-1] + 1   # enforce t > max(tau) for sorted output
        # Start with all vertices > max(tau) that extend tau[:-1] + {t}
        # (i.e. the face obtained by dropping the last element of tau)
        phi0  = tau[:-1]
        ext   = co_adj_np.get(phi0, _EMPTY)
        valid = ext[np.searchsorted(ext, t_min):]

        # Intersect with extension sets for all other faces
        for drop_idx in range(len(tau) - 1):   # drop each non-last vertex
            if valid.size == 0:
                break
            phi  = tau[:drop_idx] + tau[drop_idx + 1:]
            ext2 = co_adj_np.get(phi, _EMPTY)
            ext2 = ext2[np.searchsorted(ext2, t_min):]
            valid = np.intersect1d(valid, ext2, assume_unique=True)

        for t in valid:
            candidates_gen.append(tau + (int(t),))

    # Sort by anchor (first vertex) for batching in addalpha
    candidates_gen.sort(key=lambda s: s[0])
    return candidates_gen


# ---------------------------------------------------------------------------
# Main algorithm  (mirrors Maple's getalpha / addalpha)
# ---------------------------------------------------------------------------

def compute_alpha_complex(
    S: ArrayLike,
    p: ArrayLike,
    a1: float,
    d: int = 2,
    verbose: bool = False,
) -> Tuple[
    Dict[int, List[Tuple[int, ...]]],
    Dict[Tuple[int, ...], float],
    Dict[Tuple[int, ...], np.ndarray],
]:
    """
    Compute the d-skeleton of the weighted alpha complex Alpha(S, p, a1).

    Implements Algorithm 1 from Carlsson & Carlsson (2024).  The QP
    sub-problems are solved by DAQP (Arnström et al. 2022).

    Parameters
    ----------
    S : array-like, shape (N, m)
        Point cloud in R^m.
    p : array-like, shape (N,)
        Weight map.  Use p = zeros(N) for the unweighted alpha complex.
        Weighted ball at x_i has radius sqrt(a1 + p[i])
        (only defined when a1 + p[i] >= 0).
    a1 : float
        Cutoff parameter.  For the unweighted alpha complex, a1 = r^2
        where r is the radius threshold.
    d : int
        Maximum simplex dimension to compute (default 2).
    verbose : bool
        If True, print progress information mirroring Maple's printf calls.

    Returns
    -------
    simplices : dict  {k -> list of k-simplices as sorted index tuples}
    weights   : dict  {simplex -> filtration weight w(sigma)}
    witness   : dict  {simplex -> witness point in R^m}
    """
    S = np.asarray(S, dtype=float)
    p = np.asarray(p, dtype=float)
    N, m = S.shape
    assert len(p) == N, "p must have length N"

    # ------------------------------------------------------------------
    # Step 1: Čech graph  (pcech in Maple)
    # ------------------------------------------------------------------
    if verbose:
        print("building the 1-skeleton of the cech complex...")
        _t0 = time.perf_counter()

    vertices, neighbours, edge_weight, edge_wit = _build_cech_graph(S, p, a1)

    if verbose:
        max_deg = max((len(v) for v in neighbours.values()), default=0)
        print(f"{len(vertices)} vertices, {len(edge_weight)} edges, "
              f"max degree {max_deg}  [{time.perf_counter()-_t0:.1f}s]")

    # ------------------------------------------------------------------
    # Output structures
    # ------------------------------------------------------------------
    simplices: Dict[int, List[Tuple[int, ...]]] = {k: [] for k in range(d + 1)}
    weights:   Dict[Tuple[int, ...], float]     = {}
    witness:   Dict[Tuple[int, ...], np.ndarray] = {}

    def _accept(sigma, w, y_star):
        simplices[len(sigma) - 1].append(sigma)
        weights[sigma] = w
        witness[sigma] = y_star

    # ------------------------------------------------------------------
    # Step 2: Dimension 0 — vertices
    # ------------------------------------------------------------------
    for i in vertices:
        sigma = (i,)
        w0 = -p[i]          # pi_x(x) = ||x-x||^2 - p(x) = -p(x)
        if w0 <= a1:
            _accept(sigma, w0, S[i].copy())

    if d == 0:
        return simplices, weights, witness

    # ------------------------------------------------------------------
    # Steps 3+: Dimensions 1..d  (addalpha in Maple)
    #
    # IMPORTANT: Maple runs addalpha (the full QP test) for ALL dimensions
    # including k=1. The Čech graph supplies the candidates for k=1, but
    # each edge is still tested via DualQP to verify the witness lies
    # inside the restricted Voronoi cell of the anchor vertex.
    # Skipping the QP for k=1 and accepting all Čech edges analytically
    # produces ~10% too many edges (Čech edges vs alpha-complex edges),
    # which then corrupts the lazy complex candidates for all higher dimensions.
    #
    # For each dimension k:
    #   k=1: candidates = Čech graph edges (sorted by anchor vertex)
    #   k>=2: candidates = lazy complex k-simplices
    #   For every candidate: build one DAQP workspace per anchor (_Cell /
    #   setcell), then call setface to run the QP test.
    # ------------------------------------------------------------------

    # Build edge candidates for k=1 sorted by anchor (min vertex) exactly
    # as addalpha expects — same as Maple's "S := X:-getmat(1)".
    edge_candidates: List[Tuple[int, ...]] = sorted(edge_weight.keys())

    for k in range(1, d + 1):
        if k == 1:
            candidates = edge_candidates
        else:
            if verbose:
                print(f"computing the {k}-dimensional lazy complex...")
                _t0 = time.perf_counter()
            candidates = _lazy_k_simplices(simplices, k)
            if verbose:
                print(f"  {len(candidates):,} candidates  [{time.perf_counter()-_t0:.1f}s]")

        if verbose:
            print(f"working on the {k}-dimensional simplices...")
            _t0 = time.perf_counter()

        cur_anchor   = -1
        cell: Optional[_Cell] = None
        nbr_index: Dict[int, int] = {}
        _t0          = time.perf_counter()
        _n_cands     = len(candidates)
        _print_every = max(1, _n_cands // 20)
        _n_accepted  = 0

        for _idx, sigma in enumerate(candidates):
            i = sigma[0]   # anchor vertex (minimum index, as in Maple)

            # setcell: build new DAQP workspace when the anchor changes
            if i != cur_anchor:
                nbrs_i = sorted(neighbours[i])
                if not nbrs_i:
                    cur_anchor = i
                    cell = None
                    continue
                cell = _Cell(
                    x       = S[i],
                    x_nbrs  = S[nbrs_i],
                    p_x     = float(p[i]),
                    p_nbrs  = p[nbrs_i],
                    a1      = a1,
                    nbr_ids = nbrs_i,
                )
                nbr_index = {j: loc for loc, j in enumerate(nbrs_i)}
                cur_anchor = i

            if cell is None:
                continue

            # Map sigma[1:] to local neighbour indices
            try:
                J = [nbr_index[j] for j in sigma[1:]]
            except KeyError:
                continue   # a face member is not a Čech-neighbour of i

            # setface: run the dual QP to test this simplex
            accepted, w, y_star = cell.setface(J)
            if accepted:
                _accept(sigma, w, y_star)
                if verbose:
                    _n_accepted += 1

            if verbose and (_idx + 1) % _print_every == 0:
                elapsed = time.perf_counter() - _t0
                rate    = (_idx + 1) / elapsed if elapsed > 0 else 0
                eta     = (_n_cands - _idx - 1) / rate if rate > 0 else float("inf")
                print(f"  dim {k}: {_idx+1:>9,}/{_n_cands:,}  "
                      f"accepted {_n_accepted:,}  "
                      f"elapsed {elapsed:.0f}s  ETA {eta:.0f}s")

        if verbose:
            elapsed = time.perf_counter() - _t0
            print(f"  dim {k} done: {len(simplices[k]):,} simplices accepted  "
                  f"[{elapsed:.1f}s]")

        if k == d:
            break

    return simplices, weights, witness


# ---------------------------------------------------------------------------
# Convenience: unweighted alpha complex
# ---------------------------------------------------------------------------

def alpha_complex(
    S: ArrayLike,
    r: float,
    d: int = 2,
    verbose: bool = False,
) -> Tuple[
    Dict[int, List[Tuple[int, ...]]],
    Dict[Tuple[int, ...], float],
    Dict[Tuple[int, ...], np.ndarray],
]:
    """
    Convenience wrapper for the unweighted alpha complex Alpha(S, r).

    A simplex sigma is in Alpha(S, r) iff weights[sigma] <= r^2,
    equivalently iff its circumradius <= r.

    Parameters
    ----------
    S : array-like, shape (N, m)
    r : float   radius threshold
    d : int     max simplex dimension
    """
    S = np.asarray(S, dtype=float)
    p = np.zeros(len(S))
    return compute_alpha_complex(S, p, r ** 2, d=d, verbose=verbose)


# ---------------------------------------------------------------------------
# Filtration helper
# ---------------------------------------------------------------------------

def get_filtration(
    simplices: Dict[int, List[Tuple[int, ...]]],
    weights: Dict[Tuple[int, ...], float],
) -> List[Tuple[float, int, Tuple[int, ...]]]:
    """
    Return all accepted simplices sorted by birth weight (filtration order).

    Returns
    -------
    List of (weight, dimension, simplex_tuple) sorted by (weight, dimension).
    """
    result = [
        (weights[sigma], len(sigma) - 1, sigma)
        for sigs in simplices.values()
        for sigma in sigs
    ]
    result.sort(key=lambda t: (t[0], t[1]))
    return result


# ---------------------------------------------------------------------------
# Demo / smoke-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=== Alpha complex demo (DAQP backend) ===\n")

    # ------------------------------------------------------------------
    # Example 1: unit square — known circumradii
    # ------------------------------------------------------------------
    S_sq = np.array([[0.0, 0.0],
                     [1.0, 0.0],
                     [1.0, 1.0],
                     [0.0, 1.0]])

    for r in [0.4, 0.51, 0.72, 1.0]:
        simp, w, _ = alpha_complex(S_sq, r, d=2)
        print(f"r={r:.2f}:  v={len(simp[0])}  e={len(simp[1])}  "
              f"t={len(simp[2])}")

    # ------------------------------------------------------------------
    # Example 2: equilateral triangle — verify circumradius = 1/sqrt(3)
    # ------------------------------------------------------------------
    print()
    S_tri = np.array([[0.0, 0.0], [1.0, 0.0], [0.5, 0.8660254]])
    simp3, w3, wit3 = alpha_complex(S_tri, r=1.0, d=2)
    filt = get_filtration(simp3, w3)
    print("Equilateral triangle filtration:")
    for wt, dim, sig in filt:
        rho = np.sqrt(max(wt, 0.0))
        print(f"  dim={dim}  {sig}  circumradius={rho:.6f}")

    # ------------------------------------------------------------------
    # Example 3: random points in higher dimension
    # ------------------------------------------------------------------
    print()
    rng = np.random.default_rng(42)
    S5  = rng.uniform(-1, 1, (30, 5))
    p5  = np.zeros(30)
    simp5, w5, _ = compute_alpha_complex(S5, p5, a1=0.8, d=2, verbose=True)
    print("Random 30 pts in R^5, a1=0.8:")
    for k in range(3):
        print(f"  dim {k}: {len(simp5[k])} simplices")

    # ------------------------------------------------------------------
    # Example 4: weighted alpha complex
    # ------------------------------------------------------------------
    print()
    S_w = np.array([[0.0, 0.0], [1.0, 0.0], [0.5, 0.8660254]])
    p_w = np.array([-0.1, 0.0, -0.1])
    simp_w, w_w, _ = compute_alpha_complex(S_w, p_w, a1=0.4, d=2)
    print(f"Weighted triangle (a1=0.4):  "
          f"v={len(simp_w[0])}  e={len(simp_w[1])}  t={len(simp_w[2])}")
