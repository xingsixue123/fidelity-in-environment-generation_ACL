#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n,m;f>>n>>m;Tokens t(argv[2]);
    vector<char> selected(n+1);long long x,k=0;
    for(int i=1;i<=n;i++){if(!t.integer(x)||(x!=0&&x!=1)){points(0);return 0;}selected[i]=x;k+=x;}
    if(!t.end()){points(0);return 0;}
    for(int i=0,u,v;i<m;i++){f>>u>>v;if(selected[u]&&selected[v]){points(0);return 0;}}
    static int R[]={4200,4200,4154,4154,3000,1830,1599,3475,3512,3512};
    int id=case_number(argv[1]);if(id<1||id>10){points(0);return 0;}
    double low=60.*k/R[id-1];points(low<=60?low:min(100.,60+log((double)k/R[id-1])));
}
