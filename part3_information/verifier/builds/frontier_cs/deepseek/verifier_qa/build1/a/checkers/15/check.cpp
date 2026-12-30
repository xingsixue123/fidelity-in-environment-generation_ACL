#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data; size_t pos=0; bool ok=true;
    explicit Scanner(const string& path, size_t cap = 64u*1024*1024) {
        FILE* f = fopen(path.c_str(), "rb");
        if (!f) { ok=false; return; }
        fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
        if (sz < 0) { fclose(f); ok=false; return; }
        if ((size_t)sz > cap) sz = (long)cap;
        data.resize((size_t)sz);
        size_t rd = fread(data.data(), 1, (size_t)sz, f);
        data.resize(rd); fclose(f);
    }
    bool eof() { skip(); return pos>=data.size(); }
    void skip(){ while(pos<data.size() && isspace((unsigned char)data[pos])) pos++; }
    bool nextInt(long long &v){
        skip();
        if(pos>=data.size()) return false;
        size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){ if(data[i]=='-') sign=-1; i++; }
        if(i>=data.size() || !isdigit((unsigned char)data[i])) return false;
        long long x=0;
        while(i<data.size() && isdigit((unsigned char)data[i])){
            if (x > (LLONG_MAX-9)/10) return false;
            x=x*10+(data[i]-'0'); i++;
        }
        v=sign*x; pos=i; return true;
    }
};

static double score_for(long long x, long long n){
    if (x == 0) return 100.0;
    double nn = (double)n;
    double B = 2.0*nn + 1.0; // a
    double L = 60.0 * max(0.0, (4.0*nn - (double)x) / (2.0*nn - 1.0));
    double P;
    if (L <= 60.0) P = L;
    else {
        double r = B / (double)x;
        P = 60.0 + log(r);
        if (P > 100.0) P = 100.0;
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    return P;
}

int main(int argc, char** argv){
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    try {
        Scanner in(argv[1]), out(argv[2]);
        long long n;
        if (!in.nextInt(n) || n < 3 || n > 1000) { printf("POINTS 0\n"); return 0; }
        vector<int> p(n), target(n);
        for (long long i=0;i<n;i++){ long long v; if(!in.nextInt(v) || v<1 || v>n){ printf("POINTS 0\n"); return 0;} p[i]=(int)v; }
        // Determine target permutation.
        if (n == 3) {
            target = p;
            vector<int> rev(p.rbegin(), p.rend());
            if (lexicographical_compare(rev.begin(), rev.end(), target.begin(), target.end())) target = rev;
        } else {
            for (int i=0;i<n;i++) target[i]=i+1;
        }
        long long m;
        if (!out.nextInt(m) || m < 0) { printf("POINTS 0\n"); return 0; }
        if (m > 4*n) { printf("POINTS 0\n"); return 0; }
        vector<int> cur = p;
        for (long long t=0;t<m;t++){
            long long x,y;
            if (!out.nextInt(x) || !out.nextInt(y)) { printf("POINTS 0\n"); return 0; }
            if (x <= 0 || y <= 0 || x+y >= n) { printf("POINTS 0\n"); return 0; }
            if (x > n || y > n) { printf("POINTS 0\n"); return 0; }
            int xa=(int)x, ya=(int)y;
            vector<int> nxt;
            nxt.reserve(n);
            // [Suffix | Middle | Prefix]
            for (int i=n-ya;i<n;i++) nxt.push_back(cur[i]);
            for (int i=xa;i<n-ya;i++) nxt.push_back(cur[i]);
            for (int i=0;i<xa;i++) nxt.push_back(cur[i]);
            cur.swap(nxt);
        }
        if (!out.eof()) { printf("POINTS 0\n"); return 0; }
        if (cur != target) { printf("POINTS 0\n"); return 0; }
        double P = score_for(m, n);
        printf("POINTS %.6f\n", P);
    } catch (...) {
        printf("POINTS 0\n");
    }
    return 0;
}
