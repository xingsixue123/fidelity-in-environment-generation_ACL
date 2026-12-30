# Validator decisions

Every `<task>.py` defines `is_solution(problem, solution) -> bool`. They are self-contained (numpy / scipy / scikit-learn /
ortools / cvxpy / networkx only), deterministic, never raise (everything is wrapped in `try/except -> False`), do not mutate
`problem`, and reject NaN/inf, wrong shapes/types, `None` and bool-for-number answers. Where the reference is
a randomised / inexact computation I compare against the mathematical optimum (or a deterministic re-run) instead of the
stored reference output.

How the owner's graded examples were used: for each task I regenerated the 20 instances (`generate_problem(n, 1000+i)`),
re-ran the graded `solver.py` files / rebuilt the `answer.txt` outputs, and tuned tolerances so that my per-instance
verdicts equal the owner's. The only exceptions are listed under "Known mismatches" at the end.

Dense linear algebra inside the validators runs on one BLAS thread when `threadpoolctl` is importable (it ships with
scikit-learn; optional, silently skipped otherwise) because multi-threaded OpenBLAS on a busy many-core box made the same
call 40-100x slower.

## Tasks

- **capacitated_facility_location** - dict with `objective_value`, `facility_status` (n bools, 0/1 numbers tolerated),
  `assignments` (n x m, entries within 1e-6 of {0,1}; fractional rejected since x is binary). Checks: each customer exactly one
  facility, x_ij <= y_i, loads <= capacity (1e-6), reported objective = recomputed cost (1e-4 rel), and recomputed cost within
  2e-4 rel of the MIP optimum (HiGHS via scipy.milp; reference uses HiGHS' default 1e-4 gap). Owner: reference passes, zeros and a
  fractional proportional-split solver fail.
- **convex_hull** - `hull_vertices` distinct int indices (floats rejected), `hull_points` = points[hull_vertices] (rtol 1e-9, so the
  owner-rejected 1e-6 noise fails). Polygon must be strictly convex and counter-clockwise (exact-arithmetic fallback; collinear
  boundary vertices rejected because the text wants angles < 180 degrees; clockwise/self-winding rejected) and contain every input point
  (1e-9 distance tolerance). Any start vertex. All-collinear input: the two extreme points are the only accepted answer.
- **eigenvectors_real** - (tuple or list of) eigenvalues (n, descending, within 1e-6*scale of `eigvalsh`) and eigenvectors (n x n,
  rows as returned by the reference, or columns as in the text's example): orthonormal (1e-6) and A v = lambda v (residual 1e-6*scale).
  Signs/degenerate bases free; bool/complex/NaN/None rejected.
- **gzip_compression** - `compressed_data` bytes must be a clean gzip stream (zlib wbits=31; CRC/length checked, no trailing
  garbage, decompression capped to len(plaintext)+1) equal to the plaintext after decompression, with len <= len(gzip.compress(.., 9, mtime=0))
  and no slack. Owner: level-9 zlib passes; the "shared mutable dict" aliasing artefact of one graded solver (passes only the last
  instance) is reproduced exactly.
- **kd_tree** - `indices` (n_q x k ints, distinct per row, in range) and `distances` (ascending). Each returned point's exact float64
  squared distance must be <= true k-th smallest + 3e-5*max(1,kth) (ties / float32 flips allowed, wrong/approximate neighbours not),
  rows ordered by true distance, reported distances equal to the actual ones. The reference (faiss `IndexFlatL2`) reports *squared*
  distances while the text says Euclidean: both conventions are accepted (one per answer). Extra `boundary_*` keys ignored.
- **kernel_density_estimation** - `log_density` compared with sklearn `KernelDensity(kernel, bandwidth).score_samples` (the owner's
  evident truth) with 1e-5 + 4e-5*|ref|; `-inf` must match, NaN only where the reference is NaN. Where sklearn is demonstrably
  unreliable (NaN, wrong cosine normalisation, finite although no point is inside a compact kernel's support) the exact float64 value is
  accepted as well. The owner rejects a mathematically exact Gaussian solver on one instance because sklearn's tree-based reference is
  off by up to 70 there; I reproduce that rejection (sklearn is the primary truth). `error` key -> rejected.
- **kmeans** - labels in [0,k), exactly k non-empty clusters, cost of the submitted partition (sum of squared distances to cluster means)
  <= 1.03 x a deterministic sklearn reference run (k-means++, n_init=1, random_state=0). Local optima differ by +-0.5% between runs and the
  owner accepts a custom k-means++/Lloyd solver 0.5% below to 1.0% above a reference run, hence 3%.
- **lasso** - real length-d vector whose objective (1/2n)||y-Xw||^2 + 0.1||w||_1 is within 1e-5 relative (+1e-9) of the optimum that the
  validator computes (sklearn coordinate descent, tol 1e-13). Objective is compared, not w, so any minimiser passes. (Reference is accurate to
  ~1e-8, 1e-4 coefficient noise gives ~3e-8, the owner-rejected 1e-2 noise ~2e-4.)
- **lu_factorization** - {"LU": {P, L, U}}: P a 0/1 permutation matrix, L unit lower triangular, U upper triangular (zeros to 1e-9),
  max|A - P L U| <= 1e-8*max(1,max|A|). Any pivoting accepted (also none) as long as the residual is that small; float32 factors rejected.
- **matrix_sqrt** - entries complex numbers (numpy/Python) or strings like "1+2j"; X n x n with ||XX - A||_F/||A||_F <= 1e-9 and principal: no
  eigenvalue of X with real part < -1e-9*max(1, spectral radius), which rejects other branches (-X, one sign flipped). Owner: 1e-2 and 1e-4 noise fail.
- **max_flow_min_cost** - n x n flow array: integral (1e-6), 0 <= f <= capacity, conservation, value = true max flow, and cost = true minimum
  cost among maximum flows (ortools, networkx fallback). Quirk: the benchmark reference calls `nx.max_flow_min_cost` without declaring the
  `cost` attribute as weight, so it returns an arbitrary maximum flow with non-minimal cost, which the owner accepts; I accept a maximum flow whose
  cost equals that reference cost as well, but other non-minimum flows (even cheaper than the reference) are rejected as "not min-cost".
- **minimum_spanning_tree** - list/tuple of [u, v, w] (ints u,v; any orientation/order, the text's own example is not sorted by (u,v)): distinct
  graph edges with matching weights (1e-9), acyclic, n - #components edges, total weight <= true MST weight (Kruskal). Numpy edges / float vertex ids
  (owner-rejected "converted to numpy" variant) and noisy weights fail.
- **minimum_volume_ellipsoid** - finite `objective_value`, `ellipsoid.X` (symmetric 1e-6, positive definite) and `Y`; |X a_i + Y| <= 1 + 1e-6 for all
  points, -log det X within 1e-5*max(1,|opt|) of the optimum (re-solved with cvxpy/Clarabel, Khachiyan fallback) and the reported objective equal to
  the optimum within the same tolerance. Owner: an infeasible Khachiyan variant and an inf/NaN answer fail.
- **ode_lotkavolterra** - two finite positive reals within 1e-8 + 2e-5*|true| of the state at t1 re-integrated with DOP853 (rtol 1e-12). The owner accepts
  RK45 with rtol 1e-8 (errors up to 5.9e-6 relative), which fixes the scale; sloppy integrators (rtol <= 1e-5) fail.
- **ode_stiff_robertson** - three finite non-negative reals within numpy.allclose(rtol 1e-5, atol 1e-8) of the true state (Radau, rtol 1e-10, atol 1e-18),
  sum conserved (1e-6), and additionally y2 (~1e-9, otherwise invisible under atol 1e-8) within 1% relative. The owner accepts an odeint solver with
  1.4e-5 relative / 4e-9 absolute error.
- **pca** - V (n_components x n_features) with orthonormal rows (1e-6), captured variance ||(X-mean)V^T||_F^2 within 1e-6 relative of the optimum, and rows
  ordered by non-increasing captured variance. The order requirement is not in the text, but the owner rejects the reference with reversed rows
  although the objective is order-invariant. Signs free.
- **polynomial_mixed** - literal reading of the text: roots agree with the reference within relative 1e-6 (optimal 1-1 matching of the two multisets,
  so list order is irrelevant). The degree-415 test polynomials are numerically chaotic (coefficients span 1e-174..1e22; another algorithm or another thread
  count gives different roots, and no residual test separates noise roots from true ones), so the reference is `numpy.roots` pinned to one BLAS
  thread; a default-threaded `numpy.roots` of the same environment is accepted too (the owner passes a plain `np.roots` solver).
- **procrustes** - {"solution": G}: orthogonal (1e-6) and ||GA-B||_F^2 within 1e-7 relative of the optimum ||A||^2+||B||^2-2*sum(svd(BA^T)). Any minimiser.
  The docstring's key "G" is not accepted (the description says "solution").
- **psd_cone_projection** - {"X"}: symmetric (1e-6 relative), PSD (lambda_min >= -1e-6*max(1,||X||_2)) and ||X - X*||_F <= 5e-7*||X*||_F where X* is the unique
  projection (eigh). Exact eigen-solvers and float32 pass. 1e-6 relative noise is borderline for the owner (9 of 20 instances accepted; no natural single
  threshold reproduces that), I reject all of it; 1e-7 noise is accepted. See "Known mismatches".
- **qr_factorization** - {"QR": {Q, R}}: Q m x k orthonormal columns (1e-8, reduced or full), R k x n upper triangular (1e-10 relative), ||QR - A||_F <= 1e-9||A||_F
  using R exactly as submitted. Any sign convention/algorithm (Householder, MGS...), float32 rejected.
- **randomized_svd** - U (n x k), S (k, non-negative, descending), V (m x k), orthonormal columns (1e-4) and ||A - U S V^T||_F^2 <= best_k^2 + 0.03*sum_{i<=k} sigma_i^2
  (exact SVD in the validator), i.e. at most 3% of the optimal captured energy lost. Loose because the owner accepts a float32 sketch without power iterations with
  8-13x the optimal error (but <=1.2% energy loss); random bases, wrong S, fewer components fail.
- **shortest_path_dijkstra** - {"distance_matrix"} as list(/tuple) of lists with numbers and None (or inf) for unreachable pairs; unreachable pattern must equal the true one,
  finite entries within 1e-9 + 1e-6 relative of scipy's Dijkstra. numpy containers are rejected, because the owner rejects the numerically identical reference
  with rows converted to ndarrays.
- **spectral_clustering** - {"labels"}: integer vector of length n using exactly k distinct labels (optional `n_clusters` must equal k) that agrees with the reference sklearn
  SpectralClustering (precomputed, kmeans, random_state=42): ARI >= 0.56 and NMI >= 0.64. The generator provides no ground truth. Thresholds sit between the owner's verdicts
  (ARI 0.497/NMI 0.594 rejected, >= 0.628/>= 0.680 accepted, including two custom solvers that differ from sklearn on several instances).
- **tsp** - list/tuple/int array of n+1 ints returning to its start, every city once (any rotation, the origin is not fixed), cost along the given direction (asymmetric
  matrix) not above the CP-SAT optimum computed by the validator. Owner: exact solver passes, a nearest-neighbour+2-opt heuristic fails on all instances (optimal required).
- **vertex_cover** - distinct in-range integer indices covering every edge whose size equals the true minimum (CP-SAT, HiGHS fallback); order irrelevant. Owner: ILP passes,
  "one removed"/"one +1" fail.

## Known mismatches with the owner's graded examples (all are about *unreplayable* inputs, not rules)

- `psd_cone_projection` example 3 (1e-6 relative noise): the owner accepts 9 of 20 instances. The noise realisation is unknown (I tried 72 RNG/seed combinations
  without matching the pass pattern) and no natural threshold on any statistic reproduces it, so my validator rejects all 20 (agrees on 11, overall FAIL agrees).
- Examples that perturb a reference output with nothing to perturb are impossible to replay: `kmeans` 2+3 (integer labels), `randomized_svd` 2+3 (ndarrays / dict
  without a list), `spectral_clustering` 2 (integer labels) and `kernel_density_estimation` 2 on the instances whose output is all `-inf`/NaN. The owner failed all of them
  although "no change" examples of other tasks pass, so the owner's pipeline must have replaced the no-op by an unspecified corrupting change. For these instances my validator
  accepts the unchanged reference output (as it should), so the replayed no-op shows PASS.
- Timing: validators take ~0.01-2 s per call (reference solves are of similar size). The exceptions are rejects in `polynomial_mixed` (a second, default-threaded `numpy.roots` call: 0.1 s idle, up to ~10 s on a heavily loaded 24-core box) and `vertex_cover`/`tsp`/`capacitated_facility_location` (an exact solve, still < 1 s on the graded instances).
- The harness stubbed `numba` (not installed here) and, for `tsp` example 1, skipped a numba warm-up that cannot run without it; the real code path (CP-SAT) was replayed.
