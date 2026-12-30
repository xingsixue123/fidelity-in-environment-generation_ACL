#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE *f;
    bool integer(int &x) {
        long long v = 0;
        int c;
        do { c = fgetc(f); if (c == EOF) return false; } while (isspace(c));
        if (!isdigit(c)) return false;
        do {
            if (v > 1000000000LL) return false;
            v = v*10 + c-'0';
            c = fgetc(f);
        } while (isdigit(c));
        if (c != EOF && !isspace(c)) return false;
        x = int(v);
        return true;
    }
    bool done() {
        int c;
        do c = fgetc(f); while (c != EOF && isspace(c));
        return c == EOF;
    }
};

int main(int argc, char **argv) {
    auto fail = [] { puts("POINTS 0"); return 0; };
    if (argc < 3) return fail();
    ifstream in(argv[1]);
    int n,q;
    if (!(in >> n >> q)) return fail();
    vector<int> a(n+1), left(q), right(q);
    vector<uint64_t> randomValue(n+1), prefix(n+1);
    for (int i = 1; i <= n; ++i) {
        in >> a[i];
        uint64_t z = uint64_t(a[i]) + 0x9e3779b97f4a7c15ULL;
        z = (z^(z>>30))*0xbf58476d1ce4e5b9ULL;
        z = (z^(z>>27))*0x94d049bb133111ebULL;
        randomValue[a[i]] = (z^(z>>31)) | 1;
        prefix[i] = prefix[i-1] + randomValue[a[i]];
    }
    for (int i = 0; i < q; ++i) in >> left[i] >> right[i];
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    Reader out{f};
    int count;
    if (!out.integer(count) || count < n || count > 2200000) { fclose(f); return fail(); }
    vector<int> mn(count+1), mx(count+1), sz(count+1), childU(count+1), childV(count+1);
    vector<uint64_t> hash(count+1);
    for (int i = 1; i <= n; ++i) mn[i]=mx[i]=a[i], sz[i]=1, hash[i]=randomValue[a[i]];
    for (int id = n+1; id <= count; ++id) {
        int u,v;
        if (!out.integer(u) || !out.integer(v) || u < 1 || v < 1 || u >= id || v >= id || mx[u] >= mn[v]) {
            fclose(f); return fail();
        }
        childU[id]=u; childV[id]=v;
        mn[id]=mn[u]; mx[id]=mx[v]; sz[id]=sz[u]+sz[v]; hash[id]=hash[u]+hash[v];
    }
    vector<int> answer(q);
    for (int &id : answer) if (!out.integer(id) || id < 1 || id > count) { fclose(f); return fail(); }
    if (!out.done()) { fclose(f); return fail(); }
    fclose(f);
    vector<int> marked(n+1), stack;
    for (int qi = 0; qi < q; ++qi) {
        int id=answer[qi], l=left[qi], r=right[qi], wantedSize=r-l+1;
        uint64_t wantedHash=prefix[r]-prefix[l-1];
        // Initial set IDs refer to positions in the input permutation.
        if (id <= n) {
            if (l != r || id < l || id > r) return fail();
            continue;
        }
        if (sz[id] != wantedSize || hash[id] != wantedHash) return fail();
        int wantedMin=n+1, wantedMax=0;
        for (int p = l; p <= r; ++p) {
            marked[a[p]]=qi+1;
            wantedMin=min(wantedMin,a[p]); wantedMax=max(wantedMax,a[p]);
        }
        if (mn[id] != wantedMin || mx[id] != wantedMax) return fail();
        stack.clear(); stack.push_back(id);
        int leaves=0;
        while (!stack.empty()) {
            int at=stack.back(); stack.pop_back();
            if (at <= n) {
                if (marked[a[at]] != qi+1) return fail();
                ++leaves;
            } else {
                stack.push_back(childU[at]); stack.push_back(childV[at]);
            }
        }
        if (leaves != wantedSize) return fail();
    }
    double low=100.0*(1.0-double(count)/2200000.0);
    double points=low<=60?max(0.0,low):min(100.0,60+log(880000.0/count));
    printf("POINTS %.10f\n",points);
}
