#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<3)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>1000000)return finish(0);ifstream in(argv[1]),out(argv[2]);int scenarios;if(!(in>>scenarios)||scenarios!=1)return finish(0);
    int n,m;if(!(in>>n>>m)||n<1||n>40)return finish(0);set<pair<int,int>>edges;
    for(int i=0,u,v;i<m;++i){if(!(in>>u>>v))return finish(0);if(u>v)swap(u,v);edges.insert({u,v});}
    int k;if(!(out>>k)||k<1||k>240)return finish(0);vector<int>width(k);for(int&x:width)if(!(out>>x)||x!=k)return finish(0);
    vector<vector<int>>a(k,vector<int>(k));vector<char>present(n+1);
    for(auto&row:a)for(int&x:row){if(!(out>>x)||x<1||x>n)return finish(0);present[x]=1;}
    string extra;if(out>>extra)return finish(0);for(int i=1;i<=n;++i)if(!present[i])return finish(0);
    set<pair<int,int>>seen;
    for(int r=0;r<k;++r)for(int c=0;c<k;++c)for(auto [dr,dc]:vector<pair<int,int>>{{0,1},{1,0}}){int rr=r+dr,cc=c+dc;if(rr>=k||cc>=k)continue;int u=a[r][c],v=a[rr][cc];if(u==v)continue;if(u>v)swap(u,v);if(!edges.count({u,v}))return finish(0);seen.insert({u,v});}
    if(seen!=edges)return finish(0);double low=60.0*max(0.0,(6.0-double(k)/n)/4.5);if(low<=60)return finish(low);
    return finish(min(100.0,60.0+log(1.5*n/k)));
}
