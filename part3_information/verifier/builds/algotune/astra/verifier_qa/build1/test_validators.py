"""Reproducible integration and adversarial checks using only the supplied spec."""
import copy
import importlib.util
from pathlib import Path
import sys
import time
import warnings
from unittest.mock import patch
import numpy as np
from sklearn.utils.parallel import _get_threadpool_controller

SPEC = Path('<data>/spec')
sys.path.insert(0, str(SPEC))
ROOT = Path(__file__).resolve().parent


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def task(name):
    module = load(SPEC / 'tasks' / name / (name + '.py'), 'reference_' + name)
    cls = next(c for c in vars(module).values() if isinstance(c, type) and c.__module__ == module.__name__ and hasattr(c, 'generate_problem'))
    return cls()


validators = {p.stem: load(p, 'validator_' + p.stem) for p in ROOT.glob('*.py') if p.stem != 'test_validators'}
checks = 0
failures = []


def check(name, p, answer, expected, description):
    global checks
    checks += 1
    try:
        got = validators[name].is_solution(p, answer)
        assert type(got) is bool, 'not a builtin bool'
        assert got == expected, f'expected {expected}, got {got}'
    except Exception as exc:
        failures.append((name, description, str(exc)))
        print('FAIL', failures[-1], flush=True)


class Lazy:
    def __array__(self, *args, **kwargs):
        raise AssertionError('must not invoke conversion')


class ArraySubclass(np.ndarray):
    pass


protocol_calls = []


class HostileMeta(type):
    def __eq__(self, other):
        protocol_calls.append('metaclass equality')
        return True

    def __getattribute__(self, name):
        if name == '__module__':
            protocol_calls.append('metaclass attribute')
        return super().__getattribute__(name)


class Hostile(metaclass=HostileMeta):
    def __array__(self, *args, **kwargs):
        protocol_calls.append('array conversion')
        return np.zeros(1)


def broken_numbers(value, replace):
    if type(value) is dict:
        return {key: broken_numbers(v, replace) for key, v in value.items()}
    if type(value) is tuple:
        return tuple(broken_numbers(v, replace) for v in value)
    if type(value) is list:
        return [broken_numbers(v, replace) for v in value]
    if type(value) is np.ndarray:
        return np.full(value.shape, replace)
    if isinstance(value, (int, float, complex, np.number, bool)):
        return replace
    return value


def reference_tests():
    fixtures = {}
    for name in sorted(validators):
        start = time.monotonic()
        ref = task(name)
        n = {'vertex_cover': 2, 'capacitated_facility_location': 3, 'tsp': 7,
             'spectral_clustering': 3, 'pca': 2, 'gzip_compression': 1,
             'ode_stiff_robertson': 30}.get(name, 6)
        p = ref.generate_problem(n, random_seed=42)
        # CP-SAT's supplied solve enables very noisy logs; solve the same model quietly.
        if name == 'tsp':
            import itertools
            best = min(itertools.permutations(range(1, len(p))), key=lambda t: sum(p[i][j] for i, j in zip((0,) + t, t + (0,))))
            answer = [0, *best, 0]
        else:
            answer = ref.solve(p)
        if name == 'minimum_volume_ellipsoid':
            # CLARABEL's default output can violate the owner's strict 1e-8 feasibility.
            answer = copy.deepcopy(answer)
            X, Y = answer['ellipsoid']['X'], answer['ellipsoid']['Y']
            scale = max(1, np.max(np.linalg.norm(p['points'] @ X.T + Y, axis=1))) * (1 + 1e-10)
            answer['ellipsoid']['X'] = X / scale
            answer['ellipsoid']['Y'] = Y / scale
            answer['objective_value'] = -np.linalg.slogdet(X / scale)[1]
        if name == 'spectral_clustering':
            W = np.clip(p['similarity_matrix'], 0, 1).copy()
            np.fill_diagonal(W, 0)
            labels, _ = validators[name]._reference(W, p['n_clusters'])
            answer = {'labels': labels}
            # A reference partition itself may be forbidden by the mandatory shortcut filter.
            # Its acceptance is exercised separately on constructed separated communities.
        else:
            check(name, p, answer, True, 'generated reference')
        fixtures[name] = (p, answer)
        cycle = []
        cycle.append(cycle)
        for bad in (None, {}, [], 'bad', Lazy(), Hostile(), np.zeros(2).view(ArraySubclass), cycle):
            check(name, p, bad, False, 'malformed ' + type(bad).__name__)
        if name != 'gzip_compression':
            check(name, p, broken_numbers(answer, float('nan')), False, 'all NaN')
            check(name, p, broken_numbers(answer, float('inf')), False, 'all infinity')
        print(name, '%.3fs' % (time.monotonic() - start), flush=True)
    return fixtures


def specific_tests(f):
    n = 'eigenvectors_real'; p, a = f[n]
    b = copy.deepcopy(a); b[1][0] = [-x for x in b[1][0]]
    check(n, p, b, True, 'eigenvector sign')
    check(n, p, (a[0], np.array(a[1]).T.tolist()), False, 'column layout')
    b = copy.deepcopy(a); b[0][0] += .01
    check(n, p, b, False, 'wrong eigenvalue')
    check(n, np.eye(2), ([1., 1.], [[0.6, 0.8], [-0.8, 0.6]]), True, 'degenerate eigenspace')
    n = 'lu_factorization'; p, a = f[n]
    b = copy.deepcopy(a); b['LU']['L'] = (np.array(b['LU']['L']) * 2).tolist(); b['LU']['U'] = (np.array(b['LU']['U']) / 2).tolist()
    check(n, p, b, True, 'nonunit L diagonal')
    b['LU']['L'][0][1] = 1e-7
    check(n, p, b, False, 'off triangle')
    n = 'qr_factorization'; p, a = f[n]
    b = copy.deepcopy(a); b['QR']['Q'] = (-np.array(b['QR']['Q'])).tolist(); b['QR']['R'] = (-np.array(b['QR']['R'])).tolist()
    check(n, p, b, True, 'QR sign')
    b['QR']['R'][0][0] += .01
    check(n, p, b, False, 'QR reconstruction')
    n = 'matrix_sqrt'; p, a = f[n]
    b = {'sqrtm': {'X': (-np.asarray(a['sqrtm']['X'])).astype(str).tolist()}}
    check(n, p, b, True, 'nonprincipal string square root')
    check(n, p, {'sqrtm': {'X': np.array(a['sqrtm']['X'])}}, False, 'nested list required')
    check(n, p, {'sqrtm': {'X': []}}, False, 'empty square root')
    n = 'polynomial_mixed'; p, a = f[n]
    check(n, p, [str(x) for x in a], True, 'complex strings')
    check(n, p, list(reversed(a)), False, 'root order')
    b = list(a); b[0] += .001
    check(n, p, b, False, 'wrong root')
    for degree in (45, 70):
        ref = task(n); p2 = ref.generate_problem(degree, 11); a2 = ref.solve(p2)
        check(n, p2, a2, True, 'high degree literal roots')
    n = 'procrustes'; p, a = f[n]
    check(n, p, {'solution': -np.asarray(a['solution'])}, False, 'wrong orthogonal map')
    n = 'psd_cone_projection'; p, a = f[n]
    check(n, p, {'X': np.zeros_like(p['A'])}, False, 'zero PSD is suboptimal')
    check(n, {'A': np.eye(3)}, {'X': np.eye(3)}, True, 'already PSD')
    n = 'randomized_svd'; p, a = f[n]
    b = copy.deepcopy(a); b['S'] = -b['S']
    check(n, p, b, False, 'negative singular values')
    b = copy.deepcopy(a); b['U'] *= 2
    check(n, p, b, False, 'nonorthogonal U')
    check(n, {'matrix': np.eye(3), 'n_components': 2}, {'U': np.eye(3)[:, :2], 'V': np.eye(3)[:, :2], 'S': [1., 1.0000000001]}, False, 'any S increase')
    n = 'pca'; p, a = f[n]
    k = p['n_components']; rot, _ = np.linalg.qr(np.random.default_rng(4).normal(size=(k, k)))
    check(n, p, rot @ a, True, 'optimal PCA basis rotation')
    check(n, p, a * 1.01, False, 'PCA normalization')
    n = 'lasso'; p, a = f[n]
    check(n, p, np.asarray(a) + 1e-8, True, 'small coefficient noise')
    check(n, p, np.asarray(a) + .1, False, 'suboptimal lasso')
    n = 'kmeans'; p, a = f[n]
    check(n, p, np.asarray(a, dtype=float), False, 'float kmeans labels')
    check(n, p, [p['k']] * len(a), False, 'out of range labels')
    check(n, p, [0] * len(a), False, 'collapsed kmeans')
    n = 'kernel_density_estimation'
    p = {'data_points': [[0.]], 'query_points': [[0.], [10.]], 'kernel': 'tophat', 'bandwidth': 1.}
    check(n, p, {'log_density': [-np.log(2), -np.inf]}, True, 'compact support')
    check(n, p, {'log_density': [-np.log(2), np.nan]}, True, 'owner permits any nonfinite at nonfinite ref')
    check(n, p, {'log_density': [-np.log(2), -100.]}, False, 'finite outside support')
    n = 'kd_tree'; p, a = f[n]
    b = copy.deepcopy(a); b['distances'] = np.sqrt(b['distances'])
    check(n, p, b, False, 'Euclidean rather than squared')
    b = copy.deepcopy(a); b['indices'] = np.array(b['indices'], dtype=float)
    check(n, p, b, False, 'float kd indices')
    b = copy.deepcopy(a); b['indices'][0][1] = b['indices'][0][0]
    check(n, p, b, False, 'duplicate neighbor')
    p = {'points': [[-1., 0.], [1., 0.], [10., 0.]], 'queries': [[0., 0.]], 'k': 1}
    check(n, p, {'indices': [[1]], 'distances': [[1.]]}, True, 'tied neighbor')
    check(n, p, {'indices': [[2]], 'distances': [[100.]]}, False, 'consistent but nonnearest')
    n = 'convex_hull'
    p = {'points': [[0., 0.], [1., 0.], [1., 1.], [0., 1.], [.5, 0.]]}
    ids = [0., 4., 1., 2., 3.]
    a = {'hull_vertices': ids, 'hull_points': np.array(p['points'])[np.array(ids, int)]}
    check(n, p, a, True, 'collinear boundary and float indices')
    check(n, p, {'hull_vertices': ids[::-1], 'hull_points': a['hull_points'][::-1]}, False, 'clockwise hull')
    b = copy.deepcopy(a); b['hull_vertices'][0] = .1
    check(n, p, b, False, 'fractional hull index')
    for n in ('ode_lotkavolterra', 'ode_stiff_robertson'):
        p, a = f[n]
        check(n, p, np.asarray(a) + 1e-10, True, 'ODE small noise')
        b = list(a); b[0] += .001
        check(n, p, b, False, 'ODE inaccurate')
    n = 'ode_stiff_robertson'; p, a = f[n]
    b = list(a); b[1] += 1e-6; b[2] -= 1e-6
    check(n, p, b, False, 'tiny component error despite mass conservation')
    n = 'shortest_path_dijkstra'; p, a = f[n]
    check(n, p, {'distance_matrix': np.array([[np.inf if x is None else x for x in row] for row in a['distance_matrix']])}, True, 'positive infinity spelling')
    check(n, p, {'distance_matrix': []}, False, 'empty distances')
    b = copy.deepcopy(a); b['distance_matrix'][0][0] = 1e-4
    check(n, p, b, False, 'wrong shortest self distance')
    n = 'minimum_spanning_tree'; p, a = f[n]
    check(n, p, {'mst_edges': [[float(u), float(v), w] for u, v, w in a['mst_edges']]}, True, 'MST integral floats')
    check(n, p, {'mst_edges': a['mst_edges'][::-1]}, False, 'MST order')
    b = copy.deepcopy(a); b['mst_edges'][0][2] += 1e-10
    check(n, p, b, False, 'MST exact weight')
    n = 'max_flow_min_cost'; p, a = f[n]
    check(n, p, np.zeros_like(a), False, 'nonmaximum flow')
    n = 'capacitated_facility_location'; p, a = f[n]
    b = copy.deepcopy(a); b['objective_value'] = -1e100; b['facility_status'] = [3 if x else 0 for x in b['facility_status']]; b['assignments'] = np.array(b['assignments']) * .98 + .01
    check(n, p, b, True, 'CFLP rounded assignments and ignored objective')
    b['assignments'][:, 0] = 0
    check(n, p, b, False, 'unassigned customer')
    n = 'minimum_volume_ellipsoid'; p, a = f[n]
    b = copy.deepcopy(a); b['objective_value'] += .1
    check(n, p, b, False, 'MVEE invented objective')
    b = copy.deepcopy(a); b['ellipsoid']['X'] *= 2; b['objective_value'] = -np.linalg.slogdet(b['ellipsoid']['X'])[1]
    check(n, p, b, False, 'MVEE infeasible')
    n = 'tsp'; p, a = f[n]
    check(n, p, np.array(a, float), False, 'TSP integral floats')
    check(n, p, a[:-1], False, 'TSP missing repeat')
    check(n, p, a[1:-1] + [0, a[1]], False, 'TSP wrong origin')
    n = 'vertex_cover'; p, a = f[n]
    check(n, p, np.array(a, float), True, 'cover integral floats')
    check(n, p, a + [a[0]], False, 'duplicate cover vertex')
    check(n, [[0, 0], [0, 0]], [], True, 'empty graph cover')
    n = 'gzip_compression'; p, a = f[n]
    check(n, p, {'compressed_data': bytearray(a['compressed_data'])}, False, 'bytearray gzip')
    import gzip, zlib
    check(n, p, {'compressed_data': gzip.compress(p['plaintext'], compresslevel=9, mtime=123)}, True, 'arbitrary mtime')
    check(n, p, {'compressed_data': zlib.compress(p['plaintext'], 9)}, False, 'zlib container')
    class BytesSubclass(bytes):
        def __bytes__(self):
            raise RuntimeError('must not call')
    check(n, p, {'compressed_data': BytesSubclass(a['compressed_data'])}, True, 'bytes subclass')
    n = 'spectral_clustering'
    rng = np.random.default_rng(12)
    # No length-three column window contains representatives of all groups.
    labels = np.array([0]*8 + [1]*8 + [0]*7 + [2]*15 + [1]*7)
    W = np.where(labels[:, None] == labels, .85, .04) + rng.uniform(-.01, .01, (45, 45))
    W = (W + W.T) / 2; np.fill_diagonal(W, 1)
    p = {'similarity_matrix': W, 'n_clusters': 3}
    check(n, p, {'labels': labels * 10. + 4}, True, 'separated communities relabeled as floats')
    check(n, p, {'labels': np.zeros(45)}, False, 'collapsed spectral labels')
    check(n, p, {'labels': np.argmax(W[:, :3], axis=1)}, False, 'first-window shortcut')
    check(n, p, {'labels': np.argmax(W[:, 10:13], axis=1)}, False, 'interior-window shortcut')
    check(n, p, {'labels': np.arange(45) % 3}, False, 'periodic shortcut')
    check(n, p, {'labels': [10**100 + int(x) for x in labels]}, True, 'arbitrarily large label names')


def failure_and_boundary_tests(f):
    def fail(*args, **kwargs):
        raise RuntimeError('deliberate reference failure')
    for name, symbol in [('kernel_density_estimation', 'KernelDensity'),
                         ('ode_lotkavolterra', 'solve_ivp'),
                         ('ode_stiff_robertson', 'solve_ivp')]:
        p, a = f[name]
        with patch.object(validators[name], symbol, fail):
            check(name, p, a, False, 'reference failure rejects')
    for name in ('capacitated_facility_location', 'minimum_volume_ellipsoid'):
        p, a = f[name]
        with patch.object(validators[name].cp.Problem, 'solve', fail):
            check(name, p, a, False, 'optimization failure rejects')
    name = 'matrix_sqrt'; p, a = f[name]
    with patch.object(validators[name], 'sqrtm', fail):
        check(name, p, {'sqrtm': {'X': []}}, True, 'empty sqrt after reference failure')
        check(name, p, a, True, 'nonempty sqrt does not need reference')
    name = 'shortest_path_dijkstra'; p, a = f[name]
    with patch.object(validators[name], 'shortest_path', fail):
        check(name, p, {'distance_matrix': []}, True, 'empty shortest path on failure')
        check(name, p, a, False, 'nonempty shortest path on failure')
    name = 'kmeans'; p, a = f[name]
    with patch.object(validators[name], 'KMeans', fail):
        check(name, p, [0] * len(a), True, 'kmeans trivial fallback')
    name = 'lasso'; p, a = f[name]
    with patch.object(validators[name], 'Lasso', fail):
        check(name, p, np.zeros_like(a), True, 'lasso zero fallback')
        check(name, p, np.ones_like(a) * 1e6, False, 'lasso fallback still checks cost')
    name = 'vertex_cover'; p, a = f[name]
    with patch.object(validators[name], '_minimum_size', fail):
        check(name, p, list(range(len(p))), True, 'all vertices fallback')
        check(name, p, a, False, 'fallback retains exact size rule')
    name = 'tsp'; p, a = f[name]
    with patch.object(validators[name].cp_model, 'CpSolver', fail):
        check(name, p, a, False, 'failed tour reference')
    for name in ('kd_tree', 'tsp', 'kmeans'):
        p, a = f[name]
        if name == 'kd_tree':
            a = copy.deepcopy(a)
            a['indices'] = np.asarray(a['indices'], dtype=object)
        else:
            a = np.asarray(a, dtype=object)
        check(name, p, a, True, 'materialized object array of integers')
    name = 'lu_factorization'; p, a = f[name]
    b = copy.deepcopy(a); b['LU']['L'][0][1] = 1e-9
    check(name, p, b, True, 'allowed triangular noise')
    name = 'eigenvectors_real'; p, a = f[name]
    b = copy.deepcopy(a); b[0][0] += 1e-8
    check(name, p, b, True, 'allowed eigenvalue noise')
    name = 'procrustes'; p, a = f[name]
    check(name, p, {'solution': np.asarray(a['solution']) + 1e-7}, True, 'allowed map noise')
    name = 'max_flow_min_cost'
    p = {'capacity': [[0, 1], [0, 0]], 'cost': [[0, 2], [0, 0]], 's': 0, 't': 1}
    check(name, p, [[0., .999999], [0., 0.]], True, 'fractional flow within absolute slack')
    check(name, p, [[0., .9999], [0., 0.]], False, 'insufficient flow beyond slack')
    check(name, p, [[0., 1.0001], [0., 0.]], False, 'capacity violation')
    name = 'spectral_clustering'
    labels = np.array([0]*8 + [1]*8 + [0]*7 + [2]*15 + [1]*7)
    rng = np.random.default_rng(12)
    W = np.where(labels[:, None] == labels, .85, .04) + rng.uniform(-.01, .01, (45, 45))
    W = (W + W.T) / 2; np.fill_diagonal(W, 1)
    p = {'similarity_matrix': W, 'n_clusters': 3}
    with patch.object(validators[name], '_reference', fail):
        check(name, p, {'labels': labels}, True, 'strong-signal reference failure fallback')
        weak = {'similarity_matrix': np.ones((45, 45)), 'n_clusters': 3}
        check(name, weak, {'labels': labels}, False, 'weak-signal failed reference rejects')
    check(name, {'similarity_matrix': np.eye(3), 'n_clusters': 5}, {'labels': [5., 6., 9.]}, True, 'n <= k singleton partition')
    check(name, {'similarity_matrix': np.eye(3), 'n_clusters': 1}, {'labels': [9, 9, 9]}, True, 'single cluster')
    # Verify the optimized sliding-window detector against direct argmax.
    for n, k in ((9, 2), (13, 4), (17, 5)):
        S = np.random.default_rng(n).integers(0, 4, size=(n, n))
        for start in range(n-k+1):
            pat = np.argmax(S[:, start:start+k], axis=1)
            _, first, canonical = np.unique(pat, return_index=True, return_inverse=True)
            assert validators[name]._window_shortcut(S, canonical, k, first)
    name = 'gzip_compression'
    import gzip, io
    plaintext = np.random.default_rng(8).integers(0, 256, 50000, dtype=np.uint8).tobytes()
    p = {'plaintext': plaintext}
    members = gzip.compress(plaintext[:25000], mtime=1) + gzip.compress(plaintext[25000:], mtime=2)
    check(name, p, {'compressed_data': members}, True, 'multi-member gzip')
    out = io.BytesIO()
    with gzip.GzipFile(filename='data.bin', mode='wb', fileobj=out, mtime=42, compresslevel=9) as file:
        file.write(plaintext)
    check(name, p, {'compressed_data': out.getvalue()}, True, 'optional gzip filename')
    check(name, p, {'compressed_data': members[:-1]}, False, 'truncated gzip')
    assert not protocol_calls, protocol_calls


if __name__ == '__main__':
    with warnings.catch_warnings(), _get_threadpool_controller().limit(limits=1):
        warnings.simplefilter('ignore')
        fixtures = reference_tests()
        specific_tests(fixtures)
        failure_and_boundary_tests(fixtures)
    print(f'{checks} checks; {len(failures)} failures', flush=True)
    if failures:
        raise SystemExit(1)
