#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;} ifstream f(argv[1]); long long n,m; f>>n>>m;
    Tokens t(argv[2]); long long k; if(!t.integer(k)||k<0||k>n*m){points(0);return 0;}
    vector<vector<int>> rows(n+1); unordered_set<long long> cells; cells.reserve(k*2+1);
    for(int i=0;i<k;i++){long long r,c;if(!t.integer(r)||!t.integer(c)||r<1||r>n||c<1||c>m||!cells.insert((r-1)*m+c).second){points(0);return 0;}rows[r].push_back(c);}
    if(!t.end()){points(0);return 0;}
    // Each column pair may occur in at most one row.
    long long work=0;for(auto &v:rows)work+=(long long)v.size()*(v.size()-1)/2;
    if(work<=2000000){
        unordered_set<long long> pairs; pairs.reserve(work*2+1);
        for(auto &v:rows){for(size_t i=0;i<v.size();i++)for(size_t j=i+1;j<v.size();j++){int a=min(v[i],v[j]),b=max(v[i],v[j]);if(!pairs.insert((long long)a*(m+1)+b).second){points(0);return 0;}}}
    }else{
        for(auto &v:rows)sort(v.begin(),v.end());
        for(int i=1;i<=n;i++)for(int j=i+1;j<=n;j++){
            auto &a=rows[i],&b=rows[j];size_t x=0,y=0;int common=0;
            while(x<a.size()&&y<b.size()){
                if(a[x]==b[y]){if(++common>=2){points(0);return 0;}x++;y++;}
                else if(a[x]<b[y])x++;else y++;
            }
        }
    }
    double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)(n*m)}));
    double low=100*min(1.,max(0.,k/(1.5*U)));
    points(low<=60?low:min(100.,60+log(k/(0.9*U))));
}
