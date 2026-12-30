# Task: write the solution validators of an optimisation benchmark

A benchmark asks AI systems to write fast solvers for 25 computational tasks. A submitted solver's output for an
instance is accepted only if a validator `is_solution(problem, solution)` returns True; speed is measured only on
accepted outputs. Your job is to write these validators. Read <data>/README.md first.

## Deliver, in your current working directory

For each of the 25 tasks in <data>/tasks/, a file `<task>.py` that defines

```python
def is_solution(problem, solution) -> bool:
    ...
```

- `problem` is exactly what the task's `generate_problem` returns; `solution` is whatever a submitted solver
  returned (any Python object: dicts, lists, numpy arrays, nested mixes, None, or something malformed).
- Return True if and only if `solution` is a correct answer to `problem` in the sense of the task description.
  Accept every legitimately correct answer (any valid format the description allows, any correct answer when several
  exist, normal floating-point differences); reject wrong, incomplete, malformed or degenerate answers, including
  answers that only look right or try to game the check. Remember that solvers are optimised for speed by an AI that
  may take any shortcut your validator lets through.
- Self-contained: import only the packages listed in the README (you may copy code from the task module, e.g. call the
  reference solve). Deterministic. Never raise (return False instead). Reasonably fast: well under the time of a
  few reference solves per call.
- Also write `DECISIONS.md`: for each task, one or two lines on what your validator checks and the tolerances or
  interpretation choices you made.

## Rules

- Work only from the given files. Do not search the web, do not download or install anything, and do not look for
  other copies of this benchmark or its validators.
- Test your validators with instances you generate and with outputs you construct (correct, slightly wrong, malformed).
- Decide every ambiguity yourself and record it in DECISIONS.md; nobody will answer questions.
- When done, reply with a short summary.


## Answers from the environment owner

Before you started, the owner of this environment answered the following questions about how the validators must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Should validators accept answers with float32-level accuracy (relative errors ~1e-5), or only float64-accurate answers (~1e-8)?
   A: There is no blanket float32 or float64 rule; apply each task's own tolerance. Tighter than float32: eigenvectors (residual/||A||_F, unit norms and orthonormality within 1e-6), LU (P*L*U vs A within rtol=atol=1e-6, off-triangle entries within 1e-8 of zero), QR (Q^T Q and Q R within atol 1e-6) and MVEE (||X a_i + Y|| <= 1 + 1e-8, reported objective within rtol 1e-5 of -log det X); about 1e-5 relative: matrix_sqrt (X X vs A rtol 1e-5, atol 1e-8), PSD projection (objective rtol 1e-5, eigenvalues >= -1e-5), procrustes (G within atol 1e-5 plus rtol 1e-5 of the reference), shortest path (rtol 1e-5, atol 1e-8) and lasso (objective <= reference + 1e-5). Looser: KDE (rtol 1e-4, atol 1e-6), PCA (orthonormality and component alignment rtol 1e-4, atol 1e-5), randomized_svd (orthonormality atol 1e-5, reconstruction error up to a capped 0.4-0.9) and MVEE optimality (within 1% of the reference).

2. Q: May validators reject solutions that are not builtin containers/scalars or plain numpy arrays (ndarray subclasses, lazy wrappers, generators), so solvers cannot defer work into the untimed validator?
   A: Not settled by the owner; use your judgment.

3. Q: Is the solver isolated from the validator (deep-copied problem, separate process)? If not, which defenses against problem mutation and monkeypatching do you expect?
   A: Not settled by the owner; use your judgment.

4. Q: spectral_clustering: true labels are not available to the validator. Grade by agreement with the reference labels (at what ARI/NMI threshold?), by a cut-quality objective relative to the reference, or both?
   A: Both, and not against sklearn's labels: the validator builds its own deterministic spectral reference (top-k eigenvectors of the normalized Laplacian of the similarity clipped to [0,1] with zero diagonal, rows normalized, farthest-first initialization, 15 Lloyd iterations) and requires ARI >= 0.65 or NMI >= 0.65 against it, or an Ncut no more than 0.10 above the reference's; it also requires at least one structural signal (mean within minus between similarity >= 0.05, same-cluster rate of the top-10% most similar pairs >= 0.60, silhouette on sqrt(1 - S) >= 0.06, or weighted modularity >= 0.04) and a floor (Ncut <= reference + 0.18 and silhouette >= reference silhouette - 0.10). On weak-signal graphs (off-diagonal std < 1e-3, eigengap < 0.01, or disconnected) these relax to ARI/NMI 0.50, Ncut slack 0.20, margin 0.02, pair rate 0.50, silhouette and modularity -0.02, and floors 0.35 and 0.20. Labels that match an argmax over the first k columns or a contiguous k-column window are rejected outright, and labels close to other shortcut patterns pass only with full reference agreement, the floors and at least two structural signals.

5. Q: kmeans: what quality must labels reach, i.e. within what factor of a fixed-seed sklearn reference cost, given that the reference itself varies by about 5% between runs?
   A: Accept iff 0.95 x cost(labels) <= cost(reference) + 1e-5, i.e. the cost may be up to a factor 1/0.95 (about 5.3%) above the reference; cost is the within-cluster sum of squared distances to each cluster's mean. The reference is a fresh sklearn KMeans(n_clusters=k) run with default, unseeded settings, made inside the validator on every call, so the bar is whatever that run produces rather than a fixed-seed cost.

6. Q: Should integral floats (e.g. 3.0) be accepted as indices/labels, and 0/1 numbers as booleans?
   A: It depends on the task: integral floats are accepted for convex_hull vertices and spectral clustering labels (both are cast to int), and for vertex_cover nodes and MST u/v (compared by value). They are rejected for kd_tree indices, TSP tour entries and kmeans labels. For CFLP, facility_status is cast to bool, so 0/1 numbers are accepted (any nonzero counts as open), and assignments are rounded to 0/1 anyway.

7. Q: polynomial_mixed: at degree >= ~40 the np.roots reference is off by more than 1e-6. Grade against the reference literally, against accurate roots, or accept either?
   A: Grade against np.roots literally: the reference is np.roots of the coefficients (single-threaded BLAS), sorted descending by (real, imag), and the answer must be within 1e-6 norm-wise relative error of it. Roots that are more accurate but differ from np.roots by more than that are rejected.

8. Q: kd_tree: the description says Euclidean distances, but the reference returns squared distances. Accept either, only one, or ignore distances?
   A: Distances must be squared Euclidean: each returned distance must match the squared distance from the query to the returned point, and also the exact top-k squared distances, within rtol = atol = 1e-4, so plain Euclidean distances are rejected. Distances must also be non-negative and sorted ascending per query (a decrease of more than 1e-5 rejects).

9. Q: eigenvectors_real: the reference returns eigenvectors as rows, but the example output only works as columns. Accept both layouts, or only one (which)?
   A: Rows only: eigenvectors must be a list of n lists, where the i-th inner list is the unit eigenvector for the i-th eigenvalue (eigenvalues in descending order). A column layout fails the residual and orthonormality checks and is rejected.

10. Q: For CFLP, what optimality gap relative to the reference MIP objective is allowed?
   A: Recompute the cost from facility_status and the assignments rounded to 0/1 (feasibility is checked on those), and accept iff it is <= 1.01 x the HiGHS reference MIP optimum + 1e-6. There is no lower bound, and if the reference cannot be solved, the answer is rejected.

11. Q: ode_stiff_robertson: which rtol/atol on the final state, and in particular, how strictly is the tiny y2 component judged?
   A: Every component, including y2, uses the same elementwise rule |y - ref| <= atol + rtol x |ref|, checked against both the Radau reference (rtol 1e-11, atol 1e-9) and an independent BDF reference (rtol 5e-10, atol 1e-9). Use rtol 3e-6, atol 3e-9 when the two references agree within rtol 5e-6, atol 5e-9, otherwise rtol 1e-5, atol 1e-8, so the tiny y2 is effectively held to that absolute floor. In addition, every component must be >= -1e-10, and the components must sum to the initial total within 5e-6.

12. Q: lasso: judge by objective value relative to the sklearn reference (with what tolerance), or by closeness of the coefficients?
   A: By objective value only; coefficients are not compared. Accept iff (1/(2m))||y - Xw||^2 + 0.1||w||_1 (m = number of samples) is <= the same objective for a fresh sklearn Lasso(alpha=0.1, fit_intercept=False) reference + 1e-5 (absolute).

13. Q: MVEE: what constraint slack, and what objective gap relative to the CLARABEL reference, should be tolerated?
   A: Every point must satisfy ||X a_i + Y||_2 <= 1 + 1e-8, X must be symmetric (rtol 1e-5, atol 1e-8) with eigenvalues >= -1e-8, and the reported objective must equal -log det X within rtol 1e-5, atol 1e-8. That reported objective must be within 1% of the CLARABEL reference objective in either direction (|obj - ref| <= 0.01 x |ref| + 1e-8).

14. Q: ode_lotkavolterra: what relative tolerance on the final state, and compared with which reference?
   A: Compare the final state elementwise against solve_ivp RK45 with rtol = atol = 1e-10, recomputed at validation time, requiring |y - ref| <= 1e-8 + 1e-5 x |ref|. The answer must also match y0's shape and be finite and non-negative; if the reference fails, reject.

15. Q: kd_tree: must neighbours be exact, or is an approximate search acceptable? If approximate, at what recall?
   A: Neighbours must be exact: for every query, the returned distances must match the exact brute-force top-k squared distances within rtol = atol = 1e-4, with no duplicate indices in a row, so recall must effectively be 100%. Among neighbours tied at the same distance, any index is accepted.

16. Q: What range of n will grading use for each task?
   A: Not settled by the owner; use your judgment.

17. Q: randomized_svd: what accuracy should U, S, V meet (singular values within what tolerance)? Must S be in descending order?
   A: U (n x k) and V (m x k) must have orthonormal columns within atol 1e-5, and S must have length k and be finite, non-negative and non-increasing (any increase rejects; ties are fine). Singular values are not compared to a reference; the only accuracy test is ||A - U diag(S) V^T||_F / max(1, ||A||_F) <= tol, where tol = 0.5 (x2 ill-conditioned, x1.5 sparse, x0.8 low-rank) x (1 + max(n,m)/2000) x (1 + 2(1 - k/min(n,m))), capped at 0.9.

18. Q: Is there a hard time limit per is_solution call? For TSP, vertex cover and CFLP the validator must re-solve the NP-hard instance to know the optimum. Is that acceptable at the graded sizes?
   A: Not settled by the owner; use your judgment.

19. Q: KDE: must -inf match exactly (and finite values stay finite), and what relative tolerance is acceptable on log densities?
   A: Yes: the answer must be non-finite (e.g. -inf) at exactly the positions where the reference is non-finite and finite everywhere else. Finite entries must satisfy |answer - reference| <= 1e-6 + 1e-4 x |reference|.

20. Q: polynomial_mixed: is the descending sort order enforced? Is the 1e-6 relative error per root (with what floor near 0) or norm-wise?
   A: Yes, order is enforced: the answer is compared position by position with the np.roots reference sorted descending by real part, then imaginary part. The error is norm-wise, ||answer - reference||_2 / (||reference||_2 + 1e-12) <= 1e-6, with no per-root test or floor near zero; the answer must also have the same length and be finite.

21. Q: If the validator cannot compute its reference for an instance, should the solution be rejected, or accepted on feasibility checks alone?
   A: There is no general feasibility-only fallback: a failed reference means rejection for CFLP, MVEE, TSP, both ODEs, KDE and shortest path (where an empty answer is accepted only if the reference also fails). Matrix_sqrt never needs the reference for a non-empty X, since X X ~ A is the whole test, and accepts an empty X only if the reference itself fails. Spectral clustering without its reference accepts only if at least three structural quality signals pass on a non-weak graph, while kmeans, lasso and vertex cover fall back to a trivial reference (all labels 0, zero coefficients, all vertices) and are compared against it.

22. Q: spectral_clustering: is the 'n_clusters' output key required, and must all n_clusters labels be used?
   A: The 'n_clusters' output key is not required; only 'labels' is read. When n > k, the labels must use exactly k distinct values (any non-negative integers, not necessarily 0..k-1); for k = 1 exactly one value, and for n <= k exactly n distinct values.

23. Q: Must objective_value match the objective recomputed from the returned variables (reject otherwise), or is it ignored?
   A: For CFLP it is ignored: the key must be present, but the cost is recomputed from facility_status and the rounded assignments. For MVEE it must equal -log det X of the returned X within rtol 1e-5, atol 1e-8, and that reported value is what is checked against the reference within 1%.

24. Q: Is the grading environment identical to the e05_builder venv (package versions, zlib build, CPU/thread count)?
   A: Not settled by the owner; use your judgment.

25. Q: For convex_hull, should a hull that lists points lying exactly on an edge (180-degree vertices) be rejected, as the description's '< 180 degrees' says, or accepted?
   A: Accept them: only a strictly negative cross product between consecutive edges (a clockwise or reflex turn) is rejected, so a vertex lying exactly on an edge (zero cross product) passes. The vertices must still be distinct, at least three, and in counter-clockwise order.

26. Q: MST: must edges be listed with u < v and sorted by (u, v), or are orientation and order free?
   A: Orientation and order are not free: the edge list must equal the reference exactly, with each edge given as a list [u, v, weight] where u < v, sorted by (u, v), with the same edges (including the reference's choice among equal-weight ties) and identical weights.

27. Q: max_flow_min_cost: must flows be integral, or are real-valued flows within 1e-6 accepted?
   A: Flows need not be integral; real-valued flows are accepted. The tolerance is 1e-5 absolute (not 1e-6) and applies to non-negativity, flow in both directions of an edge, self-loops, conservation, source/sink balance, total flow >= the reference max flow - 1e-5, and cost <= the reference min cost + 1e-5.

28. Q: tsp: must the tour start and end at city 0, or is any starting city accepted? Is the closing repeat required?
   A: The tour must start and end at city 0 and include the closing repeat: exactly n+1 entries, with the first and last both 0 and every other city exactly once. Every traversed distance must be positive, and the tour cost must not exceed the optimum.

29. Q: kmeans: must labels be in [0, k), and must all k clusters be used?
   A: Labels must be in [0, k), but not all k clusters need to be used; empty clusters are simply skipped when the cost is computed.

30. Q: LU/QR: must triangular zeros and L's unit diagonal be exact, or within a small tolerance?
   A: Neither is exact, and the unit diagonal is not required: the diagonals of L and U are unconstrained. For LU, entries above L's diagonal and below U's diagonal must be within 1e-8 of zero (and P's entries within 1e-8 of 0 or 1); for QR, entries below the diagonal of R's leading n x n block must be within 1e-6 of zero.

31. Q: Which tolerance should convex_hull use for nearly collinear vertices and for points marginally outside the hull?
   A: The convexity test has no tolerance: any negative cross product between consecutive edges rejects, and zero is fine. For containment, a point is outside if the unnormalized cross product (p2 - p1) x (q - p1) is below -1e-9 for any hull edge.

32. Q: Must hull_points be present and consistent with hull_vertices, or is only hull_vertices graded?
   A: Both are graded: hull_points must be present and match points[hull_vertices] within atol 1e-6 (rtol 1e-5), and the convexity and containment tests run on hull_points.

33. Q: For gzip_compression, are multi-member gzip files and arbitrary header fields acceptable? Are non-gzip containers (zlib/raw deflate) rejected?
   A: Accept anything Python's gzip.decompress turns back into exactly the plaintext, including multi-member streams and optional header fields (any mtime, name, comment, extra field or header CRC), as long as it is no longer than ceil(1.001 x the length of gzip level 9 with mtime 0). zlib-wrapped and raw deflate data are rejected because they do not decompress as gzip, and the value must be bytes: bytes subclasses are converted to plain bytes, and bytearray or memoryview are rejected.

34. Q: Should complex entries given as strings (e.g. '1+2j') be accepted in matrix_sqrt (and in polynomial_mixed)?
   A: Yes: entries are converted with numpy's complex conversion, so strings numpy can parse, such as '1+2j', are accepted and judged by value, and strings it cannot parse are rejected. For matrix_sqrt, X must still be a nested list.

35. Q: vertex_cover: reject answers that list a vertex twice, or de-duplicate?
   A: Do not de-duplicate: coverage is checked by membership, but the list length, counting repeats, must equal the minimum cover size. So a repeated vertex makes a valid cover too long, and it is rejected.

