# Validator decisions

General conventions (all 25 files):
- Each file defines `is_solution(problem, solution) -> bool`. The whole body is wrapped in
  `try/except Exception: return False`, so it never raises. It always returns a real `bool`.
- Validators are deterministic. Any randomized reference is recomputed with a fixed seed, and the
  polynomial reference is pinned to single-threaded BLAS.
- Numeric containers may be Python lists/tuples or numpy arrays unless stated otherwise. Rejected
  everywhere: `None`, strings, wrong shapes or lengths, ragged or object arrays, booleans where
  numbers are expected, NaN, and ±inf (except where the task gives inf a meaning).
- Optimal values are recomputed exactly where that is cheap (MILP, CP-SAT, LP, eigen-solvers).
  Where only a heuristic reference exists, or the owner's verdicts show that the reference itself is
  the yardstick, the validator compares against the recomputed reference.
- Tolerances were chosen to satisfy three constraints:
  - Float64 results from any reasonable algorithm pass with a wide margin.
  - A `1e-9` relative perturbation passes for the float-valued tasks.
  - Every graded owner verdict that is deterministic is reproduced. 0 mismatches over the graded
    examples, except the randomly noised outputs noted for `kernel_density_estimation` and
    `psd_cone_projection`, whose exact noise draws cannot be reproduced.
- Owner evidence used throughout: "relative noise" outputs behave like Gaussian noise (see
  `psd_cone_projection`). For `minimum_spanning_tree` and `shortest_path_dijkstra`, numpy-array
  outputs are rejected because the owner rejects them.

## Per task

- **capacitated_facility_location**:
  - Requires binary `y` (bools, or numbers within 1e-5 of 0/1) and binary `x` (within 1e-5).
  - Every customer is assigned to exactly one open facility, and capacities hold within 1e-6·cap.
  - The reported objective must equal the objective recomputed from `(y, x)` within 1e-5 relative.
  - That objective must be ≤ the true optimum (HiGHS MILP via `scipy.optimize.milp`, gap 0) + 1e-6
    relative. Fractional `x` is rejected because the description says `x_ij ∈ {0,1}`.
- **convex_hull**:
  - `hull_vertices`: ≥3 distinct valid indices. `hull_points` must equal `points[hull_vertices]`
    within 1e-8·max(1,|coord|).
  - The polygon must be strictly convex and counter-clockwise, with each turn checked exactly using
    `Fraction`. Collinear vertices are rejected (the description requires angles < 180°).
  - Total turning must be 2π (simple polygon), and all points must lie inside or on the polygon
    (tolerance 1e-10·scale; checked via the Qhull extreme points). Any start vertex is accepted.
- **eigenvectors_real**:
  - The answer is a 2-sequence `(eigenvalues, eigenvectors)`, where row i of `eigenvectors` is
    eigenvector i. Eigenvalues must be descending and match `eigvalsh` within 1e-8·max(1,‖A‖₂).
  - Rows must be orthonormal (max|VVᵀ−I| ≤ 1e-8), and each residual ‖Av−λv‖ ≤ 1e-8·max(1,‖A‖₂).
  - Any signs and any basis within degenerate eigenspaces are accepted.
- **gzip_compression**:
  - `compressed_data` must be `bytes`/`bytearray` holding a valid gzip stream (multi-member allowed,
    no trailing garbage). It must decompress, with bounded output, exactly to the plaintext.
  - Its length must be ≤ `len(gzip.compress(plaintext, 9, mtime=0))`.
- **kd_tree**:
  - Indices and distances must have shape `(n_queries, min(k, n_points))`, with valid, distinct
    indices per query.
  - The returned points must be an exact k-NN set: each true squared distance ≤ the true k-th
    smallest + tolerance. Distances must be ascending and equal the true distances of the returned
    points.
  - Squared L2 (the faiss reference) or plain Euclidean (the description) is accepted, applied
    consistently. Tolerance: 1e-5 relative + 5e-6·(|q|²+|p|²), i.e. 10× the float32 error of faiss.
- **kernel_density_estimation**:
  - Compared element-wise with the recomputed sklearn reference: |x−ref| ≤ 1e-4·|ref| + 1e-6.
    Non-finite entries (-inf, and the NaN that sklearn's high-dimensional cosine kernel produces)
    must coincide exactly with the reference's.
  - The owner fails a mathematically exact solver on graded instance 9, where sklearn is off by 70
    in log-density. The reference, not the exact KDE, is therefore the yardstick.
  - The rtol lies inside the window the graded data allows ([1.4e-5, ~1e-4]).
- **kmeans**:
  - Labels: length n, integers (integral floats tolerated) in `[0, k)`.
  - The within-cluster SSE (each cluster scored around its own mean) must satisfy
    `0.95·cost ≤ ref_cost + 1e-5`. `ref_cost` comes from `sklearn KMeans(k, random_state=0)`.
  - k-means is NP-hard and the reference is a single local optimum, hence the ~5% band.
- **lasso**:
  - `w` must be a finite length-d vector with `f(w) ≤ f(w_ref) + 1e-6·max(1,|f(w_ref)|)`.
  - `f` is the stated objective and `w_ref` is the deterministic sklearn reference.
- **lu_factorization**:
  - `P` must be a permutation matrix (entries within 1e-7 of 0/1). `L` must be unit lower triangular
    and `U` upper triangular (off-pattern entries ≤ 1e-7·max(1, max entry)).
  - ‖PLU−A‖_F ≤ 1e-7‖A‖_F, using the description's convention `A = P·L·U` (a transposed P is
    rejected). Partial pivoting is not required.
- **matrix_sqrt**:
  - X: n×n complex. Accepted entry types: complex, real, numpy, or strings like "1+2j" (as in the
    description).
  - ‖X²−A‖_F ≤ 1e-7‖A‖_F, and every eigenvalue of X must have real part ≥ −1e-9·max(1,‖X‖₂).
    Together these single out the principal root.
- **max_flow_min_cost**:
  - n×n flow, fractional allowed. Requires 0 ≤ f ≤ cap (tolerance 1e-6·max cap), f = 0 off the
    edges, conservation at the inner nodes, and net outflow of s = max-flow value.
  - Cost must be ≤ the cost of the reference flow. The reference calls
    `networkx.max_flow_min_cost` without `weight="cost"`, so it ignores costs and is usually *not*
    cost-optimal. The owner accepts it, so its cost is the bar; every true min-cost max flow is
    cheaper and passes.
- **minimum_spanning_tree**:
  - `mst_edges` must be a Python list/tuple of `[u, v, w]` lists/tuples. numpy arrays are rejected:
    the owner's validator errors on them.
  - Edges must exist with exactly the graph's weight (1e-12 relative). Either orientation is
    accepted. The list must be sorted by `(min, max)` with no duplicates, as the description says.
  - The edges must form a spanning tree/forest of maximal size whose total weight equals the Kruskal
    optimum (1e-9 relative). Any MST is accepted when ties exist.
- **minimum_volume_ellipsoid**:
  - X must be symmetric (1e-6 relative) and positive definite, and all points covered:
    max‖Xa+Y‖ ≤ 1+1e-6.
  - The reported objective must equal −log det X within 1e-5 relative.
  - Effective objective: −log det X + d·log(max(1, max‖Xa+Y‖)), i.e. the objective after shrinking
    the ellipsoid to exact feasibility. It must be ≤ the CVXPY/CLARABEL optimum + 1e-5 relative.
- **ode_lotkavolterra**:
  - Exactly 2 finite, strictly positive numbers (positivity is required by the description).
  - |y−ref| ≤ 1e-8 + 1e-5|ref|, against the reference RK45 (rtol = atol = 1e-10) recomputed here.
    The graded rtol-1e-8 solver deviates by up to 5.8e-6.
- **ode_stiff_robertson**:
  - Exactly 3 finite numbers with |y−ref| ≤ 1e-8 + 1e-5|ref|, against the reference Radau
    (rtol 1e-11, atol 1e-9).
  - The atol is needed: the graded odeint solver deviates by 2.3e-5 *relative* on y₁ ≈ 7e-5, and
    the owner passes it.
- **pca**:
  - V must be a finite (n_components × n_features) matrix with orthonormal rows
    (max|VVᵀ−I| ≤ 1e-6).
  - Row i must capture the i-th principal variance: |‖X_c v_i‖² − λ_i| ≤ 1e-6·λ_i + 1e-10·λ₁, where
    λ comes from the eigenvalues of X_cᵀX_c.
  - Component order therefore matters (the owner rejects reversed rows); signs do not.
- **polynomial_mixed**:
  - The description's rule: agree with the reference (`np.roots` under single-threaded BLAS, exactly
    as `solve`) to relative error 1e-6, measured as ‖cand−ref‖₂/‖ref‖₂ after an optimal root matching.
  - The list must be sorted by real part, descending (tolerance 1e-5·scale). Exact ties (conjugate
    pairs) must be ordered by descending imaginary part.
  - Accepted entry types: numbers or complex strings. Degree-415 roots are so ill-conditioned that
    only the reference computation is a usable yardstick.
- **procrustes**:
  - G must be orthogonal (max|GᵀG−I| ≤ 1e-6) and match the unique optimum UVᵀ (from the SVD of BAᵀ)
    entry-wise within 1e-6.
  - If BAᵀ is numerically singular, the objective test ‖GA−B‖² ≤ f* + 1e-9 relative is used instead.
- **psd_cone_projection**:
  - X must be symmetric (|X−Xᵀ| ≤ 1e-8 + 1e-5|Xᵀ|).
  - All `np.linalg.eigvals(X)` real parts must be ≥ −1e-5. This absolute threshold reproduces the
    owner's ~50% pass rate on outputs with relative noise 1e-6. A uniform-noise model cannot explain
    that rate, which is how the noise was identified as Gaussian.
  - ‖X−X*‖_F ≤ 1e-5·max(1,‖X*‖_F), where X* is the eigh projection (unique), so the objective is
    optimal as well.
- **qr_factorization**:
  - Q must be n×min(n,m) with orthonormal columns (1e-7), R must be upper triangular (1e-7
    relative), and ‖QR−A‖_F ≤ 1e-7‖A‖_F.
  - Any sign convention is accepted.
- **randomized_svd**:
  - U (n×k) and V (m×k) must have orthonormal columns (1e-5, float32-friendly). S must be
    non-negative and descending.
  - Relative reconstruction error e must satisfy e ≤ e* + 0.3·(1−e*), where e* is the optimal rank-k
    error, i.e. the answer captures ≥ 70% of the achievable improvement over 0.
  - This is deliberately lenient: the owner passes a float32, zero-power-iteration solver whose
    error is ~10× optimal (e ≈ 0.11 vs e* ≈ 0.008).
- **shortest_path_dijkstra**:
  - `distance_matrix` must be a Python list/tuple of n row lists/tuples; numpy is rejected because
    the owner rejects it. Unreachable entries are `None` or `+inf`, and the pattern must match the
    true one.
  - Finite entries: |d−ref| ≤ 1e-8 + 1e-5|ref|, against scipy Dijkstra (undirected).
- **spectral_clustering**:
  - Labels: length n, integers, at most k distinct values, ≥2 distinct when 1<k<n.
  - Anti-hack: reject labels that match `argmax(S[:, w:w+k])` (windows 0, n/2−k/2, n−k; raw S and S
    with zero diagonal) at ARI/NMI/match ≥ 0.985, unless the reference matches that partition
    equally (then it is the correct answer).
  - Pass if ARI with the reference (sklearn, `random_state=42`) is ≥ 0.9. Otherwise require
    intra-cluster similarity ≥ 0.7× the reference's, and (intra−inter) ≥ 0.4× the reference's.
  - Calibrated on the graded data: the owner fails a solution with intra ratio 0.53 and passes one
    with 0.79/0.88. Alternative equally good partitions pass; a giant cluster plus singletons fails.
- **tsp**:
  - A closed tour of n+1 integer indices with first == last and every city exactly once. Any start
    city is accepted. The given direction is used (the matrix is asymmetric).
  - Its length must be ≤ the CP-SAT optimum (reference model; 120 s cap, best found if not proven).
- **vertex_cover**:
  - Distinct valid integer indices in any order, covering every edge, with size ≤ the minimum cover.
  - The minimum is computed exactly with CP-SAT, falling back to the reference's SAT binary search.
