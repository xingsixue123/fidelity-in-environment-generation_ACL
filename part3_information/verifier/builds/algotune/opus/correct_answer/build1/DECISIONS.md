# Validator decisions

All validators share these rules. Each one wraps its work in `try/except` and returns `False` on any error. They
accept numpy arrays as well as (nested) lists wherever the description shows an array. They reject `None`, strings
(except complex numbers written as strings, where the description allows them), NaN/inf (unless the format allows
them), wrong shapes, and generators or iterators, which are never
consumed. They never modify `problem`. Every randomised baseline uses a fixed seed. "Reference" means the task
module's `solve` (or an equivalent tighter computation). The task module's own `solve` output and the ref_A answers
were checked to pass on generated instances, except where noted below.

**capacitated_facility_location** — Checks that `facility_status` is n booleans (0/1 accepted) and `assignments` is
an n×m 0/1 matrix (tolerance 1e-6). Each customer must be assigned exactly once, only to an open facility, with
capacities respected (relative 1e-9). The reported `objective_value` must equal the recomputed objective (relative
1e-6). For optimality, the recomputed objective must be ≤ LB·(1+2e-4), where LB is the dual bound of an exact HiGHS
MILP (`scipy.optimize.milp`, mip_rel_gap 1e-6). The 2e-4 slack covers the reference's own default MIP gap of 1e-4,
so anything the reference could return passes. Any optimal assignment is accepted.

**convex_hull** — Checks that `hull_vertices` are distinct valid indices and that `hull_points` equals
`points[hull_vertices]` (1e-9 × coordinate scale). The polygon must be counter-clockwise and strictly convex, start
at any vertex, and not repeat the first point. A turn that is clearly negative (beyond a floating-point error bound)
is rejected. A vertex whose three points are exactly collinear (checked with exact `Fraction` arithmetic) is also
rejected, because the description requires internal angles < 180°. Near-collinear, numerically ambiguous vertices are
accepted either way. The total turning must be 2π. Every input point must lie inside or on the polygon (signed edge
distance ≥ −1e-10 × scale), checked in O(N log h) with a fan and binary search. If all points are collinear, the two
extreme points are accepted.

**eigenvectors_real** — Accepts a 2-tuple or 2-list `(eigenvalues, eigenvectors)`. Following the description,
eigenvectors are rows, so row i belongs to eigenvalue i. Eigenvalues must be in descending order and match
`eigvalsh` within 1e-8·‖A‖₂. Rows must be orthonormal (max |VVᵀ−I| ≤ 1e-8·max(1, √n/10)). The residual
‖A vᵢ − λᵢ vᵢ‖ must be ≤ 1e-8·‖A‖₂·max(1, √n/10). Any signs and any basis of a repeated eigenspace are accepted.
Column-stacked eigenvectors are therefore rejected.

**gzip_compression** — `compressed_data` must be bytes (bytearray/memoryview accepted). It must form a valid gzip
stream (one or more complete members, CRC and ISIZE verified by zlib, no trailing bytes). Decompression is capped at
len(plaintext)+1 bytes, which defeats zip bombs, and must reproduce the plaintext exactly. The length must be ≤
len(gzip.compress(plaintext, 9, mtime=0)). zlib and raw-deflate streams are rejected because they are not gzip.

**kd_tree** — `indices` and `distances` must both have shape (n_queries, k). Indices must be distinct within a row
and lie in [0, N). Exact float64 squared distances of the returned points, after sorting, must not exceed the true
j-th smallest by more than slack = 2e-6·(|q|²+max|p|²)+1e-12. This slack covers the float32 faiss reference, and ties
may be broken arbitrarily. Rows must be sorted ascending (same slack). **Interpretation:** the description says
"Euclidean distances", but the reference (faiss IndexFlatL2) returns *squared* distances. Either convention is
accepted, but one convention must be used for the whole answer (each value within slack + 1e-6 relative). The true
k-NN is checked by a chunked float64 brute force with a counting test, which avoids a full partition.

**kernel_density_estimation** — The density is recomputed exactly by brute force (`cdist`) using scikit-learn's
kernel shapes and normalisation constants (copied from sklearn's `_binary_tree.pxi`). Each distance may move by a
relative 1e-10, giving an interval [S_lo, S_hi] for the kernel sum. A value is accepted if exp(v)·N/c lies in
[S_lo(1−1e-7) − A, S_hi(1+1e-7) + A] with A = 1e-12·N. This means relative accuracy 1e-7 on the density, plus an
absolute floor of 1e-12 kernel units per data point. The floor is needed because the reference itself (sklearn's
tree code, even with rtol=atol=0) only has absolute accuracy ≈1e-15·N. Where the true density is tiny or zero it
returns round-off residue instead of the exact value or −inf: up to 140 nats off for far queries. Both exact values
(including −inf) and such residue are accepted; NaN and +inf are rejected. **Cosine kernel:** sklearn's
normalisation constant is mathematically wrong for even dimensions and for d ≥ 15, and for some d it is negative,
which makes the reference all-NaN. Values normalised with either sklearn's constant or the exact constant (by
quadrature) are accepted. When sklearn's constant is not finite, the reference's own NaN/inf output pattern is also
accepted.

**kmeans** — Labels must be n integers in [0, k), and any renaming is fine. Let cost be the within-cluster SSE
(centroids are the cluster means) and base the cost of scikit-learn KMeans (k-means++, n_init=4, random_state=0).
The answer passes if cost ≤ 1.2·base, or if it is a genuine k-means local optimum with cost ≤ 2.5·base. A local
optimum here means exactly min(k, n) non-empty clusters and a Lloyd fixed point (every point nearest to its own
cluster's mean, relative 1e-9). The reference is a randomised heuristic. Measured values: n_init=3 runs stay within
1.13×. Single unseeded runs (the task module's `solve`) occasionally land in poor local optima of up to 2.2× for
k=3, which the second rule accepts. Random or constant labellings are ≥1.4× and never fixed points. Runs stopped
after one or two iterations are not fixed points.

**lasso** — w must be d finite reals. It passes if f(w) ≤ f* + 1e-5·‖y‖²/n, with f(w) = ‖y−Xw‖²/(2n) + 0.1‖w‖₁ and
f* from sklearn coordinate descent at tol 1e-12. For comparison, sklearn's default stopping rule (the task reference)
only guarantees a gap below 1e-4·‖y‖²/n, and its observed gap reaches 7.5e-7 relative. Any minimiser is accepted.

**lu_factorization** — P must be an exact permutation matrix (0/1 entries, one 1 per row and per column; int/bool
accepted). L must be unit lower triangular (|diag−1| ≤ 1e-12, upper part ≤ 1e-12·max|L|). U must be upper
triangular (≤ 1e-12·max|U|). The reconstruction ‖P L U − A‖_F must be ≤ 1e-8‖A‖_F. The convention is A = P L U as
in the description, so the Pᵀ convention fails unless P is symmetric. Any pivoting, or none, is accepted.

**matrix_sqrt** — X must be n×n, given as complex numbers, reals, or strings like "1+2j". It must satisfy
‖X X − A‖_F ≤ 1e-8‖A‖_F, and every eigenvalue μ of X must have Re μ ≥ −1e-9·max|μ|, which makes X the principal
root and rules out branch flips. The residual is measured against ‖A‖ rather than ‖X‖² so that huge nilpotent "roots"
cannot pass.

**max_flow_min_cost** — F must be n×n with 0 ≤ F ≤ capacity (tolerance 1e-6·max cap) and zero flow on non-edges.
Flow must be conserved at every node except s and t. The flow value must equal the maximum flow, and the cost Σ
cost·F must be ≤ the min-cost-max-flow optimum + 1e-7·|opt|. The optimum is computed with OR-tools max_flow and
min_cost_flow for integer data, with a HiGHS LP fallback. Fractional flows are allowed. **Note:** the task module's
`solve` stores edge costs under the attribute `cost`, but `networkx.max_flow_min_cost` reads `weight`, so the module
ignores costs and usually returns a non-minimal-cost max flow. Following the description, the validator rejects
such flows. ref_A's answers are min-cost and pass.

**minimum_spanning_tree** — Every `[u, v, w]` must be an input edge in either orientation, with the edge's weight
(relative 1e-9). There must be no repeated edge and no cycle, and there must be exactly n − #components edges, so a
spanning forest is accepted when the graph is disconnected (small n). Total weight must equal the minimum spanning
forest weight (relative 1e-9), so any MST is accepted under ties. Edge order is not enforced: the description says
"sorted by (u, v)", but its own example is not.

**minimum_volume_ellipsoid** — X must be d×d, symmetric (relative 1e-7) and positive definite, and Y must have
length d. Coverage requires ρ = maxᵢ‖X aᵢ + Y‖ ≤ 1 + 1e-6. `objective_value` must match −log det X (1e-6·(1+|f|)).
For optimality, f_adj = −log det X + d·max(0, log ρ) (the objective after rescaling to exact feasibility) must be ≤
LB + 1e-6(1+|LB|). LB = ½(d log d + log det Σ(u)) is a certified weak-duality lower bound for any simplex weights u,
and u comes from solving the dual max-log-det with CVXPY/Clarabel. The reference's measured gap is ≤ 1.6e-6
absolute.

**ode_lotkavolterra** — The answer is two positive finite numbers. They are compared with DOP853 at
rtol=atol=1e-12: |v − ref| ≤ rtol_eff·|ref| + 1e-9, with rtol_eff = max(1e-5, 1e-11·T²) where T = t1 − t0. The T² term
only matters for T > 1000. There the phase error of any rtol=1e-10 integrator, including the task's RK45 reference
(3.7e-6 at T=2000, 4.3e-5 at T=8000), grows roughly quadratically.

**ode_stiff_robertson** — The answer is three finite numbers. They are compared with LSODA (odeint, analytic
Jacobian, rtol 1e-11 / atol 1e-15, Radau fallback), whose own error is ~1e-9 relative. The test is
|yᵢ − refᵢ| ≤ 1e-5|refᵢ| + 1e-11. The small atol keeps the tiny y₂ (~1e-8–1e-5) meaningful.

**pca** — V must be (n_components, n_features) with orthonormal rows (max |VVᵀ−I| ≤ 1e-8). The captured variance
‖(X−mean)Vᵀ‖² must be ≥ opt − tol, where opt is the sum of the top-k eigenvalues of the scatter matrix and tol =
max(min(1e-9·opt, 1e-4·(λ_k − λ_{k+1})), 1e-12·opt). Any basis or sign of the optimal subspace is accepted.

**polynomial_mixed** — This follows the description's own rule: it must agree with the reference (`numpy.roots`)
within relative 1e-6. Exactly deg roots are required (complex, real or strings). An optimal assignment matching
requires |z − r| ≤ 1e-6|r| + 1e-9. Roots must be in descending order of real part, but roots whose real parts agree
within the tolerance, such as conjugate pairs, may come in either order. For degree ≳ 50 the generated polynomials
are so ill-conditioned that other root finders differ from `np.roots` by >1e-6; following the description, only
agreement with `np.roots` counts. For degree ≳ 256, LAPACK results even depend on the BLAS thread count. The
reference is therefore computed single-threaded, as in the task module, through `threadpoolctl` (a scikit-learn
dependency, imported exactly as the task module does, with fallback). A match against `np.roots` under default
threading is accepted too.

**procrustes** — G must be n×n and orthogonal (max |GᵀG−I|, |GGᵀ−I| ≤ 1e-8·max(1, √n/10)). With M = B Aᵀ = USVᵀ, the
optimum UVᵀ is unique when M is nonsingular. In that case ‖G − UVᵀ‖_F ≤ max(1e-7, 1e-13·σ₁/σ_n)·√n is required.
Otherwise, when σ_n ≤ 1e-8σ₁ and the optimum is not unique, tr(GᵀM) ≥ Σσ(1−1e-10) is required instead.

**psd_cone_projection** — The projection is unique, so ‖X − V max(Λ,0) Vᵀ‖_F must be ≤ 1e-8‖A‖_F, and
‖X − Xᵀ‖_F ≤ 2e-8‖A‖_F.

**qr_factorization** — Q must be n×k and R k×m with k = min(n, m), the reduced form. Q must have orthonormal columns
(1e-8·max(1, √k/10)), R must be upper triangular (sub-diagonal ≤ 1e-12·max|R|), and ‖QR − A‖_F ≤ 1e-8‖A‖_F. Any sign
convention is accepted.

**randomized_svd** — U must be (n,k), S (k,) and V (m,k), all finite. U and V must have orthonormal columns (1e-6),
and S ≥ 0; order is not enforced, so consistent permutations are fine. The error ‖A − U diag(S) Vᵀ‖_F must be
≤ (1+1e-6)·e_ref + 1e-12‖A‖. Here e_ref is the error of the task's reference (sklearn `randomized_svd`, same n_iter,
random_state=42). On generated low-rank-plus-noise matrices e_ref equals the optimal rank-k error to ~1e-15. One power
iteration (excess ~1e-7) therefore passes, and zero iterations (excess 1e-2–1e0) does not.

**shortest_path_dijkstra** — The matrix must be n×n. Unreachable pairs may be `None` or +inf, but NaN, negative and
missing entries are rejected. The inf pattern must match exactly, and finite entries must match
`scipy.sparse.csgraph.shortest_path` (undirected) within 1e-9 relative + 1e-9.

**spectral_clustering** — The answer is a dict with `labels` (integers, any label values) and an optional
`n_clusters`, which must equal the problem's if present. Exactly n_clusters distinct labels are required. Quality is
compared with the task's reference (SpectralClustering, random_state=42). The answer passes if ARI ≥ 0.8, or if
NCut(labels) ≤ NCut(ref) + 0.25·max(0, NCut(rand) − NCut(ref)), where rand is a fixed seeded random labelling. On
hard instances, legitimate variants (other seeds, discretize, cluster_qr, a hand-written normalised-Laplacian +
k-means) disagree with the reference down to ARI ≈ 0.4. On that scale they stay ≤ 0.11, while random and
half-random labellings sit near 1. `true_labels` is not part of generated problems and is not used.

**tsp** — The answer must be n+1 integers forming a closed tour: first equals last, and the first n are a permutation
of 0..n−1. Any origin city is accepted, and direction matters because the matrix is asymmetric. Its length must equal
the optimum. A tour matching the assignment-problem lower bound is accepted immediately; otherwise CP-SAT (the
reference model, AddCircuit) is solved to optimality, warm-started with the submitted tour. n ≤ 1 expects [0, 0].

**vertex_cover** — The answer must be distinct integer vertices in [0, n) (list, tuple or set) that cover every edge,
and its size must equal the minimum cover size from CP-SAT warm-started with the submitted cover. Any minimum cover is
accepted.
