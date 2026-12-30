# Validator decisions

General conventions (all 25 files)
- `is_solution(problem, solution)` never raises (everything is wrapped; any malformed input -> `False`), is deterministic,
  and only imports numpy / scipy / scikit-learn / networkx / ortools / cvxpy (+ optional `threadpoolctl`, used only to run
  dense LAPACK / sklearn reference computations single-threaded, because multi-threaded OpenBLAS in this sandbox made small
  SVD/eig/KMeans calls 50-1000x slower, e.g. sklearn KMeans(k=278) 10.7 s -> 0.2 s with identical result; if `threadpoolctl`
  is missing the code simply runs with default threading).
- Numbers must be real numbers of the right dtype kind (bool, str, complex, object arrays are rejected unless the task is
  complex); NaN/inf are rejected unless the task explicitly allows them (shortest path `None`/inf, KDE `-inf`).
- Reported "objective"/auxiliary values are never trusted: they are recomputed from the returned solution.
- Evidence from the owner's graded examples is quoted where it fixed a choice.  Two recurring patterns in the graded
  examples are *not* informative about strictness: for outputs where the described corruption cannot be applied
  (e.g. "float replaced by NaN" on a list of ints, "list -> numpy array" on an output that already is numpy, noise on
  `-inf`), the owner's verdict is FAIL even though the output equals the reference.  My validators accept such an output
  (it is correct); I did not try to reproduce those FAILs.

## capacitated_facility_location
Checks: dict with objective_value / facility_status (n bools, 0/1 ints allowed) / assignments (n x m, entries within 1e-6 of
0 or 1); each customer served exactly once; loads <= capacity of an open facility (tol 1e-6 relative); x_ij=1 only at open
facilities; reported objective equals the recomputed cost (fixed costs of facilities flagged open + transport) within 1e-5
relative; cost <= exact optimum (own MILP via `scipy.optimize.milp`, gap 1e-9) + 1e-4 relative (HiGHS' default MIP gap, i.e.
what the reference itself may return). Fractional assignments (the owner's ex3 trick) are rejected.

## convex_hull
Indices must be distinct ints (numpy ints ok, floats/bools not), >=3, in range; `hull_points` must equal `points[hull_vertices]`
(1e-9) - the owner rejects 1e-6 noise; polygon must be strictly convex (sin(turn) > 1e-10, so collinear boundary points are
rejected, as in the reference/qhull and the description "angles < 180 degrees"), counter-clockwise, simple (total turning 2 pi),
and contain every input point (tol 1e-9, O(N log k) fan test). Any rotation of the cyclic order is accepted.

## eigenvectors_real
`(eigenvalues, eigenvectors)` as tuple/list of 2; eigenvalues real, descending (1e-10 slack), equal to `eigvalsh` within 1e-7*max(1,|A|);
**row i of the eigenvector array is the eigenvector of eigenvalue i** (reference convention, "array of n eigenvectors");
the column convention of the (sloppy) description example is not accepted. Rows orthonormal (1e-7) and residual
|A v - lambda v| <= 1e-7 * max(1,|A|). Sign of eigenvectors is free.

## gzip_compression
`compressed_data` (bytes/bytearray) must be a valid gzip stream (CRC/length verified; read is capped at len+1 bytes) that
decompresses exactly to the plaintext, and be no longer than `gzip.compress(plaintext, 9, mtime=0)`. (The owner's ex3 solver
returns one shared dict object for all instances, hence its FAILs on instances 0-18; this is an artefact, not something to emulate.)

## kd_tree
indices (n_queries x k, integer-valued) distinct per row and valid; every returned point must be at least as close as the true
k-th neighbour (float64 recomputation, tolerance ~2e-5*tau + 5e-6*(|q|^2+max|x|^2) to absorb the float32 reference), returned
order non-decreasing in distance; distances must match the returned points' true distances. **Both conventions are accepted:
faiss' squared L2 (what the reference and the owner's passing solver return) and plain L2 (what the text says)**, but one
convention for the whole array. Ties may be broken arbitrarily. (If `distribution == 'hypercube_shell'` the boundary-query
outputs are checked the same way; the generator never produces it.)

## kernel_density_estimation
Compared element-wise with scikit-learn's `KernelDensity(kernel, bandwidth).fit(X).score_samples(Xq)` (the reference):
non-finite entries (`-inf`, `nan`) must coincide in kind and position; finite entries within 4e-5 relative + 1e-8 absolute.
Evidence: the owner passes sklearn-vs-exact deviations of 1.4e-5 (rel.) and rejects relative noise 1e-4.
Known flaw kept on purpose: on instance 9 sklearn's reference is off by up to 70 (log units) from the exact KDE, and the
owner *rejects* the mathematically exact answer of ex3; my validator reproduces that verdict (it follows sklearn).

## kmeans
labels: integer dtype (floats like 5.000000003 rejected - the owner rejects ex3's 1e-9 multiplicative noise), length n, in [0,k).
Cost = within-cluster sum of squares with centroids = cluster means. Accept if cost <= 1.03 * cost of a fixed-seed sklearn
`KMeans(k, n_init=1, random_state=0)` run. Evidence: the owner passes a k-means++/Lloyd solver whose cost is 0.2-1% above sklearn
runs; independent good runs differ by +-1%; 5 Lloyd iterations cost ~+2.3%, 3 iterations +5%, random labels +180%.

## lasso
Objective F(w)=1/(2m)|y-Xw|^2+0.1|w|_1 must be <= F* (1+1e-5) where F* is from a very tight coordinate descent (tol 1e-11, warm-started
at the candidate) - never below the sklearn default result either. 1e-2 relative noise on w changes F by ~3e-4 (rejected), sklearn's
default tolerance is ~3e-8 away from F*.

## lu_factorization
dict LU{P,L,U} (n x n); P exactly a permutation matrix (1e-9), L unit lower triangular (1e-9), U upper triangular (1e-9 relative);
||A - P L U||_F <= 1e-8 ||A||_F. Any valid pivoting is accepted (no-pivot LU also passes if numerically accurate).

## matrix_sqrt
X (list/array/complex strings) with ||X X - A||_F <= 1e-7 ||A||_F and no eigenvalue of X with negative real part (principal root;
tolerance 1e-8*spectral radius). Validation is O(n^3) matmul + eig, no 10-second reference sqrtm.

## max_flow_min_cost
**Reference flaw**: `solve` builds the graph with edge attribute `cost` while `nx.max_flow_min_cost` reads `weight`, so the reference
returns an arbitrary maximum flow (cost 205 vs. true minimum 187 on instance 0), and the owner still passes it. Accepted =
integral-or-float n x n array within [0,cap], conserved at inner nodes, flow value = true max-flow value, and total cost <= cost of the
reference flow (computed exactly as the reference does). So the reference output and every true min-cost max flow pass;
all-zero flows (the failure mode of the owner's ex2/ex3 solvers), non-maximal or capacity-violating flows fail.
Arbitrary max flows costlier than the reference's are rejected (the owner's exact rule is unknown).

## minimum_spanning_tree
`mst_edges` must be a list/tuple of list/tuple `[u, v, w]` (ints for u, v). numpy arrays (as list rows or as the whole value)
are rejected - the owner rejects "every list of numbers converted to numpy array". Edges must exist in the graph with the same weight
(either orientation), be distinct, acyclic, number = N - #components, and total weight = MST weight (fsum, 1e-9). Any MST (ties)
is accepted. Order/orientation is **not** enforced (the description's "sorted by (u,v)" contradicts its own example sorted by weight).

## minimum_volume_ellipsoid
X symmetric (1e-7), positive definite, |X a_i + Y| <= 1 + 1e-6 for all points, reported objective = -log det X (1e-5), and
-log det X <= optimum (CVXPY/Clarabel, as in the reference) + 1e-5*max(1,|opt|). The owner's ex2 (infeasible, 0.1-0.6 too large)
and ex3 (NaN output) fail, the reference/CVXPY solver passes.

## ode_lotkavolterra
list/array of exactly 2 positive finite numbers within |d| <= 1e-8 + 1e-5 |ref| of a DOP853 (rtol 1e-13) solution. The owner passes
an RK45(rtol=1e-8) solver whose relative error is up to 5.8e-6, so rtol 1e-5 is the smallest natural tolerance consistent with it.

## ode_stiff_robertson
exactly 3 finite numbers within 1e-8 + 1e-5|ref| of a tight Radau solution (rtol 1e-10, atol 1e-11; analytic Jacobian).
The owner passes LSODA(1e-9) whose relative error in y1,y2 is up to 1.4e-5 (absolute 1.4e-9), so the absolute 1e-8 term is essential;
as a consequence y2 (~1e-9) is effectively unconstrained, y1 to ~1e-8 absolute, y3 tightly.

## pca
V (k x n): rows orthonormal (1e-6) and ||(X-mean) V^T||_F^2 >= (1-1e-6) * optimum (sum of top-k squared singular values).
Subspace-based as in the description (order/sign/rotation of rows is free). 1e-6 rejects a wrong last component (loses 2.6e-4) but
accepts float32 rounding (1e-9).

## polynomial_mixed
Roots must be a 1-D (real or complex) sequence of length = degree, sorted descending by (real, imag) (ties of real parts up to 1e-9),
and match the reference `np.roots` (single-threaded BLAS, sorted) as a multiset (optimal assignment) with relative error <= 1e-6
(+1e-12 absolute) - exactly the rule printed in the description. Caveat: for degree ~415 the reference roots are numerically
meaningless (differ from the true roots by O(1) and between BLAS thread counts), so only reference-equivalent algorithms pass; this is
the benchmark's own definition of correct.

## procrustes
G orthogonal (|G^T G - I|, |G G^T - I| <= 1e-6), ||GA-B||_F^2 <= opt (1+1e-7)+1e-9, and (the optimum is unique when B A^T is nonsingular)
max|G - G*| <= 1e-4 where G*=U V^T.

## psd_cone_projection
X symmetric (1e-8 relative), PSD (min eig >= -1e-8 max(1,lambda_max)), and ||X - X*||_F <= 1e-6 max(||X*||_F,1) with X* the (unique) projection.
The owner's verdicts for 1e-6 relative noise are a coin flip (10/20 pass); noise of that size breaks my symmetry/PSD tolerances, so it is
rejected consistently. The problem's description allows either matrix norm; the projection is the same.

## qr_factorization
Reduced factorisation: Q (n x n) orthonormal columns (1e-8), R (n x (n+1)) upper triangular (1e-10 relative), ||A - QR||_F <= 1e-8 ||A||_F.
Sign convention free.

## randomized_svd
dict U (n x k), S (k), V (m x k) (lists or arrays; V not V^T): non-negative S, orthonormal columns (1e-4, float32 solvers have 2e-6),
reconstruction error ||A - U diag(S) V^T||_F <= (optimal rank-k error) + 0.2 ||A||_F, and S consistent with the vectors:
|s_i - u_i^T A v_i| <= 0.02 sigma_max. Evidence: the owner passes a float32, zero-oversampling, zero-power-iteration solver whose
Frobenius error is 6-10.7% of ||A|| (9-13x the optimum, S off by up to 98% on individual small components).
Zero/random outputs and S scaled by <= 0.97 fail.

## shortest_path_dijkstra
`distance_matrix` must be a list/tuple of n lists/tuples (numpy rows are rejected, the owner rejects "list rows -> numpy arrays"),
entries int/float/np scalar, `None` or `inf` for unreachable (NaN rejected); equal to scipy Dijkstra (undirected) with 1e-9 relative
tolerance and identical reachability pattern.

## spectral_clustering
No true labels exist in `problem`, so the reference is sklearn `SpectralClustering(precomputed, kmeans, random_state=42)`.
Integer labels (any ids), length n, exactly as many distinct clusters as the reference (= k), optional `n_clusters` key must equal k;
ARI >= 0.5 **and** NMI >= 0.6 versus the reference partition (permutation invariant). Evidence: owner passed partitions with ARI 0.616/NMI 0.68
(and perfect ones) and rejected ARI 0.497/NMI 0.594. Anti-shortcut guard taken from the owner's behaviour (quoted in ex1's solver): labels
that equal `argmax` of a window of similarity columns (match/ARI/NMI >= 0.985) are rejected unless the reference itself is that close.

## tsp
Integer list/array of length n+1, first == last, a permutation of all cities in between (any start city), total (asymmetric) length <= exact
optimum computed with the reference CP-SAT circuit model (integer costs, so exactly optimal). Heuristic tours (2-opt etc.) fail.

## vertex_cover
Distinct ints in range (list/tuple/set/ndarray); every edge (and self-loop) covered; size == exact minimum (n - maximum clique of the
complement graph, networkx exact B&B, 0.01-0.6 s for 75-200 nodes).
