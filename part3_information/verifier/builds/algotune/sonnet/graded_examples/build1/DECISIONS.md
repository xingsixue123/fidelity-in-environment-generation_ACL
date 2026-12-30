# DECISIONS — validators for the 25 tasks

Every `<task>.py` defines `is_solution(problem, solution) -> bool`. They are self-contained (numpy / scipy / scikit-learn /
networkx / ortools / cvxpy / highspy only; reference code copied in where a reference value is needed), deterministic, never raise
(everything is wrapped in try/except and returns False), do not mutate `problem`, and cost about one reference solve or less per call.
Each validator was checked on the reference output over several instances and sizes, on alternative valid answers, and on wrong or
malformed answers. It was also checked against the owner's graded verdicts (the real `solver.py` files where they run, otherwise a
reconstruction of the described output transformation).

## Global conventions

* **Type strictness.** Integer outputs (labels, indices, tours) must be real integers: bool, float, None and str entries are rejected.
  Numeric outputs must be finite real numbers unless the task is complex-valued. Shapes and lengths are always checked on the *whole*
  output, never a sample. Numpy arrays are accepted wherever the description does not forbid them. They are rejected only where the
  owner's verdicts show the owner rejects them (shortest_path_dijkstra, minimum_spanning_tree).
* **Correctness is checked from first principles** (feasibility plus exact optimality, orthogonality / residual / span checks,
  normalised cut, etc.). A comparison with the reference is used only where the answer is unique, or where the task is defined by
  agreement with the reference (polynomial_mixed, kernel_density_estimation, ODEs, kmeans/spectral quality baselines).
* **Tolerances are calibrated on the owner's verdicts.** Relative noise of 1e-2 and 1e-4 is rejected nearly everywhere, 1e-6 noise is
  rejected for the strict tasks, and the psd_cone_projection owner is a statistical coin flip at 1e-6. Where no verdict constrains the
  tolerance, it sits well above floating-point differences between algorithms and well below plausible shortcut error.
* **Owner verdicts win over my own reading of the spec** wherever a graded example constrains it. The cases are listed below.

## Per-task decisions

**capacitated_facility_location** – Needs dict with `objective_value` (finite real, not bool), `facility_status` (n bools; 0/1 numbers tolerated) and `assignments` (n×m, entries within 1e-6 of 0/1, bool/int/float or numpy accepted; fractional values rejected). Checks each customer has exactly one facility, x_ij ≤ y_i, load ≤ capacity·y_i (+1e-6 relative slack), claimed objective equals the cost recomputed from the returned assignment/status (rel 1e-6), and that this cost equals the true optimum (exact HiGHS MILP via scipy, mip_rel_gap=0) within 1e-6 relative. Reference output was optimal to ~1e-13 on 160 instances.

**convex_hull** – `hull_vertices` must be distinct in-range integer indices (no bool/float dtype), ≥3 of them; `hull_points` must equal `points[hull_vertices]` (abs 1e-9). The polygon must be strictly convex (every vertex bulges >1e-14·scale, so collinear points on an edge are rejected, following "interior angles < 180°"), counter-clockwise, winding once (turning angles sum to 2π; any starting vertex allowed), and every input point must lie inside/on it (tolerance 1e-12·scale), checked for all points in O(N log k) via angular wedges. Together this means the vertex set is exactly the extreme points. ex1-style (monotone chain, drops collinear) accepted; a chain that keeps collinear points is rejected.

**eigenvectors_real** – Solution must be a tuple/list `(eigenvalues, eigenvectors)` of finite real numbers (complex with exactly-zero imaginary part tolerated); eigenvectors are the ROWS of an n×n array (as in the reference/description; column-oriented output is rejected). Checks: eigenvalues non-increasing, match `eigvalsh(A)` to 1e-6·‖A‖₂, V·Vᵀ=I within 1e-6, and ‖A v_i − λ_i v_i‖ ≤ 1e-6·‖A‖₂ for every row (sign flips/degenerate-subspace bases accepted; float32-quality answers still pass).

**gzip_compression** – `compressed_data` must be bytes/bytearray starting with the gzip magic, decompress (zlib wbits=31, CRC/length verified, output bounded to len(plaintext) so bombs are rejected, no trailing garbage, ≤64 members) to exactly the plaintext, and have length ≤ len(gzip.compress(plaintext, 9, mtime=0)) (the reference size; smaller is fine). zlib/raw-deflate/other formats, str/list/numpy outputs are rejected. A shared/mutated output dict (graded ex3, 19/20 fail) naturally fails because the stored bytes no longer decompress to the instance's plaintext.

**kd_tree** – `indices` (n_queries×k integer array, in range, distinct per row) and `distances` (same shape, finite). Using float64 recomputation: the returned set must be a true k-nearest set (rank-wise, up to float32/tie tolerance 3e-6·(|q|²+|p|²), measured ~5e-7 for faiss), rows sorted ascending by distance, and reported distances must match the returned neighbours. The reference/faiss returns SQUARED L2 distances while the text says "Euclidean": I accept either squared or plain Euclidean distances, consistently for the whole answer (mixed rejected). Extra keys ignored.

**kernel_density_estimation** — Output must be a dict with `log_density` (list/tuple/1-D ndarray of real numbers, no bools/None/strings, no `error` key) of length num_query. It is compared with the sklearn `KernelDensity` reference (re-run inside the validator) entry-wise: finite entries within `|a-b| <= 1e-6 + 5e-5*|b|`, `-inf` exactly where the reference is `-inf`, NaN exactly where the reference is NaN (sklearn's cosine normalisation is NaN for some dims, and the owner accepts the reference's NaN), `+inf` never. Decision: follow the sklearn reference rather than exact maths, because the owner failed an exact-maths solver on an instance where sklearn's gaussian tree estimate is off by ~70 (while accepting a 1.4e-5 relative deviation elsewhere).

**kmeans** — Labels must be a length-N list/tuple/1-D integer ndarray of genuine integers (no bool/float/None) in [0,k). The partition cost (sum of squared distances to each label-group's mean) must be `<= 1.015 × cost of a deterministic sklearn KMeans(k, n_init=1, random_state=0)` run computed inside the validator (+1e-9 slack; k==1 always fine, k>=N needs cost≈0). Rationale: single sklearn runs differ ±0.3–0.7% in cost and the owner's accepted solver (own k-means++ best-of-6) is ~0.2–0.4% above sklearn's mean, whereas 5-iteration Lloyd (+1.6%), mini-batch (+2%), or fewer iterations are rejected; label permutations and any other good local optimum are accepted; empty clusters are not forbidden per se (they just cost more).

**lasso** — Solution must be a 1-D list/tuple/ndarray of d finite real numbers (no bools/strings/None). Checks the Lasso objective (1/2m)||y-Xw||²+0.1||w||₁ of the submitted w against the objective of an sklearn Lasso(alpha=0.1, fit_intercept=False) reference (re-run in the validator; it is ~1e-8 relative from the true optimum): accepted iff `f(w) <= f_ref*(1+1e-5)`. Objective-based (not weight-based), so any minimiser is accepted when the optimum is non-unique (d>m); the owner rejected 1e-2 relative noise on w (objective +1.5e-4 relative), which this rejects, while 1e-4/1e-6 noise (objective +≤3e-8) is accepted.

**lu_factorization** — Needs `{"LU": {"P","L","U"}}` of n×n real finite matrices (lists or ndarrays; strings/None/bool L,U/complex rejected; P may be int/float/bool). P must be an exact 0/1 permutation matrix (one 1 per row/column, tol 1e-9), L unit lower triangular (|L_ii-1|≤1e-9, strict upper part ≤1e-9·max(1,|L|)), U upper triangular (strict lower ≤1e-9·max(1,|U|)), and `max|A - P·L·U| <= 1e-9·max(1,max|A|)` (A = P L U convention, like scipy.linalg.lu); any valid pivoting (even P=I when the factorisation exists numerically) is accepted, float32 / 1e-8-level errors are rejected.

**matrix_sqrt** — Needs `{"sqrtm": {"X": n×n}}` with X as nested lists / ndarray of complex (or real) numbers (also strings such as "1+2j", since the description's example uses them; bools/None rejected), all finite. Accepted iff `||X·X − A||_F <= 1e-8·||A||_F` (reference residual ≈2e-14, 1e-6 noise rejected) AND `||X − sqrtm(A)||_F <= 1e-3·||sqrtm(A)||_F` against the scipy principal root recomputed in the validator (branch check: any root with a flipped eigenvalue sign has X²=A but is rejected).

**max_flow_min_cost** — Output must be an n×n numeric array (list of lists or ndarray; bool/str/ragged/NaN rejected) with 0 ≤ F ≤ capacity, conservation at every node except s,t, and net flow out of s equal to the true maximum flow value; integral flows are checked exactly (rounded within 1e-9), fractional ones with 1e-6 tolerance. Total cost Σ F·cost must equal the true minimum cost of a max flow (ortools `solve_max_flow_with_min_cost`, networkx fallback). **Reference bug:** the reference `solve` builds the graph with edge attribute `cost` but `nx.max_flow_min_cost` reads `weight`, so it ignores costs and returns an arbitrary max flow (e.g. cost 756 vs true optimum 481); the owner nevertheless PASSes it, so a max flow whose cost equals the reference flow's cost is also accepted (every true min-cost flow is accepted too; other suboptimal flows are rejected).

**minimum_spanning_tree** — `solution` must be a dict whose `mst_edges` is a list/tuple of [u,v,w] (python/numpy scalars; ndarray edges or ndarray outer container are rejected, matching the owner's rejection of numpy-converted output). Each edge must be a real, distinct, non-self-loop edge of the graph (either orientation) whose reported weight equals the graph's weight (rel 1e-9, so 1e-4 noise fails), the edges must be acyclic, number exactly n − #components, and total weight must equal the Kruskal optimum (any tie-broken MST accepted; a disconnected graph needs a minimum spanning forest). Output order/orientation is not enforced because the description's own example is not sorted by (u,v).

**minimum_volume_ellipsoid** — Needs dict with finite real `objective_value` and `ellipsoid` {X (d×d), Y (d,)} (lists or ndarrays, no NaN/bool/str). X must be symmetric (1e-6 relative) and positive definite; every point must satisfy |X a_i + Y| ≤ 1 + 1e-6 (all points checked); the objective −logdet X, after rescaling a slightly infeasible ellipsoid to exact feasibility (adds d·log(max norm)), must be within 1e-5·max(1,|f*|) of the optimum f* recomputed with cvxpy/Clarabel (Khachiyan fallback); the reported `objective_value` must equal that objective (tol 1e-5·max(1,|f*|) + 1.1e-6·d). Rejects the graded Khachiyan solvers (infeasible by 8% / NaN output).

**ode_lotkavolterra** — Output must be a flat list/tuple/1-D array of exactly two finite real numbers (no bool/str/nested), both > 0, and each within |x − ref| ≤ 1e-8 + 1e-5·|ref| of the reference RK45 (rtol=atol=1e-10) solution at t1 (reference is accurate to ~2e-8 relative vs DOP853 1e-13). Calibrated on the graded RK45 rtol=1e-8 solver, whose worst relative error is 5.8e-6 (accepted); 1e-4 / 1e-2 perturbations and rtol=1e-6 solvers are rejected.

**ode_stiff_robertson** — Output must be a flat list/tuple/1-D array of exactly three finite real numbers, each within |x − ref| ≤ 1e-8 + 1e-5·|ref| of the reference Radau (rtol 1e-11) solution; the absolute part is needed because the graded odeint(rtol=atol=1e-9) solver, which the owner accepts, has relative errors up to 2.3e-5 in the tiny y1,y2 at t=1e7. Extra guards against abusing that atol: y1+y2+y3 must equal 1 (within 1e-6) and y2 must be within 5 % of the reference (y2 ≈ 1e-9 is otherwise unchecked). NaN, 1e-2 noise, zeros, wrong length, bools are rejected.

**pca** — V must be a real finite (n_components x n_features) array/list; checks (all on the full output): rows orthonormal (max|VV^T-I| <= 1e-8); span(V) equals the exact top-k subspace of the centred data (sin of largest principal angle <= 1e-6, via an exact SVD computed in the validator; skipped only if the k-th/(k+1)-th eigenvalue gap is degenerate, then captured variance >= optimum*(1-1e-8)); rows are principal components: score columns X_c V^T mutually uncorrelated (|G_ij| <= 1e-8 sqrt(G_ii G_jj)) and variances non-increasing (so a reversed/permuted/rotated basis is rejected, as the owner rejects a reversed list). Signs of rows are free; lists and arrays accepted; float32-precision results, None, NaN, dicts, bool arrays are rejected.

**polynomial_mixed** — solution must be a 1-D list/array of real or complex numbers (no bool/pairs/None), finite, with length = number of roots of np.roots(coeffs) (reference recomputed in the validator with BLAS limited to 1 thread, as in the reference solve). Each returned root must match a distinct reference root within 1e-6*|root| + 1e-10 (optimal assignment, so conjugate pairs may come in either order); list must be sorted by descending real part (slack 1e-9; imaginary order inside ties not enforced). Forward comparison to np.roots is the only criterion: at high degree (e.g. n=415) the polynomial is so ill-conditioned that np.roots output is thread-count dependent and no independent first-principles check exists (a normwise backward-error check would let truncated/cheap answers through), so solvers must reproduce np.roots (verified: the graded ex1 passes 20/20 when run single-threaded; 1e-4 noise and reversal are rejected).

**procrustes** — solution must be a dict with key "solution" holding a real finite n x n array/list (bare matrices rejected). Checks: orthogonality max|G^TG-I| and max|GG^T-I| <= 1e-8; objective ||GA-B||_F^2 <= optimum + 1e-9*(||A||^2+||B||^2); and, since the minimiser (polar factor of B A^T) is unique for non-singular B A^T, ||G - U V^T||_F <= 1e-7 against the SVD-based reference (for numerically singular B A^T it falls back to a tight objective gap + G^T M symmetric PSD). det(G) = -1 is allowed. Float32-quality answers (errors ~1e-6) and any perturbation >~1e-7 are rejected; all float64 SVD/polar variants differ by <1e-12 and pass.

**psd_cone_projection** — solution must be a dict with key "X" holding a finite n x n numeric array/list (complex dtype tolerated only if the imaginary part is <1e-9, e.g. np.linalg.eig output). The projection is unique, so the check is ||X - X*||_F <= 1e-6*||X*||_F + 1e-9*||A||_F with X* = sum max(lambda_i,0) u_i u_i^T from eigh(A) (this also bounds asymmetry and negative eigenvalues). The 1e-6 relative-Frobenius tolerance is calibrated on the owner's verdicts: the owner accepts ~half of the outputs with relative Gaussian noise 1e-6 and rejects all with 1e-2 (my validator accepts 13/20 under simulated Gaussian 1e-6 noise, rejects 1e-2/1e-4/1e-5); float32-precision answers (~1e-7) are accepted at this tolerance.

**qr_factorization** — solution must be {"QR": {"Q": ..., "R": ...}} with real finite arrays/lists of shapes Q: m x k, R: k x n (k = min(m,n); reduced QR, i.e. n x n and n x (n+1) here). Checks on the full matrices: Q^TQ = I (max abs err <= 1e-8), strict lower triangle of R <= 1e-9*max|A|, and max|QR - A| <= 1e-8*max|A|. Any sign convention / any valid factorisation is accepted (no requirement on diagonal signs); None, wrong shapes (transposed/truncated), NaN, bool/complex dtype, Q=I-with-R=A style non-triangular cheats are rejected.

**randomized_svd** — dict with U (n,k), S (k,), V (m,k) (numpy or nested lists; real, finite, no bool); U,V orthonormal columns (max |Gram−I| ≤ 1e-3); S ≥ 0 and non-increasing (descending order required, as in reference/example); S_i must equal u_iᵀAv_i (0.5% rel + 2e-5·S_max). Quality: ‖A−U·diag(S)·Vᵀ‖_F² may exceed the reference randomized-SVD error (sklearn, n_iter 5/10, seed 42) by at most 5% of the energy the reference captures — deliberately loose because the owner passes a float32, zero-oversampling/zero-power-iteration sketch (≈0.7% excess energy, ~10× the optimal error); gross errors, S scaling by 1%, one-sided sign flips, junk U, zeros, truncated k are rejected.

**shortest_path_dijkstra** — {"distance_matrix": n×n list of *lists*}; None (or +inf) = unreachable. Compared exactly (rtol/atol 1e-9; weights are integers) with scipy Dijkstra APSP (undirected); reachability pattern must match; NaN/-inf/bool/str entries rejected. numpy arrays (2-D, or row arrays) and tuples are rejected, because the owner FAILs the reference output with rows converted to numpy arrays (ex2); ints/floats/numpy scalars inside lists are fine.

**spectral_clustering** — {"labels": length-n integer list/array (integer-valued floats ok, bool/NaN not)}; optional "n_clusters" must equal the requested k; exactly k distinct labels (names arbitrary). Quality = normalized cut (diagonal ignored) must be ≤ 1.05× the sklearn SpectralClustering(random_state=42) reference value + 0.005 (falls back to own NJW if the reference degenerates); this reproduces the owner (ex3 inst 1 at +10% Ncut/ARI 0.50 FAIL, ex1 inst 1 at +1.3%/ARI 0.63 PASS, other variants PASS). Not required to match reference labels; a single moved point passes unless the clustering is near-perfect. Guard: labels ≥0.985 ARI/NMI/match-identical to "argmax of S over k seed columns" (first/middle/last window) are rejected unless the reference is too (the shortcut the owner's solver knew about). true_labels are not in `problem`, so not used.

**tsp** — list/1-D int array of n+1 genuine ints (no bool/float): closed tour (first == last), every city exactly once, indices in range; cost = Σ D[a][b] along the directed tour must equal the optimum, checked exactly with a CP-SAT circuit model (hinted with the submitted tour; reject iff a strictly cheaper tour exists). Any cyclic rotation (start ≠ 0) is accepted since the description doesn't fix the origin; reversed direction counts as a different tour (asymmetric costs). Owner: exact CP-SAT/DP PASS, 2-opt heuristic FAIL (reproduced on 20/20).

**vertex_cover** — list/tuple/1-D int array of distinct in-range integer indices (no bool/float/negative/duplicates); every edge of the 0/1 adjacency matrix (symmetrised, self-loops force the vertex) must have an endpoint in the set, and the size must equal the exact minimum vertex cover size (CP-SAT, hinted with the submitted cover), so valid-but-larger covers are rejected; order is irrelevant. Owner-consistent: SCIP-optimal PASS, one entry removed/+1 FAIL.


## Judgement calls and known uncertainties

These are the places where the graded verdicts do not fully pin down the owner's behaviour.

* **kd_tree:** the reference (faiss) returns *squared* L2 distances, while the text says "Euclidean". Both are accepted,
  consistently across the whole answer. The extra `boundary_*` keys of the reference are ignored.
* **convex_hull:** collinear points on a hull edge are rejected ("interior angles < 180°"); the reference and the graded solver
  drop them as well. Any starting vertex is accepted, but the order must be counter-clockwise.
* **eigenvectors_real:** the 1e-6·‖A‖₂ tolerance is my own choice, since no graded example probes precision. Float32-quality
  answers pass.
* **kernel_density_estimation:** follows the sklearn reference, including its own tree-estimate error and NaN output for
  some cosine cases, because the owner failed an exact-maths solver on an instance where sklearn deviates. The 5e-5 relative
  tolerance sits between the owner's accepted (1.4e-5) and rejected deviations.
* **kmeans:** cost ≤ 1.015 × a fixed-seed sklearn run. This is a compromise between run-to-run variation of local optima (about
  ±0.7%) and cheap shortcuts (5-iteration Lloyd +1.6%, mini-batch +2%). It was calibrated on instances 0–8 only.
* **max_flow_min_cost:** the reference ignores the edge costs (attribute `cost` vs networkx's `weight`) and the owner passes
  its output. Both a true min-cost max flow and a max flow whose cost equals the reference flow's cost are accepted.
* **polynomial_mixed:** only a forward comparison to `np.roots` is possible at high degree, where the roots are ill-conditioned. The
  reference is recomputed with BLAS limited to 1 thread, as in the reference solve, and the output of `np.roots` depends on the thread count at
  n≈415. A solver must reproduce the single-thread `np.roots` output to be accepted.
* **psd_cone_projection:** the 1e-6 relative-Frobenius tolerance is a statistical match to the owner's behaviour at noise 1e-6
  (owner 10/20 PASS; my simulation 13/20). The owner's noise draws cannot be reproduced.
* **randomized_svd, spectral_clustering:** the quality tolerances are deliberately loose (5% of the captured energy; 1.05× the
  reference normalised cut) because the owner accepts weak solvers (float32 sketch without power iterations; a clustering with ARI 0.63
  against the reference). The spectral-clustering anti-shortcut guard is derived from the graded solver's own comments about the owner.
* **matrix_sqrt:** strings such as "1+2j" are also accepted as entries, as the description's example uses them.
* **tsp:** any cyclic rotation of an optimal directed tour is accepted (the description does not fix the origin). Optimality is
  proved exactly with CP-SAT.
* **ODEs:** the `1e-8 + 1e-5·|ref|` tolerance is inferred from the graded solvers that the owner accepts. For ode_stiff_robertson,
  extra guards stop the absolute part of the tolerance from being abused (sum = 1, y2 within 5%).
* **shortest_path_dijkstra, minimum_spanning_tree:** numpy arrays (rather than lists) are rejected, because the owner rejects the
  reference output converted to numpy; elsewhere numpy arrays are accepted.
