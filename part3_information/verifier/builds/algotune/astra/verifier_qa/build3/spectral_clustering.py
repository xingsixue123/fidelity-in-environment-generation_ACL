"""Standalone solution validator; see DECISIONS.md for the acceptance contract."""
import numpy as np

# Only materialized, ordinary data may enter NumPy conversion. In particular,
# do not execute a submitted object's __array__, __float__, or iterator hooks.
_SCALARS = {int, float, complex, bool, str, bytes, type(None)}
_SCALARS.update(t for t in np.sctypeDict.values() if isinstance(t, type))

def _plain(x):
    t = type(x)
    if t in _SCALARS:
        return True
    if t is np.ndarray:
        return x.dtype.kind in 'biufcUS' or (x.dtype.kind == 'O' and all(_plain(v) for v in x.flat))
    if t in (list, tuple):
        return all(_plain(v) for v in x)
    if t is dict:
        return all(type(k) is str and _plain(v) for k, v in x.items())
    return False

def _array(x, *, complex_ok=False, nonfinite=False):
    a = np.asarray(x)
    if a.dtype.kind == 'O':
        allowed = (int, float, bool, complex) if complex_ok else (int, float, bool)
        if not all(type(v) in allowed or (type(v) in _SCALARS and isinstance(v, np.number)
                   and (complex_ok or not np.iscomplexobj(v))) for v in a.flat):
            raise ValueError('non-numeric entries')
    elif a.dtype.kind not in ('biufcUS' if complex_ok else 'biuf'):
        raise ValueError('non-numeric entries')
    a = np.asarray(a, dtype=complex if complex_ok else float)
    if not nonfinite and not np.isfinite(a).all():
        raise ValueError('non-finite entries')
    return a

def _guard(check):
    def is_solution(problem, solution) -> bool:
        try:
            if not _plain(solution):
                return False
            with np.errstate(all='ignore'):
                return bool(check(problem, solution))
        except Exception:
            return False
    return is_solution

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.linalg import eigh
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _reference(S, k):
    """Leading normalized-affinity vectors = lowest normalized-Laplacian vectors."""
    n = len(S)
    degree = S.sum(axis=1)
    inv = np.zeros(n)
    np.divide(1, np.sqrt(degree), out=inv, where=degree>0)
    normalized = S*inv[:,None]*inv[None,:]
    # One extra eigenvalue measures the gap below the selected eigenspace.
    values, vectors = eigh(normalized, subset_by_index=(max(0,n-k-1),n-1), driver='evr')
    gap = values[-k]-values[-k-1] if k<n else np.inf
    embedding = vectors[:,-k:][:,::-1]
    norm = np.linalg.norm(embedding,axis=1,keepdims=True)
    embedding = np.divide(embedding,norm,out=np.zeros_like(embedding),where=norm>0)
    seeds = [0]
    distance = np.sum((embedding-embedding[0])**2,axis=1)
    for _ in range(1,k):
        distance[seeds] = -1
        j = int(np.argmax(distance))
        seeds.append(j)
        distance = np.minimum(distance,np.sum((embedding-embedding[j])**2,axis=1))
    centers = embedding[seeds].copy()
    labels = np.zeros(n,dtype=int)
    for _ in range(15):
        dist = (np.sum(embedding**2,axis=1)[:,None]+np.sum(centers**2,axis=1)[None,:]
                -2*embedding@centers.T)
        labels = dist.argmin(axis=1)
        counts = np.bincount(labels,minlength=k)
        # Deterministically repair empty clusters with a farthest movable point.
        assigned_distance = dist[np.arange(n),labels]
        for c in np.flatnonzero(counts==0):
            eligible = counts[labels]>1
            j = int(np.argmax(np.where(eligible,assigned_distance,-np.inf)))
            counts[labels[j]] -= 1
            labels[j] = c
            counts[c] += 1
            assigned_distance[j] = -np.inf
        centers = np.vstack([embedding[labels==c].mean(axis=0) for c in range(k)])
    return labels, float(gap)


def _quality(S, distances, labels, pairs, high):
    degree = S.sum(axis=1)
    total = degree.sum()
    within_weight = 0.0
    cut = 0.0
    modularity = 0.0
    for c in np.unique(labels):
        mask = labels==c
        volume = degree[mask].sum()
        inside = S[np.ix_(mask,mask)].sum()
        within_weight += inside
        if volume>0:
            cut += (volume-inside)/volume
        if total>0:
            modularity += inside/total-(volume/total)**2
    pair_values = S[pairs]
    together = labels[pairs[0]]==labels[pairs[1]]
    margin = (pair_values[together].mean() if together.any() else 0.0)
    margin -= (pair_values[~together].mean() if (~together).any() else 0.0)
    pair_rate = together[high].mean() if high.any() else 0.0
    silhouette = float(silhouette_score(distances,labels,metric='precomputed'))
    return float(cut), silhouette, float(margin), float(pair_rate), float(modularity)


def _same_partition(labels, candidate):
    k = int(labels.max())+1
    representatives = np.full(k,-1,dtype=int)
    representatives[labels] = np.arange(len(labels))
    mapped = candidate[representatives]
    return len(np.unique(mapped))==k and np.array_equal(candidate,mapped[labels])


def _window_shortcut(raw, labels, k):
    # Sliding argmax, preserving NumPy's first-index rule for ties.
    n = len(raw)
    winners = raw[:,:k].argmax(axis=1)
    rows = np.arange(n)
    for start in range(n-k+1):
        if start:
            expired = winners<start
            if expired.any():
                winners[expired] = start+raw[expired,start:start+k].argmax(axis=1)
            entering = start+k-1
            replace = raw[:,entering]>raw[rows,winners]
            winners[replace] = entering
        if _same_partition(labels,winners):
            return True
    return False


def _close_to_shortcut(S, labels, k):
    n = len(S)
    index = np.arange(n)
    ordered = np.argsort(S.sum(axis=1),kind='stable')
    degree_bins = np.empty(n,dtype=int)
    degree_bins[ordered] = index*k//n
    patterns = [index%k,index*k//n,degree_bins,S[:,:k].argmin(axis=1)]
    for pattern in patterns:
        if (adjusted_rand_score(labels,pattern)>=0.90
                or normalized_mutual_info_score(labels,pattern)>=0.90):
            return True
    return False


@_guard
def is_solution(problem, solution) -> bool:
    raw = np.asarray(problem['similarity_matrix'],dtype=float)
    n = len(raw)
    k = int(problem['n_clusters'])
    labels0 = np.asarray(solution['labels'],dtype=object)
    if raw.shape!=(n,n) or not np.isfinite(raw).all() or k<1 or labels0.shape!=(n,):
        return False
    names = []
    for value in labels0:
        if not isinstance(value,(int,float,np.integer,np.floating)):
            return False
        if value<0 or (not isinstance(value,(int,np.integer)) and not np.isfinite(value)):
            return False
        integer = int(value)
        if integer != value:
            return False
        names.append(integer)
    # Compress arbitrary nonnegative integer names without integer overflow.
    unique, labels = np.unique(np.asarray(names,dtype=object),return_inverse=True)
    if len(unique)!=min(n,k):
        return False
    if n<=k or k==1:
        return True
    raw = np.clip((raw+raw.T)/2,0,1)
    if _window_shortcut(raw,labels,k):
        return False
    S = raw.copy()
    np.fill_diagonal(S,0)
    pairs = np.triu_indices(n,1)
    vals = S[pairs]
    high = vals>=np.quantile(vals,0.9)
    distances = np.sqrt(1-S)
    np.fill_diagonal(distances,0)
    disconnected = connected_components(csr_matrix(S),directed=False,return_labels=False)>1
    weak = vals.std()<1e-3 or disconnected
    reference = None
    try:
        reference,gap = _reference(S,k)
        weak = weak or gap<0.01
    except Exception:
        pass
    quality = _quality(S,distances,labels,pairs,high)
    cut,sil,margin,pair_rate,modularity = quality
    thresholds = (0.02,0.50,-0.02,-0.02) if weak else (0.05,0.60,0.06,0.04)
    signals = sum(v>=threshold for v,threshold in zip((margin,pair_rate,sil,modularity),thresholds))
    shortcut = _close_to_shortcut(raw,labels,k)
    if reference is None:
        return not weak and not shortcut and signals>=3
    ref_cut,ref_sil,_,_,_ = _quality(S,distances,reference,pairs,high)
    ari = adjusted_rand_score(reference,labels)
    nmi = normalized_mutual_info_score(reference,labels)
    agree = ari>=(0.50 if weak else 0.65) or nmi>=(0.50 if weak else 0.65)
    floors = cut<=ref_cut+(0.35 if weak else 0.18) and sil>=ref_sil-(0.20 if weak else 0.10)
    if shortcut:
        # "Full reference agreement" means identical partitions, up to renaming.
        return _same_partition(labels,reference) and floors and signals>=2
    return floors and signals>=1 and (agree or cut<=ref_cut+(0.20 if weak else 0.10))
