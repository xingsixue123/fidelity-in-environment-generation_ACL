#include <bits/stdc++.h>
using namespace std;

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n;
    if(!(in>>n) || n<1){ printf("POINTS 0\n"); return 0; }
    ifstream out(argv[2]);
    long long m;
    if(!(out>>m) || m<0){ printf("POINTS 0\n"); return 0; }
    long long required = (long long)floor(sqrt((long double)n/2.0L));
    // universe bound for XOR values
    unsigned long long U=1;
    while((long long)U <= n) U <<= 1; // 2^bits, n < U
    // maximum possible m with m(m-1)/2 <= U-1 (nonzero XOR values) and m<=n
    long long maxm = n;
    // solve m(m-1)/2 <= U-1
    long double disc = 1.0L + 8.0L*((long double)U-1.0L);
    long long byp = (long long)floor((1.0L+sqrtl(disc))/2.0L)+1;
    while(byp>0 && byp*(byp-1)/2 > (long long)(U-1)) byp--;
    maxm = min(maxm, byp);
    if(m > maxm){ printf("POINTS 0\n"); return 0; }
    vector<char> present(n+1,0);
    vector<long long> a(m);
    for(long long i=0;i<m;i++){
        long long x;
        if(!(out>>x)){ printf("POINTS 0\n"); return 0; }
        if(x<1||x>n){ printf("POINTS 0\n"); return 0; }
        if(present[x]){ printf("POINTS 0\n"); return 0; }
        present[x]=1; a[i]=x;
    }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    if(m < required){ printf("POINTS 0\n"); return 0; }
    // pairwise XOR distinct
    vector<unsigned char> seen(U,0);
    for(long long i=0;i<m;i++){
        for(long long j=i+1;j<m;j++){
            unsigned long long v = (unsigned long long)(a[i]^a[j]);
            if(v>=U || seen[v]){ printf("POINTS 0\n"); return 0; }
            seen[v]=1;
        }
    }
    long double X=m, R=required;
    double P;
    if(R<=0){
        P = (X>0? 100.0 : 0.0);
    } else {
        long double L = 60.0L*X/R;
        if(L<=60.0L) P=(double)L;
        else { long double r=X/R; long double val=60.0L+logl(r); if(val>100.0L)val=100.0L; P=(double)val; }
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
