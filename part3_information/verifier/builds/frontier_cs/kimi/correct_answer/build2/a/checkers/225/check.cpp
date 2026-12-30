#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

static uint64_t mix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x = (x^(x>>27))*0x94d049bb133111ebULL;
    return x^(x>>31);
}
struct SetInfo {
    int minimum,maximum,size;
    uint64_t hash1,hash2;
};

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    struct stat st;
    if (stat(argv[2],&st) != 0 || st.st_size > 134217728) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int n,q;
    if (!(in >> n >> q)) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n+1);
    vector<uint64_t> weight1(n+1),weight2(n+1),prefix1(n+1),prefix2(n+1);
    for (int i = 1; i <= n; ++i) {
        in >> a[i];
        weight1[i] = mix64(i);
        weight2[i] = mix64(i+0x123456789abcdef0ULL);
    }
    for (int i = 1; i <= n; ++i) {
        prefix1[i] = prefix1[i-1]+weight1[a[i]];
        prefix2[i] = prefix2[i-1]+weight2[a[i]];
    }
    vector<pair<int,int>> requirements(q);
    for (auto &v : requirements) in >> v.first >> v.second;

    ifstream out(argv[2]);
    ios::sync_with_stdio(false);
    out.tie(nullptr);
    long long count;
    if (!(out >> count) || count < n || count > 2200000) { cout << "POINTS 0\n"; return 0; }
    vector<SetInfo> sets;
    sets.reserve(count);
    for (int i = 1; i <= n; ++i) sets.push_back({a[i],a[i],1,weight1[a[i]],weight2[a[i]]});
    for (long long id = n+1; id <= count; ++id) {
        long long u,v;
        if (!(out >> u >> v) || u < 1 || v < 1 || u >= id || v >= id) { cout << "POINTS 0\n"; return 0; }
        const auto &left = sets[u-1], &right = sets[v-1];
        if (left.maximum >= right.minimum) { cout << "POINTS 0\n"; return 0; }
        sets.push_back({left.minimum,right.maximum,left.size+right.size,
                        left.hash1+right.hash1,left.hash2+right.hash2});
    }
    for (auto [l,r] : requirements) {
        long long id;
        if (!(out >> id) || id < 1 || id > count) { cout << "POINTS 0\n"; return 0; }
        const auto &s = sets[id-1];
        if (s.size != r-l+1 || s.hash1 != prefix1[r]-prefix1[l-1] || s.hash2 != prefix2[r]-prefix2[l-1]) {
            cout << "POINTS 0\n"; return 0;
        }
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    double low = 100.0*(1.0-double(count)/2200000.0);
    double points = low <= 60 ? max(0.0,low) : min(100.0,60.0+log(880000.0/count));
    cout << setprecision(12) << "POINTS " << points << '\n';
}
