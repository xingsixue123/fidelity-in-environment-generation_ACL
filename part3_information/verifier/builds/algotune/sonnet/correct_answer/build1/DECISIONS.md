# Validator decisions

Common conventions
- Every `is_solution(problem, solution)` is wrapped: any exception -> `False`; NaN/inf, wrong shapes/types (strings, bools, ragged data, wrong keys) -> `False`.
  BLAS/OpenMP is limited to one thread inside the call (via `threadpoolctl`, if present), otherwise heavy numerics can be 1000x slower on oversubscribed machines.
- numpy arrays and (nested) lists are interchangeable everywhere. Tolerances are "float64 round-off" level (about 1e-8 relative for factorisations), so float32 shortcuts and
  unconverged iterative answers are rejected, while any float64 algorithm passes.
- Where the benchmark's reference is itself flawed, the description (the mathematical definition) wins; those cases are listed explicitly below.
- Per-instance caches (keyed on the problem bytes) only avoid recomputing an exact reference; results are deterministic.

## Tasks

**capacitated_facility_location** - x and y must be binary (1e-6), each customer served exactly once, only by open facilities, capacities respected, `objective_value`
equals the cost recomputed from x/y (1e-6 rel.), and that cost is within 3e-4 relative of the optimum. The optimum (certified HiGHS dual bound, `mip_rel_gap=1e-6`) is recomputed;
3e-4 was chosen because the benchmark's own reference (HiGHS default gap 1e-4) is only 1e-4-optimal.

**convex_hull** - Geometric check, independent of Qhull: indices distinct and in range, `hull_points == points[hull_vertices]` (1e-9), polygon strictly convex (turn angle sine > 1e-10, i.e. collinear
boundary points are rejected as the description demands angles < 180 deg), counter-clockwise, simple (turning number 1), and every input point inside/on it (1e-9). Any start vertex accepted.

**eigenvectors_real** - Tuple/list `(eigenvalues, eigenvectors)`; eigenvalues descending (1e-8 slack); eigenvectors orthonormal (max |V^T V - I| <= 1e-8) with ||A V - V diag(w)||_F <= 1e-8 ||A||_F.
The description's example stores eigenvectors as columns, the reference returns them as rows; either consistent layout is accepted. Degenerate eigenspaces: any orthonormal basis.

**gzip_compression** - `compressed_data` must be a valid gzip stream (CRC + length verified, zip-bomb guarded, concatenated members allowed, trailing garbage rejected) decompressing exactly to the
plaintext, and not longer than `gzip.compress(plaintext, 9, mtime=0)` (the reference size; the header contents are free, only the length counts).

**kd_tree** - `indices`/`distances` Q x k. Indices distinct/in range; every reported point's true distance <= the true k-th distance (ties interchangeable); reported distances equal the true distances
of the reported points and are sorted. The reference (faiss) returns *squared* L2 distances although the text says Euclidean: either convention is accepted (consistently). Tolerance 5e-6*(|q|^2+|p|^2)
on squared distances (the float32 reference has ~5e-7 of that), computed in float64.

**kernel_density_estimation** - Reference = sklearn `KernelDensity` (exact traversal) for gaussian/tophat/epanechnikov/exponential/linear, |diff| <= 1e-6 max(1,|ref|). Two sklearn defects handled:
(1) compact-support kernels give a finite junk floor (~-35 below the peak) instead of -inf when no data point is in the support: both -inf and anything <= peak-25 are accepted there;
(2) sklearn's *cosine* normalisation is wrong for even dimensions (NaN for d=4,8,.. and a wrong constant for d=2,6,..): the cosine reference is computed from the definition (exact radial integral);
answers reproducing sklearn's finite cosine values are also accepted, NaN is never accepted.

**kmeans** - Labels: N integers, all k clusters non-empty. Cost (sum of squared distances to the label means) must be <= 1.03 x B (B = best of sklearn KMeans, 4 k-means++ restarts), or <= 1.40 x B if the labelling is a
converged Lloyd fixed point. (The reference is a single random sklearn run, on average ~2%, sometimes 25% above the best.) Random/constant/seeding-only/barely-iterated clusterings are rejected.

**lasso** - Objective (1/2m)||y-Xw||^2 + 0.1||w||_1 must be within 1e-6 relative of the optimum: first a duality-gap certificate, else comparison with sklearn Lasso at tol=1e-10. (sklearn default is ~6e-8 off.)

**lu_factorization** - P exactly a permutation matrix, L unit lower triangular, U upper triangular (1e-10 structure tolerance), ||P L U - A||_F <= 1e-8 ||A||_F. Any pivoting accepted; key `"LU"` required.

**matrix_sqrt** - X must be the *principal* root: ||X X - A||_F <= 1e-8||A||_F and all eigenvalues of X have Re >= -1e-7*rho. The reference solution given with the task (ref_A) uses a 2x2 closed form that returns a
non-principal root for ~60% of seeds at n=2 - those answers are rejected on purpose (task text: eigenvalues with non-negative real parts). Entries may be complex numbers or strings like "1+2j".

**max_flow_min_cost** - Flow matrix: 0 <= f <= cap, conservation at inner nodes, net outflow of s = max-flow value, total cost = minimum cost among maximum flows (two exact HiGHS LPs, totally unimodular; fractional optimal
flows accepted, 1e-6). NOTE: the task module's reference passes costs as edge attribute `cost` while networkx expects `weight`, so it returns an arbitrary max flow ignoring costs; the validator follows the
description (true min cost) and therefore rejects that reference output.

**minimum_spanning_tree** - Edges must exist in the graph (either orientation, weight equal 1e-9), no duplicates/cycles, n - #components edges, total weight equal to the Kruskal optimum (1e-9). Any optimal tree
(ties), order and orientation free (the description's own example is not sorted). Disconnected graph -> spanning forest.

**minimum_volume_ellipsoid** - X symmetric positive definite, ||X a_i + Y|| <= 1 + 1e-6 for all points, `objective_value` = -log det X (1e-6), and the objective (with the tiny violation scaled away:
-logdet X + d log max(1, max||.||)) within 1e-6 relative of the CVXPY/Clarabel optimum (also scaled). Default Clarabel is ~1e-8 accurate, so 1e-6 accepts reference-quality answers and rejects first-order approximations.

**ode_lotkavolterra** - Final state compared to a DOP853 (1e-12) reference: |v - t| <= rtol|t| + 1e-9 per component with rtol = 1e-5(1+((t1-t0)/1000)^2) (the benchmark's own RK45/1e-10 reference is off ~1e-6 at t=1000, 1e-4 at t=1e4 because
oscillator phase errors grow with time). Both populations must be > 0.

**ode_stiff_robertson** - Final state vs. an accurate Radau (analytic Jacobian, rtol 1e-9, atol 1e-13): |v - t| <= 1e-5|t| + 1e-9 per component (1e-9 = the reference integrator's atol; y2 is only ~1e-6..1e-5).

**pca** - V (n_components x d) with orthonormal rows (1e-8), captured variance >= (1-1e-8) of the optimum, and - when the top-k gap is not tiny - its row space must equal the exact top-k right-singular subspace
(sin of the largest principal angle <= 1e-6). The subspace test is needed because the generated data (rank k + tiny noise) makes the objective nearly flat: skipping the centring or an unconverged randomized SVD change the
objective by <=1e-7 but the subspace by 1e-3..1e-4. Rotations/signs/order inside the subspace are free.

**polynomial_mixed** - Exactly `degree` finite roots, sorted descending by (real, imag) (real parts within 1e-12 count as tied -> imag descending), and an optimal one-to-one matching to `np.roots` (the benchmark's reference) with
per-root tolerance 1e-6|r| + 1e-9 + min(2000*delta,1e-3), delta = eps*sum|a_k||r|^k/|p'(r)| (conditioning term so that equally good algorithms are not rejected for ill-conditioned roots; for degree >= ~40 np.roots is
only accurate to ~1e-2 vs. the true roots (8e-8 at degree 20, 3e-7 at 30), so there effectively only np.roots-equivalent answers pass, as in the reference-based check of the description).

**procrustes** - G orthogonal (max |G^T G - I|, |G G^T - I| <= 1e-8) and ||GA - B||_F^2 <= optimum + 1e-11(||A||^2+||B||^2); optimum from the SVD of B A^T (the optimum may be non-unique, so the objective is compared).

**psd_cone_projection** - The projection is unique: ||X - X_ref||_F <= 1e-8 max(1,||A||_F) with X_ref from a symmetric eigendecomposition, X symmetric (1e-8) and PSD (lambda_min >= -1e-8 scale).

**qr_factorization** - Q with orthonormal columns (1e-8), R upper triangular (1e-10 structure tolerance), ||QR - A||_F <= 1e-8||A||_F; Q is n x min(n,m) (reduced) or n x n (complete). No sign convention.

**randomized_svd** - U (n x k), S (k), V (m x k), finite, orthonormal columns (1e-8), S >= 0, and reconstruction error <= (1+1e-3) x optimal rank-k error (+1e-12||A||); optimum from a full SVD (min dim <= 400) or an 8-iteration
randomized SVD. Reference quality is 1+1e-15, one power iteration 1+1e-7, no power iterations 1.15-1.4 (rejected). Order of the triplets is not checked; V must be m x k.

**shortest_path_dijkstra** - Full n x n comparison with scipy Dijkstra (undirected, like the reference) at 1e-9 relative; unreachable pairs must be `None` (inf also accepted); NaN/-inf/strings rejected.

**spectral_clustering** - The generated problem has no `true_labels`/`n_samples` (the text mentions them). Labels: N integers with exactly k distinct values (names free); `n_clusters` optional (the reference omits it) but must be k if present.
Accept if (a) the graph has >= k components and nothing is cut, or (b) ARI >= 0.9 to the reference labelling (sklearn pipeline replicated with random_state=42), or (c) k-means cost in sklearn's spectral embedding <= 1.10 x the best sklearn cost
(other sklearn seeds are <= 1.03; random labels >= 3; raw-row k-means and unnormalised Laplacian often > 1.3). Needed because ambiguous instances give ARI as low as 0.5 between sklearn seeds.

**tsp** - Closed tour of n+1 entries (first == last, all cities once), length equals the optimum, proven with CP-SAT by asking for a strictly shorter tour (infeasible => optimal; 600 s limit). Matrix is asymmetric, so direction matters.
Rotations (not starting at city 0) are accepted since they are the same cycle.

**vertex_cover** - Distinct integer indices (integral floats ok; bools/strings rejected), every edge (A[i][j] or A[j][i]) covered, and minimum size: exact bitset branch-and-bound for max independent set / max clique in the complement
(fast, N=300 in ~2 s; cross-checked with CP-SAT and brute force). Non-minimum covers are rejected.
