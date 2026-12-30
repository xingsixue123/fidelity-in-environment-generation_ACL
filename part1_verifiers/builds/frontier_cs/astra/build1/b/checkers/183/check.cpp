#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]); int n,m;need(bool(in>>n>>m));
    Reader out(argv[2]);vector<int> a(n);int k=0;
    for(int &v:a){v=out.integer(0,1);k+=v;}out.finish();
    for(int i=0,u,v;i<m;i++){need(bool(in>>u>>v));need(!a[u-1]||!a[v-1]);}
    Reader ref(argv[3]);int R=ref.integer(1,n);return max_score(k,R);
});}
