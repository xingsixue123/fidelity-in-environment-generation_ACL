#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv){
    if(argc < 3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n=0,m=0;
    if(!(in>>n>>m)){ printf("POINTS 0\n"); return 0; }
    if(n<=0||m<=0||n*m>100000LL){ printf("POINTS 0\n"); return 0; }
    // read contestant output
    ifstream out(argv[2]);
    long long k;
    if(!(out>>k)){ printf("POINTS 0\n"); return 0; }
    if(k<0 || k>n*m){ printf("POINTS 0\n"); return 0; }
    vector<pair<long long,long long>> pts;
    pts.reserve((size_t)k);
    for(long long i=0;i<k;i++){
        long long r,c;
        if(!(out>>r>>c)){ printf("POINTS 0\n"); return 0; }
        if(r<1||r>n||c<1||c>m){ printf("POINTS 0\n"); return 0; }
        pts.push_back({r-1,c-1});
    }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    // distinct
    vector<long long> enc;
    enc.reserve(pts.size());
    for(auto &p: pts) enc.push_back(p.first*m + p.second);
    sort(enc.begin(),enc.end());
    for(size_t i=1;i<enc.size();i++) if(enc[i]==enc[i-1]){ printf("POINTS 0\n"); return 0; }
    // rows as bitsets
    int W=(int)((m+63)/64);
    vector<int> cnt(n,0);
    for(auto &p: pts) cnt[p.first]++;
    vector<int> active;
    vector<vector<unsigned long long>> bits;
    vector<int> bidx(n,-1);
    for(long long i=0;i<n;i++) if(cnt[i]>=2){ bidx[i]=(int)active.size(); active.push_back((int)i); }
    bits.assign(active.size(), vector<unsigned long long>(W,0));
    for(auto &p: pts){
        int bi=bidx[p.first];
        if(bi>=0){ int c=(int)p.second; bits[bi][c>>6] |= 1ULL<<(c&63); }
    }
    for(size_t ii=0; ii<active.size(); ii++){
        for(size_t jj=ii+1; jj<active.size(); jj++){
            int common=0;
            for(int w=0; w<W; w++){
                unsigned long long x = bits[ii][w] & bits[jj][w];
                if(x){
                    common += __builtin_popcountll(x);
                    if(common>=2) break;
                }
            }
            if(common>=2){ printf("POINTS 0\n"); return 0; }
        }
    }
    long double N=n,M=m;
    long double t1 = N*sqrtl(M) + M;
    long double t2 = M*sqrtl(N) + N;
    long double t3 = N*M;
    long double u = min({t1,t2,t3});
    long long U = (long long)floorl(u);
    if(U<=0){ printf("POINTS 0\n"); return 0; }
    long double a = 0.9L * (long double)U;
    long double Lscore = 100.0L * min((long double)1.0L, max((long double)0.0L, (long double)k/(1.5L*(long double)U)));
    long double P;
    if(Lscore <= 60.0L){
        P = Lscore;
    } else {
        long double r = (long double)k / a;
        P = 60.0L + logl(r);
        if(P>100.0L) P=100.0L;
    }
    if(P<0) P=0;
    if(P>100) P=100;
    printf("POINTS %.12Lf\n", P);
    return 0;
}
