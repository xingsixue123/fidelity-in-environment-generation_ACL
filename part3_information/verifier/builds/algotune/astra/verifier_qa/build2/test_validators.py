"""Reproducible generated-instance and adversarial checks for the validators.

Run with the interpreter specified in the packet README. No external fixtures.
"""
import copy
import gzip
import importlib.util
import itertools
from pathlib import Path
import sys
import time
import warnings

import numpy as np
from scipy.spatial.distance import cdist

SPEC = Path('<data>/spec')
sys.path.insert(0, str(SPEC))
ROOT = Path(__file__).resolve().parent
warnings.filterwarnings('ignore')


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validators = {}
tasks = {}
for directory in sorted((SPEC / 'tasks').iterdir()):
    name = directory.name
    mod = load(directory / (name+'.py'), 'reference_'+name)
    cls = next(v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == mod.__name__)
    tasks[name] = cls()
    validators[name] = load(ROOT / (name+'.py'), 'validator_'+name)

checks = 0
failures = []


def check(name, p, s, expected, label):
    global checks
    checks += 1
    try:
        result = validators[name].is_solution(p, s)
        if type(result) is not bool or result != expected:
            failures.append((name, label, expected, result))
            print('FAIL', failures[-1], flush=True)
    except BaseException as exc:
        failures.append((name, label, 'raised', repr(exc)))
        print('FAIL', failures[-1], flush=True)


class Deferred:
    def __array__(self, *args, **kwargs):
        raise AssertionError('Deferred calculation must not run')
    def __float__(self):
        raise AssertionError('Deferred calculation must not run')


class FakeArray(np.ndarray):
    pass


samples = {}
for name, task in tasks.items():
    started = time.perf_counter()
    for seed in (1, 7):
        n = 6 if name not in ('capacitated_facility_location', 'minimum_volume_ellipsoid', 'vertex_cover', 'pca') else 3
        p = task.generate_problem(n, random_seed=seed)
        s = task.solve(copy.deepcopy(p))
        if name == 'max_flow_min_cost':
            # The packet solver omits the edge-weight keyword. Construct the
            # actual minimum-cost maximum flow required by the description.
            import networkx as nx
            g = nx.DiGraph()
            g.add_nodes_from(range(len(p['capacity'])))
            for i, row in enumerate(p['capacity']):
                for j, capacity in enumerate(row):
                    if capacity:
                        g.add_edge(i, j, capacity=capacity, weight=p['cost'][i][j])
            flow = nx.max_flow_min_cost(g, p['s'], p['t'])
            s = [[flow[i].get(j, 0) for j in g.nodes] for i in g.nodes]
        if name == 'minimum_volume_ellipsoid':
            # CLARABEL sometimes exceeds the owner's strict containment slack.
            scale = max(1.0, np.max(np.linalg.norm(p['points'] @ s['ellipsoid']['X'].T + s['ellipsoid']['Y'], axis=1)))
            s['ellipsoid']['X'] /= scale * (1 + 1e-10)
            s['ellipsoid']['Y'] /= scale * (1 + 1e-10)
            s['objective_value'] = -np.linalg.slogdet(s['ellipsoid']['X'])[1]
        if name == 'spectral_clustering':
            # Acceptance of the sklearn answer is deliberately heuristic.
            result = validators[name].is_solution(p, s)
            print('SPECTRAL sklearn', seed, result, flush=True)
        else:
            check(name, p, s, True, f'generated correct {seed}')
        samples[name] = (p, s)
        for bad in (None, {}, [], 1, 'bad', Deferred(), np.array([np.nan]), iter([1, 2]), np.zeros(3).view(FakeArray)):
            check(name, p, bad, False, f'malformed {type(bad).__name__}')
        cyclic = []
        cyclic.append(cyclic)
        check(name, p, cyclic, False, 'cyclic')
        if type(s) is dict:
            for key in s:
                bad = copy.deepcopy(s)
                bad[key] = Deferred()
                # These fields explicitly do not affect grading.
                if (name == 'capacitated_facility_location' and key == 'objective_value') or (name == 'spectral_clustering' and key == 'n_clusters'):
                    continue
                check(name, p, bad, False, f'deferred field {key}')
    print('GENERATED', name, round(time.perf_counter()-started, 3), flush=True)

# Direct numerical failures and permitted alternatives.
for name in ('lu_factorization', 'qr_factorization'):
    p, s = samples[name]
    key = 'LU' if name.startswith('lu') else 'QR'
    field = 'U' if key == 'LU' else 'R'
    bad = copy.deepcopy(s)
    bad[key][field][0][0] += 0.01
    check(name, p, bad, False, 'incorrect reconstruction')
    bad = copy.deepcopy(s)
    bad[key][field] = np.full_like(bad[key][field], np.nan).tolist()
    check(name, p, bad, False, 'NaN factor')
p, s = samples['lu_factorization']
s = copy.deepcopy(s)
s['LU']['L'] = (np.asarray(s['LU']['L'])*2).tolist()
s['LU']['U'] = (np.asarray(s['LU']['U'])/2).tolist()
check('lu_factorization', p, s, True, 'nonunit L diagonal')
p, s = samples['eigenvectors_real']
check('eigenvectors_real', p, (s[0], np.asarray(s[1]).T.tolist()), False, 'columns rejected')
check('eigenvectors_real', p, (s[0], (-np.asarray(s[1])).tolist()), True, 'sign freedom')
check('eigenvectors_real', p, (s[0][::-1], s[1][::-1]), False, 'wrong order')
check('eigenvectors_real', p, (s[0], (np.asarray(s[1])*1.01).tolist()), False, 'nonunit')
p, s = samples['matrix_sqrt']
X = np.asarray(s['sqrtm']['X'], dtype=complex)
check('matrix_sqrt', p, {'sqrtm': {'X': [[str(x) for x in row] for row in X]}}, True, 'complex strings')
check('matrix_sqrt', p, {'sqrtm': {'X': (-X).tolist()}}, True, 'reconstruction-only rule')
check('matrix_sqrt', p, {'sqrtm': {'X': X}}, False, 'nested lists required')
check('matrix_sqrt', p, {'sqrtm': {'X': (X*1.01).tolist()}}, False, 'incorrect square root')
check('matrix_sqrt', p, {'sqrtm': {'X': []}}, False, 'false failure sentinel')
p, s = samples['psd_cone_projection']
check('psd_cone_projection', p, {'X': np.eye(len(p['A']))}, False, 'PSD but not projection')
check('psd_cone_projection', p, {'X': -np.eye(len(p['A']))}, False, 'negative definite')
p, s = samples['procrustes']
check('procrustes', p, {'solution': np.eye(len(p['A']))}, False, 'wrong orthogonal matrix')
p, s = samples['pca']
Q, _ = np.linalg.qr(np.random.default_rng(12).normal(size=(len(s), len(s))))
check('pca', p, Q @ s, True, 'rotated principal basis')
check('pca', p, np.zeros_like(s), False, 'zero components')
check('pca', p, np.eye(np.shape(s)[1])[:len(s)], False, 'arbitrary orthonormal components')
p, s = samples['randomized_svd']
bad = copy.deepcopy(s)
bad['S'] = -np.asarray(s['S'])
check('randomized_svd', p, bad, False, 'negative singular values')
bad['S'] = np.zeros_like(s['S'])
check('randomized_svd', p, bad, False, 'zero approximation')
bad = copy.deepcopy(s)
bad['U'] = np.asarray(s['U']) * 1.1
check('randomized_svd', p, bad, False, 'nonorthogonal SVD')
for matrix_type in ('low_rank', 'random', 'sparse', 'ill_conditioned', 'exponential_decay', 'block_diagonal'):
    p = tasks['randomized_svd'].generate_problem(18, 13, m=12, n_components=5, matrix_type=matrix_type)
    s = tasks['randomized_svd'].solve(p)
    A = p['matrix']
    U, S, Vt = np.linalg.svd(A, full_matrices=False)
    exact = {'U': U[:, :5], 'S': S[:5], 'V': Vt[:5].T}
    check('randomized_svd', p, exact, True, matrix_type)
for degree in (1, 15, 45, 80):
    p = tasks['polynomial_mixed'].generate_problem(degree, 3)
    s = tasks['polynomial_mixed'].solve(p)
    check('polynomial_mixed', p, s, True, f'degree {degree}')
    check('polynomial_mixed', p, [str(z) for z in s], True, 'string roots')
    check('polynomial_mixed', p, np.asarray(s)*1.0001, False, 'perturbed roots')
p, s = samples['polynomial_mixed']
check('polynomial_mixed', p, s[::-1], False, 'reversed roots')
p, s = samples['kd_tree']
bad = copy.deepcopy(s)
bad['distances'] = np.sqrt(bad['distances'])
check('kd_tree', p, bad, False, 'unsquared distances')
bad = copy.deepcopy(s)
bad['indices'] = np.asarray(bad['indices'], dtype=float)
check('kd_tree', p, bad, False, 'float indices')
bad = copy.deepcopy(s)
bad['indices'][0][1] = bad['indices'][0][0]
bad['distances'][0][1] = bad['distances'][0][0]
check('kd_tree', p, bad, False, 'duplicate neighbour')
p_tie = {'points': np.array([[0., 0], [1, 0], [-1, 0], [0, 1]]), 'queries': np.array([[0., 0]]), 'k': 2}
for index in (1, 2, 3):
    check('kd_tree', p_tie, {'indices': [[0, index]], 'distances': [[0, 1]]}, True, 'exact tied neighbour')
p, s = samples['kmeans']
check('kmeans', p, np.asarray(s, dtype=float), False, 'float labels')
check('kmeans', p, np.asarray(s) + p['k'], False, 'out of range labels')
check('kmeans', p, np.zeros(len(s), dtype=int), False, 'collapsed clustering')
p, s = samples['lasso']
check('lasso', p, np.asarray(s) + 0.1, False, 'bad lasso objective')
for name in ('ode_lotkavolterra', 'ode_stiff_robertson'):
    p, s = samples[name]
    check(name, p, np.asarray(s)*1.001, False, 'wrong final state')
    check(name, p, [s], False, 'broadcast shape')
    check(name, p, np.asarray(s)*(1+1e-8), True, 'normal rounding')
p, s = samples['ode_stiff_robertson']
bad = list(s)
bad[1] = 0
check('ode_stiff_robertson', p, bad, False, 'tiny component missing')
p, s = samples['kernel_density_estimation']
for kernel in ('gaussian', 'tophat', 'epanechnikov', 'exponential', 'linear', 'cosine'):
    p = {'data_points': [[0., 0.], [1., 0]], 'query_points': [[0., 0], [100., 100]], 'kernel': kernel, 'bandwidth': .5}
    s = tasks['kernel_density_estimation'].solve(p)
    check('kernel_density_estimation', p, s, True, kernel)
    bad = copy.deepcopy(s)
    bad['log_density'][0] += .01
    check('kernel_density_estimation', p, bad, False, 'density perturbation')
    if not np.isfinite(s['log_density'][1]):
        bad = copy.deepcopy(s)
        bad['log_density'][1] = 0
        check('kernel_density_estimation', p, bad, False, 'missing infinity')
        bad['log_density'][1] = float('nan')
        check('kernel_density_estimation', p, bad, True, 'owner nonfinite-mask rule')
p = {'points': np.array([[0., 0], [.5, 0], [1, 0], [1, 1], [0, 1], [.5, .5]])}
s = {'hull_vertices': [0., 1., 2., 3., 4.], 'hull_points': p['points'][:5]}
check('convex_hull', p, s, True, 'collinear edge point and integral floats')
check('convex_hull', p, {'hull_vertices': s['hull_vertices'][::-1], 'hull_points': s['hull_points'][::-1]}, False, 'clockwise')
check('convex_hull', p, {'hull_vertices': [0, 2, 5], 'hull_points': p['points'][[0, 2, 5]]}, False, 'missing hull extent')
p, s = samples['gzip_compression']
check('gzip_compression', p, {'compressed_data': bytearray(s['compressed_data'])}, False, 'bytearray')
check('gzip_compression', p, {'compressed_data': gzip.compress(b'wrong', mtime=0)}, False, 'wrong plaintext')
import zlib
check('gzip_compression', p, {'compressed_data': zlib.compress(p['plaintext'], 9)}, False, 'zlib container')
class ByteSubclass(bytes):
    def __len__(self):
        return 0
check('gzip_compression', p, {'compressed_data': ByteSubclass(s['compressed_data'])}, True, 'bytes subclass')
p, s = samples['capacitated_facility_location']
bad = copy.deepcopy(s)
bad['objective_value'] = None
check('capacitated_facility_location', p, bad, True, 'ignored reported objective')
bad['assignments'] = np.asarray(s['assignments']) * .8 + .1
bad['facility_status'] = np.asarray(s['facility_status'], dtype=int) * 7
check('capacitated_facility_location', p, bad, True, 'rounding and bool conversion')
bad['assignments'] = np.zeros_like(s['assignments'])
check('capacitated_facility_location', p, bad, False, 'unassigned clients')
p, s = samples['minimum_volume_ellipsoid']
bad = copy.deepcopy(s)
bad['objective_value'] += .1
check('minimum_volume_ellipsoid', p, bad, False, 'dishonest objective')
bad = copy.deepcopy(s)
bad['ellipsoid']['X'] *= 1.01
bad['objective_value'] = -np.linalg.slogdet(bad['ellipsoid']['X'])[1]
check('minimum_volume_ellipsoid', p, bad, False, 'not enclosing')
p, s = samples['tsp']
check('tsp', p, np.asarray(s, dtype=float), False, 'floating tour')
check('tsp', p, s[:-1], False, 'missing closure')
n = len(p)
all_tours = [[0] + list(tail) + [0] for tail in itertools.permutations(range(1, n))]
cost = lambda tour: sum(p[a][b] for a,b in zip(tour, tour[1:]))
best = min(all_tours, key=cost)
worst = max(all_tours, key=cost)
check('tsp', p, best, True, 'independent enumeration optimum')
check('tsp', p, worst, False, 'feasible suboptimal tour')
p, s = samples['vertex_cover']
check('vertex_cover', p, np.asarray(s, dtype=float), True, 'integral float vertices')
check('vertex_cover', p, s + [s[0]], False, 'repeated vertex')
check('vertex_cover', p, list(range(len(p))), False, 'nonminimum cover')
check('vertex_cover', [[0, 0], [0, 0]], [], True, 'empty cover')
p, s = samples['max_flow_min_cost']
check('max_flow_min_cost', p, np.zeros_like(s), False, 'zero flow')
check('max_flow_min_cost', p, np.asarray(s)*.99, False, 'submaximal flow')
check('max_flow_min_cost', p, np.asarray(s, dtype=float), True, 'real flows')
p, s = samples['minimum_spanning_tree']
check('minimum_spanning_tree', p, {'mst_edges': s['mst_edges'][::-1]}, False, 'edge order')
bad = copy.deepcopy(s)
bad['mst_edges'][0][2] += 1e-12
check('minimum_spanning_tree', p, bad, False, 'weight must be exact')
bad = copy.deepcopy(s)
bad['mst_edges'] = [[float(u), float(v), w] for u, v, w in s['mst_edges']]
check('minimum_spanning_tree', p, bad, True, 'integral float endpoints')
p, s = samples['shortest_path_dijkstra']
converted = [[np.inf if v is None else v for v in row] for row in s['distance_matrix']]
check('shortest_path_dijkstra', p, {'distance_matrix': converted}, True, 'positive infinity sentinel')
bad = copy.deepcopy(s)
bad['distance_matrix'][0][0] = float('nan')
check('shortest_path_dijkstra', p, bad, False, 'NaN sentinel')
check('shortest_path_dijkstra', p, {'distance_matrix': [[0]]}, False, 'broadcast distances')
# Spectral tests use a well-separated graph whose memberships are shuffled.
rng = np.random.default_rng(100)
labels = rng.permutation(np.repeat(np.arange(3), 18))
S = np.where(labels[:,None] == labels[None,:], .85, .05)
S += rng.uniform(0, .02, S.shape)
S = (S + S.T)/2
np.fill_diagonal(S, 1)
p = {'similarity_matrix': S, 'n_clusters': 3}
check('spectral_clustering', p, {'labels': labels}, False, 'strong graph matching a forbidden exact shortcut')
accepted_p, accepted_s = samples['spectral_clustering']
check('spectral_clustering', accepted_p, {'labels': np.asarray(accepted_s['labels'], dtype=float)*7+2}, True, 'renamed integral float labels')
check('spectral_clustering', p, {'labels': np.arange(len(S)) % 3}, False, 'index shortcut')
check('spectral_clustering', p, {'labels': np.zeros(len(S), dtype=int)}, False, 'missing clusters')
for start in (0, 4, 15):
    check('spectral_clustering', p, {'labels': np.argmax(S[:,start:start+3], axis=1)}, False, 'argmax shortcut')
for k in (1, len(S), len(S)+1):
    p1 = dict(p, n_clusters=k)
    answer = np.zeros(len(S), dtype=int) if k == 1 else np.arange(len(S))
    check('spectral_clustering', p1, {'labels': answer}, True, 'trivial partition')

# Boundary, serialization and failed-reference behavior.
for name in ('kd_tree', 'kmeans', 'tsp', 'vertex_cover', 'convex_hull', 'spectral_clustering'):
    p, s = samples[name]
    bad = copy.deepcopy(s)
    if name == 'kd_tree':
        bad['indices'][0][0] = True
    elif name in ('convex_hull', 'spectral_clustering'):
        field = 'hull_vertices' if name == 'convex_hull' else 'labels'
        bad[field] = list(bad[field])
        bad[field][0] = True
    else:
        bad = list(bad)
        bad[0] = True
    check(name, p, bad, False, 'boolean mixed into indices')
p = [1., -2.00000001, 1.00000001]
s = tasks['polynomial_mixed'].solve(p)
if s[0] != s[1]:
    check('polynomial_mixed', p, s[::-1], False, 'close roots still require order')
for name in ('lu_factorization', 'qr_factorization'):
    p, s = samples[name]
    bad = copy.deepcopy(s)
    key, field = ('LU', 'L') if name == 'lu_factorization' else ('QR', 'R')
    row, col = (0, 1) if name == 'lu_factorization' else (1, 0)
    bad[key][field][row][col] = 2e-8 if name == 'lu_factorization' else 2e-6
    check(name, p, bad, False, 'off-triangle threshold')
for name in ('eigenvectors_real', 'lu_factorization', 'qr_factorization', 'psd_cone_projection', 'procrustes', 'pca', 'lasso'):
    p, s = samples[name]
    def quantize(v):
        if type(v) is dict:
            return {key: quantize(value) for key, value in v.items()}
        if type(v) in (tuple, list):
            return type(v)(quantize(value) for value in v)
        if type(v) is np.ndarray:
            return v.astype(np.float32)
        if isinstance(v, (float, np.floating)):
            return np.float32(v)
        return v
    check(name, p, quantize(s), True, 'float32 rounding within task tolerance')
import io
rng = np.random.default_rng(415)
prefix = rng.integers(0, 256, 50000, dtype=np.uint8).tobytes()
plain = prefix + bytes(50000)
p = {'plaintext': plain}
multi = gzip.compress(prefix, mtime=0) + gzip.compress(bytes(50000), mtime=0)
check('gzip_compression', p, {'compressed_data': multi}, True, 'multiple gzip members')
buffer = io.BytesIO()
with gzip.GzipFile(filename='data', mode='wb', fileobj=buffer, compresslevel=9, mtime=123) as stream:
    stream.write(plain)
check('gzip_compression', p, {'compressed_data': buffer.getvalue()}, True, 'optional filename and mtime')
check('gzip_compression', {'plaintext': b''}, {'compressed_data': b''}, True, 'gzip.decompress empty stream rule')
check('gzip_compression', p, {'compressed_data': multi[:-1]}, False, 'truncated checksum')
check('gzip_compression', p, {'compressed_data': gzip.compress(bytes(1000000), mtime=0)}, False, 'bounded oversized expansion')
for n in (1, 20, 45):
    p = tasks['shortest_path_dijkstra'].generate_problem(n, 5)
    s = tasks['shortest_path_dijkstra'].solve(p)
    check('shortest_path_dijkstra', p, s, True, f'generated graph size {n}')
for n in (0, 1, 8):
    p = tasks['minimum_spanning_tree'].generate_problem(n, 4)
    check('minimum_spanning_tree', p, tasks['minimum_spanning_tree'].solve(p), True, f'MST size {n}')

def raises(*args, **kwargs):
    raise RuntimeError('test injected reference failure')

for name, attribute, answer in (
    ('matrix_sqrt', 'sqrtm', {'sqrtm': {'X': []}}),
    ('shortest_path_dijkstra', 'shortest_path', {'distance_matrix': []}),
    ('kmeans', 'KMeans', None), ('lasso', 'Lasso', None),
    ('vertex_cover', '_minimum_size', None),
    ('kernel_density_estimation', 'KernelDensity', None),
    ('ode_lotkavolterra', 'solve_ivp', None), ('ode_stiff_robertson', 'solve_ivp', None),
):
    module = validators[name]
    p, s = samples[name]
    if answer is None:
        answer = s
        if name == 'vertex_cover':
            answer = list(range(len(p)))
        elif name == 'kmeans':
            answer = np.zeros(len(p['X']), dtype=int)
        elif name == 'lasso':
            answer = np.zeros(np.shape(p['X'])[1])
    saved = getattr(module, attribute)
    setattr(module, attribute, raises)
    try:
        expected = name in ('matrix_sqrt', 'shortest_path_dijkstra', 'kmeans', 'lasso', 'vertex_cover')
        check(name, p, answer, expected, 'specified reference-failure behavior')
    finally:
        setattr(module, attribute, saved)

print('RESULT', checks, 'checks;', len(failures), 'failures', flush=True)
for fail in failures:
    print('FAILURE', fail, flush=True)
if failures:
    sys.exit(1)
