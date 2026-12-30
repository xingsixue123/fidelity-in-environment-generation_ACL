# Validator decisions

All validators are `<task>.py` with `is_solution(problem, solution) -> bool`. They never raise (everything is wrapped,
malformed input returns `False`), are deterministic, accept lists / numpy arrays / tuples interchangeably, reject
NaN/inf (except where `None`/`inf` is the documented "unreachable" marker, or `-inf` is the correct log-density),
and return a plain Python `bool`. Where an exact optimum is needed it is recomputed with the packages from the README
(and cached per instance inside the process). "Ref" below means the task module's own `solve`.

Findings about the benchmark itself that shaped some decisions (please read):

* **max_flow_min_cost**: the task's own `solve` is *not* min-cost. It builds the networkx graph with a `cost` attribute but
  `nx.max_flow_min_cost` reads `weight`, so costs are ignored and an arbitrary maximum flow is returned (e.g. cost 256 vs
  true minimum 204). The validator follows the description (true min-cost max-flow), so the module's own output is
  rejected and the `ref_A` answer (ortools) is accepted.
* **matrix_sqrt**: the description demands the *principal* root. `ref_A`'s closed-form 2x2 branch returns a non-principal
  root (an eigenvalue with negative real part) for ~45% of random 2x2 instances; it satisfies X@X = A but is rejected.
  All other `ref_A` sizes (eig / sqrtm branches) pass.
* **kernel_density_estimation**: sklearn's `KernelDensity` (the task reference) is not exact even with atol=rtol=0: for
  high-dimensional gaussian data it is off by several nats, it returns finite values where compact kernels
  (epanechnikov, ...) have density exactly 0, and its cosine normalisation is wrong for even dimension (and NaN for some).
  Therefore the exact estimate is computed by direct summation and sklearn's own output is accepted as an alternative.
* **kd_tree**: the reference (faiss `IndexFlatL2`) returns *squared* L2 distances, the description says "Euclidean".
  Both conventions are accepted.
* **eigenvectors_real**: the description example shows eigenvectors as columns, the reference returns them as rows.
  Both orientations are accepted.

## Per task

**capacitated_facility_location** – `objective_value`, `facility_status` (bool or 0/1, length n), `assignments` (n x m, 0/1
within 1e-6). Each customer assigned exactly once, only to open facilities, load <= capacity (rel 1e-7), reported objective
= recomputed fixed+transport cost (rel 1e-6), and cost <= 1.0002 x (HiGHS dual bound, MIP gap 1e-5). The 2e-4 slack is
needed because the reference solvers (cvxpy/HiGHS, scipy.milp) stop at the default MIP gap 1e-4.

**convex_hull** – `hull_vertices` distinct valid indices, `hull_points` == points[hull_vertices] (1e-9), polygon strictly
convex (all turns strictly left, no collinear vertex = no 180° angle, total turning 2π, so CCW and simple), every input
point inside/on it (distance tolerance 1e-9 x extent), and polygon area equals Qhull's hull area (1e-9). Starting vertex
is free. A strictly convex polygon with input-point vertices containing all points is exactly the hull.

**eigenvectors_real** – tuple/list (eigenvalues, eigenvectors). Eigenvalues descending (ties within 1e-9 x scale) and equal
to eigvalsh(A) (1e-8 x scale); eigenvector matrix orthonormal (max abs 1e-8) and ||A V - V diag(w)||_F <= 1e-8 x scale x
sqrt(n). Rows-as-vectors or columns-as-vectors accepted (one orientation for the whole answer). Signs free.

**gzip_compression** – `compressed_data` bytes (bytes/bytearray/memoryview) must be a gzip stream (zlib, header/CRC32/ISIZE
verified, whole input consumed, multi-member allowed), decompress to exactly `plaintext` (output size capped at
len(plaintext)+1 to defeat decompression bombs) and be no longer than `gzip.compress(plaintext, 9, mtime=0)`.

**kd_tree** – `indices` (n_queries x k, distinct per row, valid) and `distances`. True squared distances (float64) of the
returned neighbours must be ascending and equal, position by position, the k smallest true squared distances, within
4e-6 x (|q|² + max|p|²) (float32-level; arbitrary tie-breaking allowed). `distances` must match those distances either as
squared (reference) or as Euclidean values (whole answer one convention) and be ascending. Extra keys (boundary_*)
are ignored; the generator never produces `hypercube_shell`.

**kernel_density_estimation** – `log_density` length m. Accepted if it matches (|a-b| <= 1e-6 + 1e-6|b|, -inf pattern equal,
NaN/+inf rejected) either the exact log-KDE (log-sum-exp; kernels normalised to integrate to 1 as sklearn does; cosine
constant by numerical integration) or sklearn's `score_samples`. Zero-density queries must be exactly -inf.

**kmeans** – labels: length n, integers in [0,k), exactly min(k, #distinct points) clusters used. Cost = within-cluster sum of squares
with cluster means. k-means is non-convex and a single sklearn k-means++ run is within ~6% of the best known cost on most
instances but sometimes (small k, separated clusters) lands in a local optimum 1.3x-2.2x worse. Accepted if the labelling is
near a Lloyd fixed point (one nearest-mean reassignment lowers the cost by <= 2%) and either cost <= 1.15 x best of 4
deterministic sklearn restarts, or it is a fully converged local optimum (reassignment gain < 0.1%) with cost <= 1.6 x that
best-of-4. Measured: 557/560 single-init sklearn runs accepted (the 3 refused are >1.6x); random labels, merged/split
clusters and 1-2 iteration Lloyd are rejected; MiniBatchKMeans accepted.

**lasso** – w finite, length d. Objective (1/2n)||y-Xw||² + 0.1||w||₁ (no intercept) <= optimum + 1e-6 x optimum, optimum from
sklearn coordinate descent at tol 1e-14 (or, alternatively, the answer's own duality gap certifies that accuracy).
sklearn's default solution (objective gap ~1e-8, coefficients off by ~1e-4) is accepted; objective-based on purpose.

**lu_factorization** – `{"LU": {"P","L","U"}}`, all n x n. P exact 0/1 permutation matrix; L unit lower triangular (1e-9);
U upper triangular (1e-9 x max|A|); ||A - P L U||_F <= 1e-8 ||A||_F. Any valid factorisation (also without pivoting).

**matrix_sqrt** – `{"sqrtm": {"X"}}`, complex (strings like "1+2j" also parsed). ||X X - A||_F <= 1e-6 ||A||_F and
||X - sqrtm(A)||_F <= 1e-5 ||sqrtm(A)||_F, i.e. the *principal* root (every other root differs by >= 2|mu| in some
eigen-direction). -X or any eigenvalue-flipped root is rejected.

**max_flow_min_cost** – n x n flow matrix: 0 <= F <= capacity (1e-6 rel), conservation at all nodes except s,t (1e-6 abs),
net out-flow of s (= net in-flow of t) equals the max-flow value, and sum(cost*F) <= minimum cost over max flows (1e-6 rel).
Reference value from scipy max-flow + ortools min-cost flow (HiGHS LP fallback for non-integral data). Fractional optimal
flows are accepted.

**minimum_spanning_tree** – every edge is an input edge with its input weight (rel 1e-9), no duplicates / self loops /
cycles, n - (#components) edges (so a spanning tree, or a forest for disconnected graphs like networkx), total weight
<= MST weight (+1e-9 rel). Order and (u,v) orientation are not enforced (the description's example is itself not sorted
by (u,v)). Any of several equal-weight trees is fine.

**minimum_volume_ellipsoid** – X symmetric (1e-6) and positive definite, Y vector; |X a_i + Y| <= 1 + 1e-5 for all points;
reported `objective_value` = -logdet X (1e-5 rel); and -logdet X + d·log(max(1, max_i|X a_i+Y|)) (charges any constraint
violation) <= f* + 1e-5·max(1,|f*|), f* from CVXPY/Clarabel (the reference formulation).

**ode_lotkavolterra** – [x, y] finite, positive, compared with DOP853 (rtol=atol=1e-13): |a-b| <= (1e-5 + 5e-9 (t1-t0))|b| + 1e-9.
The tolerance grows with the horizon because the reference's own RK45(1e-10) error grows (≈1e-6 at t1=1000).

**ode_stiff_robertson** – [y1,y2,y3] compared with LSODA (analytic Jacobian, rtol 1e-13, tiny atol; Radau fallback; cross-checked
with BDF) per component: |a-b| <= 1e-5|b| + 1e-12 (relative, because y2 ~ 1e-6..1e-8 would be invisible to an absolute 1e-8
check). Negative values (< -1e-12) rejected.

**pca** – V shape (k, n_features), VV^T = I (1e-8); captured energy ||(X - mean) V^T||_F² within 1e-5 x (optimal residual
energy) + 1e-12 x total of the optimal (top-k singular values). Any orthonormal basis of the optimal subspace passes
(rows in any order/sign); a subspace tilted by 0.01 rad is rejected; randomized SVD with >= 1 power iteration passes.

**polynomial_mixed** – roots (complex or real numbers) matched one-to-one (optimal assignment) with numpy.roots: |z-r| <=
1e-6|r| + 1e-9 + conditioning allowance 64·n·eps·Σ|a_k||r|^k/|p'(r)| (capped at 1e-2(1+|r|)). That keeps the stated
relative 1e-6 for well-conditioned cases and does not reject different but equally backward-stable algorithms on
ill-conditioned (n >~ 40) polynomials. The list must be ordered by non-increasing real part (up to the same tolerance; the
order of conjugates is free), as the description states.

**procrustes** – `{"solution": G}`; G^T G = G G^T = I (1e-8) and ||GA-B||² <= optimum (closed form via SVD) + 1e-11(||A||²+||B||²).

**psd_cone_projection** – `{"X"}` symmetric (1e-7 ||A||), and ||sym(X) - Proj(A)||_F <= 1e-6 ||A||_F (Proj via eigh; the
projection is unique, which also implies PSD up to 1e-6).

**qr_factorization** – `{"QR": {"Q","R"}}`; Q has orthonormal columns (1e-8), number of columns between min(m,n) and m (reduced or
complete), R upper triangular (1e-9 x max|A|), ||A - QR||_F <= 1e-8||A||_F. Signs free.

**randomized_svd** – U (n,k), S (k,), V (m,k): UᵀU = VᵀV = I (1e-8), S >= 0 non-increasing, and ||A - U diag(S) Vᵀ||_F <=
(1+1e-4) x the optimal rank-k error (from exact singular values). Accepts exact truncated SVD and randomized SVD with >= 1
power iteration; rejects a sketch without power iteration (up to 3x the optimal error on the default low-rank matrices),
wrong singular vectors or scaled S. For non-default matrix types a result as good as sklearn's randomized_svd (task settings) is accepted too.

**shortest_path_dijkstra** – `distance_matrix` n x n (None or +inf for unreachable; NaN, -inf rejected); the inf pattern must equal
scipy's all-pairs Dijkstra (same call as the task, undirected) and finite entries agree (rtol 1e-9).

**spectral_clustering** – the problem has no ground truth, so quality is judged on the similarity graph: `labels` (n integers,
exactly n_clusters distinct; n distinct if n_clusters >= n as the reference does); `n_clusters` key optional (the task's own
solve omits it) but must equal the problem's if present; normalized cut <= 1.15 x best of three reference clusterings
(sklearn as in the task, Ng-Jordan-Weiss and Shi-Malik embeddings) + 1e-6 (forces the connected components on disconnected
graphs), and unless it is at least as good as all references it must agree with one of them (ARI >= 0.3), which rejects
random labels. sklearn's discretize / cluster_qr / other seeds pass; k-means on raw rows is rejected when clearly worse.

**tsp** – closed tour `[c, ..., c]` of length n+1 visiting every city once (any start city accepted, cyclic), integer indices; cost =
optimal tour cost from CP-SAT's circuit constraint (exact; asymmetric matrix, direction matters), tolerance 0.5 for
integer distances.

**vertex_cover** – distinct indices in range covering every edge of the (symmetrised) adjacency matrix with size == minimum vertex cover
size (CP-SAT, proven optimal). Duplicates / out-of-range / booleans masks rejected.
