"""Run with the README interpreter; uses only the supplied spec and local validators."""
import copy
import importlib.util
import itertools
import gzip
import sys
import time
import warnings
from pathlib import Path
import numpy as np
import networkx as nx
from scipy.linalg import sqrtm
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from sklearn.cluster import KMeans
from sklearn.utils.extmath import randomized_svd

SPEC = Path(__file__).resolve().parents[2] / 'spec'
# The deliverable directory may be moved; permit the spec location as argv[1].
if len(sys.argv) > 1:
    SPEC = Path(sys.argv[1])
sys.path.insert(0, str(SPEC))
from tasklib.base import Task

ROOT = Path(__file__).resolve().parent
CHECKS = 0
FAILURES = []
TIMES = {}

def load(path, name):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(name, problem, solution, expected, note):
    global CHECKS
    CHECKS += 1
    start = time.perf_counter()
    try:
        actual = validators[name].is_solution(problem,solution)
    except BaseException as error:
        FAILURES.append((name,note,'RAISED '+repr(error)))
        return
    TIMES[name] = TIMES.get(name,0) + time.perf_counter()-start
    if type(actual) is not bool or actual != expected:
        FAILURES.append((name,note,repr(actual)+' != '+repr(expected)))


def mapped(obj, mode):
    if isinstance(obj,dict):
        return {key:mapped(value,mode) for key,value in obj.items()}
    if isinstance(obj, (bytes,bytearray)):
        return obj
    if isinstance(obj,tuple):
        return tuple(mapped(x,mode) for x in obj)
    if isinstance(obj,(list,np.ndarray)):
        a = np.asarray(obj)
        if mode == 'lists':
            return a.tolist()
        if mode == 'object':
            return a.astype(object)
        if mode == 'nan':
            if a.size == 0:
                return [float('nan')]
            a = a.astype(complex if np.iscomplexobj(a) else float)
            a.flat[0] = float('nan')
            return a
        if mode == 'inf':
            if a.size == 0:
                return [float('inf')]
            a = a.astype(complex if np.iscomplexobj(a) else float)
            a.flat[0] = float('inf')
            return a
        if mode == 'zero':
            return np.zeros_like(a)
        if mode == 'truncate':
            return a[:-1]
    if mode in ('nan','inf') and isinstance(obj,(int,float,np.number)):
        return float(mode)
    return obj

validators = {}
tasks = {}
for path in sorted((SPEC/'tasks').glob('*/*.py')):
    name = path.stem
    module = load(path,'reference_'+name)
    cls = next(v for v in vars(module).values() if isinstance(v,type) and issubclass(v,Task) and v is not Task)
    tasks[name] = cls()
    validators[name] = load(ROOT/(name+'.py'),'validator_'+name)

warnings.simplefilter('ignore')
fixtures = {}
for name,task in tasks.items():
    for n,seed in [(1,1),(3,7),(8,42)]:
        problem = task.generate_problem(n,seed)
        if name == 'tsp':
            size = len(problem)
            solution = min(([0]+list(p)+[0] for p in itertools.permutations(range(1,size))), key=lambda p: sum(problem[a][b] for a,b in zip(p,p[1:])))
        elif name == 'max_flow_min_cost':
            cap = np.asarray(problem['capacity']);cost = np.asarray(problem['cost'])
            graph = nx.DiGraph();graph.add_nodes_from(range(len(cap)))
            for i,j in zip(*np.nonzero(cap)):
                graph.add_edge(int(i),int(j),capacity=int(cap[i,j]),weight=int(cost[i,j]))
            flow = nx.max_flow_min_cost(graph,problem['s'],problem['t'])
            solution = [[flow[i].get(j,0) for j in graph] for i in graph]
        elif name == 'kd_tree':
            dist,idx = cKDTree(problem['points']).query(problem['queries'],k=problem['k'])
            solution = {'indices':idx,'distances':dist}
        else:
            solution = task.solve(problem)
        fixtures[name] = (problem,solution)
        check(name,problem,solution,True,f'generated n={n}, seed={seed}')
        if n == 3:
            check(name,problem,mapped(solution,'lists'),True,'lists')
            check(name,problem,mapped(solution,'object'),True,'object arrays')
            for malformed in [None,{},[],[[]],42,'garbage',np.array(1),{'x':None}]:
                check(name,problem,malformed,False,'malformed '+str(type(malformed)))
            if name != 'gzip_compression':
                for mode in ('nan','inf','truncate'):
                    check(name,problem,mapped(solution,mode),False,mode)
        print('GENERATED',name,n,flush=True)

# Alternate optima, representation freedoms, and carefully forged near-solutions.
def trial(name,solution,expected,note,problem=None):
    p,s = fixtures[name]
    check(name,p if problem is None else problem,solution,expected,note)

p,s=fixtures['qr_factorization'];q=np.array(s['QR']['Q']);r=np.array(s['QR']['R'])
trial('qr_factorization',{'QR':{'Q':-q,'R':-r}},True,'sign choices')
trial('qr_factorization',{'QR':{'Q':2*q,'R':r/2}},False,'scaled factors reconstruct')
trial('qr_factorization',{'QR':{'Q':q,'R':r+1e-3}},False,'wrong residual')
trial('qr_factorization',{'QR':{'Q':q,'R':r+1e-9}},True,'roundoff')
p,s=fixtures['lu_factorization'];s=copy.deepcopy(s);s['LU']['P'][0][0]+=0.1
trial('lu_factorization',s,False,'not a permutation')
p,s=fixtures['lu_factorization'];a=np.asarray(p['matrix'])
trial('lu_factorization',{'LU':{'P':np.eye(len(a)),'L':np.eye(len(a)),'U':a}},False,'nontriangular reconstruction')
p,s=fixtures['eigenvectors_real'];v=np.array(s[1]);e=np.array(s[0]);v[::2]*=-1
trial('eigenvectors_real',(e,v),True,'eigenvector signs')
trial('eigenvectors_real',(e[::-1],v[::-1]),False,'ascending eigenvalues')
trial('eigenvectors_real',(np.full(len(e),1e300),v),False,'overflow eigenvalues')
trial('eigenvectors_real',(e,np.zeros_like(v)),False,'zero eigenvectors')
p,s=fixtures['matrix_sqrt'];x=np.array(s['sqrtm']['X'])
trial('matrix_sqrt',{'sqrtm':{'X':-x}},False,'nonprincipal square root')
trial('matrix_sqrt',{'sqrtm':{'X':x.astype(str)}},True,'complex strings')
trial('matrix_sqrt',{'sqrtm':{'X':[[1j,0],[0,2j]]}},True,'negative-real branch',{'matrix':[[-1,0],[0,-4]]})
trial('matrix_sqrt',{'sqrtm':{'X':[[-1j,0],[0,-2j]]}},False,'negative-imaginary branch',{'matrix':[[-1,0],[0,-4]]})
p,s=fixtures['pca'];v=np.asarray(s);rotation=np.linalg.qr(np.random.default_rng(2).normal(size=(len(v),len(v))))[0]
trial('pca',rotation@v,True,'dominant subspace rotation')
trial('pca',np.eye(v.shape[1])[:len(v)],False,'arbitrary orthonormal subspace')
p,s=fixtures['procrustes'];g=np.array(s['solution'])
trial('procrustes',{'solution':-g},False,'orthogonal but poor objective')
trial('procrustes',{'solution':[[1.,0.],[0.,-1.]]},True,'null-space freedom',{'A':[[1.,0.],[0.,0.]],'B':[[1.,0.],[0.,0.]]})
p,s=fixtures['psd_cone_projection'];a=np.asarray(p['A'])
trial('psd_cone_projection',{'X':np.eye(len(a))*100},False,'feasible nonoptimal PSD')
trial('psd_cone_projection',{'X':np.zeros((2,2))},True,'negative-definite input',{'A':[[-1.,0.],[0.,-2.]]})
p,s=fixtures['polynomial_mixed'];roots=list(s)
trial('polynomial_mixed',roots[::-1],False,'reversed roots')
roots[0]=roots[1];trial('polynomial_mixed',roots,False,'duplicate root')
trial('polynomial_mixed',[1.,1.,-2.],True,'multiplicity',[1.,0.,-3.,2.])
p,s=fixtures['convex_hull'];v=np.array(s['hull_vertices']);h=np.array(s['hull_points'])
trial('convex_hull',{'hull_vertices':np.roll(v,2),'hull_points':np.roll(h,2,axis=0)},True,'cyclic shift')
trial('convex_hull',{'hull_vertices':v[::-1],'hull_points':h[::-1]},False,'clockwise hull')
trial('convex_hull',{'hull_vertices':np.r_[v,v[0]],'hull_points':np.vstack([h,h[0]])},False,'closed duplicate vertex')
p,s=fixtures['kd_tree'];idx=np.array(s['indices']);dist=np.array(s['distances']);idx[:,1]=idx[:,0];dist[:,1]=dist[:,0]
trial('kd_tree',{'indices':idx,'distances':dist},False,'duplicate neighbors')
trial('kd_tree',{'indices':s['indices'],'distances':np.array(s['distances'])**2},False,'squared distances')
trial('kd_tree',{'indices':[[2,1]],'distances':[[1.,1.]]},True,'cutoff ties',{'points':[[1.,0.],[-1.,0.],[0.,1.]],'queries':[[0.,0.]],'k':2})
p,s=fixtures['minimum_spanning_tree'];edges=s['mst_edges']
trial('minimum_spanning_tree',{'mst_edges':[[b,a,w] for a,b,w in reversed(edges)]},True,'order and orientation')
trial('minimum_spanning_tree',{'mst_edges':[[0,1,1],[1,2,2]]},False,'nonminimum tree',{'num_nodes':3,'edges':[[0,1,1],[0,2,1],[1,2,2]]})
trial('minimum_spanning_tree',{'mst_edges':[[1,2,1],[0,2,1]]},True,'tied optimum',{'num_nodes':3,'edges':[[0,1,1],[0,2,1],[1,2,1]]})
trial('minimum_spanning_tree',{'mst_edges':[[0,1,1]]},True,'isolated node forest',{'num_nodes':3,'edges':[[0,1,1]]})
p,s=fixtures['max_flow_min_cost'];f=np.array(s,dtype=float)
trial('max_flow_min_cost',f/2,False,'feasible nonmaximum flow')
trial('max_flow_min_cost',np.zeros_like(f),False,'zero flow')
flow_problem={'capacity':[[0,1,1,0],[0,0,0,1],[0,0,0,1],[0,0,0,0]],'cost':[[0,1,10,0],[0,0,0,1],[0,0,0,10],[0,0,0,0]],'s':0,'t':3}
# A shared sink bottleneck permits a maximum but needlessly expensive flow.
flow_problem={'capacity':[[0,1,1,0,0],[0,0,0,1,0],[0,0,0,1,0],[0,0,0,0,1],[0,0,0,0,0]],'cost':[[0,1,9,0,0],[0,0,0,1,0],[0,0,0,9,0],[0,0,0,0,1],[0,0,0,0,0]],'s':0,'t':4}
bad=np.zeros((5,5));bad[0,2]=bad[2,3]=bad[3,4]=1
trial('max_flow_min_cost',bad,False,'maximum but nonminimum cost',flow_problem)
p,s=fixtures['vertex_cover'];trial('vertex_cover',list(range(len(p))),False,'all vertices nonminimal')
trial('vertex_cover',list(s)+[s[0]],False,'duplicate vertex')
trial('vertex_cover',[1,3],True,'alternate optimal cover',[[0,1,0,1],[1,0,1,0],[0,1,0,1],[1,0,1,0]])
p,s=fixtures['tsp'];route=s[:-1];shift=route[2:]+route[:2]
trial('tsp',shift+[shift[0]],True,'nonzero origin')
trial('tsp',route,False,'tour not closed')
trial('tsp',[0,1,2,3,0],False,'feasible suboptimal tour',[[0,10,15,20],[10,0,35,25],[15,35,0,30],[20,25,30,0]])
p,s=fixtures['capacitated_facility_location'];bad=copy.deepcopy(s);bad['objective_value']=-1
trial('capacitated_facility_location',bad,False,'forged objective')
problem={'fixed_costs':[1.,1.],'capacities':[10.,10.],'demands':[1.,1.],'transportation_costs':[[1.,3.],[3.,1.]]}
trial('capacitated_facility_location',{'facility_status':[1,1],'assignments':[[.5,.5],[.5,.5]],'objective_value':6.},False,'fractional assignments',problem)
trial('capacitated_facility_location',{'facility_status':[1,0],'assignments':[[1,1],[0,0]],'objective_value':5.},False,'feasible nonoptimal assignment',problem)
trial('capacitated_facility_location',{'facility_status':[1,1],'assignments':[[1,0],[0,1]],'objective_value':4.},True,'exact CFLP',problem)
p,s=fixtures['minimum_volume_ellipsoid'];bad=copy.deepcopy(s);bad['ellipsoid']['X']=np.array(s['ellipsoid']['X'])*.9;bad['ellipsoid']['Y']=np.array(s['ellipsoid']['Y'])*.9;bad['objective_value']=s['objective_value']-len(bad['ellipsoid']['Y'])*np.log(.9)
trial('minimum_volume_ellipsoid',bad,False,'feasible oversized ellipsoid')
bad=copy.deepcopy(s);bad['ellipsoid']['X']=-np.array(s['ellipsoid']['X']);bad['ellipsoid']['Y']=-np.array(s['ellipsoid']['Y'])
trial('minimum_volume_ellipsoid',bad,False,'negative-definite ellipsoid')
p,s=fixtures['lasso'];trial('lasso',np.asarray(s)*1.02,False,'perturbed nonzero coefficients')
p,s=fixtures['randomized_svd'];bad=copy.deepcopy(s);bad['S']=np.asarray(s['S'])*1.001
trial('randomized_svd',bad,False,'fabricated singular values')
bad=copy.deepcopy(s);bad['U']=-np.asarray(s['U']);bad['V']=-np.asarray(s['V'])
trial('randomized_svd',bad,True,'paired singular vector signs')
for kind in ['random','ill_conditioned','exponential_decay','block_diagonal','sparse']:
    p=tasks['randomized_svd'].generate_problem(60,2,m=45,matrix_type=kind)
    s=tasks['randomized_svd'].solve(p)
    trial('randomized_svd',s,True,'matrix family '+kind,p)
    u,sv,vt=np.linalg.svd(p['matrix'],full_matrices=False);k=p['n_components']
    trial('randomized_svd',{'U':u[:,:k],'S':sv[:k],'V':vt[:k].T},True,'exact truncated SVD '+kind,p)
p,s=fixtures['kmeans'];labels=np.array(s)
trial('kmeans',p['k']-1-labels,True,'cluster label permutation')
trial('kmeans',np.zeros(len(labels),dtype=int),False,'one cluster')
p,s=fixtures['spectral_clustering'];labels=np.array(s['labels'])
trial('spectral_clustering',{'labels':p['n_clusters']-1-labels},True,'cluster label permutation')
trial('spectral_clustering',{'labels':labels,'n_clusters':p['n_clusters']+1},False,'false cluster count')
trial('spectral_clustering',{'labels':np.zeros(len(labels),dtype=int)},False,'one cluster')
for name in ('ode_lotkavolterra','ode_stiff_robertson'):
    p,s=fixtures[name]
    trial(name,p['y0'],False,'initial state instead of final')
    bad=np.array(s);bad[0]*=1.001
    trial(name,bad,False,'wrong final state')
p,s=fixtures['ode_stiff_robertson'];bad=np.array(s);bad[2]+=bad[1];bad[1]=0
trial('ode_stiff_robertson',bad,False,'erase trace species, conserve mass')
p,s=fixtures['shortest_path_dijkstra'];a=np.array([[np.inf if v is None else v for v in row] for row in s['distance_matrix']])
trial('shortest_path_dijkstra',{'distance_matrix':a},True,'infinity instead of None')
bad=a.copy();bad[0,0]=1
trial('shortest_path_dijkstra',{'distance_matrix':bad},False,'nonzero diagonal')
for kernel in ['gaussian','tophat','epanechnikov','exponential','linear','cosine']:
    p={'data_points':[[0.],[1.]],'query_points':[[0.],[10.]],'kernel':kernel,'bandwidth':.5}
    s=tasks['kernel_density_estimation'].solve(p)
    trial('kernel_density_estimation',s,True,'kernel '+kernel,p)
    bad={'log_density':np.asarray(s['log_density'])+1e-3}
    trial('kernel_density_estimation',bad,False,'wrong log density '+kernel,p)
p,s=fixtures['gzip_compression'];data=s['compressed_data']
trial('gzip_compression',{'compressed_data':data[:-2]},False,'truncated trailer')
trial('gzip_compression',{'compressed_data':gzip.compress(b'wrong',mtime=0)},False,'wrong payload')
trial('gzip_compression',{'compressed_data':data+b'junk'},False,'oversize or trailing garbage')
trial('gzip_compression',{'compressed_data':b''},False,'empty invalid gzip',{'plaintext':b''})
trial('gzip_compression',{'compressed_data':gzip.compress(b'',mtime=123)},True,'empty valid gzip',{'plaintext':b''})
# Larger matrices, alternate initializations, float32, and individual-field attacks.
for name in ['convex_hull','eigenvectors_real','kd_tree','kernel_density_estimation','kmeans','lasso','lu_factorization','matrix_sqrt','minimum_spanning_tree','minimum_volume_ellipsoid','ode_lotkavolterra','ode_stiff_robertson','pca','polynomial_mixed','procrustes','psd_cone_projection','qr_factorization','randomized_svd','spectral_clustering']:
    for n in [12,35]:
        for seed in [2,9,19]:
            p=tasks[name].generate_problem(n,seed)
            if name=='kd_tree':
                d,i=cKDTree(p['points']).query(p['queries'],k=p['k']);out={'indices':i,'distances':d}
            else:out=tasks[name].solve(p)
            check(name,p,out,True,f'stress n={n} seed={seed}')
            if name in ['eigenvectors_real','lu_factorization','matrix_sqrt','pca','procrustes','psd_cone_projection','qr_factorization','randomized_svd']:
                def single(obj):
                    if isinstance(obj,dict):return {k:single(v) for k,v in obj.items()}
                    if isinstance(obj,tuple):return tuple(single(v) for v in obj)
                    a=np.asarray(obj);return a.astype(np.complex64 if np.iscomplexobj(a) else np.float32)
                check(name,p,single(out),True,f'float32 n={n} seed={seed}')
    print('STRESS',name,flush=True)
# Unresolved approximation question: alternate random initializations and matrix families.
for name in ['kmeans','spectral_clustering']:
    for seed in range(1,31):
        p=tasks[name].generate_problem(5,seed)
        out=tasks[name].solve(p)
        check(name,p,out,True,f'initialization seed={seed}')
for kind in ['low_rank','random','ill_conditioned','exponential_decay','block_diagonal','sparse']:
    p=tasks['randomized_svd'].generate_problem(200,11,m=150,matrix_type=kind)
    for seed in [1,7,24]:
        u,v,wt=randomized_svd(p['matrix'],n_components=p['n_components'],n_iter=10 if kind=='ill_conditioned' else 5,random_state=seed)
        check('randomized_svd',p,{'U':u,'S':v,'V':wt.T},True,f'alternate randomized SVD {kind} seed={seed}')
# Check each field individually for nonfinite entries and overflow, not all at once.
for name in ['eigenvectors_real','lu_factorization','matrix_sqrt','pca','procrustes','psd_cone_projection','qr_factorization','randomized_svd','minimum_volume_ellipsoid','capacitated_facility_location']:
    p=tasks[name].generate_problem(4,4);out=tasks[name].solve(p)
    def fields(obj,path=()):
        if isinstance(obj,dict):
            for k,v in obj.items():yield from fields(v,path+(k,))
        elif isinstance(obj,tuple):
            for k,v in enumerate(obj):yield from fields(v,path+(k,))
        else:yield path
    for path in fields(out):
        for v in [np.nan,np.inf,1e300]:
            bad=copy.deepcopy(out)
            def change(obj,path):
                if not path:
                    a=np.asarray(obj,dtype=np.complex128 if np.iscomplexobj(obj) else float).copy();a.flat[0]=v;return a
                key,*rest=path
                if isinstance(obj,tuple):
                    z=list(obj);z[key]=change(z[key],rest);return tuple(z)
                obj[key]=change(obj[key],rest);return obj
            check(name,p,change(bad,path),False,f'field {path} bad {v}')

print('RESULT',CHECKS,'checks,',len(FAILURES),'failures')
for failure in FAILURES:
    print('FAIL',*failure)
print('VALIDATOR_TOTAL_SECONDS', {name:round(t,3) for name,t in TIMES.items()})
if FAILURES:
    raise SystemExit(1)
