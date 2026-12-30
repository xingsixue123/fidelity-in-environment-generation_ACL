#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if(argc < 3){ cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    long long n;
    if(!(fin >> n) || n < 1){ cout << "POINTS 0\n"; return 0; }

    long long m;
    if(!(fout >> m) || m < 0){ cout << "POINTS 0\n"; return 0; }
    if(m > n || m > 10000000LL){ cout << "POINTS 0\n"; return 0; }
    // minimum size required by the statement
    long long req = 0;
    while((__int128)(req+1)*(req+1) <= (__int128)n/2) ++req;

    vector<int> a(m);
    for(long long i=0;i<m;i++){
        long long x;
        if(!(fout >> x) || x < 1 || x > n){ cout << "POINTS 0\n"; return 0; }
        a[i] = (int)x;
    }
    // no extra tokens
    string extra;
    if(fout >> extra){ cout << "POINTS 0\n"; return 0; }

    if(m < req){ cout << "POINTS 0\n"; return 0; }

    vector<char> seen((size_t)n+1, 0);
    for(long long i=0;i<m;i++){
        if(seen[a[i]]){ cout << "POINTS 0\n"; return 0; }
        seen[a[i]] = 1;
    }

    long long pairs = m*(m-1)/2;
    int bits = 0;
    { long long t=n; while(t>0){ bits++; t>>=1; } }
    if(bits < 1) bits = 1;
    __int128 maxxor = ((__int128)1) << bits;
    if((__int128)pairs > maxxor){ cout << "POINTS 0\n"; return 0; }

    vector<uint32_t> xs;
    xs.reserve((size_t)pairs);
    for(long long i=0;i<m;i++)
        for(long long j=i+1;j<m;j++)
            xs.push_back((uint32_t)(a[i]^a[j]));
    sort(xs.begin(), xs.end());
    for(size_t i=1;i<xs.size();i++)
        if(xs[i]==xs[i-1]){ cout << "POINTS 0\n"; return 0; }

    long long R = 0;
    if(argc >= 4){
        ifstream fr(argv[3]);
        fr >> R;
    }
    if(R <= 0){ cout << "POINTS 0\n"; return 0; }

    long double x = (long double)m, r = (long double)R;
    long double L = 60.0L * x / r;
    long double P;
    if(L <= 60.0L) P = max((long double)0.0L, L);
    else {
        long double ratio = x / r;
        P = min((long double)100.0L, 60.0L + logl(ratio));
    }
    if(!isfinite((double)P)) P = 0;
    if(P < 0) P = 0; if(P > 100) P = 100;
    cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
