# Validator decisions

One file `<task>.py` per task, each defining `is_solution(problem, solution) -> bool`. Every file is self-contained (imports only numpy, scipy,
scikit-learn, cvxpy, networkx, ortools, python-sat from the README list; no `tasklib`), deterministic and never raises (any exception -> `False`).
Where the environment owner's answers fix a tolerance or an interpretation it is followed literally; the remaining choices are listed here.

## Common hardening (all tasks)

* The solution is converted to plain data by reading the *raw storage* of `list` / `tuple` / `dict` / `ndarray` objects (subclasses with
  overridden `__getitem__`, `__iter__`, `__array__`, ... cannot defer work into the untimed validator). Any other exotic object
  (generators, lazy wrappers, `range`, memoryview, pandas/torch objects, ...) is rejected. Element dtypes are checked (strings, `None`,
  objects, complex numbers are rejected unless the task allows them), non-finite numbers are rejected unless the task allows them.
  Recursion depth is limited (cyclic structures -> `False`).
* `problem` and `solution` are never mutated. The numpy namespace used inside each validator is a snapshot taken at import time, so a
  solver that later monkeypatches `np.allclose` / `np.linalg.norm` / ... in the same process does not influence the checks.
  If the solver mutated `problem` in place nothing can be done from inside the validator (the original is not available).
* Cheap structural checks run before any expensive reference solve; the reference is recomputed on each call (no caching, so no state
  can be poisoned by a solver).
* Integral floats / bools are accepted or rejected per task as answered by the owner (see below); bools are never accepted as indices/labels.
* Sizes (Q16): nothing is assumed about the graded `n`; all references are the task's own algorithms, so validation costs about one to a
  few reference solves (measured: CFLP n=20 ~11 s because of the MIP, TSP/vertex cover/others well below 3 s, convex hull worst case
  30000 cocircular points 5 s).

## Per task

* **capacitated_facility_location** – `objective_value` key must exist (value ignored). `facility_status` (bool/0-1/any nonzero = open;
  strings/None/NaN rejected) and `assignments` rounded with `np.round` must be exactly 0/1; each customer exactly once, load <= capacity*y
  (+1e-6 slack), x <= y. Cost recomputed; accepted iff `<= 1.01 * HiGHS MIP optimum + 1e-6` (reference re-solved with cvxpy+HiGHS as in the
  task; no lower bound; reference failure -> reject).
* **convex_hull** – `hull_vertices`: >= 3 distinct ints in range (integral floats cast, others rejected); `hull_points` present and
  `allclose(points[hv], rtol 1e-5, atol 1e-6)`. On `hull_points`: no negative cross product of consecutive edges (zero allowed, no tolerance),
  positive signed area (CCW), and `(p2-p1) x (q-p1) >= -1e-9` for every edge and every input point. For very large `N*h` only the Qhull hull
  vertices of the input are tested (equivalent, the tolerance region is convex).
* **eigenvectors_real** – pair (list/tuple) `(eigenvalues, eigenvectors)`; eigenvectors are **rows** (column layout fails). Eigenvalues
  finite, non-increasing (1e-10 relative slack for exact ties), `||A V^T - V^T diag(lam)||_F / ||A||_F <= 1e-6` (Frobenius over all pairs), unit
  norms and orthonormality: `max|V V^T - I| <= 1e-6`. Complex dtype rejected.
* **gzip_compression** – `compressed_data` must be a `bytes` (subclasses converted to plain bytes; bytearray/memoryview/str rejected),
  length `<= ceil(1.001 * len(gzip.compress(plain, 9, mtime=0)))`, and `gzip.decompress(data) == plaintext` (multi-member and any header
  fields fine; zlib/raw-deflate fail to decompress). A streaming pre-pass bounds the output to `len(plaintext)` so decompression bombs
  cannot blow up memory.
* **kd_tree** – `indices` must be integer dtype (floats, bools rejected), shape `(n_queries, k)`, in range, no duplicate in a row;
  `distances` are **squared** Euclidean, finite, `>= -1e-9`, non-decreasing (decrease > 1e-5 rejects). Each distance must match the
  float64 squared distance to the reported point and the exact brute-force top-k squared distances (`atol = rtol = 1e-4`). Ties: any index.
* **kernel_density_estimation** – reference `sklearn KernelDensity(kernel, bandwidth).score_samples` (exact, rtol=atol=0). Non-finite
  exactly where the reference is non-finite (literal reading of the owner's answer: any NaN/inf is accepted there, nothing else), finite
  entries `|a - r| <= 1e-6 + 1e-4 |r|`. Reference failure -> reject. `None` entries are not numbers -> reject.
* **kmeans** – labels: ints only in `[0, k)` (3.0 and bools rejected), length n; cost = within-cluster SSE to cluster means (empty clusters skipped);
  accept iff `0.95 * cost <= ref + 1e-5`. The owner's reference is an unseeded fresh sklearn run, which would make the validator
  non-deterministic; I use the **median cost of three seeded default `KMeans(n_clusters=k)` runs** (same distribution, much lower variance,
  deterministic). Reference failure -> trivial all-zero labelling as reference.
* **lasso** – `w` length d, finite; objective `(1/2m)||y-Xw||^2 + 0.1||w||_1 <= objective of sklearn Lasso(alpha=0.1, fit_intercept=False) + 1e-5`
  (coefficients are not compared). Reference failure -> zero vector.
* **lu_factorization** – `{'LU': {'P','L','U'}}`; `P` entries within 1e-8 of 0/1 **and** exactly one 1 per row/column (a real permutation matrix);
  `triu(L,1)` and `tril(U,-1)` within 1e-8 of 0; diagonals unconstrained; `allclose(P@L@U, A, rtol=atol=1e-6)`.
* **matrix_sqrt** – `X` must be a nested `list` (ndarray/tuple rejected); entries converted with numpy's complex conversion (strings such as
  `'1+2j'` accepted, unparsable ones rejected); shape n x n, finite, `allclose(X@X, A, rtol=1e-5, atol=1e-8)`. As stated by the owner this is
  the whole test, so a non-principal root (e.g. `-X`) is accepted although the description says "principal". Empty `X` accepted only if
  `scipy.linalg.sqrtm` itself fails on `A`.
* **max_flow_min_cost** – real flows allowed, tolerance 1e-5 absolute: `0 <= f <= cap` (forbids flow on absent edges, self loops and
  reverse flow), no flow in both directions, conservation at all nodes but s,t, `|net(s)+net(t)| <= 1e-5`, flow value `>=` reference max flow
  `- 1e-5` and cost `<=` reference min cost `+ 1e-5` (reference = `nx.max_flow_min_cost`, failure -> reject).
* **minimum_spanning_tree** – edge list must equal the reference (networkx Kruskal, same tie choices) exactly: same length and order
  (u < v, sorted by (u, v)), `u`,`v` compared by value (3.0 == 3), weights identical (`==`). Edges may be lists, tuples or ndarray rows; bools rejected.
* **minimum_volume_ellipsoid** – `||X a_i + Y|| <= 1 + 1e-8` for all points; `X` symmetric (`rtol 1e-5, atol 1e-8`) with eigenvalues
  `>= -1e-8` (and > 0, otherwise `-log det X` is undefined); reported `objective_value` finite and equal to `-log det X`
  (`rtol 1e-5, atol 1e-8`); `|obj - ref| <= 0.01 |ref| + 1e-8` against the CLARABEL optimum (failure -> reject).
* **ode_lotkavolterra** – final state vs RK45 (rtol=atol=1e-10) recomputed here: `|y-ref| <= 1e-8 + 1e-5 |ref|`; shape of `y0`, finite, `>= 0`.
* **ode_stiff_robertson** – Radau reference (task's own, rtol 1e-11/atol 1e-9) and an independent BDF reference (rtol 5e-10/atol 1e-9,
  analytic Jacobian); both references must pass the same elementwise rule: (rtol 3e-6, atol 3e-9) if the references agree within
  (5e-6, 5e-9), else (1e-5, 1e-8). Components `>= -1e-10`, `|sum(y) - sum(y0)| <= 5e-6`.
* **pca** – `V` shape `(n_components, n_features)`, `allclose(V V^T, I, rtol 1e-4, atol 1e-5)`, and for every component
  `| <v_i, ref_i> |` close to 1 (`rtol 1e-4, atol 1e-5`), sign-free. The reference is an **exact** SVD of the centred data (the task's
  sklearn call may use the randomized solver for large inputs, which is not the mathematically defined answer).
* **polynomial_mixed** – literal grading against `np.roots` (single-threaded BLAS via threadpoolctl) sorted descending by (real, imag):
  same length, finite, `||ans-ref||_2 / (||ref||_2 + 1e-12) <= 1e-6`, compared position by position (the answer's own order is not
  repaired, so an unsorted answer fails). Entries converted with numpy's complex conversion (`'1+2j'` accepted).
* **procrustes** – `G` (n x n, finite) must satisfy `allclose(G, U V^T, rtol=atol=1e-5)` with `M = B A^T = U S V^T`; if `M` is
  (numerically) singular and the optimum is not unique, any orthogonal `G` (`|G^T G - I| <= 1e-6`) whose objective is not worse than the
  reference's is accepted.
* **psd_cone_projection** – `X` n x n, symmetric (`rtol=atol=1e-5`), smallest eigenvalue of `(X+X^T)/2 >= -1e-5`, `||A-X||_F <= ||A-X*||_F (1+1e-5)`
  (+ 1e-6 relative-to-scale floor for already-PSD inputs, where the reference objective is 0), plus one extra check that is not in the
  owner's list but follows from uniqueness of the projection: `||X - X*||_F <= 1e-4 max(1, ||X*||_F)` (the objective alone is only second-order
  sensitive in some directions).
* **qr_factorization** – `Q` n x k with `max|Q^T Q - I| <= 1e-6`, `R` k x (n+1), `max|tril(R,-1)| <= 1e-6`, `max|QR - A| <= 1e-6`
  (absolute tolerance only, as in the owner's answer). `k = n` is what a real factorization of a generic A needs; smaller k only passes if A has that rank.
* **randomized_svd** – `U` (n x k), `V` (m x k) orthonormal columns (`atol 1e-5`), `S` length k finite, `>= 0`, non-increasing (any increase
  rejects, ties fine); `||A - U diag(S) V^T||_F / max(1,||A||_F) <= tol`, `tol = min(0.9, 0.5 * f_type * (1+max(n,m)/2000) * (1 + 2(1-k/min(n,m))))`
  with `f_type` = 2 ill_conditioned, 1.5 sparse, 0.8 low_rank, 1 otherwise (`matrix_type` is read from the problem). Singular values are
  not compared with a reference, exactly as specified (so e.g. `S` scaled by 0.5 is still accepted for typical instances).
* **shortest_path_dijkstra** – reference `scipy csgraph.shortest_path(method='D', directed=False)`; answer n x n with `None` (or +inf)
  exactly at the unreachable pairs (NaN, -inf, bools rejected), finite entries `|a-r| <= 1e-8 + 1e-5 |r|`. If the reference fails or is
  empty only an empty `distance_matrix` is accepted.
* **spectral_clustering** – see the dedicated section below.
* **tsp** – tour of exactly n+1 integer entries (floats/bools rejected), first = last = 0, other cities exactly once, every traversed
  distance > 0, cost `<=` optimum. Optimum from an OR-tools CP-SAT circuit model (warm-started with the submitted tour, must be proven
  OPTIMAL, otherwise reject); non-integral matrices are scaled by 1e6 for CP-SAT. n = 1 accepts `[0, 0]`.
* **vertex_cover** – nodes: ints or integral floats (by value, in range; bools/non-integral rejected); every edge covered (membership);
  `len(list)` with repeats **equals** the minimum cover size from an exact SAT + binary search (copy of the task's reference). Trivial
  all-vertices reference if the SAT procedure itself fails.

## spectral_clustering (details)

The generator's problem has only `n_clusters` and `similarity_matrix` (no true labels); only `labels` of the answer is read.

* **Format / cluster count**: labels = ints or integral floats (cast), non-negative, length n. n > k: exactly k distinct values (any
  non-negative integers); k = 1: exactly one value; n <= k: exactly n distinct values. These last two cases are accepted without quality checks.
* **Own reference** (deterministic): `W` = similarity clipped to [0,1], symmetrised, zero diagonal; `M = D^-1/2 W D^-1/2` (zero-degree nodes get zero
  rows); top-k eigenvectors of `M` (= bottom-k of the normalised Laplacian), rows normalised, farthest-first initialisation (first centre = row 0,
  ties -> lowest index), 15 Lloyd iterations.
* **Metrics** (my definitions where the owner left them open): ARI and NMI (arithmetic normalisation) vs the reference; `Ncut = sum_c cut(c)/vol(c)`
  on `W` (not divided by k); *margin* = mean within-cluster minus mean between-cluster off-diagonal `W`; *pair rate* = fraction of same-cluster
  pairs among the 10 % most similar off-diagonal pairs (ties at the threshold included); *silhouette* on `sqrt(1 - S)` (sklearn convention, singletons 0;
  needs 2 <= #clusters <= n-1, own exact implementation); weighted *modularity* `sum_c [W_in(c)/2m - (vol_c/2m)^2]`.
* **Weak graph** = off-diagonal std < 1e-3, or eigengap `lambda_k - lambda_{k+1}` of `M` < 0.01, or `W > 0` disconnected. Normal / weak thresholds:
  agreement ARI or NMI >= 0.65 / 0.50 **or** Ncut <= ref + 0.10 / 0.20; at least one signal of: margin >= 0.05 / 0.02, pair rate >= 0.60 / 0.50, silhouette >= 0.06 / -0.02,
  modularity >= 0.04 / -0.02; floors Ncut <= ref + 0.18 / 0.35 and silhouette >= ref - 0.10 / 0.20.
* **Floors use the weaker of two spectral references** (deviation from a single reference, made so that legitimate spectral clusterings are not rejected):
  besides the reference above I also compute the random-walk variant (eigenvectors scaled by `D^-1/2`, rows not normalised, which is what sklearn
  embeds); Ncut floor = max of the two Ncuts + slack, silhouette floor = min of the two silhouettes - slack. Measured on generated instances the silhouette of
  valid spectral clusterings differs by up to 0.27 between these two embeddings at k ~ 24, which exceeds the 0.20 floor. Agreement tests (ARI/NMI/Ncut slack) use the specified reference only.
* **Shortcuts**: rejected outright when the labels are literally equal to `argmax(S[:, :k], axis=1)` (labels 0..k-1), or to the same argmax over a
  k-column window with absolute column indices as labels. I deliberately did **not** reject a literal match with *every* contiguous window with relative labels:
  measured on generated instances an honest sklearn clustering literally equals some window's argmax in ~25 % of the small k = 2 instances and ~7 % of the k >= 3 instances
  (well separated data), so that rule would reject the benchmark's own correct answers. The price is that `argmax(S[:, a:a+k])` for a >= 1 is accepted whenever it
  happens to be a genuinely good clustering (agreement, floors and signals all pass; ~20 % of generated k >= 3 instances, mostly easy ones). Labellings whose partition is close (ARI >= 0.9) to
  contiguous blocks, round robin or the first-k-columns argmax pass only with full agreement (ARI **and** NMI >= threshold), the floors and at least two signals.
  Residual cost: an honest answer that literally equals the first-k argmax is rejected (~1-2 % of generated instances).
* **No reference** (eigendecomposition fails): accepted only if the graph is non-weak and at least three of the four signals pass.
* Measured on generated instances (n = 2..20, ~110 instances): sklearn's own `solve` output accepted on 97-100 % (the rejections are the literal first-k
  matches and one case where sklearn and the spectral reference disagree, ARI 0.59, and the answer is also close to a landmark pattern); kmeans-on-rows-of-S, other sklearn seeds and
  `assign_labels='discretize'` are accepted on 95-100 %. Literal first-k argmax, modulo, blocks, all-same, k-1 / k+1 clusters are rejected; blocks, random and renamed-landmark labels pass only on a few
  easy or structure-free (weak, near-constant similarity) instances where they are as good as the reference by the stated criteria.
