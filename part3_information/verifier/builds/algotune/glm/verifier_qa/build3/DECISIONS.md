# Validator decisions

## General

- Validators catch all exceptions and return `False`; they rebuild references rather than importing benchmark task modules.
- Plain lists/tuples/dicts/bytes and ordinary NumPy arrays are accepted; generators and other lazy/custom wrappers are rejected where output is structured.
- A failed reference generally rejects the answer. Exceptions are the fallbacks noted below.

## Tasks

- `capacitated_facility_location`: requires the output key, casts facility status to bool, rounds assignments only if within `1e-5`, checks assignment/capacity feasibility, recomputes cost, and accepts within `1e-6` of a fresh HiGHS optimum.
- `convex_hull`: checks distinct valid vertices, CCW orientation with no negative turn, containment with `-1e-9`, and `hull_points` within `rtol=1e-5`, `atol=1e-6`; collinear edge points with zero cross product are accepted.
- `eigenvectors_real`: accepts only row eigenvectors; requires descending eigenvalues, unit vectors and orthogonality within `1e-6`, and residual norm `<= 1e-6 * max(1, ||A||_F)`.
- `gzip_compression`: accepts only true `bytes`, requires exact `gzip.decompress`, and bounds length by `ceil(1.001 * len(gzip level 9, mtime=0))`.
- `kd_tree`: requires exact nonnegative squared Euclidean neighbor distances, unique integer indices, near-ascending order (`1e-5`), row distance match to returned points and exact top-k distances within `rtol=atol=1e-4`.
- `kernel_density_estimation`: recomputes the configured sklearn KDE; non-finite positions must match exactly and finite log densities use `atol=1e-6`, `rtol=1e-4`.
- `kmeans`: labels must be strict integers in `[0,k)`; compares within-cluster sum of squares to a fresh unseeded KMeans and accepts if `0.95 * solution_cost <= reference_cost + 1e-5`. KMeans failure falls back to all-zero labels.
- `lasso`: scores only the objective `(1/(2m))||y-Xw||^2 + 0.1||w||_1`; coefficients are not compared. Accepts at sklearn Lasso objective plus `1e-5`; sklearn failure falls back to zero coefficients.
- `lu_factorization`: requires a 0/1 permutation, triangular zeros within `1e-8`, and `P L U = A` elementwise with `atol=rtol=1e-6`.
- `matrix_sqrt`: converts NumPy-parseable complex values, requires nested-list `X` with finite entries and `X X = A` elementwise using `atol=1e-8`, `rtol=1e-5`; empty `X` is accepted only if SciPy `sqrtm` also fails.
- `max_flow_min_cost`: validates real flows with absolute tolerance `1e-5`, including nonnegativity/capacity, self-loops, conservation and balances; requires max-flow within `1e-5` and cost at most reference cost plus `1e-5`.
- `minimum_spanning_tree`: requires original edges with `u < v`, already sorted by `(u,v)`, and exact equality to NetworkX's MST choice/weights within `rtol=1e-6`, `atol=1e-8`.
- `minimum_volume_ellipsoid`: checks symmetry, eigenvalues `>= -1e-8`, all point constraints `<= 1+1e-8`, objective consistency with `-log det X` within `rtol=1e-5`, and agreement with CLARABEL within 1% plus `1e-8`.
- `ode_lotkavolterra`: recomputes RK45 at `rtol=atol=1e-10`, rejects failed/nonfinite/negative answers, and uses final-state tolerance `1e-8 + 1e-5|ref|`.
- `ode_stiff_robertson`: recomputes Radau and BDF references, selects `rtol=3e-6, atol=3e-9` if they agree, otherwise `rtol=1e-5, atol=1e-8`; also enforces nonnegativity `>= -1e-10` and mass conservation within `5e-6`.
- `pca`: checks row orthonormality within `1e-4`; it accepts either alignment with SVD principal directions or optimality of the projected variance, so rotations in degenerate singular subspaces remain valid.
- `polynomial_mixed`: uses single-threaded NumPy `roots`, sorts descending by `(real, imag)`, and requires same-length finite roots with norm-wise relative error `<= 1e-6`.
- `procrustes`: requires finite orthogonal `G` (`1e-5`) and elementwise agreement with the SVD reference within `atol=rtol=1e-5`.
- `psd_cone_projection`: checks symmetry, eigenvalues `>= -1e-5`, and squared Frobenius objective against the eigenvalue-based optimum with relative tolerance `1e-5`.
- `qr_factorization`: checks `Q^T Q = I` within `1e-6`, lower-triangular zeros within `1e-6`, and `Q R = A` elementwise with `atol=rtol=1e-6`.
- `randomized_svd`: checks shapes, finite descending singular values, U/V orthonormality within `1e-5`, and reconstruction relative error under the task's capped matrix-type/shape/rank tolerance.
- `shortest_path_dijkstra`: recomputes SciPy Dijkstra distances; finite values use `atol=1e-8`, `rtol=1e-5`, and unreachable positions must be exactly `None`. Empty output is accepted only if the reference computation fails.
- `spectral_clustering`: builds the deterministic normalized-Laplacian reference (top-k eigenvectors, normalized rows, farthest-first, 15 Lloyd steps), applies ARI/NMI/Ncut and structural-signal rules with weak-graph relaxation, and rejects obvious argmax/periodic shortcuts unless they have full reference agreement, floors, and two signals.
- `tsp`: requires start/end at 0, all other cities once, positive traversals, and cost no worse than the exact CP-SAT optimum.
- `vertex_cover`: verifies all edges covered, accepts integer-valued nodes compared by value, and requires list length (including repeats) no greater than the binary-searched minimum. A solver failure falls back to the all-vertices cover.
