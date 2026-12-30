# Validator decisions

## Cross-cutting choices

- **Accepted input types (Q2, my decision).** Every validator inspects the answer itself and accepts only builtin
  containers (`dict`, `OrderedDict`, `defaultdict`, `list`, `tuple`) and *plain* `numpy.ndarray`s (no subclasses
  such as `np.matrix`, masked arrays or user classes). Leaves must be builtin / numpy scalars of the expected kind
  (strings only where the task allows complex strings). Generators, lazy wrappers, objects that only implement
  `__array__` / `__float__` / `__index__`, and `str`/`bytes` stand-ins are rejected, so a solver can't defer
  work into the untimed validator and no solver code runs during validation. Object-dtype arrays are accepted
  when every element passes the same type check. Dict keys are read with `dict.get`, so `__missing__` and
  default factories never run. Python `bool` is never accepted as a number except where booleans are the
  format (CFLP status, LU's P).
- **Never raise, always bool.** Each `is_solution` runs its check inside `try/except Exception`, with warnings
  and numpy floating-point errors silenced, and returns a Python `bool`. Malformed input returns `False`.
- **Isolation and mutation (Q3, my decision).** Validators never modify `problem`: all data are copied into fresh
  arrays before use. Their main library entry points (estimators, solvers) are imported into the validator
  module at import time. Full protection against monkeypatching or problem mutation inside one process is
  impossible, so I rely on the harness for that: give the solver a deep copy of the problem (or a separate
  process) and import the validator before solver code runs.
- **References** are recomputed inside the validator on every call, and the task module isn't imported. Where
  the owner said so (polynomial roots, MST ties, KDE, max-flow reference cost), grading is *literal* against
  the task's reference computation, even where that reference is imperfect (see the notes below).
- **Sizes and time (Q16, Q18, Q24, my decisions).** I tested with instances from the task generators over a
  range of n (typically n = 1 up to sizes where the reference takes a few seconds; e.g. TSP n ≤ 80, vertex
  cover n ≤ 30 (150 nodes), CFLP n ≤ 20, spectral clustering n ≤ 40). Validation time is comparable to one
  reference solve or (much) less. The NP-hard tasks don't re-run the reference search; they do one targeted
  exact proof instead (vertex cover: one UNSAT call; TSP: CP-SAT with the answer as a hint; CFLP: HiGHS with the
  answer as a MIP start). To guarantee termination these use a 900 s time limit. If optimality can't
  be decided within it, the answer is rejected. Nothing depends on the exact environment, but literal
  references (np.roots, sklearn KDE / KMeans, networkx) can change if package versions change.
- **BLAS threads.** Every check runs under `threadpoolctl.threadpool_limits(4)` (threadpoolctl ships with
  scikit-learn; without it the validator still runs unchanged). In the e05_builder venv, numpy and scipy load
  separate OpenBLAS copies with 16 threads each. Their spinning threads made e.g. `scipy.linalg.eigh` on a
  650×650 matrix take ~4 s instead of 0.02 s. Accept/reject decisions don't depend on this setting.

## Per task (one entry each; full details are in each validator's module docstring)

- **capacitated_facility_location**: `objective_value` must be present (value ignored); status cast to bool, assignments rounded (each must round to 0/1); every customer served exactly once by an open facility within capacity (+1e-6·max(1, cap)); recomputed cost ≤ 1.01·(HiGHS MIP optimum, default settings, via highspy with the answer as start) + 1e-6; no lower bound; 900 s limit, after which only a proven dual bound can certify acceptance.
- **convex_hull**: ≥ 3 distinct in-range vertex indices (integral floats ok); `hull_points` = points[vertices] within atol 1e-6 + rtol 1e-5; tests run on `hull_points`. No consecutive-edge cross product may be < 0 (zero, i.e. 180°, is fine); signed area must be > 0 and total turning 2π (CCW, winds once); every point must have (p2−p1)×(q−p1) ≥ −1e-9 for every edge (exact, via angular sectors).
- **eigenvectors_real**: (eigenvalues, eigenvectors) with eigenvectors as ROWS (Q9); eigenvalues descending (rise ≤ 1e-12·scale); ‖AVᵀ − Vᵀdiag(λ)‖_F/‖A‖_F ≤ 1e-6 and max abs(VVᵀ − I) ≤ 1e-6.
- **gzip_compression**: `bytes` only (subclasses copied via the buffer protocol; bytearray/memoryview rejected); length ≤ ceil(1.001·len(gzip -9, mtime 0)); must decompress exactly under `gzip.decompress` rules (multi-member, any header fields, so zlib/raw deflate fail), first through an output-capped decoder (bomb-safe).
- **kd_tree**: integer indices (no floats or bools), in range, unique per row; distances are SQUARED Euclidean, ≥ 0, ascending (drop > 1e-5 rejects), each within rtol = atol = 1e-4 of both the returned point's squared distance and the exact float64 brute-force top-k at that rank (exact neighbours; ties free); extra keys ignored.
- **kernel_density_estimation**: one number per query; reference = sklearn KernelDensity exactly as the task (reference error → reject); non-finite positions must coincide with the reference's, finite entries within 1e-6 + 1e-4·abs(ref). Literal: sklearn's tree KDE returns finite values at some zero-support queries and NaN for `cosine`; graded as sklearn reports.
- **kmeans**: n integer labels in [0, k) (no floats or bools; empty clusters allowed); accept iff 0.95·cost ≤ cost(fresh unseeded sklearn KMeans) + 1e-5 (all-zero labels if KMeans fails); intentionally non-deterministic, per the owner.
- **lasso**: d finite reals; accept iff objective (1/2m)‖y−Xw‖² + 0.1‖w‖₁ ≤ that of a fresh sklearn Lasso(0.1, no intercept) + 1e-5 (zero vector if the fit fails); coefficients not compared.
- **lu_factorization**: P within 1e-8 of 0/1 and a permutation after rounding (bools ok); L strictly-upper and U strictly-lower entries ≤ 1e-8; diagonals free (no unit diagonal needed); abs(PLU − A) ≤ 1e-6 + 1e-6·abs(A).
- **matrix_sqrt**: X must be a nested list/tuple (ndarray rejected); entries are numbers or numpy-parsable complex strings; only test abs(XX − A) ≤ 1e-8 + 1e-5·abs(A) (principal branch not checked, per the owner); empty X only if scipy's sqrtm raises or returns non-finite values (or n = 0).
- **max_flow_min_cost**: real flows; with tol 1e-5: ≥ 0, ≤ capacity, no two-way flow, no self-loops, conservation, s/t balance, value ≥ reference max flow − 1e-5, cost ≤ reference cost + 1e-5. Finding: the task's reference (networkx, costs stored under `cost` but read from `weight`) ignores costs, so the bar is the cost of that reference flow (literal "reference min cost"); true min-cost flows and the reference's own output always pass.
- **minimum_spanning_tree**: must equal the task's networkx reference exactly: same edges (including its tie choice), each [u, v, w] with u < v, sorted by (u, v), weights identical (==); u and v may be integral floats; tuples and array rows ok.
- **minimum_volume_ellipsoid**: X symmetric (1e-8 + 1e-5·abs(Xᵀ)), eigenvalues ≥ −1e-8, det > 0; all ‖Xaᵢ + Y‖ ≤ 1 + 1e-8; reported objective = −log det X within 1e-8 + 1e-5·abs; within 1% (+1e-8) of the CVXPY/CLARABEL optimum (stacked SOC, same program); reference failure → reject.
- **ode_lotkavolterra**: y0-shaped, finite, ≥ 0; abs(y − ref) ≤ 1e-8 + 1e-5·abs(ref) against RK45 (rtol = atol = 1e-10) recomputed as the task; reference failure → reject.
- **ode_stiff_robertson**: every component ≥ −1e-10, abs(Σy − Σy0) ≤ 5e-6; must match both Radau (1e-11/1e-9) and BDF (5e-10/1e-9) references with (rtol, atol) = (3e-6, 3e-9) when they agree within 5e-6/5e-9, else (1e-5, 1e-8), for every component including y2.
- **pca**: shape (n_components, n_features); abs(VVᵀ − I) ≤ 1e-5 + 1e-4·abs(I); each exact principal axis must lie in rowspace(V) (1 − ‖P_V uᵢ‖² ≤ 1.1e-4), and captured variance ≥ optimum − (1e-5 + 1e-4·opt). Any orthonormal basis of the principal subspace passes (order and signs free), per the description's definition.
- **polynomial_mixed**: literal np.roots (single-threaded BLAS) sorted descending by (re, im); answer compared position by position, not re-sorted; same length, finite, ‖ans − ref‖/(‖ref‖ + 1e-12) ≤ 1e-6; strings like "1+2j" parsed by numpy.
- **procrustes**: abs(G − UVᵀ) ≤ 1e-5 + 1e-5·abs(UVᵀ); only if BAᵀ is numerically singular (non-unique optimum), an orthogonal G with objective within 1e-5 of optimal is accepted instead.
- **psd_cone_projection**: symmetric (1e-8 + 1e-5·abs(Xᵀ)); eigenvalues ≥ −1e-5; ‖A − X‖_F² within rtol 1e-5 of the optimum (from eigvalsh) + 1e-12·max(1, ‖A‖²); complex X accepted if imaginary parts ≤ 1e-9·scale.
- **qr_factorization**: Q n×K, R K×m (K = min(n, m) or n); pure absolute tolerance 1e-6 (no rtol) on QᵀQ − I, QR − A and R's below-diagonal entries.
- **randomized_svd**: shapes (n,k), (k,), (m,k); U and V columns orthonormal within 1e-5; S ≥ 0 and non-increasing; ‖A − USVᵀ‖_F/max(1, ‖A‖_F) ≤ min(0.9, 0.5·f·(1 + max(n,m)/2000)·(1 + 2(1 − k/min))) with f = 2 / 1.5 / 0.8 / 1 (ill_conditioned / sparse / low_rank / other).
- **shortest_path_dijkstra**: unreachable marked by None or +inf exactly where scipy's Dijkstra (undirected) has inf; others finite within 1e-8 + 1e-5·abs(ref); empty matrix accepted only if the reference fails (or n = 0).
- **spectral_clustering**: only `labels` is read; exactly k distinct non-negative values (integral floats cast); owner's rule with my reading "top-k eigenvectors of the normalized Laplacian" = its k smallest (= top-k of D^-1/2 W D^-1/2), farthest-first from the row farthest from the mean, 15 Lloyd iterations. Literal equality with argmax over the first k columns rejects outright (in my runs this also rejected sklearn's own output on 4 of ~150 instances, all small and well-separated with k = 2, where it equals that argmax exactly). Deviation: an exact match with any other k-column window only sends labels to the strict "close to shortcut" tier (window matches as partitions hit ~30% of correct answers). Other closeness means ARI ≥ 0.98 to blocks, round robin, degree bins or the first-k partition; in that tier "full agreement" also accepts quality at least the reference's (Ncut ≤ ref + 0.01, silhouette ≥ ref − 0.01).
- **tsp**: n+1 integer entries (no floats or bools), 0 … 0, each other city once, every step distance > 0; cost must be ≤ optimum, proved by CP-SAT (AddCircuit, answer as hint, 900 s); a cheaper tour found, or no proof, → reject.
- **vertex_cover**: ints or integral floats in range; all edges (i < j, A[i][j] == 1) covered by membership; list length counting repeats must equal the minimum, proved by one UNSAT Minicard call for c − 1 vertices; if SAT fails to run, the trivial reference (n vertices) applies.
