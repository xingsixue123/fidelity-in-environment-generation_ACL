#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in),m=rd(in),caseid=case_no(argv[1]);
 const int ref[]={0,4200,4200,4154,4154,3000,1830,1599,3475,3512,3512};
 if(!in.ok||n<1||m<0||caseid<1||caseid>10)return finish(0);
 vector<pair<int,int>> edges;edges.reserve(m);
 for(int i=0;i<m;++i){int u=rd(in),v=rd(in);if(!in.ok)return finish(0);edges.push_back({u,v});}
 vector<uint8_t> chosen(n+1);int k=0;
 for(int i=1;i<=n;++i){long long x=rd(out);if(!out.ok||(x!=0&&x!=1))return finish(0);chosen[i]=x;k+=x;}
 if(!out.end())return finish(0);
 for(auto [u,v]:edges)if(chosen[u]&&chosen[v])return finish(0);
 return finish(max_score(k,ref[caseid]));
}
