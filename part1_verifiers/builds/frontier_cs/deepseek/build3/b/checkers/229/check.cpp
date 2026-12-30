#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n,x;
    if(!(in>>n>>x) || n<1){ printf("POINTS 0\n"); return 0; }
    vector<long long> t(n);
    for(long long i=0;i<n;i++){ if(!(in>>t[i])){ printf("POINTS 0\n"); return 0; } }
    ifstream out(argv[2]);
    vector<long long> vals; vals.reserve(40);
    long long z;
    while(out>>z){ vals.push_back(z); if(vals.size()>40) break; }
    if(vals.size()!=31){ printf("POINTS 0\n"); return 0; }
    long long claimed=vals[0];
    vector<long long> L(10),R(10),D(10);
    for(int i=0;i<10;i++){ L[i]=vals[1+3*i]; R[i]=vals[2+3*i]; D[i]=vals[3+3*i]; }
    if(claimed<0 || claimed>n){ printf("POINTS 0\n"); return 0; }
    for(int i=0;i<10;i++){
        if(L[i]<1||L[i]>R[i]||R[i]>n){ printf("POINTS 0\n"); return 0; }
        if(D[i] < -x || D[i] > x){ printf("POINTS 0\n"); return 0; }
    }
    vector<long long> diff(n+1,0);
    for(int i=0;i<10;i++){
        diff[L[i]-1]+=D[i];
        diff[R[i]]-=D[i];
    }
    vector<long long> a(n);
    long long cur=0;
    for(long long i=0;i<n;i++){ cur+=diff[i]; a[i]=t[i]+cur; }
    vector<long long> tails;
    tails.reserve(n);
    for(long long v: a){
        auto it=lower_bound(tails.begin(),tails.end(),v);
        if(it==tails.end()) tails.push_back(v);
        else *it=v;
    }
    long long len=(long long)tails.size();
    if(claimed != len){ printf("POINTS 0\n"); return 0; }
    double P;
    double a_ref=0.6*(double)n;
    double Plow=100.0*(double)len/(double)n;
    if(Plow<=60.0){
        P=Plow;
    } else {
        double r=(double)len/a_ref;
        P=60.0+log(r);
        if(P>100.0)P=100.0;
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
