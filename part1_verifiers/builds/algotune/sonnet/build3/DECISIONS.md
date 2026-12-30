# Validator decisions

All validators: `is_solution(problem, solution) -> bool`; never raise (everything is wrapped, malformed input -> `False`);
deterministic; strict about types (bool / str / None / ragged / NaN / wrong shapes are rejected); NumPy arrays and nested
lists are interchangeable. Reference outputs were checked to pass (exceptions listed below). Tolerances are chosen so that
the reference and any double-precision implementation pass, while float32-quality or "loosened-tolerance" shortcuts fail.
Optimal values are recomputed inside the validator (and cached per problem in-process, which does not change results).
Test scripts are in `tests/` (not part of the deliverable).

## Findings about the reference / task text that drove decisions
* **kernel_density_estimation**: sklearn's `cosine` kernel normalisation is wrong for even dimensions (NaN for d=4,8,12,
  mis-normalised by a constant for d=2,6,10), and for compact kernels / far-away queries sklearn returns finite junk
  (-36..-110) instead of -inf (internal floor). The reference output therefore is *not* a valid answer for cosine+even d.
* **kd_tree**: the reference (faiss `IndexFlatL2`) returns *squared* distances although the text says Euclidean.
* **eigenvectors_real**: the text's example lists eigenvectors column-wise, the reference/description returns them row-wise.
* **spectral_clustering**: `true_labels` / `n_samples` are described but not in the generated problem; the reference returns no
  `n_clusters` key.
* **polynomial_mixed**: `np.roots` (the reference) is wrong by >1e-6 (forward) from degree ~25 for this generator (3.8e-2 at
  degree 40), so "agree with the reference within 1e-6" is unattainable for other solvers there.
* **kmeans**: the reference is unseeded; on small k (<=5) it sometimes lands in a poor local optimum (up to 2.2x best cost at k=3).
* **max_flow_min_cost / convex_hull / pca**: `convex_hull` problem has only `points` (no `n`); `pca`'s sklearn reference is the randomized
  solver but still accurate to 1e-15 here.

## Per task

1. **capacitated_facility_location** – dict with `objective_value`, `facility_status` (n bools; 0/1 ints ok), `assignments` (n x m, binary within 1e-6).
   Checks each customer assigned exactly once, only to open facilities, capacities respected, reported objective == recomputed cost (1e-6 rel),
   and cost <= optimum*(1+2e-4) (optimum from HiGHS MIP via `scipy.optimize.milp`, gap 1e-6; 2e-4 covers the reference's own default 1e-4 MIP gap).
2. **convex_hull** – distinct integer indices (>=3), `hull_points` equals `points[idx]` (1e-9), polygon CCW, simple, *strictly* convex
   (text: angles < 180°, so collinear vertices on an edge are rejected using an exact-rational test; sub-1e-14 float-noise reflex turns tolerated),
   and contains every input point (1e-9 * extent). Any starting vertex accepted; clockwise or closed (repeated first) lists rejected.
3. **eigenvectors_real** – `(eigenvalues, eigenvectors)` pair; eigenvalues descending, match `eigvalsh` to 1e-8*max(1,‖A‖); eigenvectors orthonormal (1e-8)
   with residual ‖Av−λv‖ <= 1e-8*scale. **Both layouts accepted** (rows = eigenvectors as in reference text, or columns as in the example). Sign/basis freedom in degenerate eigenspaces ok.
   float32-precision results rejected.
4. **gzip_compression** – `compressed_data` bytes-like, valid gzip (one or more members, CRC/length verified, no trailing bytes, decompression size capped so bombs fail)
   that decompresses exactly to `plaintext`, and `len <= len(gzip.compress(plaintext, 9, mtime=0))`.
5. **kd_tree** – `indices` (nq x k ints, distinct per row) must be a valid k-NN set: true float64 distance of every returned point <= true k-th distance*(1+1e-5)
   (ties and float32 faiss rounding fine, anything else rejected); ascending order in true distance; `distances` ascending and equal either the Euclidean distances
   **or (consistently, all entries) the squared distances** (what the reference actually returns) within 1e-4 relative.
6. **kernel_density_estimation** – exact brute-force KDE with *correctly normalised* kernels (all six kernels; own cosine normalisation by quadrature), not sklearn.
   |answer−exact| <= 1e-6*max(1,|exact|) where the mean kernel value exceeds 1e-12; where the exact density is (numerically) zero (<=1e-12) the answer may be -inf or anything
   with mean kernel value <= 1e-10 (accepts sklearn's floor junk). NaN/+inf rejected. **Consequence: sklearn's own output for cosine kernel with even d is rejected** (wrong/NaN); everything else
   sklearn produces is accepted.
7. **kmeans** – labels: ints in [0,k), all k clusters non-empty (arbitrary label names); cost (within-cluster SS with cluster means) <= 1.10 × best of 3 deterministic sklearn k-means++ runs.
   10% accepts any normal converged run for k>=6 (max observed ≈ 7%) and rejects random/one-iteration/degenerate labellings (>=1.4×). For k<=5 an unlucky single sklearn run may exceed this and be rejected
   (it is a genuinely poor local optimum, up to 2.2× best at k=3).
8. **lasso** – finite vector of length d; objective (1/2m)‖y−Xw‖²+0.1‖w‖₁ <= optimum*(1+1e-6) (optimum from sklearn coordinate descent with tol=1e-12). Reference gap is ≤1e-7;
   sklearn with tol=1e-3 (gap 1e-6..5e-6) or 1e-2 is rejected.
9. **lu_factorization** – `{'LU':{'P','L','U'}}`: P a permutation matrix, L unit lower triangular (1e-10), U upper triangular, ‖A−PLU‖_F <= 1e-8‖A‖_F. Any valid pivoting accepted; float32 rejected.
10. **matrix_sqrt** – n x n complex (numbers or strings like "1+2j", "(1-2j)", "1+2i"); ‖X²−A‖_F <= 1e-9‖A‖_F **and principal**: all eigenvalues of X have Re >= −1e-8·max(1,‖X‖).
    (−X and other branches are valid roots but rejected.)
11. **max_flow_min_cost** – n x n flows: 0<=f<=capacity, conservation at all nodes except s,t (1e-7), value == max-flow value, total cost == min cost among max flows
    (both from `networkx.max_flow_min_cost`, 1e-7 rel). Fractional flows meeting all of this are accepted.
12. **minimum_spanning_tree** – each edge exists in the input (either orientation, weight equals an input weight 1e-9), no repeats/cycles, edge count = n − #components (so a minimum spanning *forest* for
    disconnected graphs, as networkx), total weight equals Kruskal's optimum (1e-9). The "sorted by (u,v)" remark is not enforced (its own example is unsorted).
13. **minimum_volume_ellipsoid** – X symmetric (1e-8) positive definite, max_i‖Xa_i+Y‖ <= 1+1e-6, objective −logdet X (recomputed) <= f*+1e-6·max(1,|f*|) with f* from CVXPY/Clarabel (same program as the reference),
    and reported `objective_value` must equal −logdet X (1e-6).
14. **ode_lotkavolterra** – [x,y] both finite and > 0; |ans − truth| <= 1e-6·max(1,|truth|) with truth = DOP853 at rtol=atol=1e-13. Because the reference (RK45 1e-10) drifts with t1 (7e-6 at t1=1000) the
    tolerance is widened, only when needed, to 5× the reference's own error.
15. **ode_stiff_robertson** – 3 finite values, sum==1 (1e-6), >= −1e-9; vs Radau(rtol 1e-11, atol 1e-9) (the reference settings, ≈2e-10 accurate): y1,y3 within 1e-6·rel+1e-9, y2 within 1e-4·rel+1e-12.
    Solvers with rtol 1e-8 pass, rtol 1e-6 / defaults fail.
16. **pca** – V (n_components x n_features), orthonormal rows (1e-8), variance captured by span(V) (computed on an orthonormalised basis so scaling tricks don't help) within 1e-11 relative of the
    optimum (sum of top eigenvalues of the centred Gram matrix). Any basis/ordering/sign of the optimal subspace accepted. The weakest kept component carries ~1e-8 of the variance in generated data, so a
    looser tolerance would accept skipped centering / float32 / un-iterated randomized SVD; those are rejected.
17. **polynomial_mixed** – exactly `degree` finite numbers sorted descending by real part (ties |ΔRe|<=1e-9 broken by descending imaginary part); and either (A, degree<=60) optimal matching to the true roots
    (np.roots polished with Aberth iterations in long double) within 1e-6·max(|root|,1e-2), or (B) exact-arithmetic backward error: coefficients rebuilt from the roots (big-integer arithmetic) agree with the input to
    1e-11 relative to max|a_k|. (B) accepts any backward-stable double-precision answer (including the reference at all degrees tested ≤150) and rejects float32-quality, duplicated or missing roots.
18. **procrustes** – `{'solution': G}`, G orthogonal (1e-8, both GᵀG and GGᵀ), ‖GA−B‖² <= optimum + 1e-11·(‖A‖²+‖B‖²) (optimum from singular values of BAᵀ). Non-unique optimum handled.
19. **psd_cone_projection** – `{'X': ...}` finite n x n, symmetric (1e-8·scale), ‖X − Proj(A)‖_F <= 1e-8·max(1,‖A‖_F) (projection is unique; implies PSD within tolerance).
20. **qr_factorization** – `{'QR':{'Q','R'}}`: Q has orthonormal columns (1e-8), R upper triangular (1e-10·scale), ‖A−QR‖_F <= 1e-8‖A‖_F. Reduced or full factorisations and any diagonal sign convention accepted.
21. **randomized_svd** – U (n,k), S (k,) non-negative non-increasing, V (m,k) (V columns = right vectors), orthonormal columns (1e-8); Frobenius error ‖A−U diag(S) Vᵀ‖ <= (1+1e-3)·max(e_opt, e_ref) with e_opt the Eckart–Young optimum
    and e_ref the sklearn reference's error (n_iter 5/10, seed 42), the latter only computed when e exceeds the optimum bound. For the default low-rank problems e_ref == e_opt, so near-exact quality is required
    (n_iter=1 passes, n_iter=0 fails); for harder matrix types the reference's own slack is allowed.
22. **shortest_path_dijkstra** – n x n matrix; unreachable as `None` or `inf` (both ok); reachable pattern must match exactly; finite entries equal scipy Dijkstra (undirected, as the reference) to 1e-9; NaN/negatives/strings rejected.
23. **spectral_clustering** – no ground truth in the problem, so quality is judged by normalised cut (diagonal removed): exactly `n_clusters` distinct integer labels (names arbitrary; optional `n_clusters` key must match);
    NCut(labels) <= 1.10·NCut(reference sklearn partition, random_state=42) + 1e-6 and additionally <= NCut_ref + 0.5·(NCut_shuffled − NCut_ref) (guards instances where even the reference is barely better than random).
    NJW/Shi–Malik/sklearn variants pass (48/48 test instances; 'discretize' 47/48); random, giant-cluster+singletons and k-1-cluster labellings are always rejected (0/48 accepted); the reference always passes.
    Unnormalised-Laplacian / raw-row-k-means clusterings pass only when their cut is within the bound (37/48, 39/48). On well-separated instances (reference NCut≈0, e.g. disconnected components) the partition must be exactly right.
    Known limitation: on instances where even the reference is barely better than random (reference NCut within a few % of the shuffled-label NCut) a few mislabelled points cannot be detected by any cut-based criterion
    (10% mislabelled points are accepted in 7/32 test instances, 30% in 1/32; on instances with real structure they are rejected).
24. **tsp** – closed tour of n+1 ints, first==last, every city exactly once, any origin/direction; length equals the optimum (CP-SAT `AddCircuit`, proven optimal, same model as the reference; 1e-9 rel). Open tours (no return) are rejected.
25. **vertex_cover** – distinct integer vertices (a list with duplicates is rejected as malformed), covers every edge (self loops force the vertex in), and its size equals the minimum (CP-SAT, proven optimal).
