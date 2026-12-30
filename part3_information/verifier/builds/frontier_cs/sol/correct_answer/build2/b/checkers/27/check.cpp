#include "../common.hpp"
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]);int n,m;in>>n>>m;
    Reader out(argv[2]);long long kk;if(!out.integer(kk)||kk<0||kk>1LL*n*m){points(0);return 0;}
    int k=kk,groups=max(n,m),width=min(n,m);
    vector<vector<int>> cells(groups+1);
    for(int t=0;t<k;t++){long long r,c;if(!out.integer(r)||!out.integer(c)||r<1||r>n||c<1||c>m){points(0);return 0;}if(n>=m)cells[r].push_back(c);else cells[c].push_back(r);}
    if(!out.done()){points(0);return 0;}
    unordered_set<long long> pairs;pairs.reserve(min(1000000, k*8));
    for(auto&v:cells){sort(v.begin(),v.end());for(int i=1;i<(int)v.size();i++)if(v[i]==v[i-1]){points(0);return 0;}
        for(int i=0;i<(int)v.size();i++)for(int j=0;j<i;j++){long long key=1LL*v[j]*(width+1)+v[i];if(!pairs.insert(key).second){points(0);return 0;}}
    }
    double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)n*m}));
    points(maxscore(k,0.9*U,100.0*min(1.0,k/(1.5*U))));
}
