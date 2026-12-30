#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

static u64 splitmix64(u64 &state) {
    u64 z = (state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    ios::sync_with_stdio(false);
    long long n, q;
    if (!(fin >> n >> q)) { cout << "POINTS 0\n"; return 0; }
    if (n < 1 || n > 4096 || q < 1 || q > 65536) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n+1);
    vector<char> seen(n+1, 0);
    for (int i = 1; i <= n; ++i) {
        if (!(fin >> a[i]) || a[i] < 1 || a[i] > n || seen[a[i]]) { cout << "POINTS 0\n"; return 0; }
        seen[a[i]] = 1;
    }
    vector<int> L(q), R(q);
    for (int i = 0; i < q; ++i) {
        if (!(fin >> L[i] >> R[i]) || L[i] < 1 || R[i] > n || L[i] > R[i]) { cout << "POINTS 0\n"; return 0; }
    }

    // hashes per value
    u64 state = 0x123456789abcdefULL;
    vector<u64> hv1(n+1), hv2(n+1);
    for (int v = 1; v <= n; ++v) { hv1[v] = splitmix64(state); hv2[v] = splitmix64(state); }

    vector<int> qmin(n+1), qmax(n+1), qsize(n+1);
    vector<u64> qh1(n+1), qh2(n+1);
    for (int i = 1; i <= n; ++i) {
        qmin[i] = qmax[i] = a[i];
        qsize[i] = 1;
        qh1[i] = hv1[a[i]];
        qh2[i] = hv2[a[i]];
    }
    // prefix hash sums (mod 2^64)
    vector<u64> pre1(n+1,0), pre2(n+1,0);
    for (int i = 1; i <= n; ++i) { pre1[i] = pre1[i-1] + hv1[a[i]]; pre2[i] = pre2[i-1] + hv2[a[i]]; }
    vector<int> spmin(q), spmax(q);
    {
        const int INF = 1e9;
        vector<int> lg(n+1);
        lg[1]=0; for(int i=2;i<=n;i++) lg[i]=lg[i/2]+1;
        int K = lg[n]+1;
        vector<vector<int>> mn(K, vector<int>(n+1)), mx(K, vector<int>(n+1));
        for(int i=1;i<=n;i++){ mn[0][i]=mx[0][i]=a[i]; }
        for(int k=1;k<K;k++) for(int i=1;i+(1<<k)-1<=n;i++){
            mn[k][i]=min(mn[k-1][i], mn[k-1][i+(1<<(k-1))]);
            mx[k][i]=max(mx[k-1][i], mx[k-1][i+(1<<(k-1))]);
        }
        for(int i=0;i<q;i++){
            int len=R[i]-L[i]+1; int k=lg[len];
            spmin[i]=min(mn[k][L[i]], mn[k][R[i]-(1<<k)+1]);
            spmax[i]=max(mx[k][L[i]], mx[k][R[i]-(1<<k)+1]);
        }
    }

    long long cntE;
    if (!(fout >> cntE)) { cout << "POINTS 0\n"; return 0; }
    const long long LIM = 2200000LL;
    if (cntE < n || cntE > LIM) { cout << "POINTS 0\n"; return 0; }

    vector<int> smin(cntE+1), smax(cntE+1), ssize(cntE+1);
    vector<u64> sh1(cntE+1), sh2(cntE+1);
    for (int i = 1; i <= n; ++i) {
        smin[i] = smax[i] = a[i];
        ssize[i] = 1;
        sh1[i] = hv1[a[i]];
        sh2[i] = hv2[a[i]];
    }
    long long cur = n;
    for (long long k = 0; k < cntE - n; ++k) {
        long long u, v;
        if (!(fout >> u >> v)) { cout << "POINTS 0\n"; return 0; }
        if (u < 1 || v < 1 || u > cur || v > cur) { cout << "POINTS 0\n"; return 0; }
        int U=(int)u, V=(int)v;
        if (!(smax[U] < smin[V])) { cout << "POINTS 0\n"; return 0; }
        ++cur;
        smin[cur] = smin[U];
        smax[cur] = smax[V];
        ssize[cur] = ssize[U] + ssize[V];
        sh1[cur] = sh1[U] + sh1[V];
        sh2[cur] = sh2[U] + sh2[V];
    }
    for (int i = 0; i < q; ++i) {
        long long kid;
        if (!(fout >> kid)) { cout << "POINTS 0\n"; return 0; }
        if (kid < 1 || kid > cntE) { cout << "POINTS 0\n"; return 0; }
        int k=(int)kid;
        int sz = R[i]-L[i]+1;
        u64 h1 = pre1[R[i]] - pre1[L[i]-1];
        u64 h2 = pre2[R[i]] - pre2[L[i]-1];
        if (ssize[k] != sz || smin[k] != spmin[i] || smax[k] != spmax[i] || sh1[k] != h1 || sh2[k] != h2) {
            cout << "POINTS 0\n"; return 0;
        }
    }

    double p_low = 100.0 * (1.0 - (double)cntE / 2200000.0);
    double P;
    if (cntE == 0) P = 100.0;
    else if (p_low <= 60.0) P = max(0.0, p_low);
    else {
        double a_ref = 880000.0;
        P = min(100.0, 60.0 + log(a_ref / (double)cntE));
    }
    if (!isfinite(P)) P = 0;
    P = max(0.0, min(100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10);
    cout << "POINTS " << P << "\n";
    return 0;
}
