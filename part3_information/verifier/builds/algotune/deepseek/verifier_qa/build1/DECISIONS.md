# Validator decisions

All validators return `False` on malformed input or on any exception. Numeric arrays are
converted defensively; where a task calls for integer labels/indices, non-integral floats are
rejected unless the task-specific rule below says otherwise.

- `capacitated_facility_location`: ignore `objective_value` but require the key; cast
  `facility_status` to bool, round/clamp assignments to 0/1, and recompute cost after checking
  assignment, capacity and open-facility feasibility. Compare against a fresh HiGHS solve with
  `cost <= 1.01 * reference + 1e-6`.
- `convex_hull`: require matching `points[hull_vertices]` in `hull_points`, distinct valid
  vertices and at least three points. Enforce positive area and counter-clockwise order with no
  tolerance on a negative turn; collinear boundary vertices are allowed. Containment uses the
  unnormalized edge cross product with a `-1e-9` allowance for outside points.
- `eigenvectors_real`: require descending real eigenvalues and row-layout eigenvectors. Check
  `V V^T = I` and each residual relative to `||A||_F` at `1e-6`; eigenvector signs/order within
  repeated eigenspaces are free.
- `gzip_compression`: accept only `bytes` (subclasses converted; bytearray/memoryview rejected).
  Decompress safely, require exact plaintext, and cap compressed length at
  `ceil(1.001 * len(gzip.compress(plaintext, level=9, mtime=0)))`; multi-member and arbitrary
  gzip headers are accepted when they fit that size cap.
- `kd_tree`: indices must be true integers, unique per row. Distances are squared Euclidean,
  non-negative and ascending (decrease allowance `1e-5`), and must equal both the returned
  point's squared distance and the exact brute-force top-k squared distances within
  `rtol=atol=1e-4`.
- `kernel_density_estimation`: use a fresh sklearn `KernelDensity` reference. The answer must be
  non-finite exactly where the reference is non-finite and finite elsewhere; finite entries use
  `|diff| <= 1e-6 + 1e-4*|ref|`.
- `kmeans`: labels must be true integers in `[0,k)`; empty clusters are skipped. Cost is the
  within-cluster sum of squared distances to cluster means. Accept when
  `0.95*cost(labels) <= cost(fresh unseeded sklearn KMeans) + 1e-5`.
- `lasso`: require a coefficient vector of the right length and compare only the objective
  `(1/(2m))||y-Xw||^2 + 0.1||w||_1` against a fresh `Lasso(alpha=0.1,
  fit_intercept=False)` reference plus an absolute `1e-5`.
- `lu_factorization`: require finite square `P,L,U`, a 0/1 permutation `P`, lower-triangular
  `L`, upper-triangular `U`, off-triangle entries within `1e-8`, and
  `P L U ~= A` with `rtol=atol=1e-6`. Diagonal entries of `L` and `U` are unconstrained.
- `matrix_sqrt`: `X` must be an outer list with nested rows; complex strings are accepted by
  numpy conversion. Require `X X ~= A` with `rtol=1e-5, atol=1e-8`. An empty `X` is accepted
  only when the scipy reference itself fails.
- `max_flow_min_cost`: require an `n x n` real flow with absolute tolerance `1e-5` for
  non-negativity, capacities, self-loops, conservation and source/sink balance. Accept a true
  minimum-cost maximum flow, and also the benchmark module's own reference flow because that
  module stores costs as `cost` while networkx reads `weight`, making its reference a maximum
  flow with zero default weights rather than a true min-cost flow.
- `minimum_spanning_tree`: recompute networkx's MST with the same graph insertion order and
  require exact equality of the edge list: `u < v`, sorted by `(u,v)`, same tie choices and
  identical weights. Integral floats are accepted for node numbers.
- `minimum_volume_ellipsoid`: require symmetric `X` within `rtol=1e-5, atol=1e-8`, eigenvalues
  at least `-1e-8`, every constraint `||X a_i + Y|| <= 1 + 1e-8`, and reported objective equal
  to `-log det X` within `rtol=1e-5, atol=1e-8`. Also require it to be within 1% of a fresh
  CLARABEL reference; a failed reference rejects.
- `ode_lotkavolterra`: compare the final state with a fresh RK45 solve at `rtol=atol=1e-10`
  using `|y-ref| <= 1e-8 + 1e-5*|ref|`; require matching shape, finiteness and non-negativity
  (allowing only roundoff below zero).
- `ode_stiff_robertson`: compute Radau (`1e-11/1e-9`) and BDF (`5e-10/1e-9`) references,
  check the answer against both, use `3e-6/3e-9` when the references agree at `5e-6/5e-9` and
  `1e-5/1e-8` otherwise, require non-negativity within `-1e-10`, and require conservation of
  the initial total within `5e-6`.
- `pca`: require row-orthonormal components and the same top-r centered-data subspace as a
  fresh sklearn PCA reference, using objective and projection tolerances around `1e-4/1e-5`.
  Sign changes, component permutations and rotations inside repeated eigenspaces are allowed.
- `polynomial_mixed`: compute `np.roots` with single-threaded BLAS, sort descending by
  `(real, imag)`, and require the same length, finite values and norm-wise relative error
  `<=1e-6`. More accurate roots that differ from `np.roots` are rejected.
- `procrustes`: require `G` finite, orthogonal on both sides at `1e-5`, and within
  `rtol=1e-5, atol=1e-5` of the SVD reference `U V^T`.
- `psd_cone_projection`: require a symmetric finite `X`, eigenvalues at least `-1e-5`, and
  Frobenius projection objective matching the eigendecomposition reference within
  `rtol=1e-5` (plus `1e-8` absolute).
- `qr_factorization`: for an `n x (n+1)` matrix, accept the reduced shapes `Q (n,n)` and
  `R (n,n+1)`; require `Q^T Q = I` and `Q R = A` within absolute `1e-6`, and require entries
  below the diagonal of the leading `n x n` block of `R` to be within `1e-6` of zero.
- `randomized_svd`: require shapes `(n,k)`, `(k,)`, `(m,k)`, orthonormal columns in `U,V` at
  `1e-5`, finite non-negative non-increasing `S`, and reconstruction error at most the stated
  base factor (0.5, doubled for ill-conditioned, 1.5 for sparse, 0.8 for low-rank), scaled by
  `(1+max(n,m)/2000)` and `(1+2(1-k/min(n,m)))`, capped at `0.9`. Singular values are not
  compared with a reference.
- `shortest_path_dijkstra`: recompute all-pairs shortest paths with scipy Dijkstra on the given
  undirected CSR graph. Finite reference entries use `rtol=1e-5, atol=1e-8`; reference
  infinities accept `None` or infinity. An empty answer is accepted only if the reference fails.
- `spectral_clustering`: labels must be non-negative integers (integral floats cast), with
  exactly `k` distinct values when `n>k`, one value for `k=1`, and `n` values when `n<=k`.
  The deterministic reference uses the smallest `k` eigenvectors of
  `I - D^{-1/2} S D^{-1/2}` (similarity clipped to `[0,1]`, zero diagonal), row normalization,
  centroid-farthest first initialization and 15 Lloyd iterations. Acceptance uses ARI/NMI,
  Ncut, a structural signal and silhouette/Ncut floors with the normal/weak thresholds and
  shortcut rules specified by the environment owner; weak silhouette/modularity thresholds are
  `-0.02`, with Ncut/silhouette floors `0.35` and `0.20`.
- `tsp`: require exactly `n+1` true integer entries, start/end at city 0, every other city once,
  and all traversed distances positive. Re-solve with CP-SAT and require tour cost not greater
  than the proven optimum (within `1e-7` for floating roundoff).
- `vertex_cover`: require a valid cover, reject duplicates, and require length equal to the
  exact minimum cover size computed with a pysat cardinality encoding. Integral floats are
  accepted. If the exact SAT reference fails, fall back to accepting a valid cover of at most
  all `n` vertices.
