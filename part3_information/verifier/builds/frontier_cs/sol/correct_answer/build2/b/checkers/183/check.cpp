#include "../common.hpp"
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n,m,R;
    if(!(in>>n>>m)||!(ref>>R)||R<=0){points(0);return 0;}
    Reader out(argv[2]);vector<unsigned char> sel(n);int k=0;
    for(int i=0;i<n;i++){long long x;if(!out.integer(x)||(x!=0&&x!=1)){points(0);return 0;}sel[i]=x;k+=x;}
    if(!out.done()){points(0);return 0;}
    for(int i=0,u,v;i<m;i++){in>>u>>v;if(sel[u-1]&&sel[v-1]){points(0);return 0;}}
    points(maxscore(k,R,60.0*k/R));
}
