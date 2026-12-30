# Validator decisions

Global conventions: every `is_solution` is wrapped in `try/except Exception` and returns `False` on any
problem (it never raises). Plain Python lists/tuples and plain `numpy` arrays are accepted wherever the task
describes an array/list; generators, lazy objects and exotic subclasses are not accommodated. Validators do
not mutate `problem`. No defence is attempted against a solver that mutates the problem before returning or
monkeypatches library functions; all references are recomputed from the problem object received by the
validator.

## capacitated_facility_location
Require `facility_status` (any nonzero value = open) and `assignments`; round assignments with
`clip(round(x),0,1)`. Check one facility per customer, capacity, and `x <= y`; recompute cost and accept iff
`cost <= 1.01 * HiGHS MIP optimum + 1e-6`. `objective_value` must be present but is ignored. Reference failure rejects.

## convex_hull
`hull_vertices` are distinct integral indices (integral floats cast) with at least 3 entries; `hull_points`
must equal `points[hull_vertices]` within `rtol=1e-5, atol=1e-6`. Reject any negative cross product between
consecutive edges (collinear/straight vertices pass) and any original point with edge cross product `< -1e-9`.

## eigenvectors_real
Solution is `(values, vectors)`. Values must be real, descending (numerical-noise slack `1e-8*scale`) and match
`eigvalsh` sorted descending within `rtol=atol=1e-6`. Vectors are `n` rows of length `n`, unit and orthonormal
within `1e-6`, and satisfy `||A v - lambda v|| <= 1e-6 * ||A||_F`. Column layout fails. Complex values with a
nonzero imaginary part are rejected.

## gzip_compression
Value must be `bytes` (bytes subclasses converted; bytearray/memoryview rejected). A bounded, multi-member-aware
gzip decompression must reproduce the plaintext exactly, and the compressed size must be at most
`ceil(1.001 * len(gzip.compress(plaintext,9,mtime=0)))`.

## kd_tree
Each query needs exactly `k` distinct integer indices (integral floats rejected) in range and `k` finite,
nonnegative distances. Every distance must equal the squared Euclidean distance to its returned index and the
multiset of distances must equal the exact brute-force top-k squared distances within `rtol=atol=1e-4`;
distances must be ascending with at most `1e-5` decrease. Euclidean distances and duplicate indices fail.

## kernel_density_estimation
Recompute `KernelDensity(kernel, bandwidth)` on the data. Length must match the query count; positions where the
reference is non-finite must be non-finite and all other positions finite and within
`|diff| <= 1e-6 + 1e-4*|ref|`. Reference failure rejects.

## kmeans
Labels must be exactly `n` integers (floats rejected) in `[0,k)`. Cost is the within-cluster sum of squared
distances to each cluster mean (empty clusters skipped). Accept iff `0.95*cost <= cost(fresh unseeded
sklearn KMeans(n_clusters=k)) + 1e-5`. On reference failure the fallback reference is all labels 0.

## lasso
Coefficients must have length `d` and be finite. Objective is `(1/(2m))||y-Xw||^2 + 0.1||w||_1`; accept iff it
is `<=` the objective of a fresh `Lasso(alpha=0.1, fit_intercept=False)` reference `+ 1e-5`. Coefficients are
otherwise not compared. Reference failure falls back to `w = 0`.

## lu_factorization
`P,L,U` must be `n x n`. `P` must be a genuine permutation matrix (entries within `1e-8` of 0/1 and row/column
sums 1); `L` above its diagonal and `U` below its diagonal must be within `1e-8` of 0. Diagonals are
unconstrained, and `P L U` must match `A` within `rtol=atol=1e-6`.

## matrix_sqrt
`X` must be a nested list; entries are converted with numpy complex conversion (parseable strings accepted).
For non-empty `X`, shape must be `n x n`, finite, and `X X` must match `A` within `rtol=1e-5, atol=1e-8`.
The principal branch is not separately enforced. Empty `X` is accepted only when `scipy.linalg.sqrtm` fails.

## max_flow_min_cost
Flow matrix must be `n x n` and finite. All entries are at least `-1e-5`, at most `capacity+1e-5`, self-loops at
most `1e-5` in magnitude, internal-node conservation and source/sink balance are within `1e-5`. Real flows are
accepted. Require net source flow at least the reference max flow minus `1e-5` and total cost at most the
reference min cost plus `1e-5`. Reference failure rejects.

## minimum_spanning_tree
Recompute the networkx MST exactly as the task reference does. The returned edge list must equal it position by
position: `[u,v,w]`, `u < v`, sorted by `(u,v)`, same tie choices, numerically identical weights. Integral
floats are accepted for `u`/`v` (compared by value). Reference failure rejects.

## minimum_volume_ellipsoid
`X` must be symmetric within `rtol=1e-5, atol=1e-8` with eigenvalues `>= -1e-8`; `Y` must have shape `d`.
Every point must satisfy `||X a_i + Y||_2 <= 1 + 1e-8`. The reported objective must equal `-log det X` within
`rtol=1e-5, atol=1e-8` and lie within 1% (`0.01*|ref| + 1e-8`) of the CLARABEL reference. Reference failure rejects.

## ode_lotkavolterra
Final state must have `y0`'s shape, be finite and nonnegative. Recompute RK45 with `rtol=atol=1e-10` and require
`|y-ref| <= 1e-8 + 1e-5*|ref|` elementwise. Reference failure rejects.

## ode_stiff_robertson
Recompute Radau (`rtol=1e-11, atol=1e-9`) and BDF (`rtol=5e-10, atol=1e-9`). If they agree within
`rtol=5e-6, atol=5e-9`, grade with `rtol=3e-6, atol=3e-9`, otherwise with `rtol=1e-5, atol=1e-8`, against both.
Also require every component `>= -1e-10` and the component sum within `5e-6` of the initial total. Any
reference failure rejects.

## pca
`V` must have shape `(n_components, n_features)` with orthonormal rows within `1e-5`. Rows must match sklearn
PCA components (full deterministic SVD, fit on centered `X`) up to an overall sign within
`rtol=1e-4, atol=1e-5`, or the row space must match the reference principal subspace (allowing rotations among
degenerate components). Reference failure rejects.

## polynomial_mixed
Reference is `np.roots` under a single-thread BLAS context, sorted descending by `(real, imag)`. The answer must
have the same length, be finite, and satisfy the norm-wise relative error
`||ans-ref||_2 / (||ref||_2 + 1e-12) <= 1e-6` position by position. Parseable complex strings are accepted.

## procrustes
`G` must be `n x n`, finite, and orthogonal on both sides within `1e-5`. It must match the reference
`U V^T` from the SVD of `B A^T` within `atol=rtol=1e-5`. Reference failure rejects.

## psd_cone_projection
`X` must be `n x n`, finite, symmetric within `rtol=1e-5, atol=1e-8`, with eigenvalues `>= -1e-5`. Its objective
`||A-X||_F^2` must match the reference value `sum(min(eigenvalue(A),0)^2)` within `rtol=1e-5, atol=1e-8`.

## qr_factorization
With `k = min(rows, cols)`, `Q` must be `(rows,k)` with orthonormal columns within `1e-6` and `R` must be
`(k,cols)` with its leading `k x k` block upper triangular within `1e-6`; `Q R` must match `A` within
`rtol=atol=1e-6`. Sign conventions are free.

## randomized_svd
`U` is `(n,k)`, `V` is `(m,k)` with orthonormal columns within `1e-5`; `S` has length `k`, is finite,
nonnegative and non-increasing (any strict increase rejects). Relative Frobenius reconstruction error must be
at most `min(0.9, 0.5*factor*(1+max(n,m)/2000)*(1+2*(1-k/min(n,m))))`, where `factor` is 2 for
ill-conditioned, 1.5 for sparse, 0.8 for low-rank and 1 otherwise.

## shortest_path_dijkstra
Recompute scipy Dijkstra (`directed=False`). The answer must be `n x n`; finite reference entries require finite
values within `atol=1e-8, rtol=1e-5`; infinite reference entries accept `None` or infinity (not NaN/finite). If
the reference cannot be built or solved, only an empty answer is accepted.

## spectral_clustering
Labels must be `n` nonnegative integers (integral floats cast) using exactly `min(n,k)` distinct values.
The validator builds its own reference: `S = clip(similarity,0,1)` with zero diagonal, normalized Laplacian,
first `k` eigenvectors, row normalization, farthest-first initialization (first point index 0), 15 Lloyd
iterations. Acceptance requires (ARI >= t or NMI >= t or Ncut <= ref Ncut + slack), at least one structural
signal (mean within-minus-between margin, top-10%-pair same-cluster rate, silhouette on `sqrt(1-S)`, weighted
modularity), and the floors (Ncut slack and silhouette drop). Strong graphs use `t=0.65`, Ncut slack 0.10,
margin 0.05, pair rate 0.60, silhouette 0.06, modularity 0.04, floors 0.18/0.10; weak graphs (off-diagonal
std < 1e-3, eigengap < 0.01, or disconnected) use 0.50, 0.20, 0.02, 0.50, -0.02, -0.02, floors 0.35/0.20.
Labels equal to an argmax over any contiguous `k`-column window of `S` are rejected outright; labels matching
other shortcut patterns (index blocks, cyclic, degree chunks, raw nearest neighbour) require both ARI and NMI
thresholds, the floors, and at least two structural signals. Without a computable reference, only a non-weak
graph with at least three structural signals passes.

## tsp
Tour must be a list/tuple/array of exactly `n+1` integers (floats rejected), start and end at 0, and use every
other city exactly once. All traversed distances must be positive. Cost must not exceed the CP-SAT optimum plus
`1e-6`. Reference failure rejects.

## vertex_cover
Nodes may be integers or integral floats, must lie in range, and are **not** de-duplicated. The list length
(counting repeats) must equal the exact minimum vertex-cover size, computed by a pysat/CardEnc SAT binary
search; every edge must have an endpoint in the set. If the SAT computation fails, the fallback minimum is the
trivial all-vertices cover.
