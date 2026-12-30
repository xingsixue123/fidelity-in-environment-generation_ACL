# Validator decisions

Every `<task>.py` defines `is_solution(problem, solution) -> bool`. The file is self-contained: a shared helper block
(identical in all files, marked at the top) followed by the task-specific `_check`. The "owner" below is the environment
owner whose answers (Q1-Q35) were given with the brief; where an answer speaks, it was followed exactly.

## Global behaviour (all tasks)
- **Never raises, deterministic** (see kmeans for the one owner-mandated exception), no mutation of `problem`/`solution`
  (all reads go through private copies). Warnings are silenced. BLAS/OpenMP are limited to 1 thread through
  `threadpoolctl` when it is installed (reproducible reductions; on this busy 16-core box a 500x100 SVD took 4 s with
  default threading vs 8 ms single-threaded).
- **Type policy (Q2, my judgment): strict.** Only exact `dict`, `list`, `tuple`, exact `numpy.ndarray`, builtin scalars and
  numpy scalar types are accepted. Subclasses of list/dict/ndarray/bytes-like wrappers, generators, `map` objects, objects
  with `__array__`/`__float__`/`__getitem__`, object-dtype arrays, bytearray/memoryview (except gzip: bytes subclasses are
  converted) are rejected, so no work can be deferred into the untimed validator. Bools are not numbers (except CFLP
  `facility_status`). Shapes must match exactly; NaN/inf are rejected unless a task says otherwise.
- **Isolation (Q3, my judgment):** I assume the harness hands the validator an untouched `problem` (deep copy or separate
  process); a solver that mutates the problem in place or monkeypatches numpy/scipy inside the validator's process cannot
  be defended against from inside the validator, and I deliberately did not add identity guards on numpy functions
  (they would break legitimate instrumentation). The validators never mutate their inputs.
- **Sizes / time (Q16, Q18, Q24, my judgment):** nothing is capped; the validators are written for the sizes the task
  generators produce (and well beyond for the cheap tasks). A validator call costs about one reference solve or less
  (measured: CFLP n=25 17 s vs 30 s reference, MVEE n=60 4.4 s vs 5.6 s, TSP n=22 0.04 s, vertex cover n=40 0.7 s vs 124 s
  reference, kd_tree n=200 1.2 s, everything else < 1 s). NP-hard checks have time limits (CP-SAT 600 s, HiGHS 300 s) and an
  unproven result counts as "reference not solved" => reject (Q21).

## Per task
- **capacitated_facility_location** – dict with `objective_value` (must exist, ignored), `facility_status` (n numbers/bools,
  any nonzero = open), `assignments` (n x m, rounded to 0/1; anything not 0/1 after rounding is rejected). On the rounded
  values: every customer exactly once, only to open facilities, load <= capacity (+1e-5 abs +1e-9 rel for solver noise).
  Cost recomputed; accept iff cost <= 1.01 x HiGHS MIP optimum + 1e-6 (scipy `milp`, default gap 1e-4; if the time limit
  hits, accept only if cost <= 1.01 x dual bound). Failed reference => reject.
- **convex_hull** – `hull_vertices` (>= 3 distinct in-range ints; integral floats cast, others rejected) and `hull_points`
  (must exist, = points[vertices], atol 1e-6/rtol 1e-5, distinct). On hull_points: no clockwise turn (cross < 0 rejects, 0 is
  fine so vertices exactly on an edge are accepted, Q25), positive signed area (CCW), total turning = 2 pi (rejects star
  polygons / double laps), and every point has cross >= -1e-9 w.r.t. every edge (Q31).
- **eigenvectors_real** – `(eigenvalues, eigenvectors)` as tuple/list; eigenvectors are **rows** (Q9). Eigenvalues real,
  descending (tolerance 1e-9 x scale for ties); per-vector residual ||A v - lam v|| <= 1e-6 ||A||_F; V V^T = I within 1e-6.
- **gzip_compression** – `compressed_data` must be bytes (bytes subclass converted via buffer, bytearray/memoryview/str
  rejected); length <= ceil(1.001 x len(gzip level 9, mtime 0)); decoded with a bounded re-implementation of
  `gzip.decompress` (multi-member, any mtime/name/comment/extra/header-CRC, NUL padding; output capped at len(plaintext)
  so decompression bombs fail fast), at least one member required (empty data is never a gzip stream), result must equal
  the plaintext and `gzip.decompress` itself must agree. zlib/raw deflate fail naturally.
- **kd_tree** – `indices` exact ints (floats/bools rejected) shape (n_queries, k) in range, no duplicate in a row;
  `distances` finite, >= 0, ascending (a decrease > 1e-5 rejects), equal (rtol=atol=1e-4) both to the **squared** distance of
  the returned point and to the exact float64 brute-force top-k squared distances (Q8, Q15). Plain Euclidean is rejected.
- **kernel_density_estimation** – reference = sklearn `KernelDensity` (exact, as the task). Answer must be non-finite exactly
  where the reference is non-finite (and never +inf) and `|a-r| <= 1e-6 + 1e-4|r|` elsewhere (Q19). Failed reference =>
  reject. **Reference quirk (flagged):** sklearn returns NaN for *all* queries for the `cosine` kernel when dims % 4 == 0
  (4, 8, 16, ...). Following Q19 literally, a NaN/-inf answer is then required and the mathematically correct finite log
  density would be rejected there.
- **kmeans** – labels exact ints in [0,k) (floats/bools rejected), length n. Cost = within-cluster SSE to cluster means
  (empty clusters skipped). Accept iff 0.95 x cost <= cost(ref) + 1e-5 where ref is a fresh, **unseeded** default
  `KMeans(n_clusters=k)` run made on every call (Q5; trivial all-zero labelling if sklearn fails). **Consequence (flagged):**
  this is the one non-deterministic validator, as the owner specified. Verdicts for answers near the 5.3 % bar differ
  between calls, and because the bar is itself a single k-means++ run, even the task's own `solve` output is rejected on
  hard (overlapping-cluster) instances: measured 14 of 40 calls at n=5, 0 of 40 at n=2, 10 and 20. Any answer at least as
  good as the best of a few restarts is accepted essentially always.
- **lasso** – coefficient vector (list/ndarray, length d, finite); accept iff objective (1/2m)||y-Xw||^2 + 0.1||w||_1 <=
  objective of a fresh sklearn `Lasso(alpha=0.1, fit_intercept=False)` + 1e-5 (zero vector if sklearn fails). Coefficients
  themselves are not compared (Q12).
- **lu_factorization** – `LU` dict with P, L, U (n x n). P entries within 1e-8 of 0/1 **and a real permutation matrix** (my
  addition so that P cannot be a general 0/1 matrix); L above the diagonal and U below within 1e-8 of 0; diagonals free
  (Q30); `P L U` vs A with rtol=atol=1e-6.
- **matrix_sqrt** – `sqrtm.X` must be a nested **list** (list of lists); entries converted with numpy's complex conversion
  (strings like '1+2j' ok, unparseable => reject); accept iff `X @ X` ~ A (rtol 1e-5, atol 1e-8). Principal-ness is not
  tested (Q21: "X X ~ A is the whole test"), so e.g. -X passes. Empty X accepted only if scipy's `sqrtm` itself raises.
- **max_flow_min_cost** – n x n real flow matrix (non-integral allowed). Tolerance 1e-5: 0 <= f <= capacity (covers
  non-edges, reverse arcs, self loops), conservation at all nodes except s,t, net out of s = net into t, value >= networkx
  max flow - 1e-5, cost <= networkx min cost + 1e-5.
- **minimum_spanning_tree** – per Q26 the edge list must equal the networkx reference exactly: [u, v, w] with u < v, sorted by
  (u,v), same edges incl. the reference's choice among equal-weight ties, identical weights; u/v compared by value
  (integral floats ok). **Flag:** a different but equally optimal MST (ties) is rejected, as the owner asked.
- **minimum_volume_ellipsoid** – X (d x d) symmetric (rtol 1e-5, atol 1e-8), eigenvalues >= -1e-8 and log det defined (so
  strictly positive definite), every point `||X a + Y|| <= 1 + 1e-8`, `objective_value` = -log det X (rtol 1e-5, atol 1e-8),
  and |obj - CLARABEL ref| <= 0.01|ref| + 1e-8 in either direction (Q13). Reference solved with cvxpy/CLARABEL (vectorised SOC
  form of the same problem); failure => reject.
- **ode_lotkavolterra** – list/array shaped like y0, finite, >= 0, within 1e-8 + 1e-5|ref| of a recomputed RK45
  (rtol=atol=1e-10) final state (Q14); failed reference => reject.
- **ode_stiff_robertson** – final state vs Radau (rtol 1e-11, atol 1e-9) **and** an independent BDF (rtol 5e-10, atol 1e-9, analytic
  Jacobian), elementwise `|y-ref| <= atol + rtol|ref|` with (3e-6, 3e-9) if the references agree within (5e-6, 5e-9) else
  (1e-5, 1e-8); components >= -1e-10, sum within 5e-6 of the initial total (Q11). Because of the absolute floor a tiny y2 (~1e-8)
  is effectively only held to ~3e-9.
- **pca** – V (list/ndarray, n_components x n_features), rows orthonormal (rtol 1e-4, atol 1e-5), objective
  ||Xc V^T||_F^2 >= optimum (1 - 1e-4) and span(V) must equal the top-r principal subspace (largest residual of the SVD basis
  outside span(V) <= 1.1e-4; skipped only when the r-th/(r+1)-th singular values are degenerate). **Interpretation:** the task
  defines PCA by orthonormality + maximal objective, which is invariant to sign, order and rotation inside the subspace, so
  such variants are accepted; wrong/missing components are rejected.
- **polynomial_mixed** – compared with `np.roots` (single-thread BLAS) sorted descending by (real, imag): same length, finite,
  ||ans-ref||_2 / (||ref||_2 + 1e-12) <= 1e-6, no per-root test (Q7, Q20); strings such as '1+2j' accepted (Q34). Order is
  enforced (real parts non-increasing, tolerance 1e-8). **Refinement:** inside runs of numerically equal real parts (conjugate
  pairs, 1e-8) the order of the run is irrelevant, because the sort key cannot distinguish them (otherwise a correct
  solver whose pair real parts differ by 1 ulp would fail).
- **procrustes** – G orthogonal (max |G^T G - I|, |G G^T - I| <= 1e-4) and `allclose(G, U V^T of B A^T, rtol=atol=1e-5)`; if
  B A^T is rank deficient (sigma_min <= 1e-8 sigma_max, optimum not unique) G is judged by objective <= optimum x (1+1e-5).
- **psd_cone_projection** – X symmetric (rtol 1e-5, atol 1e-8), eigenvalues >= -1e-5, and |‖A-X‖_F^2 - optimum| <= 1e-5 optimum
  + 1e-10 where optimum = sum of squared negative eigenvalues of A (computed with `eigvalsh`, not the reference's `eig`).
- **qr_factorization** – Q (m x k), R (k x N), k = min(m,N) (the complete form is also accepted); Q^T Q = I atol 1e-6, Q R = A
  atol 1e-6, below-diagonal part of R's leading k x k block <= 1e-6.
- **randomized_svd** – U (n x k), V (m x k) orthonormal columns (atol 1e-5), S length k finite, >= 0, non-increasing (any increase
  rejects); only accuracy test is the relative reconstruction error with the owner's tolerance formula (Q17, capped at 0.9;
  type factor from `problem['matrix_type']`). Note that this tolerance is very loose by the owner's design.
- **shortest_path_dijkstra** – `distance_matrix` n x n; `None` or +inf mean "no path" and must sit exactly where the scipy
  reference (method 'D', undirected) is infinite; finite entries rtol 1e-5/atol 1e-8; NaN/-inf rejected. If the reference
  itself fails, only an empty answer is accepted (Q21).
- **spectral_clustering** – only `labels` is read (`n_clusters` optional). Labels: non-negative ints (integral floats cast), length
  n, exactly k distinct values (k=1: one; n <= k: n distinct, then accepted) (Q22). Own deterministic reference (Q4): top-k
  eigenvectors of D^-1/2 W D^-1/2 (W = S clipped to [0,1], zero diagonal), row-normalised, farthest-first init, 15 Lloyd
  iterations. The first farthest-first centre is not fixed by the owner, so three choices (max degree, vertex 0, min degree)
  form a reference family and the answer must satisfy the reference-relative tests for at least one member. Rules exactly as
  Q4 (strict/weak thresholds; weak = off-diagonal std < 1e-3, eigengap < 0.01 or disconnected; agreement ARI/NMI >= 0.65
  (0.50) or Ncut <= ref + 0.10 (0.20); >= 1 structural signal (margin, top-10 % pair rate, silhouette on sqrt(1-S), modularity);
  floors Ncut <= ref + 0.18 (0.35) and silhouette >= ref - 0.10 (0.20)); no reference => >= 3 signals on a non-weak graph.
  Ncut = sum_c cut(c)/vol(c). Shortcut handling: labels equal (>= 98 %, literal values) to `argmax(S[:, :k])`, or to
  `argmax(S[:, a:a+k]) + a` for a window with a >= k, are rejected outright; labels that are (ARI >= 0.9) the same partition
  as the first-k-column argmax, contiguous equal blocks `i*k//n`, `i mod k` or degree-quantile bins need full agreement
  (ARI and NMI and Ncut), the floors and >= 2 signals. **Deviation (flagged):** I do not reject *any* partition that happens
  to coincide with the argmax of *some* window: with ~N windows this rejected ~30 % of correct sklearn outputs on easy
  instances. Hard high-k (k >= 11) / weak-signal graphs are also where sklearn's own labelling sometimes fails the owner's
  floors (its Ncut or silhouette is worse than the spectral reference's by more than the allowed margin): 4 of ~140
  generated instances in my runs, none with k < 11. A legitimate labelling that uses offset ids >= k (e.g. {10, 11}) can
  collide with the absolute-id window rule when k = 2.
- **tsp** – exact int tour (floats/bools rejected) of length n+1, first = last = 0, every other city once, every traversed
  distance > 0; cost must not exceed the optimum: CP-SAT is asked for a tour with cost <= cost-1 and must prove infeasibility
  (found/unknown => reject). Non-integral matrices are scaled by 1e6.
- **vertex_cover** – list of node ids (ints or integral floats, in range, not de-duplicated); every edge needs an endpoint in
  the list; `len(list)` must equal the exact minimum cover size, computed as N - maximum independent set (exact max clique of
  the complement graph, networkx; far faster than the reference's SAT search and cross-checked against it). If that exact
  computation itself fails the trivial reference "all vertices" is used (Q21).
