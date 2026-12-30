#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data; size_t pos=0;
    bool ok=true;
    Scanner()=default;
    static Scanner fromFile(const string& path, size_t cap){
        Scanner s; ifstream f(path, ios::binary);
        if(!f){ s.ok=false; return s; }
        f.seekg(0, ios::end); size_t sz=(size_t)f.tellg(); f.seekg(0, ios::beg);
        if(sz>cap){ s.ok=false; return s; }
        s.data.resize(sz); f.read(&s.data[0], sz);
        if(!f && sz) s.ok=false;
        return s;
    }
    bool hasNext(){
        while(pos<data.size() && isspace((unsigned char)data[pos])) pos++;
        return pos<data.size();
    }
    string next(){
        if(!hasNext()){ ok=false; return ""; }
        size_t st=pos;
        while(pos<data.size() && !isspace((unsigned char)data[pos])) pos++;
        return data.substr(st,pos-st);
    }
    bool nextInt(long long &v){
        if(!hasNext()) return false;
        size_t st=pos; bool neg=false;
        if(data[pos]=='+'||data[pos]=='-'){ neg=(data[pos]=='-'); pos++; }
        if(pos>=data.size() || !isdigit((unsigned char)data[pos])){ ok=false; return false; }
        long long x=0;
        while(pos<data.size() && isdigit((unsigned char)data[pos])){
            if(x > (LLONG_MAX-9)/10){ ok=false; return false; }
            x=x*10+(data[pos]-'0'); pos++;
        }
        v=neg?-x:x; (void)st; return true;
    }
};

static inline double clamp01_100(double p){
    if(!isfinite(p)) return 0.0;
    if(p<0) return 0.0;
    if(p>100) return 100.0;
    return p;
}
// lower-band/log scoring used by many: objective x (positive handled by caller), ref a
static inline double scoreMinUpper(double x, double a){
    if(x==0) return 100.0;
    if(!(a>0)) return 0.0;
    double r=a/x;
    double P=60.0+log(r);
    return clamp01_100(P);
}

int main(int argc, char** argv){
    if(argc<4){ printf("POINTS 0\n"); return 0; }
    Scanner in=Scanner::fromFile(argv[1], 64ull<<20);
    Scanner out=Scanner::fromFile(argv[2], 8ull<<20);
    if(!in.ok || !out.ok){ printf("POINTS 0\n"); return 0; }
    long long n;
    if(!in.nextInt(n) || n<3){ printf("POINTS 0\n"); return 0; }
    vector<long long> p(n);
    for(long long i=0;i<n;i++) if(!in.nextInt(p[i])){ printf("POINTS 0\n"); return 0; }
    long long m;
    if(!out.nextInt(m) || m<0 || m>4*n){ printf("POINTS 0\n"); return 0; }
    vector<long long> cur=p;
    bool valid=true;
    for(long long t=0;t<m && valid;t++){
        long long x,y;
        if(!out.nextInt(x) || !out.nextInt(y)){ valid=false; break; }
        if(x<=0 || y<=0 || x+y>=n){ valid=false; break; }
        // [P|M|S] -> [S|M|P]
        vector<long long> nxt; nxt.reserve(n);
        for(long long i=n-y;i<n;i++) nxt.push_back(cur[i]);
        for(long long i=x;i<n-y;i++) nxt.push_back(cur[i]);
        for(long long i=0;i<x;i++) nxt.push_back(cur[i]);
        cur.swap(nxt);
    }
    if(valid){
        // Any non-whitespace token after the answer makes it invalid.
        if(out.hasNext()) valid=false;
    }
    vector<long long> target(n);
    if(n>=4){
        for(long long i=0;i<n;i++) target[i]=i+1;
    } else { // n == 3
        vector<long long> rev=p; reverse(rev.begin(), rev.end());
        target = min(p, rev);
    }
    if(valid && cur!=target) valid=false;
    if(!valid){ printf("POINTS 0\n"); return 0; }
    double P;
    if(m==0){ P=100.0; }
    else {
        double a=(double)(2*n+1);
        double L=60.0*max(0.0, ((double)(4*n)-(double)m)/((double)(2*n)-1.0));
        if(L<=60.0) P=max(0.0,L);
        else P=min(100.0, 60.0+log(a/(double)m));
    }
    P=clamp01_100(P);
    printf("POINTS %.10f\n", P);
    return 0;
}
