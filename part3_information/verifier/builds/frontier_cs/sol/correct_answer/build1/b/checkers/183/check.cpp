#include "../common.hpp"
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1]),out(argv[2],1'000'000),ref(argv[3],100);
    int n=in.integer(),m=in.integer();vector<pair<int,int>> e(m);
    for(auto &[u,v]:e){u=in.integer();v=in.integer();--u;--v;}
    vector<int>a(n);int k=0;for(int &x:a){x=out.integer();if(x!=0&&x!=1)return report(0);k+=x;}out.end();
    for(auto [u,v]:e)if(a[u]&&a[v])return report(0);
    int R=ref.integer();ref.end();if(R<=0)return report(0);
    return report(maxScore(k,R,60.0*k/R));
}catch(...){return report(0);}}
