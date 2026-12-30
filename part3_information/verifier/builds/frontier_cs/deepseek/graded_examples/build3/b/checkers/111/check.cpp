#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); long long n;
    if(!(fin>>n) || n<1){printf("POINTS 0\n");return 0;}
    ifstream fo(argv[2]);
    long long m;
    if(!(fo>>m)){printf("POINTS 0\n");return 0;}
    long long P2=1; while(P2<=n) P2<<=1;
    // maximum possible size from pair-count bound
    unsigned long long maxPairs=(unsigned long long)P2-1ULL;
    if(m<0 || m>1000000){printf("POINTS 0\n");return 0;}
    unsigned long long mc=(unsigned long long)m;
    if(mc>1 && mc*(mc-1)/2>maxPairs){printf("POINTS 0\n");return 0;}
    long long need=0; while((need+1)*(need+1)<=n/2) need++; // floor(sqrt(n/2))
    if(m<need){printf("POINTS 0\n");return 0;}
    vector<char> present(n+1,0);
    vector<unsigned int> a; a.reserve((size_t)m);
    for(long long i=0;i<m;i++){
        long long v;
        if(!(fo>>v) || v<1 || v>n){printf("POINTS 0\n");return 0;}
        if(present[v]){printf("POINTS 0\n");return 0;}
        present[v]=1; a.push_back((unsigned int)v);
    }
    string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
    vector<unsigned long long> seen((P2+63)/64,0);
    for(size_t i=0;i<a.size();i++){
        for(size_t j=i+1;j<a.size();j++){
            unsigned int x=a[i]^a[j];
            unsigned int idx=x>>6; unsigned long long bit=1ULL<<(x&63);
            if(seen[idx]&bit){printf("POINTS 0\n");return 0;}
            seen[idx]|=bit;
        }
    }
    long long R=1;
    { ifstream rf(argv[3]); long long r; if(rf>>r && r>0) R=r; }
    double X=(double)m;
    double L=60.0*X/(double)R;
    double P;
    if(L<=60.0) P=L;
    else P=min(100.0,60.0+log(X/(double)R));
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
