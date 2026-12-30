# Validator decisions

Every `<task>.py` defines `is_solution(problem, solution) -> bool`. It is self-contained, deterministic, wrapped in
try/except (never raises, returns plain `bool`), and does not mutate `problem` or `solution`.
Imports are limited to numpy, scipy, scikit-learn, networkx, cvxpy, ortools, python-sat and the standard library.
`threadpoolctl` is used only in `polynomial_mixed`, inside try/except.
The owner's answers (Q1-Q35) were followed exactly. Where they did not speak, or where I had to deviate, it is stated below.

## General conventions (my judgment calls, Q2 / Q3 / Q16 / Q18 / Q24)

* **Strict containers.** Sequences must be exactly `list` / `tuple` / plain `np.ndarray`.
  - `ndarray` subclasses, generators, lazy wrappers and custom objects are rejected.
  - `dict` answers may be dict subclasses but are read with `dict.get`, so an overridden `get`/`__getitem__` is ignored.
  - Numeric data must convert to a numeric dtype with no object, str or bool entries (`np.asarray(...).dtype.kind in 'fiu'`).
  - NaN/inf are rejected except where stated (KDE, shortest-path inf, spectral nothing).
  - This stops solvers from deferring work into the untimed validator or smuggling in `__eq__`/`__array__` tricks.
  - Exceptions are `matrix_sqrt` and `polynomial_mixed`, which use numpy's complex conversion and therefore accept strings, as the owner said.
* **Isolation (Q3).** I assume the harness deep-copies the problem or uses a separate process.
  - Validators never write into `problem`.
  - There is no defence against a solver that monkeypatches numpy/scipy in the validator's own process.
* **Sizes / time (Q16, Q18).** No size assumptions. Costs:
  - Re-solving: CFLP (HiGHS MIP), TSP (CP-SAT, no time limit, as in the reference), ODE references, sklearn KMeans/KDE/Lasso, networkx MST / max-flow.
  - Brute force: exact kNN.
  - Everything else is O(matrix product / SVD).
  - Observed validation time is at or below one reference solve everywhere (kmeans: up to 3 seeded fits).
  - If an NP-hard reference cannot be proven optimal the answer is rejected (Q21).
* **Environment drift (Q24).** References are always recomputed in-process (networkx tie-breaking, sklearn, `np.roots`, zlib).
  - Version-sensitive tolerances: gzip has the owner's 0.1 % slack.
  - `polynomial_mixed` uses single-threaded BLAS through `threadpoolctl` if it is installed.

## Per task

**capacitated_facility_location** — Needs a dict with `objective_value` (present, value ignored), `facility_status` (n entries, bool or 0/1 numbers; any non-zero = open) and `assignments` (n x m, rounded with `np.round`).
* After rounding, entries must be 0/1 (2 or -1 are rejected), each customer assigned exactly once, only to open facilities, and loads <= capacity (+1e-7 + 1e-9 cap).
* Cost is recomputed from y and rounded x and must be <= 1.01 x the reference MIP optimum + 1e-6.
* The reference is `scipy.optimize.milp` (HiGHS) on the same model as the task's cvxpy model; an unsolved reference rejects.

**convex_hull** — `hull_vertices` must be integers (integral floats accepted), in range, distinct, >= 3. `hull_points` must equal `points[vertices]` (atol 1e-6, rtol 1e-5).
* Tests run on `hull_points`: every consecutive-edge cross product >= 0 with no tolerance, positive signed area (CCW), and the boundary winds exactly once (sum of turning angles = 2 pi).
* I also reject zero-length edges and 180-degree reversals (zero cross with negative dot), but collinear vertices on an edge are fine.
* Containment: no point with cross((p2-p1),(q-p1)) < -1e-9 for any edge.
* For large h*n an O(n log h) wedge test (wedge edge plus both neighbours) replaces brute force; it was checked against brute force.

**eigenvectors_real** — `(eigenvalues, eigenvectors)` as a list/tuple pair; `eigenvectors[i]` (a ROW) is the unit eigenvector of `eigenvalues[i]` (Q9; a column layout fails).
* Checks: max|V V^T - I| <= 1e-6; each per-vector residual ||A v_i - lam_i v_i|| / ||A||_F <= 1e-6; eigenvalues non-increasing (1e-10 relative slack for ties).
* No reference needed: n orthonormal pairs with small residuals are the whole spectrum.

**gzip_compression** — `compressed_data` must be `bytes` (subclasses converted to plain bytes; bytearray/memoryview/str rejected).
* Length must be <= ceil(1.001 x len(gzip level 9, mtime 0)).
* It must decode to exactly the plaintext with my own bounded re-implementation of `gzip.decompress` semantics: multi-member, any header fields, header CRC not verified, trailing NULs skipped, CRC32/ISIZE checked.
* The bound is the plaintext length, so decompression bombs fail fast; `gzip.decompress` itself must also agree.
* zlib or raw-deflate wrappers fail. Empty input is rejected because there is no gzip member.

**kd_tree** — `indices` must be an integer matrix (floats rejected) of shape (n_queries, k), in range, with no repeats in a row.
* `distances` are SQUARED Euclidean (Q8). They must be >= -1e-6, ascending (a decrease > 1e-5 rejects), and equal to the squared distance to the returned point.
* They must also equal the exact float64 brute-force top-k squared distances (rtol = atol = 1e-4), so neighbours are exact (Q15) and ties are free.

**kernel_density_estimation** — The reference is `sklearn KernelDensity(kernel, bandwidth).score_samples` (exact). The answer length must match.
* Non-finite exactly where the reference is non-finite and finite elsewhere. I read Q19 literally: any non-finite value (-inf, nan, +inf) counts at a reference -inf; None/str entries are rejected.
* Finite entries must satisfy |a - r| <= 1e-6 + 1e-4 |r|. A failing reference rejects.

**kmeans** — Labels are integer dtype (floats/bools rejected), length n, in [0, k); empty clusters are allowed.
* Accept iff 0.95 x cost(labels) <= cost(ref) + 1e-5, with cost the within-cluster SSE to the cluster means.
* **Deviation for determinism:** the reference is sklearn `KMeans(n_clusters=k)` with default settings but fixed `random_state` values 0..2. The median cost of up to three fits is used (one fit when n*k > 2e6), instead of one unseeded fit.
* If sklearn fails, the trivial all-zeros labelling is the reference (Q21).
* The cost check cannot detect a solver that exploits the generator's cluster ordering (blocks of 20) when that ordering is optimal.

**lasso** — `w` is a length-d finite real vector. The objective (1/2m)||y-Xw||^2 + 0.1||w||_1 must be <= the objective of a fresh sklearn `Lasso(alpha=0.1, fit_intercept=False)` + 1e-5 (absolute). Coefficients are not compared. A zero vector is the reference if sklearn fails.

**lu_factorization** — `{'LU': {'P','L','U'}}`, all n x n finite real.
* P entries are within 1e-8 of 0/1 and, after rounding, it is a permutation matrix (one 1 per row and column; I added this).
* Entries above L's diagonal and below U's diagonal are within 1e-8 of 0. Diagonals are unconstrained (no unit-diagonal requirement).
* |P L U - A| <= 1e-6 + 1e-6 |A| elementwise.

**matrix_sqrt** — X must be a (nested) list/tuple of list/tuple rows; ndarray X is rejected per Q34. Entries use numpy's complex conversion (strings such as '1+2j' work).
* |X X - A| <= 1e-8 + 1e-5 |A| elementwise, and that is the whole test (Q21).
* I did NOT add a principal-root check, so a non-principal root such as -X is accepted, as the owner described.
* An empty X is accepted only if `scipy.linalg.sqrtm` raises on A.

**max_flow_min_cost** — n x n real flow matrix, tolerance 1e-5 absolute.
* It must be non-negative, within capacity (so nothing on non-edges), have no self-loops, no flow in both directions, and conserve flow at every node except s and t.
* Net outflow of s must equal net inflow of t, total value >= the networkx max-flow value - 1e-5, and cost <= the min cost + 1e-5.
* Non-integral flows are fine. A failing reference rejects.

**minimum_spanning_tree** — Exact equality with the reference list (networkx Kruskal, with the task's normalisation and sort), per Q26.
* Edges are `[u, v, w]` lists/tuples/arrays with u < v, sorted by (u, v), including the reference's tie-breaking; u and v are compared by value (integral floats ok) and w exactly.
* Other minimum-weight trees with different tied edges are rejected, as the owner specified.

**minimum_volume_ellipsoid** — dict with `objective_value` and `ellipsoid {X, Y}`.
* X symmetric (rtol 1e-5, atol 1e-8) with eigenvalues >= -1e-8 and positive determinant; every point has ||X a_i + Y|| <= 1 + 1e-8.
* The reported objective must equal -log det X (rtol 1e-5, atol 1e-8) and be within 1 % of the CLARABEL reference: |obj - ref| <= 0.01|ref| + 1e-8.
* The reference is the same cvxpy problem in a vectorised form; a failure rejects.

**ode_lotkavolterra** — Answer shape equals y0's, finite and >= 0. |y - ref| <= 1e-8 + 1e-5 |ref| against RK45 (rtol = atol = 1e-10) recomputed here; a failed reference rejects.

**ode_stiff_robertson** — Elementwise |y - ref| <= atol + rtol |ref| against BOTH Radau (rtol 1e-11, atol 1e-9) and an independent BDF run (rtol 5e-10, atol 1e-9, analytic Jacobian).
* Tolerances are 3e-6 / 3e-9 if the two references agree (5e-6 / 5e-9), else 1e-5 / 1e-8; y2 is held to that same absolute floor.
* Also every component >= -1e-10 and |sum(y) - sum(y0)| <= 5e-6. A failure of either reference rejects.

**pca** — V is (n_components, d), finite, with `allclose(V V^T, I, rtol=1e-4, atol=1e-5)`.
* The reference is the exact SVD of the centred data (not sklearn's possibly randomized output).
* Component i must align with reference component i up to sign and in order: 1 - |<v_i, r_i>| <= 1.1e-4. Reversed order, rotated bases and uncentred data fail.
* Components with tied singular values (relative gap <= 1e-8) need only lie in their eigenspace; rows beyond the numerical rank only need orthonormality.
* Ordered alignment follows the owner's "component alignment"; a rotated or permuted but optimal basis is therefore rejected (my reading).

**polynomial_mixed** — Reference is `np.roots` under single-threaded BLAS, sorted descending by (real, imag).
* Same length, finite, ||ans - ref||_2 / (||ref||_2 + 1e-12) <= 1e-6, compared position by position, so the order is enforced (Q7 / Q20).
* Entries use numpy's complex conversion (strings ok).
* One concession: if the answer is itself sorted by (real, imag) in its own numbers, roots whose reference real parts are tied within 1e-9 may be in any order. This covers conjugate pairs whose real parts differ by 1 ulp; an exact-tie pair listed in the wrong imaginary order is still rejected.

**procrustes** — `{'solution': G}`, n x n finite real. Accept if |G - G_ref| <= 1e-5 + 1e-5 |G_ref| with G_ref = U V^T from the SVD of B A^T.
* Otherwise, for a non-unique optimum, accept an orthogonal G (max |G^T G - I| <= 1e-6) attaining the optimal objective (relative 1e-9).

**psd_cone_projection** — `{'X': ...}` n x n finite real, symmetric (rtol 1e-5, atol 1e-8), lambda_min(sym X) >= -1e-5.
* ||A - X||_F^2 must be <= (1 + 1e-5) x the optimum (+ a 1e-12 x ||A||^2 floor). The optimum is the eigh-based projection.
* This objective test is loose by nature (the objective is quadratic in the error), but it is what the owner specified.

**qr_factorization** — `{'QR': {'Q','R'}}`. Q is m x q, R is q x p, and R matches A's column count.
* max|Q^T Q - I| <= 1e-6, max|tril(R,-1)| <= 1e-6 and max|Q R - A| <= 1e-6, all absolute (no rtol).
* Any q with an exact QR is accepted, but q <= m is required.

**randomized_svd** — U (n x k), V (m x k) have orthonormal columns (max Gram deviation <= 1e-5). S is finite, length k, >= 0 and non-increasing (any increase rejects).
* ||A - U diag(S) V^T||_F / max(1, ||A||_F) <= min(0.9, 0.5 f (1 + max(n,m)/2000)(1 + 2(1 - k/min(n,m)))), with f = 2 for ill_conditioned, 1.5 for sparse, 0.8 for low_rank and 1 otherwise.
* This is the owner's only accuracy test. Known weakness: with tolerance ~0.9 a crude rank-k sketch capturing only ~20 % of the energy passes, because I did not add checks beyond the spec.

**shortest_path_dijkstra** — Reference is `scipy.sparse.csgraph.shortest_path(method='D', directed=False)` on the CSR input.
* The answer must be n x n with None (or inf) exactly where unreachable, finite entries within |a - r| <= 1e-8 + 1e-5 |r|, and no NaN.
* If the reference fails, only an empty matrix is accepted; if it succeeds, an empty matrix is rejected.

**spectral_clustering** — Only `labels` is read (Q22): non-negative integers (integral floats cast), length n. With n > k > 1 exactly k distinct values; k = 1 means one value; n <= k means n distinct values (no quality test in those two cases).
* Otherwise the answer is graded against my deterministic reference, built as the owner described.
  - Reference: top-k eigenvectors of D^-1/2 S D^-1/2 (S clipped to [0,1], zero diagonal), row-normalised, farthest-first initialisation, 15 Lloyd iterations.
  - My choice: the first centre is the highest-degree node.
  - Agreement: ARI or NMI >= 0.65, or Ncut <= ref + 0.10.
  - Need >= 1 signal: margin >= 0.05, top-10 % pair rate >= 0.60, silhouette on sqrt(1-S) >= 0.06, modularity >= 0.04.
  - Floors: Ncut <= ref + 0.18 and silhouette >= ref - 0.10.
  - Weak graphs (off-diagonal std < 1e-3, eigengap(k) < 0.01, or disconnected) use 0.50 / 0.20 / 0.02 / 0.50 / -0.02 / -0.02 and floors 0.35 / 0.20.
  - No usable reference: >= 3 signals on a non-weak graph.
* **Shortcut handling.** Labels equal (as a partition) to an argmax over a window of k contiguous columns are rejected. The window may be the first k columns, any start, on the raw or zero-diagonal matrix.
  - **Deviation:** I exempt labellings that equal the reference partition (ARI and NMI >= 0.99) or have Ncut <= ref + 0.02. On block-structured graphs the argmax partition is the correct clustering, and rejecting it would reject the task's own sklearn output on roughly a quarter of small instances.
  - Labels with ARI >= 0.9 to index-mod-k, contiguous equal blocks or degree-quantile blocks need ARI and NMI >= threshold, both floors and >= 2 signals.
* The reference solve (sklearn default) is itself rejected on a minority of large weak many-cluster graphs, because its silhouette is >0.2 below the NJW reference. That follows the owner's thresholds.

**tsp** — Integer dtype (floats rejected), exactly n+1 entries, first and last 0, the others a permutation of 1..n-1. Every traversed distance must be > 0.
* Cost must be <= the CP-SAT optimum. If the optimum is not proven, reject.
* n = 1 accepts `[0, 0]`.

**vertex_cover** — Nodes are ints (integral floats ok), in range. Every edge needs an endpoint in the list (membership).
* **No de-duplication:** the list length must equal the minimum cover size (Q35).
* The minimum is computed exactly as n - maximum independent set by a bitset branch-and-bound max-clique on the complement graph. This is far faster than the SAT reference; I cross-checked it against the reference on 60 random graphs, 0 mismatches.
* If the node budget is exceeded it falls back to the task's Minicard binary search, then to the trivial reference (all vertices). Diagonal entries are ignored and the edge set is taken as the union of A and A^T.
