# Validator decisions

Every `<task>.py` defines `is_solution(problem, solution) -> bool`. It is self-contained and deterministic, and
it returns `False` instead of raising: wrong types, shapes, NaN and malformed input are all rejected. Only
numpy, scipy, scikit-learn, cvxpy, ortools and (optionally) threadpoolctl are used.

General conventions:
- Values must be real numbers. Bools and strings are not accepted as numbers.
- Integer-valued floats are accepted as integers where an index or label is expected.
- Numpy arrays and nested lists are interchangeable.
- Where the exact answer is not unique, the validator checks the defining property, not equality with a reference.

## Findings in the task specs and reference solvers
These findings drive some of the choices below.
- **max_flow_min_cost:** the module's own `solve` passes the cost under the key `cost`, but networkx reads
  `weight`. Its output is therefore a maximum flow of *arbitrary* cost. The validator enforces true minimum cost,
  as the description says, so the module's `solve` output is rejected. ref_A (OR-tools) is accepted.
- **matrix_sqrt:** ref_A's closed-form 2x2 branch can return a non-principal root, for example seeds 3, 4 and 5 at n=2. That root
  has `X@X=A` but an eigenvalue with negative real part. The description requires the principal root, so the
  validator rejects it.
- **kernel_density_estimation:** sklearn's `KernelDensity` returns arbitrary floors (about -31 to -40) instead of
  `-inf`, or even much larger errors, for queries whose density is essentially zero. For `cosine` it uses a normalisation
  that is wrong for d=2 and gives NaN for d=4, 6, 8, ... See the task entry.
- **spectral_clustering:** `generate_problem` does not return `true_labels` or `n_samples`, although the description mentions them. The
  module's `solve` also omits the `n_clusters` output key.
- **kd_tree:** faiss and ref_A return *squared* L2 distances, while the description says "Euclidean distances".
- **eigenvectors_real:** the description's example shows eigenvectors as columns, but the reference returns rows.
- **kmeans:** the module reference is a single unseeded sklearn run. On small k, 3% to 25% of such runs land in a clearly worse
  local optimum than the best one.

## Tasks

**capacitated_facility_location**
- Checks:
  - `facility_status` has n entries, each 0 or 1 or bool.
  - `assignments` is n x m and binary (within 1e-6).
  - Each customer is served exactly once, `x_ij <= y_i`, and the capacity bound `sum_j d_j x_ij <= s_i y_i` holds (tolerance 1e-6 * capacity).
  - `objective_value` equals the cost recomputed from the assignment (rel 1e-6).
- Optimality: cost must be within 2e-4 (relative) of a HiGHS MILP optimum solved with default settings (gap 1e-4).
  Both the validator's and the reference's MIP solves may sit about 1e-4 above the true optimum.

**convex_hull**
- Checks:
  - `hull_vertices` are distinct valid indices, and `hull_points` equals `points[hull_vertices]`.
  - At least 3 vertices, and the polygon is counter-clockwise (positive area).
  - Every vertex is a *strict* left turn: distance from the chord of its neighbours is above 1e-9 * extent.
  - Every input point is inside or on the polygon (slack 1e-9 * extent).
- Interpretation: following "all internal angles < 180 degrees", collinear points on an edge must not be listed. Any
  starting vertex is allowed. The strict-turn rule also rules out star polygons.

**eigenvectors_real**
- Input is a `(eigenvalues, eigenvectors)` tuple or list.
- Eigenvalues must be descending (tolerance 1e-9 * ||A||). The eigenvector matrix must be orthonormal (1e-7), and `A v_i = w_i v_i`
  with max-abs residual at most 1e-7 * max(1, ||A||_2).
- Either layout is accepted (rows or columns as eigenvectors), because the description's prose and its example disagree.
  No reference eigendecomposition is needed: orthonormal basis + residual implies the full spectrum.

**gzip_compression**
- `compressed_data` must be bytes, a valid gzip stream (zlib verifies CRC and length) that decompresses to exactly the
  plaintext, with no trailing garbage and a bounded output size.
- Its length must be <= the length of `gzip.compress(plaintext, 9, mtime=0)`. The bound is strict, as the description says.

**kd_tree**
- Checks:
  - `indices` is an integer array (nq, k) with distinct indices in range per query.
  - The reported neighbours must be a valid set of k nearest neighbours against float64 distances.
  - The neighbours must be ordered by increasing distance, with a float32-sized tolerance of about 40 eps32 * (|q|^2 + max|p|^2).
- `distances` may be either squared L2 (faiss convention, which the reference returns) or true Euclidean, but the whole
  answer must use one convention. Extra keys such as `boundary_*` are ignored.

**kernel_density_estimation**
- Reference is an exact normalised KDE computed independently in float64, with the correct normalisation for all six kernels, including the cosine integral by quadrature.
- Values with exact log-density above -30 must match within 1e-6 + 1e-6*|v|. Below -30 (density < 1e-13, including `-inf`), any value <= -30 is accepted, which covers sklearn's floors.
- NaN and +inf are always rejected. `-inf` is valid.
- For the cosine kernel only, the sklearn reference values are also accepted if they are all valid, i.e. contain no NaN.

**kmeans**
- Checks:
  - Labels are integers in [0, k) and all k clusters are used.
  - The cost (centroids = cluster means) is at most `(1+tau)` times the best of several seeded sklearn k-means++ runs on the same instance.
- `tau = clip(1.2 * spread of those runs' costs, 0.10, 0.35)`, which tolerates ordinary local optima. Random or sorted assignments are >= 40% worse. For
  very small k the true generator clusters are themselves near-optimal, and that is accepted.

**lasso**
- `w` has shape (d,). The objective `(1/2n)||y-Xw||^2 + 0.1||w||_1` must be <= opt * (1 + 1e-5) + 1e-10.
- The optimum comes from sklearn Lasso with tol 1e-12. The default sklearn output (the reference) is accurate to about 1e-7 relative in objective.

**lu_factorization**
- `P` is an exact 0/1 permutation matrix. `L` is unit lower triangular and `U` is upper triangular (off-triangle entries <= 1e-10 relative).
- Reconstruction: `||P L U - A||_F <= 1e-8 * ||A||_F`. Any pivoting strategy is accepted.

**matrix_sqrt**
- Entries may be complex numbers or strings like `"1+2j"`.
- `||X@X - A||_F <= 1e-8 ||A||_F`.
- Principal root: all eigenvalues of X have real part >= -1e-7 * max(1, max|eig|). Non-principal roots are rejected.

**max_flow_min_cost**
- Flow matrix n x n with `0 <= f <= capacity` and no flow on non-edges (tolerance 1e-6 * max capacity).
- Conservation at all nodes except s and t. The flow value must equal the maximum flow, and the cost must be <= the minimum cost among maximum flows (LP via HiGHS).
- Fractional flows are accepted if they meet the above.

**minimum_spanning_tree**
- Each edge must be an existing edge, matched to distinct input edges (either orientation, weight within 1e-9 relative).
- The edges must be acyclic with n - #components edges, and their total weight must equal the Kruskal minimum spanning forest weight (1e-9).
- Any minimum tree is accepted. The "sorted by (u,v)" note is not enforced, because the description's own example is unsorted.

**minimum_volume_ellipsoid**
- X is symmetric (1e-6) and positive definite. All points satisfy `|X a_i + Y| <= 1 + 1e-6`.
- The reported `objective_value` equals `-logdet X` (1e-4).
- The (rescaled) objective is <= the Clarabel optimum + 1e-4 * max(1, |opt|).

**ode_lotkavolterra**
- A two-element vector with strictly positive entries, compared with an accurate DOP853 solution (rtol 1e-13) at tolerance
  `|y - ref| <= 1e-8 + rtol*|ref|`, where `rtol = 1e-5 * max(1, T/1000)`.
- The allowance grows with T because phase errors accumulate even for good solvers.
  The module reference's own error is about 8e-7 at T=1000.

**ode_stiff_robertson**
- Three-element vector compared with a Radau solution (rtol 1e-12, tiny atol) at `|y - ref| <= 1e-8 + 1e-5|ref|` per component.

**pca**
- V has shape (n_components, d) with orthonormal rows (1e-6).
- The unexplained energy `||Xc - Xc Q Q^T||_F^2` (Q = orthonormalised V^T) must be <= (1+1e-4) * the optimal tail `sum_{i>k} s_i^2` + 1e-10 * total.
- Residual energy is used because on these instances the top-k captured variance is almost the whole variance, so a
  relative tolerance on the objective would accept a wrong subspace. Sign and rotation inside the subspace are free.

**polynomial_mixed**
- `deg` complex roots, sorted by descending real part (tolerance 1e-9 * scale). Exactly equal real parts must be in descending imaginary order.
- Accepted if either:
  - (a) normwise backward error <= 1e-9, i.e. `c0*prod(x - z_i)` reproduces p on circles |x| = {1, 1.5, 2} * max(1, max|z|) relative to `sum|c_k||x|^k`. This makes the check meaningful for ill-conditioned polynomials, where different correct
    solvers return different roots, and it rejects duplicated or missing roots.
  - (b) the roots match single-threaded `np.roots` as multisets within 1e-6 relative.

**procrustes**
- G must be orthogonal (max-abs 1e-6).
- When `B A^T` is nonsingular, G must equal the unique polar optimum `U V^T` (Frobenius error <= 1e-5) with objective excess <= 1e-9 relative.
- Otherwise, and as a fallback, the objective excess must be <= 1e-12 * (||A||^2 + ||B||^2).
- Direct comparison is needed because the objective is flat to second order near the optimum.

**psd_cone_projection**
- X is symmetric (1e-7 * ||A||_F) and PSD (min eigenvalue >= -1e-7 * ||A||_F).
- `||X - X*||_F <= 1e-7 * ||A||_F`, where X* = V max(L,0) V^T is the unique projection.

**qr_factorization**
- Q is m x min(m,n) with orthonormal columns (1e-8). R is min(m,n) x n upper triangular (below-diagonal <= 1e-10 relative).
- `||QR - A||_F <= 1e-8 ||A||_F`. Any sign convention is accepted.

**randomized_svd**
- Checks:
  - Shapes (n,k), (k,), (m,k); U and V have orthonormal columns (1e-6).
  - S is non-negative and descending.
  - Each S_i is within 1e-5 * sigma_1 of the exact singular value. This tolerance is 5e-2 for non-`low_rank` matrix types, which are never generated by default.
  - The Frobenius reconstruction error is <= 1.01 * the optimal rank-k error.
- Matrix types other than low_rank also allow the sklearn reference's own error. n_iter >= 1 passes. No power iteration fails on
  non-trivial sizes, where oversampling alone doesn't cover the space.

**shortest_path_dijkstra**
- n x n matrix where `None` or `inf` means unreachable (NaN is rejected).
- The `inf` pattern must match exactly, and finite entries must match scipy's undirected Dijkstra within 1e-9. The diagonal must be 0.

**spectral_clustering**
- Checks:
  - `labels` has one integer per sample with exactly k distinct values (or all distinct if k >= n).
  - `n_clusters`, if present, must equal k. It is optional because the module's own output omits it.
- Quality: accepted if ARI vs sklearn's SpectralClustering (random_state=42) is >= 0.85, **or** the normalised cut (graph without
  self-loops) is <= ncut_ref + 0.05 * (k-1 - ncut_ref). Here k-1 is the expected value for random partitions. The second path accepts
  other good partitions, which matters for instances with disconnected components or heavy overlap.
- Seeds, discretize and k-means-on-rows variants mostly pass. Random, modulo, peeled-singleton and contiguous labels fail.
  An unnormalised-Laplacian variant is usually rejected.

**tsp**
- Closed tour: n+1 integers, first == last, interior a permutation of 0..n-1. Any start city is accepted (rotations of an optimal tour have the same cost).
- The cost along the given order must equal the CP-SAT optimum (exact; the given tour is used as a hint and upper bound).

**vertex_cover**
- A list of distinct node indices in range with no bool entries.
- Every edge, including self-loops, must have an endpoint in the set, and the set size must equal the minimum: CP-SAT proves that no cover with fewer vertices exists.
