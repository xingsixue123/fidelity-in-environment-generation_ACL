#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); long long n,m; if(!(fin>>n>>m)){printf("POINTS 0\n");return 0;}
    ifstream fo(argv[2]); long long k; if(!(fo>>k) || k<0 || k>n*m){printf("POINTS 0\n");return 0;}
    vector<pair<int,int>> pts; pts.reserve((size_t)k);
    // store distinct positions using a hash set of packed keys
    unordered_set<unsigned long long> used; used.reserve((size_t)k*2+10);
    bool ok=true;
    for(long long i=0;i<k;i++){
        long long r,c; if(!(fo>>r>>c)){ok=false;break;}
        if(r<1||r>n||c<1||c>m){ok=false;break;}
        unsigned long long key=(unsigned long long)(r-1)*m+(c-1);
        if(used.count(key)){ok=false;break;}
        used.insert(key); pts.push_back({(int)r,(int)c});
    }
    string extra; if(ok && (fo>>extra)) ok=false;
    if(!ok){printf("POINTS 0\n");return 0;}
    // rectangle check, choose smaller dimension as rows
    long long R,C;
    vector<pair<int,int>> p2;
    if(n<=m){ R=n; C=m; p2=pts; }
    else { R=m; C=n; p2.reserve(pts.size()); for(auto &p:pts) p2.push_back({p.second,p.first}); }
    int W=(int)((C+63)/64);
    vector<vector<unsigned long long>> bits(R+1, vector<unsigned long long>(W,0));
    for(auto &p:p2){
        int r=p.first-1, c=p.second-1;
        bits[r][c>>6] |= 1ULL<<(c&63);
    }
    bool bad=false;
    for(int i=0;i<R && !bad;i++){
        for(int j=i+1;j<R && !bad;j++){
            int cnt=0;
            for(int w=0;w<W;w++){
                unsigned long long x=bits[i][w]&bits[j][w];
                if(x){ cnt+=__builtin_popcountll(x); if(cnt>=2){bad=true;break;} }
            }
        }
    }
    if(bad){printf("POINTS 0\n");return 0;}
    double U=floor(min(min((double)n*sqrt((double)m)+(double)m,(double)m*sqrt((double)n)+(double)n),(double)(n*m)));
    if(U<=0){printf("POINTS 0\n");return 0;}
    double a=0.9*U;
    double L=100.0*min(1.0,max(0.0,(double)k/(1.5*U)));
    double P;
    if(L<=60.0) P=L;
    else P=min(100.0,60.0+log((double)k/a));
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
