#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;}
    int n; if(!(fin>>n)){printf("POINTS 0\n");return 0;}
    vector<int> p(n);
    for(int i=0;i<n;i++) if(!(fin>>p[i])){printf("POINTS 0\n");return 0;}
    ifstream fout(argv[2]); if(!fout){printf("POINTS 0\n");return 0;}
    long long m; if(!(fout>>m)){printf("POINTS 0\n");return 0;}
    if(m<0 || m>4LL*n){printf("POINTS 0\n");return 0;}
    vector<int> cur=p;
    const long long CAP=4LL*n;
    for(long long it=0; it<m; it++){
        long long x,y; if(!(fout>>x>>y)){printf("POINTS 0\n");return 0;}
        if(x<=0||y<=0||x+y>=n){printf("POINTS 0\n");return 0;}
        vector<int> nxt; nxt.reserve(n);
        for(long long i=n-y;i<n;i++) nxt.push_back(cur[i]);
        for(long long i=x;i<n-y;i++) nxt.push_back(cur[i]);
        for(long long i=0;i<x;i++) nxt.push_back(cur[i]);
        cur.swap(nxt);
    }
    for(int i=0;i<n;i++) if(cur[i]!=i+1){printf("POINTS 0\n");return 0;}
    // Score
    if(m==0){printf("POINTS 100\n");return 0;}
    double a=2.0*n+1.0;
    double L=60.0*max(0.0,((double)(4LL*n-m))/(2.0*n-1.0));
    double P;
    if(L<=60.0) P=max(0.0,L);
    else { double r=a/(double)m; P=min(100.0,60.0+log(r)); }
    if(!isfinite(P))P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
